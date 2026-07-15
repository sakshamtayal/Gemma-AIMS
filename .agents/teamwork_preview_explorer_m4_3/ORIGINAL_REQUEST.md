## 2026-07-15T09:03:41Z
You are Explorer 3 for Milestone 4 (Tool Implementations).
Your workspace is /home/lakshay/Desktop/projects/gemma.
Your task:
1. Design the parameter schemas (JSON schema dicts) and implementation details for the remaining 3 tools:
   - `ask_user`: requests clarification/input, suspends the loop, and updates the Case.
   - `verify_citation`: interacts with ShieldAI's verifier/guards to validate citation existence and integrity.
   - `terminate`: stops the loop, transitions/commits case state, and sets target goal.
2. Verify how the Case aggregate root (from `packages/domain`) is mutated, how events are added (if any), and how state transitions are triggered or checked.
3. Check how ShieldAI verifiers are constructed (e.g. `CitationVerifier`, `CitationExistenceChecker`, `CitationIntegrityChecker`) and run.
4. Write your analysis and findings in a report at `/home/lakshay/Desktop/projects/gemma/.agents/teamwork_preview_explorer_m4_3/analysis.md` and a handoff at `/home/lakshay/Desktop/projects/gemma/.agents/teamwork_preview_explorer_m4_3/handoff.md`.
