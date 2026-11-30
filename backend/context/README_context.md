# backend/context — Context, AST & Audit Database

**skeletonizer.py** compresses Python to signatures. **ast_db.py** stores tasks,
thoughts and telemetry in SQLite. **context_builder.py** ranks skeletons against
a task and packs them into a **2,500-token budget** (a 4,096-token window still
needs room for the system prompt, the task, and the reply). **audit_check.py**
inspects the DB. **metrics_export.py** writes CSV/JSON/Markdown plus an SVG chart.

## Windows — how to run

```powershell
Set-Location backend\context
C:\Users\rstuv\.local\bin\python3.15.exe test_context.py
C:\Users\rstuv\.local\bin\python3.15.exe context_benchmark.py
C:\Users\rstuv\.local\bin\python3.15.exe run_benchmark_export.py
C:\Users\rstuv\.local\bin\python3.15.exe audit_check.py devswarm.db
C:\Users\rstuv\.local\bin\python3.15.exe ast_db.py
```

`run_benchmark_export.py` uses a **temp** database (deleted afterwards) and writes
`backend/context/reports/` (`telemetry.csv`, `summary.json`, `report.md`, `chart.html`).
Open `chart.html` by double-clicking; the bars are inline SVG (no extra libraries).

## Public functions

| File | Function | Purpose |
|---|---|---|
| skeletonizer.py | `skeleton_of_file` / `skeleton_of_folder` | AST skeletons (skips `__pycache__`, `venv`, …) |
| skeletonizer.py | `estimate_tokens` | `len(text) // 4` |
| skeletonizer.py | `compression_stats` / `get_repo_summary` | Folder token stats + full skeleton |
| context_builder.py | `extract_keywords` / `score_file` | Unique 3+ letter words; +3 path / +1 skeleton |
| context_builder.py | `build_context(..., max_tokens=2500)` | Ranked, budgeted context dict |
| context_builder.py | `build_and_log_context(task_id, ...)` | Same dict + telemetry + one thought |
| ast_db.py | `init_db` / `get_connection` | Schema; `PRAGMA foreign_keys = ON` |
| ast_db.py | `create_task` / `log_thought` / `log_telemetry` / `update_status` | Writes |
| ast_db.py | `get_task_history` | `{task, thoughts}` or `None` → 404 |
| ast_db.py | `normalize_status` | Display labels → snake_case |
| audit_check.py | `verify_audit_integrity(db_path)` | `{passed, problems, warnings}` |
| metrics_export.py | `summarize_metrics` / `export_metrics` | SQL aggregates; report folder |

`build_context` dict: `context`, `files_included`, `files_skipped`, `files_total`,
`tokens_before`, `tokens_context`, `tokens_saved`, `percent_saved`, `elapsed_seconds`.

## Tables

- **tasks** — `id`, `description`, `status` (`queued` · `coding` · `testing` ·
  `review` · `ready_to_merge` · `needs_human_help`), `branch_name`, `risk_score`
- **thoughts** — `agent_role` (`planner`/`coder`/`reviewer`/`test_writer`),
  `step_number`, `explanation`, `why_this_decision`
- **telemetry** — `tokens_before`, `tokens_after`, `execution_seconds`

Token counts in reports are **estimates** (characters / 4), not a real tokenizer.

See [integration_notes.md](integration_notes.md) and [VIVA_PREP.md](VIVA_PREP.md).
