# backend/context — Context, AST & Audit Database

Three modules: **skeletonizer.py** compresses Python into class/function
signatures. **ast_db.py** stores tasks, thoughts, and telemetry in SQLite.
**context_builder.py** ranks those skeletons against a task and packs them
into a **2,500-token budget** so a 4,096-token model still has room for the
system prompt, the task text, and its reply.

## Windows — how to run

```powershell
Set-Location backend\context
C:\Users\rstuv\.local\bin\python3.15.exe test_context.py
C:\Users\rstuv\.local\bin\python3.15.exe context_benchmark.py
C:\Users\rstuv\.local\bin\python3.15.exe ast_db.py
```

## Public functions

| File | Function | Returns | Purpose |
|---|---|---|---|
| skeletonizer.py | `skeleton_of_file(path)` | `str` | AST skeleton of one `.py` file |
| skeletonizer.py | `skeleton_of_folder(folder)` | `str` | All `.py` skeletons (skips `__pycache__`, `venv`, …) |
| skeletonizer.py | `estimate_tokens(text)` | `int` | `len(text) // 4` |
| skeletonizer.py | `compression_stats(folder)` | `dict` | Token counts for a full-folder skeleton |
| skeletonizer.py | `get_repo_summary(repo_path)` | `dict` | `summary` + compression stats |
| context_builder.py | `extract_keywords(text)` | `list[str]` | Unique 3+ letter words, stop words removed |
| context_builder.py | `score_file(rel_path, skeleton, keywords)` | `int` | +3 per path hit, +1 per skeleton hit |
| context_builder.py | `build_context(repo_path, task_description, max_tokens=2500)` | `dict` | Ranked, budgeted context (never cuts a fitting skeleton) |
| context_builder.py | `build_and_log_context(task_id, repo_path, task_description, …)` | `dict` | Same dict + one telemetry row + one thought |
| ast_db.py | `init_db` / `get_connection` | — | Schema + FK-on connection |
| ast_db.py | `create_task` / `log_thought` / `log_telemetry` / `update_status` | — | Writes (IntegrityError on bad ids/roles) |
| ast_db.py | `get_task_history(task_id)` | `dict\|None` | `{task, thoughts}` or `None` → 404 |
| ast_db.py | `normalize_status(status)` | `str` | Display labels → snake_case |

`build_context` dict: `context`, `files_included`, `files_skipped`, `files_total`,
`tokens_before`, `tokens_context`, `tokens_saved`, `percent_saved`, `elapsed_seconds`.

## Tables (SQLite)

- **tasks** — `id` (`SubTask.task_id`), `description`, `status` (`queued` · `coding` ·
  `testing` · `review` · `ready_to_merge` · `needs_human_help`), `branch_name`,
  `risk_score` (`LOW`/`MEDIUM`/`HIGH`/`NULL`), `created_at`
- **thoughts** — `task_id` FK, `agent_role` (`planner`/`coder`/`reviewer`/`test_writer`),
  `step_number`, `explanation`, `why_this_decision`
- **telemetry** — `tokens_before`, `tokens_after` (context tokens in Week 3),
  `execution_seconds`

## Tiny example

```python
from pathlib import Path
from context_builder import build_context, build_and_log_context
from ast_db import init_db, create_task

backend = Path(__file__).resolve().parent.parent
print(build_context(backend, "add an API endpoint")["percent_saved"])

init_db("devswarm.db")
create_task("t1", "add an API endpoint")
ctx = build_and_log_context("t1", str(backend), "add an API endpoint")["context"]
```

See [integration_notes.md](integration_notes.md) for orchestrator / CLI hookup.
