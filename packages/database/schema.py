"""SQLite schema for the NyayaBot offline-first database.

Every table is defined here as a single SCHEMA_SQL string so that migrations,
tests, and connections load a single source of truth.

Architecture decisions (from review, 2026-07-15):
  - ON DELETE RESTRICT: SQL DELETE on cases is blocked.  Only the domain
    aggregate tombstone path (Case.delete_case → CaseRepository.save)
    marks is_deleted=1.  Accidental or malicious SQL DELETE raises a
    foreign-key error and preserves all child data and audit trails.
  - CHECK constraints for every domain enum column: defence-in-depth
    against misspelled values from restore, repair, or migration scripts.
  - JSON validation for json/text columns (SQLite ≥3.38 on Python ≥3.11).
  - fact_corrections for traceable correction lineage.
"""

SCHEMA_SQL = """

-- ---------------------------------------------------------------------------
-- Schema version tracking (managed by the migration system)
-- ---------------------------------------------------------------------------
CREATE TABLE schema_migrations (
    version     INTEGER PRIMARY KEY,
    checksum    TEXT NOT NULL,
    applied_at  TEXT NOT NULL
);

-- ---------------------------------------------------------------------------
-- 1. CASES — the aggregate root
-- ---------------------------------------------------------------------------
CREATE TABLE cases (
    id               TEXT PRIMARY KEY,
    owner            TEXT NOT NULL,
    jurisdiction     TEXT NOT NULL
                     CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA', 'IN-TN',
                                             'IN-WB', 'IN-GJ', 'IN-UP', 'IN-RJ')),
    language         TEXT NOT NULL,
    retention_state  TEXT NOT NULL
                     CHECK (retention_state IN ('standard_3yr', 'extended_7yr', 'permanent')),
    state            TEXT NOT NULL
                     CHECK (state IN ('Open', 'Intake', 'Researching', 'Planning',
                                      'Drafting', 'Review', 'Closed', 'Escalated', 'Archived')),
    revision         INTEGER NOT NULL DEFAULT 1,
    created_at       TEXT NOT NULL,
    updated_at       TEXT NOT NULL,
    is_deleted       INTEGER NOT NULL DEFAULT 0
                     CHECK (is_deleted IN (0, 1))
);

CREATE INDEX idx_cases_owner ON cases(owner);
CREATE INDEX idx_cases_state ON cases(state);

-- ---------------------------------------------------------------------------
-- 2. FACTS — versioned, immutable child of Case
-- ---------------------------------------------------------------------------
CREATE TABLE facts (
    id                TEXT NOT NULL,
    case_id           TEXT NOT NULL,
    value             TEXT NOT NULL,
    sensitivity       TEXT NOT NULL
                      CHECK (sensitivity IN ('standard', 'sensitive', 'restricted')),
    provenance        TEXT NOT NULL
                      CHECK (json_valid(provenance)),
    status            TEXT NOT NULL
                      CHECK (status IN ('unknown', 'proposed', 'confirmed',
                                        'corrected', 'contested', 'deleted')),
    confidence        REAL NOT NULL
                      CHECK (confidence >= 0.0 AND confidence <= 1.0),
    created_at        TEXT NOT NULL,
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_facts_case ON facts(case_id);
CREATE INDEX idx_facts_status ON facts(case_id, status);

-- ---------------------------------------------------------------------------
-- 2b. FACT CORRECTIONS — fact corrections lineage (R6)
-- ---------------------------------------------------------------------------
CREATE TABLE fact_corrections (
    case_id            TEXT NOT NULL,
    fact_id            TEXT NOT NULL,
    corrected_fact_id  TEXT NOT NULL,
    created_at         TEXT NOT NULL,
    PRIMARY KEY (case_id, fact_id),
    UNIQUE (case_id, corrected_fact_id),
    FOREIGN KEY (case_id, fact_id) REFERENCES facts(case_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (case_id, corrected_fact_id) REFERENCES facts(case_id, id) ON DELETE RESTRICT,
    CHECK (fact_id != corrected_fact_id)
);

CREATE INDEX idx_fact_corrections_case ON fact_corrections(case_id);

-- ---------------------------------------------------------------------------
-- 3. EVIDENCE — metadata only; blobs live in content-addressed file store
-- ---------------------------------------------------------------------------
CREATE TABLE evidence (
    id               TEXT NOT NULL,
    case_id          TEXT NOT NULL,
    integrity_hash   TEXT NOT NULL,
    origin           TEXT NOT NULL,
    access_scope     TEXT NOT NULL
                     CHECK (access_scope IN ('case_private', 'legal_aid', 'public_record')),
    parser_state     TEXT NOT NULL
                     CHECK (parser_state IN ('pending', 'parsed', 'quarantined')),
    created_at       TEXT NOT NULL,
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_evidence_case ON evidence(case_id);

-- ---------------------------------------------------------------------------
-- 4. DRAFTS — immutable template artifacts
-- ---------------------------------------------------------------------------
CREATE TABLE drafts (
    id                   TEXT NOT NULL,
    case_id              TEXT NOT NULL,
    template_version     TEXT NOT NULL,
    verification_state   TEXT NOT NULL
                         CHECK (verification_state IN ('pending', 'passed', 'failed')),
    approval_state       TEXT NOT NULL
                         CHECK (approval_state IN ('draft', 'approved')),
    fact_bindings        TEXT NOT NULL
                         CHECK (json_valid(fact_bindings)),
    placeholders         TEXT NOT NULL
                         CHECK (json_valid(placeholders)),
    created_at           TEXT NOT NULL,
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_drafts_case ON drafts(case_id);

-- ---------------------------------------------------------------------------
-- 5. DELEGATION GRANTS — owner-authorized, revocable
-- ---------------------------------------------------------------------------
CREATE TABLE delegation_grants (
    grant_id             TEXT NOT NULL,
    case_id              TEXT NOT NULL,
    delegatee_id         TEXT NOT NULL,
    delegated_by_owner   TEXT NOT NULL,
    scope                TEXT NOT NULL,
    granted_at           TEXT NOT NULL,
    expires_at           TEXT,
    revoked              INTEGER NOT NULL DEFAULT 0
                         CHECK (revoked IN (0, 1)),
    PRIMARY KEY (case_id, grant_id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_grants_delegatee ON delegation_grants(delegatee_id);
CREATE INDEX idx_grants_case ON delegation_grants(case_id, revoked);

-- ---------------------------------------------------------------------------
-- 6. CASE EVENTS — append-only, versioned, redactable (R5)
-- ---------------------------------------------------------------------------
CREATE TABLE case_events (
    event_id          TEXT PRIMARY KEY,
    case_id           TEXT NOT NULL,
    revision          INTEGER NOT NULL,
    correlation_id    TEXT NOT NULL,
    timestamp         TEXT NOT NULL,
    schema_version    TEXT NOT NULL,
    event_type        TEXT NOT NULL,
    payload           TEXT NOT NULL
                      CHECK (json_valid(payload)),
    payload_digest    TEXT NOT NULL,
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_case_events_case ON case_events(case_id, revision);
CREATE INDEX idx_case_events_type ON case_events(case_id, event_type);

-- ---------------------------------------------------------------------------
-- 7. AUDIT EVENTS — structurally append-only, may outlive Case
-- ---------------------------------------------------------------------------
CREATE TABLE audit_events (
    id                   TEXT PRIMARY KEY,
    case_id              TEXT NOT NULL,
    action               TEXT NOT NULL,
    actor                TEXT NOT NULL,
    component_versions   TEXT NOT NULL
                         CHECK (json_valid(component_versions)),
    policy_result        TEXT NOT NULL,
    correlation_id       TEXT NOT NULL,
    timestamp            TEXT NOT NULL,
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_audit_case ON audit_events(case_id, timestamp);

-- ---------------------------------------------------------------------------
-- 8. LEGAL ISSUES — domain classification
-- ---------------------------------------------------------------------------
CREATE TABLE legal_issues (
    id                          TEXT NOT NULL,
    case_id                     TEXT NOT NULL,
    jurisdiction                TEXT NOT NULL
                                CHECK (jurisdiction IN ('IN', 'IN-DL', 'IN-MH', 'IN-KA',
                                                        'IN-TN', 'IN-WB', 'IN-GJ', 'IN-UP',
                                                        'IN-RJ')),
    timeframe                   TEXT NOT NULL,
    status                      TEXT NOT NULL
                                CHECK (status IN ('candidate', 'active', 'ruled_out')),
    alternative_classifications TEXT NOT NULL
                                CHECK (json_valid(alternative_classifications)),
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_legal_issues_case ON legal_issues(case_id);

-- ---------------------------------------------------------------------------
-- 9. APPLICABLE LAWS — linked to legal issues
-- ---------------------------------------------------------------------------
CREATE TABLE applicable_laws (
    id                        TEXT NOT NULL,
    case_id                   TEXT NOT NULL,
    legal_issue_id            TEXT NOT NULL,
    authority_version         TEXT NOT NULL,
    effective_period_start    TEXT NOT NULL,
    effective_period_end      TEXT,
    applicability_rationale   TEXT NOT NULL,
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id, legal_issue_id)
        REFERENCES legal_issues(case_id, id) ON DELETE RESTRICT
);

CREATE INDEX idx_applicable_laws_case ON applicable_laws(case_id);

-- ---------------------------------------------------------------------------
-- 10. CITATIONS — anchored to applicable laws
-- ---------------------------------------------------------------------------
CREATE TABLE citations (
    id                       TEXT NOT NULL,
    case_id                  TEXT NOT NULL,
    applicable_law_id        TEXT,
    anchor_source_collection TEXT NOT NULL,
    anchor_version_id        TEXT NOT NULL,
    anchor_section           TEXT NOT NULL,
    anchor_paragraph         TEXT,
    anchor_page              INTEGER,
    verification_result      TEXT NOT NULL
                             CHECK (verification_result IN ('verified', 'unverified', 'disputed')),
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id, applicable_law_id)
        REFERENCES applicable_laws(case_id, id) ON DELETE RESTRICT
);

CREATE INDEX idx_citations_case ON citations(case_id);

-- ---------------------------------------------------------------------------
-- 11. STRATEGIES — action plans
-- ---------------------------------------------------------------------------
CREATE TABLE strategies (
    id            TEXT NOT NULL,
    case_id       TEXT NOT NULL,
    assumptions   TEXT NOT NULL
                  CHECK (json_valid(assumptions)),
    dependencies  TEXT NOT NULL
                  CHECK (json_valid(dependencies)),
    action_risk   TEXT NOT NULL
                  CHECK (action_risk IN ('routine', 'sensitive', 'high', 'emergency')),
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_strategies_case ON strategies(case_id);

-- ---------------------------------------------------------------------------
-- 11b. STRATEGY CITATIONS — link table for Strategy.citations (R1)
-- ---------------------------------------------------------------------------
CREATE TABLE strategy_citations (
    case_id      TEXT NOT NULL,
    strategy_id  TEXT NOT NULL,
    citation_id  TEXT NOT NULL,
    PRIMARY KEY (case_id, strategy_id, citation_id),
    FOREIGN KEY (case_id, strategy_id) REFERENCES strategies(case_id, id) ON DELETE RESTRICT,
    FOREIGN KEY (case_id, citation_id) REFERENCES citations(case_id, id) ON DELETE RESTRICT
);

CREATE INDEX idx_strategy_citations_case ON strategy_citations(case_id);

-- ---------------------------------------------------------------------------
-- 12. TIMELINE EVENTS — jurisdiction-aware deadlines
-- ---------------------------------------------------------------------------
CREATE TABLE timeline_events (
    id                   TEXT NOT NULL,
    case_id              TEXT NOT NULL,
    source               TEXT NOT NULL,
    date_certainty       TEXT NOT NULL
                         CHECK (date_certainty IN ('certain', 'approximate', 'estimated')),
    timezone             TEXT NOT NULL,
    event_date           TEXT NOT NULL,
    computation_inputs   TEXT NOT NULL
                         CHECK (json_valid(computation_inputs)),
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_timeline_events_case ON timeline_events(case_id);

-- ---------------------------------------------------------------------------
-- 13. TRUST REPORTS — assurance findings
-- ---------------------------------------------------------------------------
CREATE TABLE trust_reports (
    id                  TEXT NOT NULL,
    case_id             TEXT NOT NULL,
    coverage            TEXT NOT NULL,
    freshness           TEXT NOT NULL,
    fact_completeness   TEXT NOT NULL,
    privacy             TEXT NOT NULL,
    risk                TEXT NOT NULL
                        CHECK (risk IN ('routine', 'sensitive', 'high', 'emergency')),
    limitations         TEXT NOT NULL
                        CHECK (json_valid(limitations)),
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_trust_reports_case ON trust_reports(case_id);

-- ---------------------------------------------------------------------------
-- 14. USER GOALS — child of Case
-- ---------------------------------------------------------------------------
CREATE TABLE user_goals (
    id           TEXT NOT NULL,
    case_id      TEXT NOT NULL,
    source_text  TEXT NOT NULL,
    language     TEXT NOT NULL,
    intent       TEXT NOT NULL,
    status       TEXT NOT NULL
                 CHECK (status IN ('active', 'completed', 'cancelled')),
    PRIMARY KEY (case_id, id),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_user_goals_case ON user_goals(case_id);

-- ---------------------------------------------------------------------------
-- 15. OPERATIONS — idempotency key tracking
-- ---------------------------------------------------------------------------
CREATE TABLE operations (
    case_id           TEXT NOT NULL,
    idempotency_key   TEXT NOT NULL,
    command_type      TEXT NOT NULL,
    request_digest    TEXT NOT NULL,
    status            TEXT NOT NULL
                      CHECK (status IN ('pending', 'completed', 'failed')),
    result_revision   INTEGER,
    result_reference  TEXT,
    created_at        TEXT NOT NULL,
    updated_at        TEXT NOT NULL,
    PRIMARY KEY (case_id, idempotency_key),
    FOREIGN KEY (case_id) REFERENCES cases(id) ON DELETE RESTRICT
);

CREATE INDEX idx_operations_case ON operations(case_id);

-- Triggers for block deletes and updates
CREATE TRIGGER block_cases_delete
BEFORE DELETE ON cases
BEGIN
    SELECT RAISE(ABORT, 'Direct SQL deletion of cases is blocked. Use soft delete (is_deleted=1) instead.');
END;

CREATE TRIGGER block_case_events_update
BEFORE UPDATE ON case_events
BEGIN
    SELECT RAISE(ABORT, 'Updates to case_events are not allowed (append-only).');
END;

CREATE TRIGGER block_case_events_delete
BEFORE DELETE ON case_events
BEGIN
    SELECT RAISE(ABORT, 'Deletions from case_events are not allowed (append-only).');
END;

CREATE TRIGGER block_audit_events_update
BEFORE UPDATE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'Updates to audit_events are not allowed (append-only).');
END;

CREATE TRIGGER block_audit_events_delete
BEFORE DELETE ON audit_events
BEGIN
    SELECT RAISE(ABORT, 'Deletions from audit_events are not allowed (append-only).');
END;
""".lstrip('\n')
