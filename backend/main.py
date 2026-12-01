"""FastAPI control plane for DevSwarm Local.

Wires the AgentOrchestrator, WorktreeManager, AST context builder, and SQLite
audit database to the React Kanban & Diff Review dashboard.
"""

from contextlib import asynccontextmanager
import os
from pathlib import Path
import threading
from typing import Any, Dict, List, Optional
import uuid

from fastapi import BackgroundTasks, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from backend.agents.orchestrator import (
    AgentOrchestrator,
    PRIMARY_MODEL,
    REVIEWER_MODEL,
)
from backend.context.ast_db import (
    create_task,
    get_connection,
    get_task_history,
    init_db,
    log_telemetry,
    log_thought,
    update_status,
)
from backend.context.context_builder import build_context
from backend.systems.worktree import WorktreeManager

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND_ROOT = Path(__file__).resolve().parent
DB_PATH = os.environ.get("DEVSWARM_DB_PATH", str(REPO_ROOT / "devswarm.db"))

_state_lock = threading.Lock()
TASK_RUNTIME: Dict[str, Dict[str, Any]] = {}
PENDING_PLANS: Dict[str, Dict[str, Any]] = {}


def _ensure_tables(db_path: str = DB_PATH) -> None:
    """Initialize core ast_db tables and the task_resolutions tracking table."""
    init_db(db_path)
    conn = get_connection(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS task_resolutions (
                task_id     TEXT PRIMARY KEY REFERENCES tasks(id),
                resolution  TEXT NOT NULL CHECK(resolution IN ('merged', 'rejected')),
                resolved_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def _record_resolution(task_id: str, resolution: str, db_path: str = DB_PATH) -> None:
    """Mark a task as merged or rejected so it leaves the active Kanban board."""
    conn = get_connection(db_path)
    try:
        conn.execute(
            "INSERT OR REPLACE INTO task_resolutions (task_id, resolution) VALUES (?, ?)",
            (task_id, resolution),
        )
        conn.commit()
    finally:
        conn.close()


def _update_runtime(task_id: str, **fields: Any) -> None:
    with _state_lock:
        entry = TASK_RUNTIME.setdefault(task_id, {})
        entry.update(fields)


def _get_runtime(task_id: str) -> Dict[str, Any]:
    with _state_lock:
        return dict(TASK_RUNTIME.get(task_id, {}))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _ensure_tables(DB_PATH)
    yield


app = FastAPI(
    title="DevSwarm Local API",
    description="Air-gapped multi-agent coding orchestrator control plane",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateTaskRequest(BaseModel):
    prompt: Optional[str] = None
    description: Optional[str] = None

    def resolved_prompt(self) -> str:
        text = (self.prompt or self.description or "").strip()
        return text


def _get_orchestrator() -> AgentOrchestrator:
    orch = AgentOrchestrator()
    orch.worktree_mgr = WorktreeManager(repo_root=str(REPO_ROOT))
    return orch


def _get_worktree_manager() -> WorktreeManager:
    return WorktreeManager(repo_root=str(REPO_ROOT))


def _make_status_callback(db_path: str):
    """Build an on_status_change callback that streams progress to SQLite and runtime state."""

    def _on_status_change(task_id: str, stage: str, extra: Dict[str, Any]) -> None:
        runtime = _get_runtime(task_id)
        target_file = runtime.get("target_file", "")

        if stage == "Generating Tests":
            update_status(task_id, stage, db_path=db_path)
            log_thought(
                task_id,
                "test_writer",
                f"Generating isolated pytest suite for {target_file or task_id}.",
                why_this_decision="Verifies requirements before and during self-healing coding.",
                db_path=db_path,
            )
            _update_runtime(task_id, pytest_status="pending")
            return

        if stage == "Coding":
            attempt = extra.get("attempt", 1)
            update_status(task_id, stage, db_path=db_path)
            _update_runtime(
                task_id,
                retry_count=extra.get("retry_count", max(0, attempt - 1)),
                pytest_status="running" if attempt > 1 else "pending",
            )
            return

        if stage == "Testing":
            update_status(task_id, stage, db_path=db_path)
            explain = extra.get("explainability_log")
            if isinstance(explain, dict):
                log_thought(
                    task_id,
                    "coder",
                    explain.get("human_explanation", "Updated code and running pytest."),
                    step_number=explain.get("step_number"),
                    why_this_decision=explain.get("why_this_decision"),
                    db_path=db_path,
                )
            _update_runtime(
                task_id,
                retry_count=extra.get("retry_count", extra.get("attempt", 1)),
                pytest_status=extra.get("pytest_status", "running"),
            )
            return

        if stage == "Review":
            update_status(task_id, stage, db_path=db_path)
            _update_runtime(
                task_id,
                pytest_status=extra.get("pytest_status", "passed"),
                git_diff=extra.get("git_diff", ""),
            )
            return

        # Terminal pipeline states: "Ready to Merge", "Review", "Needs Human Help"
        verdict = extra.get("reviewer_verdict") or {}
        risk_score = verdict.get("risk_score")
        update_status(task_id, stage, risk_score=risk_score, db_path=db_path)

        if verdict.get("notes"):
            log_thought(
                task_id,
                "reviewer",
                verdict["notes"],
                why_this_decision=f"Risk={risk_score}, Passed={verdict.get('passed')}",
                db_path=db_path,
            )

        _update_runtime(
            task_id,
            worktree_path=extra.get("worktree_path", runtime.get("worktree_path")),
            retry_count=extra.get("retry_count", extra.get("attempts_used", 0)),
            max_retries=extra.get("max_retries", 3),
            pytest_status=extra.get("pytest_status", "passed" if stage != "Needs Human Help" else "failed"),
            git_diff=extra.get("git_diff", runtime.get("git_diff", "")),
            reviewer_verdict=verdict or None,
        )

    return _on_status_change


def _run_swarm_job(batch_id: str, prompt: str, db_path: str = DB_PATH) -> None:
    """Background worker: build AST context, plan subtasks, and run each pipeline."""
    _ensure_tables(db_path)
    orchestrator = _get_orchestrator()

    try:
        ctx = build_context(str(BACKEND_ROOT), prompt)
        plan = orchestrator.run_planner(user_prompt=prompt, repo_skeleton=ctx["context"])
    except Exception as exc:
        err_id = f"{batch_id}-plan"
        try:
            create_task(err_id, prompt, branch_name=None, db_path=db_path)
            log_telemetry(err_id, 0, 0, execution_seconds=0.0, db_path=db_path)
            log_thought(
                err_id,
                "planner",
                f"Planner failed before creating subtasks: {exc}",
                why_this_decision="Check that Ollama is running and the primary model is pulled.",
                db_path=db_path,
            )
            update_status(err_id, "Needs Human Help", risk_score="HIGH", db_path=db_path)
            _update_runtime(err_id, pytest_status="failed", max_retries=3, retry_count=0)
        finally:
            with _state_lock:
                PENDING_PLANS.pop(batch_id, None)
        return

    prepared_subtasks = []
    for subtask in plan.subtasks:
        unique_id = f"{batch_id}-{subtask.task_id}"
        subtask.task_id = unique_id
        branch_name = f"swarm/{unique_id}"
        create_task(unique_id, subtask.description, branch_name=branch_name, db_path=db_path)
        log_telemetry(
            unique_id,
            ctx["tokens_before"],
            ctx["tokens_context"],
            execution_seconds=ctx["elapsed_seconds"],
            db_path=db_path,
        )
        log_thought(
            unique_id,
            "planner",
            (
                f"Assigned {subtask.target_file} ({subtask.role}) using "
                f"{ctx['tokens_context']:,} AST tokens (saved {ctx['percent_saved']}%)."
            ),
            why_this_decision=f"Isolated branch {branch_name} prevents parallel file collisions.",
            db_path=db_path,
        )
        _update_runtime(
            unique_id,
            role=subtask.role,
            target_file=subtask.target_file,
            branch_name=branch_name,
            worktree_path=f"worktrees/{unique_id}",
            retry_count=0,
            max_retries=3,
            pytest_status="pending",
        )
        prepared_subtasks.append(subtask)

    with _state_lock:
        PENDING_PLANS.pop(batch_id, None)

    callback = _make_status_callback(db_path)
    for subtask in prepared_subtasks:
        try:
            orchestrator.execute_subtask_pipeline(
                subtask=subtask,
                on_status_change=callback,
            )
        except Exception as exc:
            log_thought(
                subtask.task_id,
                "coder",
                f"Pipeline execution error: {exc}",
                why_this_decision="Escalated to human review after unexpected runtime failure.",
                db_path=db_path,
            )
            update_status(subtask.task_id, "Needs Human Help", risk_score="HIGH", db_path=db_path)
            _update_runtime(subtask.task_id, pytest_status="failed")


def _build_telemetry_summary(conn) -> Dict[str, Any]:
    """Compute AST token-savings telemetry for the dashboard header."""
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(tokens_before), 0) AS total_before,
            COALESCE(SUM(tokens_after), 0) AS total_after
        FROM telemetry
        """
    ).fetchone()
    total_before = int(row["total_before"]) if row else 0
    total_after = int(row["total_after"]) if row else 0

    if total_before == 0:
        ctx = build_context(str(BACKEND_ROOT), "")
        total_before = ctx["tokens_before"]
        total_after = ctx["tokens_context"]
        files_scanned = ctx["files_total"]
    else:
        files_scanned = sum(
            1 for p in BACKEND_ROOT.rglob("*.py") if "__pycache__" not in p.parts
        )

    tokens_saved = max(0, total_before - total_after)
    percent_saved = round((tokens_saved / total_before) * 100, 1) if total_before > 0 else 0.0

    return {
        "files_scanned": files_scanned,
        "tokens_before": total_before,
        "tokens_after": total_after,
        "tokens_saved": tokens_saved,
        "percent_saved": percent_saved,
        "model_primary": PRIMARY_MODEL,
        "model_reviewer": REVIEWER_MODEL,
    }


def _format_thought(row: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": row.get("id"),
        "agent_role": row.get("agent_role", "coder"),
        "step_number": row.get("step_number"),
        "human_explanation": row.get("explanation", ""),
        "why_this_decision": row.get("why_this_decision"),
        "timestamp": row.get("created_at"),
    }


@app.get("/api/health")
def health_check() -> Dict[str, str]:
    return {"status": "ok"}


@app.post("/api/tasks", status_code=status.HTTP_202_ACCEPTED)
def create_swarm_task(
    payload: CreateTaskRequest, background_tasks: BackgroundTasks
) -> Dict[str, Any]:
    prompt = payload.resolved_prompt()
    if not prompt:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Task prompt must not be empty.",
        )

    _ensure_tables(DB_PATH)
    batch_id = f"t-{uuid.uuid4().hex[:6]}"
    with _state_lock:
        PENDING_PLANS[batch_id] = {
            "task_id": f"{batch_id}-plan",
            "role": "BACKEND_DATA",
            "description": prompt,
            "target_file": "(planning subtasks...)",
            "status": "queued",
            "branch_name": f"swarm/{batch_id}",
            "worktree_path": f"worktrees/{batch_id}",
            "retry_count": 0,
            "max_retries": 3,
            "pytest_status": "pending",
            "risk_score": None,
            "thought_logs": [
                {
                    "agent_role": "planner",
                    "step_number": 1,
                    "human_explanation": "Scanning repository AST skeletons and planning subtasks.",
                    "why_this_decision": "Assigning non-overlapping target files for isolated worktrees.",
                }
            ],
        }

    background_tasks.add_task(_run_swarm_job, batch_id, prompt, DB_PATH)
    return {"status": "queued", "batch_id": batch_id, "prompt": prompt}


@app.get("/api/tasks")
def list_tasks() -> Dict[str, Any]:
    _ensure_tables(DB_PATH)
    conn = get_connection(DB_PATH)
    conn.row_factory = __import__("sqlite3").Row
    try:
        task_rows = conn.execute(
            """
            SELECT t.*
            FROM tasks t
            LEFT JOIN task_resolutions r ON t.id = r.task_id
            WHERE r.task_id IS NULL
            ORDER BY t.created_at DESC, t.rowid DESC
            """
        ).fetchall()

        tasks: List[Dict[str, Any]] = []
        for row in task_rows:
            task_dict = dict(row)
            task_id = task_dict["id"]
            thought_rows = conn.execute(
                "SELECT * FROM thoughts WHERE task_id = ? ORDER BY id ASC",
                (task_id,),
            ).fetchall()
            runtime = _get_runtime(task_id)

            tasks.append(
                {
                    "task_id": task_id,
                    "id": task_id,
                    "role": runtime.get("role"),
                    "description": task_dict["description"],
                    "target_file": runtime.get("target_file"),
                    "status": task_dict["status"],
                    "branch_name": task_dict.get("branch_name") or f"swarm/{task_id}",
                    "worktree_path": runtime.get("worktree_path") or f"worktrees/{task_id}",
                    "retry_count": runtime.get("retry_count", 0),
                    "max_retries": runtime.get("max_retries", 3),
                    "pytest_status": runtime.get("pytest_status", "pending"),
                    "risk_score": task_dict.get("risk_score"),
                    "reviewer_verdict": runtime.get("reviewer_verdict"),
                    "git_diff": runtime.get("git_diff", ""),
                    "thought_logs": [_format_thought(dict(r)) for r in thought_rows],
                    "created_at": task_dict.get("created_at"),
                }
            )

        telemetry = _build_telemetry_summary(conn)
    finally:
        conn.close()

    with _state_lock:
        pending = list(PENDING_PLANS.values())

    return {"tasks": pending + tasks, "telemetry": telemetry}


@app.post("/api/tasks/{task_id}/merge")
def merge_task(task_id: str) -> Dict[str, Any]:
    _ensure_tables(DB_PATH)
    history = get_task_history(task_id, db_path=DB_PATH)
    if history is None:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")

    mgr = _get_worktree_manager()
    try:
        ok, msg = mgr.merge_worktree(task_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Merge failed: {exc}")

    if not ok:
        log_thought(
            task_id,
            "reviewer",
            msg,
            why_this_decision="Merge conflict detected during dry-run; aborted auto-merge.",
            db_path=DB_PATH,
        )
        update_status(task_id, "Needs Human Help", risk_score="HIGH", db_path=DB_PATH)
        raise HTTPException(status_code=409, detail=msg)

    _record_resolution(task_id, "merged", db_path=DB_PATH)
    with _state_lock:
        TASK_RUNTIME.pop(task_id, None)

    return {"status": "merged", "task_id": task_id, "message": msg}


@app.post("/api/tasks/{task_id}/reject")
def reject_task(task_id: str) -> Dict[str, Any]:
    _ensure_tables(DB_PATH)
    history = get_task_history(task_id, db_path=DB_PATH)
    if history is None:
        raise HTTPException(status_code=404, detail=f"Task '{task_id}' not found.")

    mgr = _get_worktree_manager()
    try:
        ok, msg = mgr.reject_worktree(task_id)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Reject failed: {exc}")

    _record_resolution(task_id, "rejected", db_path=DB_PATH)
    with _state_lock:
        TASK_RUNTIME.pop(task_id, None)

    return {"status": "rejected", "task_id": task_id, "ok": ok, "message": msg}
