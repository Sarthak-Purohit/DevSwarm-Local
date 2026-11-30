"""
test_context.py  –  Days 5 + schema-update + Days 6, 7, 8 & 9: tests for skeletonizer.py and ast_db.py.

Runs under pytest OR plain python3.15 (a minimal runner is at the bottom).
Every test uses a temporary database file so no devswarm.db is left behind.

Windows note: sqlite3's 'with conn:' block only manages transactions, NOT the
connection lifetime.  We therefore call conn.close() explicitly before deleting
any temp file, because Windows raises PermissionError if you try to delete a
file that is still held open by the process.
"""

import os
import sqlite3
import sys
import tempfile
import types
from pathlib import Path

# ---------------------------------------------------------------------------
# Make sure Python can find sibling modules when run as a plain script.
# sys.path.insert puts our folder first so "import skeletonizer" works from
# any working directory (not just backend/context/).
# ---------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).parent))

from skeletonizer import (
    skeleton_of_file, skeleton_of_folder, estimate_tokens,
    compression_stats, get_repo_summary,
)
from ast_db import (
    init_db, get_connection, create_task, log_thought,
    get_task_history, log_telemetry, update_status, normalize_status,
    STATUS_ALIASES,
)
from context_builder import (
    extract_keywords, build_context, build_and_log_context,
)
from audit_check import verify_audit_integrity
from metrics_export import summarize_metrics, export_metrics

# Absolute path to the sample file sitting next to this test file.
SAMPLE = Path(__file__).parent / "sample_for_testing.py"
# Absolute path to the backend folder (one level above context/).
BACKEND = Path(__file__).parent.parent


# ---------------------------------------------------------------------------
# Shared helper: create a temp DB path and a cleanup function.
# ---------------------------------------------------------------------------

def _temp_db_path():
    """Create an empty temp file, release its OS handle, and return the path.

    tempfile.mkstemp() gives us an open file descriptor (fd).  We close it
    immediately with os.close() so that SQLite can open the same path.
    If we skipped os.close(), Windows would raise PermissionError when
    sqlite3.connect() tries to open the file (Windows does not allow two
    processes to hold exclusive handles on the same file simultaneously).
    """
    fd, path = tempfile.mkstemp(suffix=".db")
    # Release the Windows file-descriptor lock before returning.
    os.close(fd)
    return path


def _remove_db(path):
    """Delete the temp file, ignoring errors if it is already gone."""
    try:
        os.unlink(path)
    except FileNotFoundError:
        pass


# ===========================================================================
# TEST a  –  skeleton_of_file on sample_for_testing.py
# ===========================================================================

def test_skeleton_of_file_contains_divide():
    """skeleton_of_file must include the exact signature for 'divide'."""
    result = skeleton_of_file(SAMPLE)
    # ast.unparse omits the space around '=' in annotated defaults, giving
    # 'b: float=1.0' (no spaces).  We test the exact string the tool prints.
    assert "def divide(self, a: float, b: float=1.0) -> float: ..." in result, (
        f"Expected signature not found in skeleton:\n{result}"
    )


def test_skeleton_of_file_no_body():
    """skeleton_of_file must NOT include any function body code."""
    result = skeleton_of_file(SAMPLE)
    # 'ValueError' lives inside the divide() body – the skeleton must hide it.
    assert "ValueError" not in result, "Function body leaked into skeleton output."


# ===========================================================================
# TEST b  –  skeleton_of_folder skip behaviour and error handling
# ===========================================================================

def test_skeleton_of_folder_skips_pycache():
    """Files inside __pycache__ must be silently skipped."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        good = tmp / "good.py"
        good.write_text("def hello(): pass\n", encoding="utf-8")

        # Create a __pycache__ sub-directory with a .py file inside.
        cache_dir = tmp / "__pycache__"
        cache_dir.mkdir()
        hidden = cache_dir / "hidden.py"
        hidden.write_text("def secret(): pass\n", encoding="utf-8")

        result = skeleton_of_folder(tmp)

        assert "good.py" in result, "Expected good.py to appear in skeleton."
        assert "hidden.py" not in result, "__pycache__ file leaked into skeleton."


def test_skeleton_of_folder_skips_venv():
    """Files inside a venv folder must also be silently skipped."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        good = tmp / "real.py"
        good.write_text("def real(): pass\n", encoding="utf-8")

        venv_dir = tmp / "venv"
        venv_dir.mkdir()
        vendor = venv_dir / "vendor.py"
        vendor.write_text("def vendor(): pass\n", encoding="utf-8")

        result = skeleton_of_folder(tmp)
        assert "real.py" in result
        assert "vendor.py" not in result, "venv file leaked into skeleton."


def test_skeleton_of_folder_handles_syntax_error():
    """A file with invalid Python syntax must produce '(could not parse)'."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        broken = tmp / "broken.py"
        # 'def broken(:' is a deliberate SyntaxError.
        broken.write_text("def broken(:\n", encoding="utf-8")

        result = skeleton_of_folder(tmp)
        assert "broken.py" in result, "Header for broken file missing."
        assert "(could not parse)" in result, "Error message missing for broken file."


# ===========================================================================
# TEST c  –  estimate_tokens
# ===========================================================================

def test_estimate_tokens():
    """estimate_tokens must return len(text) // 4."""
    # "abcd" * 10 = 40 characters; 40 // 4 = 10.
    assert estimate_tokens("abcd" * 10) == 10


# ===========================================================================
# TEST d  –  init_db creates exactly the three expected tables
# ===========================================================================

def test_init_db_creates_tables():
    """init_db must create tasks, thoughts, and telemetry – nothing more."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        # Open, query, then CLOSE before we try to delete the file.
        conn = get_connection(db_path)
        rows = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"
        ).fetchall()
        # Explicit close is required on Windows to release the file lock.
        conn.close()

        table_names = {row[0] for row in rows}
        # Exclude ALL internal SQLite tables (names starting with "sqlite_").
        # SQLite creates sqlite_sequence automatically whenever any table uses
        # AUTOINCREMENT, and may add other sqlite_* tables in future versions.
        # Filtering by prefix is more robust than discarding specific names.
        table_names = {n for n in table_names if not n.startswith("sqlite_")}

        assert table_names == {"tasks", "thoughts", "telemetry"}, (
            f"Unexpected tables: {table_names}"
        )
    finally:
        _remove_db(db_path)


# ===========================================================================
# TEST e  –  foreign-key violation raises IntegrityError
# ===========================================================================

def test_thought_requires_valid_task():
    """Inserting a thought for a non-existent task_id must raise IntegrityError."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        raised = False
        conn = get_connection(db_path)
        try:
            # task_id 'nonexistent' does not exist in tasks – must fail.
            conn.execute(
                "INSERT INTO thoughts (task_id, agent_role, explanation) VALUES (?, ?, ?)",
                ("nonexistent", "planner", "This should fail.")
            )
            conn.commit()
        except sqlite3.IntegrityError:
            # This is exactly what we expect – the foreign-key check fired.
            raised = True
        finally:
            # Always close so the file lock is released before _remove_db().
            conn.close()

        assert raised, "Expected IntegrityError for missing task_id was not raised."
    finally:
        _remove_db(db_path)


# ===========================================================================
# TEST f  –  CHECK constraint rejects invalid status
# ===========================================================================

def test_invalid_status_rejected():
    """Inserting a task with status 'banana' must raise IntegrityError."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        raised = False
        conn = get_connection(db_path)
        try:
            conn.execute(
                "INSERT INTO tasks (id, description, status) VALUES (?, ?, ?)",
                ("t1", "Some task", "banana")
            )
            conn.commit()
        except sqlite3.IntegrityError:
            raised = True
        finally:
            conn.close()

        assert raised, "Expected IntegrityError for invalid status was not raised."
    finally:
        _remove_db(db_path)


# ===========================================================================
# TEST g  –  chain test: compression_stats -> insert telemetry -> read back
# ===========================================================================

def test_chain_stats_to_telemetry():
    """Run compression_stats on backend folder, store results, and read them back."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        # Get real stats from the backend folder.
        stats = compression_stats(BACKEND)

        # Confirm the skeletonizer is actually compressing something.
        assert stats["tokens_before"] > stats["tokens_after"], (
            "tokens_before should be greater than tokens_after for a real codebase."
        )

        # --- INSERT ---
        conn = get_connection(db_path)
        # Insert a parent task row first (required by the foreign key).
        conn.execute(
            "INSERT INTO tasks (id, description, status) VALUES (?, ?, ?)",
            ("task-chain-test", "Chain test task", "queued")
        )
        # We use ? placeholders – never string formatting – to prevent SQL injection.
        conn.execute(
            "INSERT INTO telemetry (task_id, tokens_before, tokens_after, execution_seconds)"
            " VALUES (?, ?, ?, ?)",
            ("task-chain-test", stats["tokens_before"], stats["tokens_after"], 0.0)
        )
        conn.commit()
        # Close before opening a second connection (also good practice).
        conn.close()

        # --- READ BACK ---
        conn2 = get_connection(db_path)
        row = conn2.execute(
            "SELECT tokens_before, tokens_after FROM telemetry WHERE task_id = ?",
            ("task-chain-test",)
        ).fetchone()
        conn2.close()

        assert row is not None, "Telemetry row not found after insert."
        tokens_before_db, tokens_after_db = row
        assert tokens_before_db > tokens_after_db, (
            "tokens_before must be greater than tokens_after in the database row."
        )
    finally:
        _remove_db(db_path)


# ===========================================================================
# TEST h  –  thoughts: step_number and why_this_decision round-trip
# ===========================================================================

def test_thought_step_number_and_why_saves_correctly():
    """step_number and why_this_decision must survive an INSERT → SELECT round-trip."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        conn = get_connection(db_path)
        # Insert the parent task first (foreign-key requirement).
        conn.execute(
            "INSERT INTO tasks (id, description, status) VALUES (?, ?, ?)",
            ("task-thought-test", "Thought round-trip task", "coding")
        )
        # Insert a coder thought with all three ExplainabilityLog fields.
        # We use ? placeholders – never string formatting – to prevent SQL injection.
        conn.execute(
            "INSERT INTO thoughts"
            " (task_id, agent_role, step_number, explanation, why_this_decision)"
            " VALUES (?, ?, ?, ?, ?)",
            (
                "task-thought-test",
                "coder",
                3,                              # step_number  → ExplainabilityLog.step_number
                "Write the divide method.",     # explanation  → ExplainabilityLog.human_explanation
                "Chosen because it handles zero-division cleanly.",  # why_this_decision
            )
        )
        conn.commit()
        conn.close()

        # Read back the row and verify every field survived the round-trip.
        conn2 = get_connection(db_path)
        row = conn2.execute(
            "SELECT step_number, explanation, why_this_decision"
            " FROM thoughts WHERE task_id = ?",
            ("task-thought-test",)
        ).fetchone()
        conn2.close()

        assert row is not None, "Thought row not found after insert."
        step, expl, why = row
        assert step == 3, f"step_number mismatch: expected 3, got {step}"
        assert expl == "Write the divide method."
        assert why == "Chosen because it handles zero-division cleanly."
    finally:
        _remove_db(db_path)


# ===========================================================================
# TEST i  –  tasks: risk_score CHECK constraint
# ===========================================================================

def test_risk_score_check_constraint():
    """'EXTREME' must be rejected; 'HIGH' and NULL must be accepted."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        # --- 'EXTREME' must be REJECTED ---
        raised = False
        conn = get_connection(db_path)
        try:
            conn.execute(
                "INSERT INTO tasks (id, description, risk_score) VALUES (?, ?, ?)",
                ("t-extreme", "Bad risk", "EXTREME")
            )
            conn.commit()
        except sqlite3.IntegrityError:
            # CHECK constraint fired – this is the correct behaviour.
            raised = True
        finally:
            conn.close()

        assert raised, "Expected IntegrityError for risk_score='EXTREME' was not raised."

        # --- 'HIGH' must be ACCEPTED ---
        conn2 = get_connection(db_path)
        conn2.execute(
            "INSERT INTO tasks (id, description, risk_score) VALUES (?, ?, ?)",
            ("t-high", "High-risk task", "HIGH")
        )
        conn2.commit()

        # Read back to confirm it was stored correctly.
        row = conn2.execute(
            "SELECT risk_score FROM tasks WHERE id = ?",
            ("t-high",)
        ).fetchone()
        conn2.close()

        assert row is not None, "High-risk task row not found."
        assert row[0] == "HIGH", f"risk_score mismatch: expected 'HIGH', got {row[0]}"

        # --- NULL must also be ACCEPTED (risk_score is nullable) ---
        conn3 = get_connection(db_path)
        conn3.execute(
            "INSERT INTO tasks (id, description) VALUES (?, ?)",
            ("t-null-risk", "No risk yet")
            # risk_score intentionally omitted → defaults to NULL
        )
        conn3.commit()
        row2 = conn3.execute(
            "SELECT risk_score FROM tasks WHERE id = ?",
            ("t-null-risk",)
        ).fetchone()
        conn3.close()

        assert row2 is not None, "Null-risk task row not found."
        assert row2[0] is None, f"risk_score should be NULL, got {row2[0]}"
    finally:
        _remove_db(db_path)


# ===========================================================================
# TESTS j-m  –  get_repo_summary  (Day 6)
# ===========================================================================

def test_get_repo_summary_returns_all_six_keys():
    """get_repo_summary on a temp folder with one .py file returns all six keys."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        # Create a minimal .py file so the folder is not completely empty.
        (tmp / "hello.py").write_text("def hi(): pass\n", encoding="utf-8")

        result = get_repo_summary(tmp)

        # Check that every required key is present in the returned dict.
        expected_keys = {
            "summary", "files_scanned",
            "tokens_before", "tokens_after",
            "tokens_saved", "percent_saved",
        }
        assert set(result.keys()) == expected_keys, (
            f"Missing or extra keys: {set(result.keys())}"
        )


def test_get_repo_summary_missing_path_raises():
    """get_repo_summary must raise FileNotFoundError for a non-existent path."""
    raised = False
    try:
        # Use a path that certainly does not exist.
        get_repo_summary("/this/path/does/not/exist/at/all")
    except FileNotFoundError:
        # This is exactly what we expect.
        raised = True

    assert raised, "Expected FileNotFoundError was not raised for a missing path."


def test_get_repo_summary_tokens_after_less_than_before():
    """On the real backend folder, tokens_after < tokens_before and saved = before - after."""
    result = get_repo_summary(BACKEND)

    assert result["tokens_after"] < result["tokens_before"], (
        "Skeleton should be smaller than the original source."
    )
    # Verify the arithmetic is consistent – saved must equal before minus after.
    assert result["tokens_saved"] == result["tokens_before"] - result["tokens_after"], (
        "tokens_saved must equal tokens_before - tokens_after."
    )


def test_get_repo_summary_contains_class_calculator():
    """The summary for the context folder must mention 'class Calculator'."""
    # We scan only the context folder (which contains sample_for_testing.py)
    # so the test does not depend on other teammates' files.
    context_folder = Path(__file__).parent
    result = get_repo_summary(context_folder)

    assert "class Calculator" in result["summary"], (
        "Expected 'class Calculator' in summary – is sample_for_testing.py present?"
    )


# ===========================================================================
# TESTS n-t  –  create_task and log_thought  (Day 7)
# ===========================================================================

def test_create_task_reads_back_correctly():
    """create_task inserts a row; status is 'queued' and branch_name is saved."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        # Call our new helper to insert a task.
        create_task("task-001", "Build the login endpoint",
                    branch_name="feature/login", db_path=db_path)

        # Open a fresh connection to read the row back directly with SQL.
        conn = get_connection(db_path)
        row = conn.execute(
            "SELECT id, description, status, branch_name"
            " FROM tasks WHERE id = ?",
            ("task-001",)
        ).fetchone()
        conn.close()

        assert row is not None, "Row not found after create_task."
        task_id, description, status, branch_name = row
        assert task_id == "task-001"
        assert description == "Build the login endpoint"
        # create_task must always set status to 'queued'.
        assert status == "queued", f"Expected 'queued', got {status!r}"
        assert branch_name == "feature/login"
    finally:
        _remove_db(db_path)


def test_create_task_duplicate_raises():
    """create_task with an already-used task_id must raise sqlite3.IntegrityError."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("dup-001", "First insert", db_path=db_path)

        raised = False
        try:
            # Inserting the same task_id a second time must violate PRIMARY KEY.
            create_task("dup-001", "Second insert", db_path=db_path)
        except sqlite3.IntegrityError:
            raised = True

        assert raised, "Expected IntegrityError for duplicate task_id."
    finally:
        _remove_db(db_path)


def test_log_thought_returns_id_and_reads_back():
    """log_thought returns an integer id; all five fields survive a round-trip."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("task-002", "Write tests", db_path=db_path)

        new_id = log_thought(
            task_id="task-002",
            agent_role="coder",
            explanation="Wrote the divide method.",
            step_number=2,
            why_this_decision="Handles zero-division via ValueError.",
            db_path=db_path,
        )

        # log_thought must return an integer (the auto-incremented row id).
        assert isinstance(new_id, int), f"Expected int, got {type(new_id)}"
        assert new_id >= 1, "Row id must be a positive integer."

        # Read the row back and check every column.
        conn = get_connection(db_path)
        row = conn.execute(
            "SELECT task_id, agent_role, explanation, step_number, why_this_decision"
            " FROM thoughts WHERE id = ?",
            (new_id,)
        ).fetchone()
        conn.close()

        assert row is not None, "Thought row not found after log_thought."
        t_id, role, expl, step, why = row
        assert t_id == "task-002"
        assert role == "coder"
        assert expl == "Wrote the divide method."
        assert step == 2
        assert why == "Handles zero-division via ValueError."
    finally:
        _remove_db(db_path)


def test_log_thought_optional_fields_are_null():
    """log_thought works when step_number and why_this_decision are omitted (NULL)."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("task-003", "Planner run", db_path=db_path)

        # Pass only the required arguments; optionals default to None.
        new_id = log_thought(
            task_id="task-003",
            agent_role="planner",
            explanation="Broke the feature into two subtasks.",
            db_path=db_path,
        )

        conn = get_connection(db_path)
        row = conn.execute(
            "SELECT step_number, why_this_decision FROM thoughts WHERE id = ?",
            (new_id,)
        ).fetchone()
        conn.close()

        assert row is not None, "Thought row not found."
        step, why = row
        # SQLite stores Python None as NULL; fetchone() returns None for NULL.
        assert step is None, f"step_number should be NULL, got {step!r}"
        assert why is None, f"why_this_decision should be NULL, got {why!r}"
    finally:
        _remove_db(db_path)


def test_log_thought_unknown_task_raises():
    """log_thought for a task_id not in tasks must raise sqlite3.IntegrityError."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        raised = False
        try:
            # 'ghost-task' was never inserted into tasks – FK must reject this.
            log_thought(
                task_id="ghost-task",
                agent_role="planner",
                explanation="This should fail.",
                db_path=db_path,
            )
        except sqlite3.IntegrityError:
            raised = True

        assert raised, "Expected IntegrityError for missing task_id."
    finally:
        _remove_db(db_path)


def test_log_thought_bad_role_raises():
    """log_thought with agent_role 'banana' must raise sqlite3.IntegrityError."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("task-004", "Some task", db_path=db_path)

        raised = False
        try:
            # 'banana' is not in the CHECK constraint – must be rejected.
            log_thought(
                task_id="task-004",
                agent_role="banana",
                explanation="Bad role.",
                db_path=db_path,
            )
        except sqlite3.IntegrityError:
            raised = True

        assert raised, "Expected IntegrityError for invalid agent_role."
    finally:
        _remove_db(db_path)


def test_sql_injection_stored_as_plain_text():
    """An injection-style description is stored safely; the tasks table still exists."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        # This string contains SQL syntax that would be dangerous if interpolated
        # directly into the query.  With ? placeholders it must be stored as
        # plain text without any effect on the database structure.
        evil = "x'); DROP TABLE tasks; --"
        create_task("task-safe", evil, db_path=db_path)

        conn = get_connection(db_path)

        # Verify the malicious string was stored verbatim, not executed.
        row = conn.execute(
            "SELECT description FROM tasks WHERE id = ?",
            ("task-safe",)
        ).fetchone()

        # Verify the tasks table still exists (was not dropped).
        tables = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='tasks'"
        ).fetchone()
        conn.close()

        assert row is not None, "Row not found after injection attempt."
        assert row[0] == evil, f"Description mismatch: {row[0]!r}"
        assert tables is not None, "tasks table was dropped – SQL injection succeeded!"
    finally:
        _remove_db(db_path)


# ===========================================================================
# TESTS u-aa  –  get_task_history, log_telemetry, update_status  (Day 8)
# ===========================================================================

def test_get_task_history_returns_task_and_thoughts():
    """get_task_history returns the task dict and its thoughts ordered oldest first."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("hist-01", "History task", db_path=db_path)

        # Insert two thoughts so we can verify ordering.
        log_thought("hist-01", "planner", "Plan step A.", db_path=db_path)
        log_thought("hist-01", "coder",   "Code step B.", db_path=db_path)

        result = get_task_history("hist-01", db_path=db_path)

        assert result is not None, "Expected a dict, got None."

        # The task sub-dict must contain the id and description.
        assert result["task"]["id"] == "hist-01"
        assert result["task"]["description"] == "History task"

        # There must be exactly two thoughts, oldest first.
        thoughts = result["thoughts"]
        assert len(thoughts) == 2, f"Expected 2 thoughts, got {len(thoughts)}"
        assert thoughts[0]["explanation"] == "Plan step A."
        assert thoughts[1]["explanation"] == "Code step B."

        # Confirm ordering: the first thought's id must be smaller (older).
        assert thoughts[0]["id"] < thoughts[1]["id"]
    finally:
        _remove_db(db_path)


def test_get_task_history_unknown_task_returns_none():
    """get_task_history returns None when the task_id does not exist."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        result = get_task_history("does-not-exist", db_path=db_path)
        assert result is None, f"Expected None, got {result!r}"
    finally:
        _remove_db(db_path)


def test_get_task_history_excludes_other_task_thoughts():
    """Thoughts that belong to a different task must NOT appear in the history."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("task-A", "Task A", db_path=db_path)
        create_task("task-B", "Task B", db_path=db_path)

        log_thought("task-A", "planner", "Thought for A.", db_path=db_path)
        log_thought("task-B", "coder",   "Thought for B.", db_path=db_path)

        result_a = get_task_history("task-A", db_path=db_path)

        # task-A's history must contain exactly one thought.
        assert len(result_a["thoughts"]) == 1, (
            f"Expected 1 thought for task-A, got {len(result_a['thoughts'])}"
        )
        # That thought must belong to task-A, not task-B.
        assert result_a["thoughts"][0]["task_id"] == "task-A"
        assert result_a["thoughts"][0]["explanation"] == "Thought for A."
    finally:
        _remove_db(db_path)


def test_log_telemetry_returns_id_and_reads_back():
    """log_telemetry returns an int id; the numbers survive a round-trip."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("tel-01", "Telemetry task", db_path=db_path)

        new_id = log_telemetry(
            task_id="tel-01",
            tokens_before=5000,
            tokens_after=400,
            execution_seconds=1.23,
            db_path=db_path,
        )

        # Must return a positive integer.
        assert isinstance(new_id, int) and new_id >= 1

        # Read the row back with plain SQL to verify every field.
        conn = get_connection(db_path)
        row = conn.execute(
            "SELECT task_id, tokens_before, tokens_after, execution_seconds"
            " FROM telemetry WHERE id = ?",
            (new_id,)
        ).fetchone()
        conn.close()

        assert row is not None, "Telemetry row not found."
        assert row[0] == "tel-01"
        assert row[1] == 5000
        assert row[2] == 400
        assert abs(row[3] - 1.23) < 1e-6   # float comparison with tiny tolerance
    finally:
        _remove_db(db_path)


def test_log_telemetry_unknown_task_raises():
    """log_telemetry for a task_id not in tasks must raise sqlite3.IntegrityError."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        raised = False
        try:
            log_telemetry("ghost", 100, 10, db_path=db_path)
        except sqlite3.IntegrityError:
            raised = True

        assert raised, "Expected IntegrityError for missing task_id."
    finally:
        _remove_db(db_path)


def test_update_status_changes_status():
    """update_status changes the tasks.status field correctly."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("upd-01", "Update test", db_path=db_path)

        update_status("upd-01", "coding", db_path=db_path)

        conn = get_connection(db_path)
        row = conn.execute(
            "SELECT status FROM tasks WHERE id = ?", ("upd-01",)
        ).fetchone()
        conn.close()

        assert row[0] == "coding", f"Expected 'coding', got {row[0]!r}"
    finally:
        _remove_db(db_path)


def test_update_status_invalid_status_raises():
    """update_status with status 'banana' must raise sqlite3.IntegrityError."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("upd-02", "Bad status test", db_path=db_path)

        raised = False
        try:
            update_status("upd-02", "banana", db_path=db_path)
        except sqlite3.IntegrityError:
            raised = True

        assert raised, "Expected IntegrityError for invalid status."
    finally:
        _remove_db(db_path)


def test_update_status_unknown_task_raises_value_error():
    """update_status for a non-existent task must raise ValueError."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        raised = False
        try:
            update_status("no-such-task", "coding", db_path=db_path)
        except ValueError:
            raised = True

        assert raised, "Expected ValueError for unknown task_id."
    finally:
        _remove_db(db_path)


def test_update_status_risk_score_high_accepted():
    """update_status with risk_score='HIGH' must save it to the tasks row."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("upd-03", "Risk score test", db_path=db_path)

        update_status("upd-03", "review", risk_score="HIGH", db_path=db_path)

        conn = get_connection(db_path)
        row = conn.execute(
            "SELECT status, risk_score FROM tasks WHERE id = ?", ("upd-03",)
        ).fetchone()
        conn.close()

        assert row[0] == "review", f"Expected 'review', got {row[0]!r}"
        assert row[1] == "HIGH",   f"Expected 'HIGH', got {row[1]!r}"
    finally:
        _remove_db(db_path)


def test_update_status_risk_score_extreme_raises():
    """update_status with risk_score='EXTREME' must raise sqlite3.IntegrityError."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("upd-04", "Bad risk score", db_path=db_path)

        raised = False
        try:
            update_status("upd-04", "review", risk_score="EXTREME", db_path=db_path)
        except sqlite3.IntegrityError:
            raised = True

        assert raised, "Expected IntegrityError for risk_score='EXTREME'."
    finally:
        _remove_db(db_path)


def test_full_pipeline_chain():
    """Full chain: get_repo_summary → create_task → log_telemetry → log_thought
    → update_status → get_task_history shows status 'review' and the thought."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        # Step 1: get real compression numbers from the backend folder.
        summary = get_repo_summary(BACKEND)
        assert summary["tokens_before"] > summary["tokens_after"]

        # Step 2: register a task in the database.
        create_task("chain-day8", "Full pipeline chain test", db_path=db_path)

        # Step 3: store the token telemetry using the real numbers.
        tel_id = log_telemetry(
            "chain-day8",
            tokens_before=summary["tokens_before"],
            tokens_after=summary["tokens_after"],
            db_path=db_path,
        )
        assert isinstance(tel_id, int) and tel_id >= 1

        # Step 4: log a thought from the reviewer agent.
        log_thought(
            "chain-day8", "reviewer",
            "Code looks clean; no security issues found.",
            db_path=db_path,
        )

        # Step 5: advance the task to 'review' status with a risk score.
        update_status("chain-day8", "review", risk_score="LOW", db_path=db_path)

        # Step 6: read everything back through get_task_history and verify.
        history = get_task_history("chain-day8", db_path=db_path)

        assert history is not None, "get_task_history returned None unexpectedly."
        assert history["task"]["status"] == "review", (
            f"Expected status 'review', got {history['task']['status']!r}"
        )
        assert history["task"]["risk_score"] == "LOW"
        assert len(history["thoughts"]) == 1
        assert history["thoughts"][0]["agent_role"] == "reviewer"
        assert "clean" in history["thoughts"][0]["explanation"]
    finally:
        _remove_db(db_path)


# ===========================================================================
# TESTS ab-ai  –  normalize_status and update_status display-label acceptance (Day 9)
# ===========================================================================

def test_normalize_status_display_labels():
    """normalize_status must convert orchestrator display labels to canonical values."""
    # Map of (input, expected output) pairs covering all five mismatches from
    # integration_notes.md M2-M6, plus a leading-space edge case.
    cases = [
        ("Coding",          "coding"),
        ("  Testing ",      "testing"),
        ("Review",          "review"),
        ("Ready to Merge",  "ready_to_merge"),
        ("Needs Human Help","needs_human_help"),
        # Already-canonical strings must pass through unchanged.
        ("queued",          "queued"),
        ("ready_to_merge",  "ready_to_merge"),
    ]
    for raw, expected in cases:
        result = normalize_status(raw)
        assert result == expected, (
            f"normalize_status({raw!r}): expected {expected!r}, got {result!r}"
        )


def test_update_status_accepts_display_labels():
    """update_status must accept orchestrator display labels and store canonical values."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("norm-01", "Normalisation test", db_path=db_path)

        # Map of (display label, expected canonical value in DB).
        cases = [
            ("Coding",           "coding"),
            ("  Testing ",       "testing"),
            ("Review",           "review"),
            ("Ready to Merge",   "ready_to_merge"),
            ("Needs Human Help", "needs_human_help"),
        ]

        for label, expected_db_value in cases:
            update_status("norm-01", label, db_path=db_path)

            conn = get_connection(db_path)
            row = conn.execute(
                "SELECT status FROM tasks WHERE id = ?", ("norm-01",)
            ).fetchone()
            conn.close()

            assert row[0] == expected_db_value, (
                f"After update_status({label!r}): "
                f"expected {expected_db_value!r}, got {row[0]!r}"
            )
    finally:
        _remove_db(db_path)


def test_update_status_generating_tests_stored_as_coding():
    """'Generating Tests' normalises to 'generating_tests', then aliases to 'coding'."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("norm-02", "Alias test", db_path=db_path)

        # After Day 10: STATUS_ALIASES maps 'generating_tests' → 'coding',
        # so update_status must SUCCEED and store 'coding' in the DB.
        update_status("norm-02", "Generating Tests", db_path=db_path)

        conn = get_connection(db_path)
        row = conn.execute(
            "SELECT status FROM tasks WHERE id = ?", ("norm-02",)
        ).fetchone()
        conn.close()

        # The alias must have converted the display label to 'coding'.
        assert row[0] == "coding", (
            f"Expected 'coding' via alias, got {row[0]!r}"
        )
    finally:
        _remove_db(db_path)


def test_update_status_banana_still_raises():
    """'banana' is not a valid status even after normalisation."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("norm-03", "Banana test", db_path=db_path)

        raised = False
        try:
            update_status("norm-03", "banana", db_path=db_path)
        except sqlite3.IntegrityError:
            raised = True

        assert raised, "Expected IntegrityError for status 'banana'."
    finally:
        _remove_db(db_path)


def test_update_status_unknown_task_still_raises_value_error():
    """Unknown task_id still raises ValueError even with a valid display label."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        raised = False
        try:
            # "Coding" is a valid display label; the ValueError must come from
            # the missing task, not from the status check.
            update_status("no-such-task", "Coding", db_path=db_path)
        except ValueError:
            raised = True

        assert raised, "Expected ValueError for unknown task_id."
    finally:
        _remove_db(db_path)


# ===========================================================================
# TESTS aj-al  –  STATUS_ALIASES and test_writer role  (Day 10)
# ===========================================================================

def test_generating_nonsense_raises_integrity_error():
    """'Generating Nonsense' has no alias, so it must still raise IntegrityError."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("alias-01", "Nonsense test", db_path=db_path)

        raised = False
        try:
            # "Generating Nonsense" → "generating_nonsense" after normalisation;
            # no alias exists for it, so the CHECK constraint must reject it.
            update_status("alias-01", "Generating Nonsense", db_path=db_path)
        except sqlite3.IntegrityError:
            raised = True

        assert raised, "Expected IntegrityError for 'Generating Nonsense' (no alias)."
    finally:
        _remove_db(db_path)


def test_status_aliases_dict_has_generating_tests():
    """STATUS_ALIASES must contain the 'generating_tests' → 'coding' mapping."""
    # We import STATUS_ALIASES at the top of this file and check the mapping
    # directly so the test is independent of the database.
    assert "generating_tests" in STATUS_ALIASES, (
        "STATUS_ALIASES must have a 'generating_tests' key."
    )
    assert STATUS_ALIASES["generating_tests"] == "coding", (
        f"Expected 'coding', got {STATUS_ALIASES['generating_tests']!r}"
    )


def test_log_thought_test_writer_accepted():
    """log_thought with agent_role='test_writer' must succeed after Day 10 schema."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("tw-01", "Test-writer thought test", db_path=db_path)

        # 'test_writer' was added to the CHECK constraint in Day 10.
        # This must NOT raise any exception.
        new_id = log_thought(
            task_id="tw-01",
            agent_role="test_writer",
            explanation="Generated pytest suite for the divide method.",
            step_number=1,
            why_this_decision="Covers edge cases: zero divisor and negative input.",
            db_path=db_path,
        )

        # Verify it returns a valid integer id (the autoincrement row id).
        assert isinstance(new_id, int) and new_id >= 1, (
            f"Expected a positive int id, got {new_id!r}"
        )

        # Read the row back to confirm agent_role was stored correctly.
        conn = get_connection(db_path)
        row = conn.execute(
            "SELECT agent_role FROM thoughts WHERE id = ?", (new_id,)
        ).fetchone()
        conn.close()

        assert row is not None, "Thought row not found after log_thought."
        assert row[0] == "test_writer", (
            f"Expected 'test_writer', got {row[0]!r}"
        )
    finally:
        _remove_db(db_path)


def test_full_flow_all_four_roles():
    """Full flow: get_repo_summary → create_task → log_telemetry → 4 thoughts
    (planner, coder, test_writer, reviewer) → update_status through display labels
    → get_task_history; assert final status 'ready_to_merge' and 4 thoughts."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)

        # Step 1: get real compression numbers from the backend folder.
        # BACKEND is defined at the top of this file as Path(__file__).parent.parent.
        summary = get_repo_summary(BACKEND)
        assert summary["tokens_before"] > summary["tokens_after"], (
            "Skeleton should be smaller than the raw source."
        )

        # Step 2: register the task with status='queued' (default).
        create_task("flow-day10", "Day 10 full-flow test", db_path=db_path)

        # Step 3: store token telemetry using the numbers from get_repo_summary.
        tel_id = log_telemetry(
            "flow-day10",
            tokens_before=summary["tokens_before"],
            tokens_after=summary["tokens_after"],
            db_path=db_path,
        )
        assert isinstance(tel_id, int) and tel_id >= 1

        # Step 4: log one thought for each of the four agent roles.
        # All four must be accepted by the CHECK constraint after Day 10.
        log_thought("flow-day10", "planner",
                    "Split the feature into two subtasks.",
                    db_path=db_path)
        log_thought("flow-day10", "coder",
                    "Implemented the divide endpoint.",
                    step_number=1,
                    why_this_decision="Raises ValueError on zero divisor.",
                    db_path=db_path)
        log_thought("flow-day10", "test_writer",
                    "Generated pytest suite covering 5 edge cases.",
                    step_number=1,
                    db_path=db_path)
        log_thought("flow-day10", "reviewer",
                    "Code is clean; no security issues found.",
                    db_path=db_path)

        # Step 5: advance status through display labels (as the orchestrator does).
        # Each update_status call must accept the display label and store the
        # canonical snake_case value via normalize_status().
        update_status("flow-day10", "Coding",         db_path=db_path)
        update_status("flow-day10", "Testing",        db_path=db_path)
        update_status("flow-day10", "Review",         db_path=db_path)
        # 'Generating Tests' is an alias → stored as 'coding'; test it here too.
        update_status("flow-day10", "Generating Tests", db_path=db_path)
        # Advance to the final state through the remaining stages.
        update_status("flow-day10", "Review",         db_path=db_path)
        update_status("flow-day10", "Ready to Merge", db_path=db_path)

        # Step 6: read everything back through get_task_history and verify.
        history = get_task_history("flow-day10", db_path=db_path)

        assert history is not None, "get_task_history returned None unexpectedly."

        # Final status must be 'ready_to_merge' (normalised from 'Ready to Merge').
        assert history["task"]["status"] == "ready_to_merge", (
            f"Expected 'ready_to_merge', got {history['task']['status']!r}"
        )

        # All four thoughts (planner, coder, test_writer, reviewer) must be present.
        thoughts = history["thoughts"]
        assert len(thoughts) == 4, (
            f"Expected 4 thoughts, got {len(thoughts)}"
        )

        # Verify each thought's agent_role in insertion order (oldest first).
        roles = [t["agent_role"] for t in thoughts]
        assert roles == ["planner", "coder", "test_writer", "reviewer"], (
            f"Unexpected roles or order: {roles}"
        )
    finally:
        _remove_db(db_path)


# ===========================================================================
# TESTS am-as  –  context_builder  (Week 3)
# ===========================================================================

def test_extract_keywords_drops_stops_and_keeps_unique():
    """Stop words and short words are dropped; unique words keep first-seen order."""
    result = extract_keywords("The API for the user user login")
    assert result == ["api", "user", "login"], f"Unexpected keywords: {result}"
    # 'to' is only 2 letters; 'a' / 'the' / 'and' are stop words.
    result2 = extract_keywords("A to of and login")
    assert result2 == ["login"]
    assert extract_keywords("the and or") == []


def test_path_keyword_ranks_above_non_match():
    """A file whose path contains a keyword must rank above one that does not."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        auth = tmp / "auth"
        auth.mkdir()
        (auth / "login.py").write_text("def handle():\n    pass\n", encoding="utf-8")
        misc = tmp / "misc"
        misc.mkdir()
        (misc / "helpers.py").write_text("def helper():\n    pass\n", encoding="utf-8")

        result = build_context(tmp, "fix the login page")
        assert result["files_included"], "Expected at least one included file."
        # login.py scored +3 for the path hit; helpers.py scored 0.
        assert result["files_included"][0] == "auth/login.py", (
            f"Expected auth/login.py first, got {result['files_included']}"
        )


def test_tiny_max_tokens_respects_budget_or_truncates():
    """Tiny budget: context tokens <= max_tokens, unless the first file is truncated."""
    max_tokens = 20
    result = build_context(BACKEND, "add an API endpoint for tasks", max_tokens=max_tokens)
    ctx = result["context"]
    ends_truncated = ctx.rstrip().endswith("# ...truncated")
    if ends_truncated:
        # The one allowed over-budget case: first skeleton did not fit whole.
        assert "# ...truncated" in ctx
    else:
        assert estimate_tokens(ctx) <= max_tokens, (
            f"estimate_tokens={estimate_tokens(ctx)} exceeded max_tokens={max_tokens}"
        )


def test_no_keyword_matches_still_nonempty():
    """If nothing matches the keywords, path-order fallback still returns files."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "alpha.py").write_text("def alpha():\n    pass\n", encoding="utf-8")
        (tmp / "beta.py").write_text("def beta():\n    pass\n", encoding="utf-8")

        result = build_context(tmp, "zzq xxq")
        assert result["context"].strip(), "Context must not be empty on fallback."
        assert result["files_included"], "files_included must not be empty on fallback."
        # Path order: alpha.py before beta.py when every score is 0.
        assert result["files_included"][0] == "alpha.py"


def test_included_skeletons_are_whole():
    """When a skeleton fits, it is never cut: the full skeleton_of_file text is present."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "one.py").write_text(
            "class One:\n    def a(self):\n        return 1\n", encoding="utf-8"
        )
        (tmp / "two.py").write_text(
            "class Two:\n    def b(self):\n        return 2\n", encoding="utf-8"
        )

        result = build_context(tmp, "class one two", max_tokens=2500)
        for rel in result["files_included"]:
            full = skeleton_of_file(tmp / rel)
            if full:
                assert full in result["context"], (
                    f"Skeleton for {rel} was cut or missing:\n{result['context']}"
                )
            assert "# ...truncated" not in result["context"]


def test_build_and_log_context_telemetry_thought_and_errors():
    """One telemetry row + one thought; unknown task_id and bad path raise."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("ctx-01", "Week 3 log test", db_path=db_path)

        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "mod.py").write_text("def mod():\n    pass\n", encoding="utf-8")
            build_and_log_context(
                "ctx-01", tmp, "update the mod helper", db_path=db_path
            )

        conn = get_connection(db_path)
        n_tel = conn.execute("SELECT COUNT(*) FROM telemetry").fetchone()[0]
        n_th = conn.execute("SELECT COUNT(*) FROM thoughts").fetchone()[0]
        thought = conn.execute(
            "SELECT explanation, why_this_decision FROM thoughts"
        ).fetchone()
        conn.close()

        assert n_tel == 1, f"Expected 1 telemetry row, got {n_tel}"
        assert n_th == 1, f"Expected 1 thought row, got {n_th}"
        assert thought[0], "Thought explanation should be plain English, not empty."
        assert "mod" in thought[1], f"Keywords should be in why_this_decision: {thought[1]!r}"

        raised_id = False
        try:
            build_and_log_context(
                "ghost-task", BACKEND, "anything", db_path=db_path
            )
        except sqlite3.IntegrityError:
            raised_id = True
        assert raised_id, "Expected IntegrityError for unknown task_id."

        raised_path = False
        try:
            build_and_log_context(
                "ctx-01", "/this/path/does/not/exist/at/all", "anything",
                db_path=db_path,
            )
        except FileNotFoundError:
            raised_path = True
        assert raised_path, "Expected FileNotFoundError for a bad repo_path."
    finally:
        _remove_db(db_path)


def test_tokens_saved_equals_before_minus_context():
    """tokens_saved must equal tokens_before - tokens_context."""
    result = build_context(BACKEND, "add a database column")
    assert result["tokens_saved"] == result["tokens_before"] - result["tokens_context"]


# ===========================================================================
# TESTS at-aw  –  audit_check + metrics_export  (Week 4)
# ===========================================================================

def test_verify_audit_integrity_passes_on_clean_db():
    """A task with a thought and telemetry must pass the integrity checker."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("clean-01", "Clean audit task", db_path=db_path)
        log_thought("clean-01", "planner", "Chose three files.", db_path=db_path)
        log_telemetry("clean-01", 1000, 200, execution_seconds=0.5, db_path=db_path)
        update_status("clean-01", "coding", db_path=db_path)

        result = verify_audit_integrity(db_path)
        assert result["passed"] is True, f"Expected pass, got {result}"
        assert result["problems"] == []
    finally:
        _remove_db(db_path)


def test_verify_audit_integrity_reports_known_problems():
    """Duplicate step_number, past-queued with no thoughts, inverted token counts."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("dup-01", "Duplicate steps", db_path=db_path)
        create_task("silent-01", "Moved on with no thoughts", db_path=db_path)
        create_task("tok-01", "Bad telemetry", db_path=db_path)

        conn = get_connection(db_path)
        # Direct INSERT so we can plant rows the helpers would not create.
        conn.execute(
            "INSERT INTO thoughts (task_id, agent_role, explanation, step_number)"
            " VALUES (?, ?, ?, ?)",
            ("dup-01", "coder", "First attempt.", 1),
        )
        conn.execute(
            "INSERT INTO thoughts (task_id, agent_role, explanation, step_number)"
            " VALUES (?, ?, ?, ?)",
            ("dup-01", "coder", "Same step again.", 1),
        )
        conn.execute(
            "UPDATE tasks SET status = 'coding' WHERE id = ?",
            ("silent-01",),
        )
        conn.execute(
            "INSERT INTO telemetry (task_id, tokens_before, tokens_after)"
            " VALUES (?, ?, ?)",
            ("tok-01", 100, 250),
        )
        conn.commit()
        conn.close()

        result = verify_audit_integrity(db_path)
        assert result["passed"] is False
        blob = " ".join(result["problems"])
        assert "duplicate step_number" in blob, blob
        assert "no thoughts" in blob, blob
        assert "bad numbers" in blob.lower() or "after=" in blob, blob
    finally:
        _remove_db(db_path)


def test_summarize_metrics_empty_and_two_rows():
    """Empty DB returns zeros; two known rows produce the right totals and averages."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        empty = summarize_metrics(db_path)
        assert empty["n_runs"] == 0
        assert empty["total_tokens_before"] == 0
        assert empty["total_tokens_after"] == 0
        assert empty["total_tokens_saved"] == 0
        assert empty["avg_percent_saved"] == 0.0
        assert empty["avg_execution_seconds"] == 0.0
        assert empty["max_execution_seconds"] == 0.0

        create_task("m-01", "Metrics A", db_path=db_path)
        create_task("m-02", "Metrics B", db_path=db_path)
        log_telemetry("m-01", 100, 40, execution_seconds=1.0, db_path=db_path)
        log_telemetry("m-02", 200, 50, execution_seconds=3.0, db_path=db_path)

        stats = summarize_metrics(db_path)
        assert stats["n_runs"] == 2
        assert stats["total_tokens_before"] == 300
        assert stats["total_tokens_after"] == 90
        assert stats["total_tokens_saved"] == 210
        # Per-row percents are 60% and 75%; SQL AVG of those is 67.5.
        assert stats["avg_percent_saved"] == 67.5
        assert stats["avg_execution_seconds"] == 2.0
        assert stats["max_execution_seconds"] == 3.0
    finally:
        _remove_db(db_path)


def test_export_metrics_writes_four_files_and_csv_header():
    """export_metrics creates csv/json/md/html; CSV is header plus one row per run."""
    db_path = _temp_db_path()
    try:
        init_db(db_path)
        create_task("ex-01", "Export task one", db_path=db_path)
        create_task("ex-02", "Export task two", db_path=db_path)
        log_telemetry("ex-01", 500, 100, execution_seconds=0.2, db_path=db_path)
        log_telemetry("ex-02", 800, 200, execution_seconds=0.3, db_path=db_path)

        with tempfile.TemporaryDirectory() as tmp:
            export_metrics(db_path, tmp)
            names = set(os.listdir(tmp))
            assert names == {
                "telemetry.csv", "summary.json", "report.md", "chart.html",
            }
            csv_text = (Path(tmp) / "telemetry.csv").read_text(encoding="utf-8")
            lines = [ln for ln in csv_text.splitlines() if ln.strip()]
            assert lines[0].startswith("telemetry_id"), f"Missing header: {lines[0]}"
            assert len(lines) == 3, f"Expected header + 2 data rows, got {len(lines)}"
            md = (Path(tmp) / "report.md").read_text(encoding="utf-8")
            assert "characters divided by 4" in md
            assert "2 run" in md
    finally:
        _remove_db(db_path)


# ===========================================================================
# Minimal test runner  –  works with plain "python3.15 test_context.py"
# ===========================================================================

if __name__ == "__main__":
    # globals() returns a dict of everything defined in this module.
    # We filter for callable functions whose names start with "test_".
    test_functions = [
        (name, obj)
        for name, obj in globals().items()
        if name.startswith("test_") and isinstance(obj, types.FunctionType)
    ]

    passed = 0
    failed = 0

    for name, fn in test_functions:
        try:
            fn()
            print(f"  PASS  {name}")
            passed += 1
        except Exception as exc:
            print(f"  FAIL  {name}")
            print(f"        {type(exc).__name__}: {exc}")
            failed += 1

    print(f"\n{passed} passed, {failed} failed.")
    # Exit with a non-zero code if any test failed, so CI can detect failures.
    sys.exit(1 if failed else 0)
