"""
audit_check.py  –  Week 4: inspect a DevSwarm SQLite file for integrity problems.

This is a read-only checker.  It does not repair rows.  Foreign-key and CHECK
rules in ast_db.py stop most bad writes; this script catches what slipped
through (duplicate step numbers, missing thoughts, inverted token counts).
"""

import sys

try:
    from ast_db import get_connection
except ImportError:
    from .ast_db import get_connection


# Same values as the tasks.status CHECK constraint – repeated here so the
# checker can still explain a bad row if someone opened the file without CHECKs.
_VALID_STATUS = {
    "queued", "coding", "testing", "review", "ready_to_merge", "needs_human_help",
}
_VALID_ROLES = {"planner", "coder", "reviewer", "test_writer"}
_REQUIRED_TABLES = {"tasks", "thoughts", "telemetry"}


def verify_audit_integrity(db_path="devswarm.db"):
    """Return {"passed": bool, "problems": list[str], "warnings": list[str]}."""

    problems = []
    warnings = []

    conn = get_connection(db_path)
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if not _REQUIRED_TABLES <= tables:
            problems.append(
                f"Missing tables: {_REQUIRED_TABLES - tables}. Run init_db() first."
            )
            return {
                "passed": False,
                "problems": problems,
                "warnings": warnings,
            }

        # PRAGMA integrity_check walks B-tree pages; 'ok' means the file is not corrupt.
        ic_rows = conn.execute("PRAGMA integrity_check").fetchall()
        if not ic_rows or ic_rows[0][0] != "ok":
            detail = "; ".join(r[0] for r in ic_rows) if ic_rows else "no result"
            problems.append(f"PRAGMA integrity_check failed: {detail}")

        # foreign_key_check lists child rows whose parent task_id does not exist.
        fk_rows = conn.execute("PRAGMA foreign_key_check").fetchall()
        for row in fk_rows:
            problems.append(
                f"Orphan row: table={row[0]} rowid={row[1]} parent={row[2]}"
            )

        for task_id, status in conn.execute("SELECT id, status FROM tasks"):
            if status not in _VALID_STATUS:
                problems.append(
                    f"Task {task_id!r} has invalid status {status!r}."
                )

        for thought_id, role in conn.execute("SELECT id, agent_role FROM thoughts"):
            if role not in _VALID_ROLES:
                problems.append(
                    f"Thought id={thought_id} has invalid agent_role {role!r}."
                )

        # NULLs are ignored: planner/reviewer thoughts often have no step_number.
        dupes = conn.execute("""
            SELECT task_id, step_number, COUNT(*) AS n
            FROM thoughts
            WHERE step_number IS NOT NULL
            GROUP BY task_id, step_number
            HAVING n > 1
        """).fetchall()
        for task_id, step, n in dupes:
            problems.append(
                f"Task {task_id!r} has duplicate step_number {step} ({n} rows)."
            )

        past_queued = conn.execute("""
            SELECT id, status FROM tasks WHERE status != 'queued'
        """).fetchall()
        for task_id, status in past_queued:
            n_thoughts = conn.execute(
                "SELECT COUNT(*) FROM thoughts WHERE task_id = ?",
                (task_id,),
            ).fetchone()[0]
            if n_thoughts == 0:
                problems.append(
                    f"Task {task_id!r} is past queued ({status}) but has no thoughts."
                )

            n_tel = conn.execute(
                "SELECT COUNT(*) FROM telemetry WHERE task_id = ?",
                (task_id,),
            ).fetchone()[0]
            # Warning only: a run can advance status before telemetry is logged.
            if n_tel == 0:
                warnings.append(
                    f"Task {task_id!r} is past queued ({status}) but has no telemetry."
                )

        bad_tokens = conn.execute("""
            SELECT id, task_id, tokens_before, tokens_after, execution_seconds
            FROM telemetry
            WHERE (tokens_after IS NOT NULL AND tokens_before IS NOT NULL
                   AND tokens_after > tokens_before)
               OR (tokens_before IS NOT NULL AND tokens_before < 0)
               OR (tokens_after IS NOT NULL AND tokens_after < 0)
               OR (execution_seconds IS NOT NULL AND execution_seconds < 0)
        """).fetchall()
        for tel_id, task_id, before, after, seconds in bad_tokens:
            problems.append(
                f"Telemetry id={tel_id} task={task_id!r} has bad numbers "
                f"(before={before}, after={after}, seconds={seconds})."
            )
    finally:
        conn.close()

    return {
        "passed": len(problems) == 0,
        "problems": problems,
        "warnings": warnings,
    }


if __name__ == "__main__":
    path = sys.argv[1] if len(sys.argv) > 1 else "devswarm.db"
    result = verify_audit_integrity(path)
    if result["passed"]:
        print("PASS")
        for warning in result["warnings"]:
            print(f"WARNING: {warning}")
    else:
        for problem in result["problems"]:
            print(problem)
        for warning in result["warnings"]:
            print(f"WARNING: {warning}")
        sys.exit(1)
