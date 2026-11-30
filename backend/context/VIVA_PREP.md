# Viva prep — Context, AST & Audit Database

## My module in 60 seconds

I own the slice of DevSwarm Local that decides **what code the LLM is allowed to see** and **what we remember afterwards**. Python’s `ast` module turns each `.py` file into a skeleton of class and function signatures, so we drop method bodies. A keyword matcher then ranks those skeletons against the user’s task and packs whole files into a **2,500-token budget** — not the full 4,096 — because the system prompt, the task text and the model’s reply still have to fit. Every run writes SQLite rows: the task, a plain-English thought about *why* those files were chosen, and telemetry (tokens before, tokens after, seconds). Week 4 checks that database for broken foreign keys and duplicate steps, and exports CSV, JSON, Markdown and a double-click SVG chart. We use the standard library only.

## Chain (diagram in text)

```
.py files
   │  skeleton_of_file / _should_skip
   ▼
skeletons (signatures + first docstring line)
   │  extract_keywords → score_file → pack until 2500
   ▼
build_context  →  context string + token counts
   │  log_telemetry + log_thought
   ▼
SQLite  (tasks / thoughts / telemetry)
   │  verify_audit_integrity
   ▼
export_metrics  →  reports/ (csv, json, md, chart.html)
```

## 12 likely questions

1. **Why AST instead of a vector database?** We only need the public shape of Python files, not semantic search. `ast` is in the standard library, deterministic, and easy to defend in a viva. A vector DB would need embeddings, a service, and still might retrieve the wrong file.

2. **How do you know tokens saved are real?** We compare `estimate_tokens(raw source)` with `estimate_tokens(packed context)` on the same files. The *ratio* is the claim, not an exact vendor token count. Tests assert `tokens_saved == tokens_before - tokens_context`.

3. **Why `len(text) // 4`?** Rule of thumb for English/code: one token ≈ four characters. It is fast, has no extra dependency, and is good enough to rank runs and stay under a budget. A real tokenizer (tiktoken) would be more accurate but is not stdlib.

4. **Why 2500 and not 4096?** 4096 is the whole window: system prompt + task + context + reply. 2500 is only the skeleton budget so the rest still fits.

5. **Why foreign keys and CHECK rules?** They reject orphan thoughts and illegal statuses even if Python has a bug. The database is the last line of defence, not just a dump.

6. **Why `?` placeholders?** Values stay data, not SQL. A description like `x'); DROP TABLE tasks; --` is stored as text. Tests prove the table still exists.

7. **What happens when a file has a syntax error?** `skeleton_of_folder` / the context builder catch `SyntaxError` and `UnicodeDecodeError`, emit `# (could not parse)`, and keep walking. Other errors (permissions) still propagate.

8. **`with sqlite3.connect` vs `conn.close()`?** `with conn:` only commits or rolls back a transaction; it does **not** close the connection. On Windows an open handle locks the file so tests cannot delete the temp DB. We `close()` in a `finally`.

9. **Why does `get_task_history` return `None`?** Missing task is a normal “not found”, not a constraint violation. The API layer can turn `None` into HTTP 404 without the DB knowing about HTTP.

10. **Why a separate `test_writer` role?** The orchestrator has four pipeline stages. `SubTask.role` (`BACKEND_DATA` / `FRONTEND_UI`) is *who owns the file*; `agent_role` is *which stage spoke*. Mixing them would break the CHECK constraint.

11. **Limits of the approach?** Python-only AST; keyword matching has no synonyms; token counts are estimates; skip-rules are a fixed folder list; the benchmark uses example prompts, not live Ollama runs.

12. **What would you improve with another week?** Language-aware parsers (TS/JS), a proper tokenizer, TF-IDF or embeddings for ranking, and wiring `build_and_log_context` into the real orchestrator so reports use live `task_id`s.

## Limitations (honest)

- **Python-only AST** — non-Python files are invisible.
- **Keyword matching is simple** — “auth” will not match a file named `login.py` unless those letters appear.
- **Token counts are estimates** (`len // 4`), not tiktoken/Ollama counts.
- **Benchmark runs are on example tasks**, not live orchestrator + model runs.
