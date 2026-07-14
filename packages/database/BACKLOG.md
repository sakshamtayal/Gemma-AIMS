# Database Contract Backlog

These items are deliberately deferred. They are architectural decisions, not
Task 2 schema work, and must be completed before their named implementation
step begins.

## Before Task 6: ArtifactStore Contract

Define the public `ArtifactStore` contract before evidence/blob staging is
implemented. Decide the opaque handle representation, content and ciphertext
integrity checks, staging/commit/rollback lifecycle, per-Case encryption-key
scope, and deletion/garbage-collection behavior. The contract must not make
artifact storage responsible for Case authorization or metadata mutation.

## Before Workflow Wiring: CommitResult Value Object

Define a typed `CommitResult` before repositories are wired to workflow/API.
It must identify the durable Case revision, idempotency outcome, persisted
event/audit references, and any operation result reference needed by callers.
Do not overload the returned `Case` with transport or persistence metadata.
