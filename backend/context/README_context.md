# backend/context — Context, AST & Audit Database

Two modules: **skeletonizer.py** compresses a Python codebase into a compact
skeleton so the LLM context window is used efficiently. **ast_db.py** persists
task state, agent thoughts, and token telemetry in a SQLite database.

## Windows — how to run

```powershell
# Run all tests
Set-Location backend\context
C:\Users\rstuv\.local\bin\python3.15.exe test_context.py

# Skeleton of one file
C:\Users\rstuv\.local\bin\python3.15.exe -c "from skeletonizer import skeleton_of_file; print(skeleton_of_file('skeletonizer.py'))"

# Skeleton of the whole backend folder
C:\Users\rstuv\.local\bin\python3.15.exe -c "from skeletonizer import skeleton_of_folder; print(skeleton_of_folder('../'))"

# Recreate the database (delete first if schema changed)
Remove-Item -Force devswarm.db -ErrorAction SilentlyContinue
C:\Users\rstuv\.local\bin\python3.15.exe ast_db.py
```

## Public functions

| File | Function | Arguments | Returns | Purpose |
|---|---|---|---|---|
| skeletonizer.py | `skeleton_of_file(path)` | `Path` | `str` | AST skeleton of one `.py` file |
| skeletonizer.py | `skeleton_of_folder(folder)` | `Path` | `str` | Skeletons of all `.py` files in a folder (skips `__pycache__`, `venv`, etc.) |
| skeletonizer.py | `estimate_tokens(text)` | `str` | `int` | `len(text) // 4` — rough LLM token estimate |
| skeletonizer.py | `compression_stats(folder)` | `Path` | `dict` | `{tokens_before, tokens_after, tokens_saved, percent_saved, files_scanned}` |
| skeletonizer.py | `get_repo_summary(repo_path)` | `Path\|str` | `dict` | Same keys as `compression_stats` plus `summary` (the full skeleton text) |
| ast_db.py | `init_db(db_path)` | `str` | `None` | Create tables if they don't exist (idempotent) |
| ast_db.py | `get_connection(db_path)` | `str` | `Connection` | Open SQLite connection with `PRAGMA foreign_keys = ON` |
| ast_db.py | `create_task(task_id, description, branch_name, db_path)` | `str, str, str\|None, str` | `None` | Insert a task row (status = `queued`) |
| ast_db.py | `log_thought(task_id, agent_role, explanation, step_number, why_this_decision, db_path)` | see below | `int` | Insert a thought row; returns its auto-increment id |
| ast_db.py | `get_task_history(task_id, db_path)` | `str, str` | `dict\|None` | Return `{task, thoughts}` or `None` if task not found |
| ast_db.py | `log_telemetry(task_id, tokens_before, tokens_after, execution_seconds, db_path)` | `str, int, int, float\|None, str` | `int` | Insert a telemetry row; returns its auto-increment id |
| ast_db.py | `update_status(task_id, status, risk_score, db_path)` | `str, str, str\|None, str` | `None` | Update task status (accepts display labels); raises `ValueError` if task missing |
| ast_db.py | `normalize_status(status)` | `str` | `str` | Strip, lowercase, replace spaces/hyphens with `_` |

## Table schemas

**tasks**

| Column | Type | Notes |
|---|---|---|
| id | TEXT PK | maps to `SubTask.task_id` |
| description | TEXT NOT NULL | maps to `SubTask.description` |
| status | TEXT | `queued` · `coding` · `testing` · `review` · `ready_to_merge` · `needs_human_help` |
| branch_name | TEXT | nullable |
| risk_score | TEXT | `LOW` · `MEDIUM` · `HIGH` · `NULL`; maps to `ReviewerVerdict.risk_score` |
| created_at | TEXT | auto-filled by SQLite |

**thoughts**

| Column | Type | Notes |
|---|---|---|
| id | INTEGER PK AUTOINCREMENT | |
| task_id | TEXT FK→tasks.id | |
| agent_role | TEXT | `planner` · `coder` · `reviewer` · `test_writer` |
| step_number | INTEGER | nullable; maps to `ExplainabilityLog.step_number` |
| explanation | TEXT NOT NULL | maps to `ExplainabilityLog.human_explanation` |
| why_this_decision | TEXT | nullable; maps to `ExplainabilityLog.why_this_decision` |
| created_at | TEXT | auto-filled |

**telemetry** — `id`, `task_id FK`, `tokens_before INT`, `tokens_after INT`, `execution_seconds REAL`, `created_at TEXT`

## Mapping to schemas.py

| schemas.py field | DB column |
|---|---|
| `SubTask.task_id` | `tasks.id` |
| `SubTask.description` | `tasks.description` |
| `ReviewerVerdict.risk_score` | `tasks.risk_score` |
| `ExplainabilityLog.step_number` | `thoughts.step_number` |
| `ExplainabilityLog.human_explanation` | `thoughts.explanation` |
| `ExplainabilityLog.why_this_decision` | `thoughts.why_this_decision` |

## Copy-paste example (all 6 public functions)

```python
import tempfile, os
from pathlib import Path
from skeletonizer import get_repo_summary
from ast_db import init_db, create_task, log_telemetry, log_thought, update_status, get_task_history

# --- setup: temporary database so this example is self-contained ---
fd, DB = tempfile.mkstemp(suffix=".db")
os.close(fd)
init_db(DB)

# 1. get_repo_summary – compress the codebase and measure tokens saved
summary = get_repo_summary(Path(__file__).parent)
print(f"Files scanned: {summary['files_scanned']}")
print(f"Tokens saved:  {summary['tokens_saved']} ({summary['percent_saved']:.1f}%)")

# 2. create_task – register a new task (status starts as 'queued')
create_task("task-example", "Build the divide endpoint", branch_name="feature/divide", db_path=DB)

# 3. log_telemetry – store the token numbers alongside the task
log_telemetry("task-example", summary["tokens_before"], summary["tokens_after"], db_path=DB)

# 4. log_thought – record one thought per agent that ran
log_thought("task-example", "planner", "Split into 2 subtasks.", db_path=DB)
log_thought("task-example", "coder",   "Implemented divide().",  step_number=1, db_path=DB)
log_thought("task-example", "test_writer", "Generated 5 pytest cases.", step_number=1, db_path=DB)
log_thought("task-example", "reviewer", "Looks clean.", db_path=DB)

# 5. update_status – advance status using the orchestrator's display labels
update_status("task-example", "Coding",         db_path=DB)
update_status("task-example", "Testing",        db_path=DB)
update_status("task-example", "Ready to Merge", db_path=DB)

# 6. get_task_history – read everything back (None → 404 in the API layer)
history = get_task_history("task-example", db_path=DB)
print(f"Status: {history['task']['status']}")
print(f"Thoughts: {len(history['thoughts'])}")

os.unlink(DB)
```

See [integration_notes.md](integration_notes.md) for orchestrator hookup details.
