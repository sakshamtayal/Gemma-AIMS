## 2026-07-15T02:47:49Z

You are teamwork_preview_explorer_schema_3. Your working directory is `/home/lakshay/Desktop/projects/gemma/.agents/teamwork_preview_explorer_schema_3`.
Your task is to analyze the requirements in `/home/lakshay/Desktop/projects/gemma/.agents/ORIGINAL_REQUEST.md` regarding triggers (blocking direct deletes on `cases`, and blocking updates/deletes on `case_events` and `audit_events`), and the `fact_corrections` table (which represents lineage relationally, removing `superseded_by_id` from facts).
Design the SQL for these triggers and the `fact_corrections` table, including indexes and foreign keys.
Write your findings and a recommended fix strategy to `analysis.md` in your working directory. Then send a message to your parent.
