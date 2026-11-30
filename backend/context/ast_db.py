"""
ast_db.py  –  Days 4-10: SQLite schema + read/write helpers for DevSwarm Local.

Creates three tables:
  tasks      – one row per coding task the orchestrator is working on
  thoughts   – one row per "explanation" an agent produces (planner/coder/reviewer/test_writer)
  telemetry  – one row per task run, storing token counts and execution time

Schema updated to match backend/schemas.py:
  thoughts now stores step_number and why_this_decision from ExplainabilityLog.
  tasks now stores risk_score from ReviewerVerdict.

Day 7  adds: create_task() and log_thought() write helpers.
Day 8  adds: get_task_history(), log_telemetry(), update_status().
Day 9  adds: normalize_status(); update_status() now accepts display labels.
Day 10 adds: STATUS_ALIASES (maps 'Generating Tests' → 'coding'); test_writer role in thoughts.

We use only the Python standard library (sqlite3, pathlib).
"""

import sqlite3          # Built-in Python module for SQLite databases
import sys              # Read command-line arguments in __main__
from pathlib import Path  # Clean path handling


# ---------------------------------------------------------------------------
# SECTION 1  –  get_connection  (helper used by init_db and by tests)
# ---------------------------------------------------------------------------

def get_connection(db_path="devswarm.db"):
    """Open a SQLite connection to *db_path* and enable foreign-key enforcement.

    SQLite does NOT enforce foreign keys by default; we must run this PRAGMA
    on every new connection or INSERT/UPDATE violations are silently ignored.
    Returning the connection object lets callers use it in a 'with' block.
    """
    # isolation_level=None would auto-commit; we leave it at the default so
    # we control commits manually with conn.commit().
    conn = sqlite3.connect(db_path)

    # PRAGMA foreign_keys = ON must be re-issued every time we open a connection
    # because SQLite resets it to OFF for each new connection by default.
    conn.execute("PRAGMA foreign_keys = ON")

    return conn


# ---------------------------------------------------------------------------
# SECTION 2  –  init_db
# ---------------------------------------------------------------------------

def init_db(db_path="devswarm.db"):
    """Create the DevSwarm database schema if it does not already exist.

    Uses CREATE TABLE IF NOT EXISTS so running this twice is safe (idempotent).
    Foreign-key constraints and CHECK constraints are enforced at the DB level
    so invalid data is rejected even if the Python code has a bug.
    """

    # We open the connection, do all our work, then close it explicitly.
    # We do NOT use 'with conn:' here because sqlite3's context manager only
    # manages transactions (commit/rollback) – it does NOT close the connection.
    # On Windows, an unclosed connection keeps a file lock, which prevents
    # other code (such as tests) from deleting the temp database file.
    conn = get_connection(db_path)
    try:

        # ------------------------------------------------------------------
        # TABLE: tasks
        # Each row represents one coding task handed to the agent pipeline.
        #
        # Columns that map to schemas.py:
        #   id          – matches SubTask.task_id (the identifier used everywhere)
        #   description – matches SubTask.description
        #   status      – not in schemas.py; tracks pipeline progress
        #   branch_name – the git worktree branch for this task
        #   risk_score  – matches ReviewerVerdict.risk_score; nullable because it
        #                 is only filled in after the reviewer agent has run
        #   created_at  – auto-filled by SQLite using CURRENT_TIMESTAMP
        # ------------------------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS tasks (
                id          TEXT PRIMARY KEY,
                description TEXT NOT NULL,
                status      TEXT NOT NULL DEFAULT 'queued'
                            CHECK(status IN (
                                'queued',
                                'coding',
                                'testing',
                                'review',
                                'ready_to_merge',
                                'needs_human_help'
                            )),
                branch_name TEXT,
                risk_score  TEXT
                            CHECK(risk_score IN ('LOW', 'MEDIUM', 'HIGH')
                                  OR risk_score IS NULL),
                created_at  TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # ------------------------------------------------------------------
        # TABLE: thoughts
        # Each row is one "explainability" entry from an agent.
        #
        # Columns that map to schemas.py ExplainabilityLog:
        #   step_number       – ExplainabilityLog.step_number (which coding step
        #                       this thought belongs to; INTEGER, nullable for
        #                       planner/reviewer thoughts that have no step number)
        #   explanation       – ExplainabilityLog.human_explanation: the plain-
        #                       English sentence a human can read and understand
        #   why_this_decision – ExplainabilityLog.why_this_decision: the technical
        #                       reasoning behind the agent's choice
        #
        # Other columns:
        #   task_id    – foreign key to tasks.id; matches SubTask.task_id
        #   agent_role – which pipeline agent wrote this thought.
        #                Values: 'planner', 'coder', 'reviewer', 'test_writer' – these
        #                map to AgentOrchestrator.run_planner/run_coder/run_reviewer and
        #                run_test_writer() respectively.
        #                NOTE: schemas.py's SubTask.role ('BACKEND_DATA',
        #                'FRONTEND_UI') is a *task-assignment* role, not an
        #                agent-pipeline stage – so agent_role uses different values.
        # ------------------------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS thoughts (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id           TEXT NOT NULL
                                  REFERENCES tasks(id),
                agent_role        TEXT NOT NULL
                                  CHECK(agent_role IN ('planner', 'coder', 'reviewer', 'test_writer')),
                step_number       INTEGER,
                explanation       TEXT NOT NULL,
                why_this_decision TEXT,
                created_at        TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # ------------------------------------------------------------------
        # TABLE: telemetry
        # Stores token-count and timing data for a task run.
        # Populated from compression_stats() and execution timing in Week 2.
        #
        # Columns:
        #   tokens_before      – raw source token estimate (from skeletonizer)
        #   tokens_after       – skeleton token estimate (from skeletonizer)
        #   execution_seconds  – how long the pipeline took (REAL = float)
        # ------------------------------------------------------------------
        conn.execute("""
            CREATE TABLE IF NOT EXISTS telemetry (
                id                 INTEGER PRIMARY KEY AUTOINCREMENT,
                task_id            TEXT NOT NULL
                                   REFERENCES tasks(id),
                tokens_before      INTEGER,
                tokens_after       INTEGER,
                execution_seconds  REAL,
                created_at         TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # ------------------------------------------------------------------
        # INDEXES
        # An index lets SQLite find all thoughts/telemetry rows for a given
        # task_id quickly without scanning the whole table.
        # IF NOT EXISTS makes this safe to run more than once.
        # ------------------------------------------------------------------
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_thoughts_task_id
            ON thoughts(task_id)
        """)

        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_telemetry_task_id
            ON telemetry(task_id)
        """)

        # Commit all the CREATE TABLE and CREATE INDEX statements at once.
        conn.commit()
    finally:
        # Explicitly close the connection so Windows releases the file lock.
        # This matters in tests where we delete the temp DB right after init_db().
        conn.close()

    # Return nothing – the caller only needs the side-effect of the DB existing.


# ---------------------------------------------------------------------------
# SECTION 3  –  create_task  (Day 7)
# ---------------------------------------------------------------------------

def create_task(task_id, description, branch_name=None, db_path="devswarm.db"):
    """Insert a new row into the tasks table with status set to 'queued'.

    Parameters
    ----------
    task_id     : str  – unique identifier for this task (maps to SubTask.task_id)
    description : str  – human-readable description of what the task does
    branch_name : str or None  – the git worktree branch for this task;
                                 may be None when the branch has not been created yet
    db_path     : str  – path to the SQLite database file (default: devswarm.db)

    Returns
    -------
    None

    Raises
    ------
    sqlite3.IntegrityError
        If task_id already exists in the tasks table (PRIMARY KEY violation).
        We intentionally let this propagate rather than catching it, because
        a duplicate task_id means the orchestrator tried to create the same
        task twice – that is a logic error that the caller must handle, not
        something we should silently ignore.
    """

    # get_connection() opens the DB and runs PRAGMA foreign_keys = ON.
    conn = get_connection(db_path)
    try:
        # We use ? placeholders for every value – never f-strings or string
        # concatenation – so that the values are treated as data, not as SQL.
        # This prevents SQL injection even if task_id or description contains
        # special characters like quotes or semicolons.
        conn.execute(
            "INSERT INTO tasks (id, description, status, branch_name)"
            " VALUES (?, ?, 'queued', ?)",
            (task_id, description, branch_name)
        )
        conn.commit()
    finally:
        # Always close explicitly on Windows to release the file lock.
        conn.close()


# ---------------------------------------------------------------------------
# SECTION 4  –  log_thought  (Day 7)
# ---------------------------------------------------------------------------

def log_thought(task_id, agent_role, explanation,
                step_number=None, why_this_decision=None,
                db_path="devswarm.db"):
    """Insert a row into the thoughts table and return its auto-generated id.

    Parameters
    ----------
    task_id           : str       – the task this thought belongs to;
                                    must exist in tasks (enforced by FK constraint)
    agent_role        : str       – which pipeline stage produced this thought;
                                    must be one of: 'planner', 'coder', 'reviewer',
                                    'test_writer' (enforced by CHECK constraint)
    explanation       : str       – plain-English description a human can read;
                                    maps to ExplainabilityLog.human_explanation
    step_number       : int|None  – which coding step this belongs to;
                                    maps to ExplainabilityLog.step_number;
                                    None for planner/reviewer thoughts
    why_this_decision : str|None  – technical reasoning behind the agent's choice;
                                    maps to ExplainabilityLog.why_this_decision;
                                    None when not provided
    db_path           : str       – path to the SQLite database file

    Returns
    -------
    int
        The auto-incremented id of the newly inserted thoughts row.
        The orchestrator can use this id to link follow-up data to the right row.

    Raises
    ------
    sqlite3.IntegrityError
        If task_id does not exist in tasks (foreign-key violation), or if
        agent_role is not one of the four allowed values (CHECK violation).
        We intentionally let this propagate so the orchestrator knows immediately
        when it has passed bad data, rather than silently recording garbage.
    """

    conn = get_connection(db_path)
    try:
        # cursor() gives us a Cursor object whose .lastrowid we need after INSERT.
        # conn.execute() returns a cursor too, but storing it explicitly makes
        # the code clearer about why we need the cursor object at all.
        cursor = conn.cursor()

        # All five user-supplied values go through ? placeholders – never
        # built into the SQL string – so special characters can't become SQL.
        cursor.execute(
            "INSERT INTO thoughts"
            " (task_id, agent_role, explanation, step_number, why_this_decision)"
            " VALUES (?, ?, ?, ?, ?)",
            (task_id, agent_role, explanation, step_number, why_this_decision)
        )
        conn.commit()

        # lastrowid is the ROWID that SQLite assigned to the row we just inserted.
        # For a table with INTEGER PRIMARY KEY AUTOINCREMENT this equals the new id.
        new_id = cursor.lastrowid
    finally:
        conn.close()

    return new_id


# ---------------------------------------------------------------------------
# SECTION 5  –  get_task_history  (Day 8)
# ---------------------------------------------------------------------------

def get_task_history(task_id, db_path="devswarm.db"):
    """Return a task and all its thoughts, or None if the task does not exist.

    Returning None (instead of raising an exception) is a deliberate design
    choice: the API layer that calls this function can convert None into an
    HTTP 404 response with a single 'if result is None' check, keeping the
    database layer free of HTTP-level concerns.

    Parameters
    ----------
    task_id : str  – the task to look up (maps to tasks.id)
    db_path : str  – path to the SQLite database file (default: devswarm.db)

    Returns
    -------
    None
        If no row with this task_id exists in the tasks table.
    dict
        {
          "task":    { all column names and values from the tasks row },
          "thoughts": [ { all column names and values }, ... ]  ordered oldest first
        }
    """

    conn = get_connection(db_path)
    try:
        # row_factory = sqlite3.Row makes fetchone() / fetchall() return objects
        # whose columns can be accessed by name (row["id"]) as well as by index.
        # We set it here so that dict(row) produces {"id": ..., "status": ...}
        # automatically, without having to list every column name manually.
        conn.row_factory = sqlite3.Row

        # Fetch the task row using a ? placeholder – never string interpolation.
        task_row = conn.execute(
            "SELECT * FROM tasks WHERE id = ?",
            (task_id,)
        ).fetchone()

        # If no row came back, the task does not exist – return None so the
        # API caller can respond with a 404 without any extra logic here.
        if task_row is None:
            return None

        # dict(row) converts the sqlite3.Row object into a plain Python dict.
        # This makes the return value easy to serialise to JSON later.
        task_dict = dict(task_row)

        # Fetch all thoughts for this task, oldest first.
        # ORDER BY id ASC works because AUTOINCREMENT ids are always increasing.
        thought_rows = conn.execute(
            "SELECT * FROM thoughts WHERE task_id = ? ORDER BY id ASC",
            (task_id,)
        ).fetchall()

        # Convert each sqlite3.Row to a plain dict for the same reason as above.
        thoughts_list = [dict(r) for r in thought_rows]

    finally:
        conn.close()

    return {"task": task_dict, "thoughts": thoughts_list}


# ---------------------------------------------------------------------------
# SECTION 6  –  log_telemetry  (Day 8)
# ---------------------------------------------------------------------------

def log_telemetry(task_id, tokens_before, tokens_after,
                  execution_seconds=None, db_path="devswarm.db"):
    """Insert a row into the telemetry table and return its auto-generated id.

    Parameters
    ----------
    task_id           : str        – task this telemetry belongs to;
                                     must exist in tasks (enforced by FK constraint)
    tokens_before     : int        – estimated token count of the raw source files
    tokens_after      : int        – estimated token count of the skeleton
    execution_seconds : float|None – wall-clock time the pipeline took; None if
                                     timing was not measured for this run
    db_path           : str        – path to the SQLite database file

    Returns
    -------
    int
        The auto-incremented id of the newly inserted telemetry row.

    Raises
    ------
    sqlite3.IntegrityError
        If task_id does not exist in the tasks table (foreign-key violation).
        We let this propagate so the orchestrator notices the bad task_id
        immediately rather than storing orphaned telemetry.
    """

    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()

        # All values go through ? placeholders – never string formatting.
        cursor.execute(
            "INSERT INTO telemetry"
            " (task_id, tokens_before, tokens_after, execution_seconds)"
            " VALUES (?, ?, ?, ?)",
            (task_id, tokens_before, tokens_after, execution_seconds)
        )
        conn.commit()

        # lastrowid gives us the AUTOINCREMENT id assigned to the new row.
        new_id = cursor.lastrowid
    finally:
        conn.close()

    return new_id


# ---------------------------------------------------------------------------
# STATUS_ALIASES  –  map normalised-but-not-canonical values to canonical ones
# (Day 10)
# ---------------------------------------------------------------------------

# The Test-Writer step in the orchestrator reports "Generating Tests", which
# has no Kanban column of its own (there is no 'generating_tests' status in
# the tasks table).  We map it to 'coding' – the closest pipeline stage the
# tasks table allows.  Add more entries here if the orchestrator gains new
# display labels that need to be redirected.
STATUS_ALIASES = {"generating_tests": "coding"}


# ---------------------------------------------------------------------------
# SECTION 7  –  normalize_status  (Day 9)
# ---------------------------------------------------------------------------

def normalize_status(status):
    """Convert a display-label status string into the canonical DB form.

    The orchestrator uses human-readable labels like "Ready to Merge" or
    "Needs Human Help" (with capital letters and spaces) in its _notify()
    calls and payload dict.  The tasks table CHECK constraint only accepts
    snake_case lowercase strings.  This function bridges the gap so that
    teammates can pass either form and always get the right DB value.

    Parameters
    ----------
    status : str  – raw status string, possibly with spaces, hyphens, or
                    mixed capitalisation (e.g. "Ready to Merge", "Coding")

    Returns
    -------
    str
        Normalised string: stripped, lowercased, spaces and hyphens replaced
        with underscores.  Example: "Ready to Merge" → "ready_to_merge".

    Note: this function does NOT validate the value – that is left to the
    CHECK constraint in SQLite, which fires after normalize_status() runs
    inside update_status().
    """

    # Strip leading/trailing whitespace so "  Testing " → "Testing".
    cleaned = status.strip()

    # Lowercase so "Coding" → "coding".
    cleaned = cleaned.lower()

    # Replace spaces and hyphens with underscores so "ready to merge"
    # and "ready-to-merge" both become "ready_to_merge".
    # We replace spaces first, then hyphens, to handle mixed input.
    cleaned = cleaned.replace(" ", "_")
    cleaned = cleaned.replace("-", "_")

    return cleaned


# ---------------------------------------------------------------------------
# SECTION 8  –  update_status  (Day 8, updated Day 9)
# ---------------------------------------------------------------------------

def update_status(task_id, status, risk_score=None, db_path="devswarm.db"):
    """Update the status (and optionally risk_score) of an existing task.

    The status argument is first normalised via normalize_status() (strips
    whitespace, lowercases, replaces spaces/hyphens with underscores), then
    an alias lookup is applied via STATUS_ALIASES so that orchestrator labels
    like "Generating Tests" are stored as "coding".  After aliasing, anything
    still not in the six canonical values is refused by the CHECK constraint.

    Parameters
    ----------
    task_id    : str       – which task to update (must already exist)
    status     : str       – new status value; display labels such as
                             "Ready to Merge" or "Generating Tests" are accepted
                             and normalised/aliased to canonical snake_case;
                             must map to one of the six canonical values after
                             normalisation + aliasing (enforced by DB CHECK)
    risk_score : str|None  – if given, also set tasks.risk_score; must be
                             'LOW', 'MEDIUM', 'HIGH' or None (the CHECK
                             constraint enforces this at the database level)
    db_path    : str       – path to the SQLite database file

    Returns
    -------
    None

    Raises
    ------
    ValueError
        If task_id does not match any row in the tasks table.  We raise
        ValueError (not IntegrityError) because "task not found" is a logic
        error from the caller, not a database constraint violation.
    sqlite3.IntegrityError
        If the normalised+aliased status or risk_score fails the CHECK constraint.
        We let this propagate directly from SQLite so no information is lost.
    """

    # Normalise the status string before saving so that display labels from
    # orchestrator.py ("Coding", "Ready to Merge", etc.) work transparently.
    status = normalize_status(status)

    # Apply the alias table: convert any normalised label that has no direct
    # DB match to its canonical equivalent.  STATUS_ALIASES.get(status, status)
    # returns the aliased value if one exists, or the original string if not.
    # Example: "generating_tests" → "coding"; "review" → "review" (no alias).
    status = STATUS_ALIASES.get(status, status)

    conn = get_connection(db_path)
    try:
        cursor = conn.cursor()

        if risk_score is not None:
            # Update both columns when a risk_score was supplied.
            # We name both columns explicitly so the query is easy to read.
            cursor.execute(
                "UPDATE tasks SET status = ?, risk_score = ? WHERE id = ?",
                (status, risk_score, task_id)
            )
        else:
            # Update only status when risk_score was not provided.
            cursor.execute(
                "UPDATE tasks SET status = ? WHERE id = ?",
                (status, task_id)
            )

        conn.commit()

        # cursor.rowcount tells us how many rows the UPDATE actually changed.
        # If it is 0, the WHERE id = ? clause matched nothing, meaning the
        # task_id does not exist.  We raise ValueError so the caller gets a
        # clear Python-level error rather than a silent no-op.
        if cursor.rowcount == 0:
            raise ValueError(f"Task not found: {task_id!r}")

    finally:
        conn.close()


# ---------------------------------------------------------------------------
# SECTION 9  –  __main__ block
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Allow an optional path argument so tests can point to a temp file.
    db_path = sys.argv[1] if len(sys.argv) > 1 else "devswarm.db"

    print(f"Initialising database: {db_path}")
    init_db(db_path)

    # Open a fresh connection to verify what was created.
    conn = get_connection(db_path)

    # Print all objects (tables + indexes) so we can see they exist.
    rows = conn.execute(
        "SELECT name, type FROM sqlite_master WHERE type IN ('table','index') ORDER BY name"
    ).fetchall()
    print("\nObjects created:")
    for name, kind in rows:
        print(f"  [{kind}] {name}")

    # Print the full CREATE TABLE SQL for tasks and thoughts so the developer
    # can verify the new columns are present without opening an external tool.
    print("\n--- CREATE TABLE: tasks ---")
    sql_tasks = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='tasks'"
    ).fetchone()[0]
    print(sql_tasks)

    print("\n--- CREATE TABLE: thoughts ---")
    sql_thoughts = conn.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='thoughts'"
    ).fetchone()[0]
    print(sql_thoughts)

    conn.close()
