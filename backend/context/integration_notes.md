# Integration Notes — Context & Audit DB (Day 9)

> Written for teammates who own `backend/agents/orchestrator.py` and `backend/agents/cli.py`.
> Read-only for everyone except the Context/AST Lead.

---

## 1. Where to call my functions (with real variable names from your code)

| Moment in orchestrator.py | My function to call | Copy-paste example |
|---|---|---|
| Start of `execute_subtask_pipeline()`, after `wt_path = …` | `create_task()` | `create_task(subtask.task_id, subtask.description, branch_name=f"swarm/{subtask.task_id}", db_path=DB)` |
| After `run_full_swarm` obtains the repo skeleton | `get_repo_summary()` + `log_telemetry()` | `s = get_repo_summary("backend"); log_telemetry(subtask.task_id, s["tokens_before"], s["tokens_after"], db_path=DB)` |
| After each `coder_step = self.run_coder(…)` inside the retry loop | `log_thought()` | `log_thought(subtask.task_id, "coder", coder_step.explainability_log.human_explanation, step_number=attempt, why_this_decision=coder_step.explainability_log.why_this_decision, db_path=DB)` |
| After `review_verdict = self.run_reviewer(git_diff)` | `log_thought()` + `update_status()` | `log_thought(subtask.task_id, "reviewer", review_verdict.notes, db_path=DB)` |
| When `final_status` is set at end of pipeline | `update_status()` | `update_status(subtask.task_id, STATUS_MAP[final_status], risk_score=review_verdict.risk_score, db_path=DB)` |
| In `cli.py` approval gate: user clicks 'y' → merge, 'N' → reject | `update_status()` | `update_status(task_id, "ready_to_merge", db_path=DB)` or `update_status(task_id, "needs_human_help", db_path=DB)` |
| Anywhere a task summary is needed for the UI | `get_task_history()` | `history = get_task_history(task_id, db_path=DB)  # None → 404` |

> **Import line to add** (top of orchestrator.py or a new glue module):
> ```python
> from backend.context.ast_db import create_task, log_thought, log_telemetry, update_status, get_task_history
> from backend.context.skeletonizer import get_repo_summary
> ```

---

## 2. Allowed values

| Field | Allowed values |
|---|---|
| `tasks.status` | `queued` · `coding` · `testing` · `review` · `ready_to_merge` · `needs_human_help` |
| `thoughts.agent_role` | `planner` · `coder` · `reviewer` |
| `tasks.risk_score` | `LOW` · `MEDIUM` · `HIGH` · `NULL` |

---

## 3. Mismatches — questions for the orchestrator owner

| # | Their string (orchestrator.py line) | Stored as | Action needed |
|---|---|---|---|
| M1 | `"Generating Tests"` (line 158) — passed to `_notify()` | *(no match even after normalisation → `generating_tests`)* | **Open Q for orchestrator owner:** Should this be stored as `status = "coding"` (closest match) or do we need a new status value added to the DB? |
| M2 | `"Coding"` (line 173) | `coding` | ✅ **No change needed** — `update_status()` now accepts this display label directly. |
| M3 | `"Testing"` (line 189) | `testing` | ✅ **No change needed** — `update_status()` now accepts this display label directly. |
| M4 | `"Review"` (line 200) | `review` | ✅ **No change needed** — `update_status()` now accepts this display label directly. |
| M5 | `"Ready to Merge"` (line 202) | `ready_to_merge` | ✅ **No change needed** — `update_status()` now accepts this display label directly. |
| M6 | `"Needs Human Help"` (line 209) | `needs_human_help` | ✅ **No change needed** — `update_status()` now accepts this display label directly. |
| M7 | `run_test_writer()` produces a `TestSuiteStep` — no `agent_role` for test-writer in DB | `thoughts.agent_role` only allows `planner`, `coder`, `reviewer` | **Open Q for orchestrator owner:** Should test-writer thoughts be stored under role `"coder"` (since it generates code) or should we add `"test_writer"` as a new allowed role? |
| M8 | `cli.py` line 29: passes a hardcoded string as `repo_skeleton` | `get_repo_summary("backend")["summary"]` | **Open Q for CLI owner:** Replace the hardcoded skeleton string with `get_repo_summary("backend")["summary"]` to use real AST data. |

---

## 4. Duplicate state storage — risk

`orchestrator.py` stores `thought_history` as a plain Python list in memory (line 168) and returns it in the payload dict (line 219). `cli.py` prints it to the terminal (lines 42–44). **Neither persists it.** The database is the only durable store — so my functions must be called during the pipeline, not after.

---

*Import path: `from backend.context.ast_db import …` · `from backend.context.skeletonizer import get_repo_summary`*

