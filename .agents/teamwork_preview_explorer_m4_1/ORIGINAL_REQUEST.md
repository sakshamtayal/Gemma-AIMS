## 2026-07-15T09:03:41Z
You are Explorer 1 for Milestone 4 (Tool Implementations).
Your workspace is /home/lakshay/Desktop/projects/gemma.
Your task:
1. Research the 8 tools to implement: search_laws, search_judgments, ask_user, draft_notice, draft_rti, draft_complaint, verify_citation, terminate.
2. Specifically, look at `packages/workflow/tools/base.py` and `packages/workflow/tool_registry.py` to identify the Tool protocol constraints.
3. Review the current stubs for these 8 tools inside `packages/workflow/tools/`.
4. Inspect the existing test suites in the packages to see how the Case entity (from `packages/domain`), RAG search/lookup engines, and ShieldAI verifiers/guards are instantiated and used in other packages or tests.
5. Identify the exact Python modules/imports needed to connect these tools with packages/rag, packages/shieldai, packages/database, and packages/domain.
6. Write your analysis and findings in a report at `/home/lakshay/Desktop/projects/gemma/.agents/teamwork_preview_explorer_m4_1/analysis.md` and a handoff at `/home/lakshay/Desktop/projects/gemma/.agents/teamwork_preview_explorer_m4_1/handoff.md`.
