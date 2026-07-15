## 2026-07-15T07:12:17Z
You are a teamwork_preview_worker (Worker for Milestone 1).
Your working directory is /home/lakshay/Desktop/projects/gemma/.agents/worker_m1/.
Your task is to implement Milestone 1: Abstraction layer structures and schemas.
Refer to the analysis reports from the Explorers:
- /home/lakshay/Desktop/projects/gemma/.agents/explorer_m1_1/analysis.md
- /home/lakshay/Desktop/projects/gemma/.agents/explorer_m1_3/analysis.md
You must implement the following files:
1. `packages/ai/errors.py`: Exception classes.
2. `packages/ai/interfaces.py`: Pydantic V2 schemas for AIRequest, AIResponse, and the abstract base class AIModelAdapter.
3. `packages/ai/__init__.py`: Export exceptions and schemas (no InferenceEngine yet, as it's not implemented).
4. `packages/ai/pyproject.toml`: The pyproject file for setuptools.
5. `packages/ai/tests/test_interfaces.py`: Unit tests to verify exceptions, schemas, and adapter abstract class as proposed in the analysis.

MANDATORY INTEGRITY WARNING:
DO NOT CHEAT. All implementations must be genuine. DO NOT hardcode test results, create dummy/facade implementations, or circumvent the intended task. A Forensic Auditor will independently verify your work. Integrity violations WILL be detected and your work WILL be rejected.

Make the files, run python unit tests using `python -m unittest packages.ai.tests.test_interfaces -v` or `python -m unittest discover -s packages/ai/tests -p "test_*.py" -v` and make sure they pass cleanly.
Write your progress in /home/lakshay/Desktop/projects/gemma/.agents/worker_m1/progress.md and write a handoff.md in your working directory when done.
Send a message with your report path to your parent conversation ID: eb4dbfc0-8114-4287-99de-4c4053c5c6d2.
