"""
run_benchmark_export.py  –  Week 4: five example tasks → temp DB → reports/.

Creates a temporary SQLite file, logs context-builder telemetry for example
task descriptions, checks integrity, writes backend/context/reports/, then
deletes the temp database so no .db is left behind.
"""

import os
import sys
import tempfile
from pathlib import Path

from ast_db import init_db, create_task, get_connection
from audit_check import verify_audit_integrity
from context_builder import build_and_log_context
from metrics_export import export_metrics


EXAMPLE_TASKS = [
    ("bench-db", "Add a database column for user email verification"),
    ("bench-api", "Add an API endpoint that returns task history"),
    ("bench-ui", "Add a UI component for the Kanban status board"),
    ("bench-test", "Fix a failing test in the context module"),
    ("bench-log", "Add logging around the planner and coder agents"),
]

SOURCE_NOTE = (
    "These runs are context-builder benchmark runs on example tasks, "
    "not live orchestrator runs."
)


def main():
    backend = Path(__file__).resolve().parent.parent
    reports = Path(__file__).resolve().parent / "reports"

    fd, db_path = tempfile.mkstemp(suffix=".db")
    # Close the OS handle so SQLite can open the same path on Windows.
    os.close(fd)

    try:
        init_db(db_path)
        for task_id, description in EXAMPLE_TASKS:
            create_task(task_id, description, db_path=db_path)
            build_and_log_context(
                task_id,
                str(backend),
                description,
                db_path=db_path,
            )

        result = verify_audit_integrity(db_path)
        if result["passed"]:
            print("AUDIT: PASS")
        else:
            print("AUDIT: FAIL")
            for problem in result["problems"]:
                print(f"  {problem}")
            sys.exit(1)

        export_metrics(db_path, reports, source_note=SOURCE_NOTE)
        print(f"Wrote reports to {reports}")
        print((reports / "report.md").read_text(encoding="utf-8"))
    finally:
        # Extra close in case a helper left a connection (Windows file lock).
        try:
            conn = get_connection(db_path)
            conn.close()
        except Exception:
            pass
        try:
            os.unlink(db_path)
        except FileNotFoundError:
            pass
        except PermissionError:
            print(f"WARNING: could not delete temp db {db_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
