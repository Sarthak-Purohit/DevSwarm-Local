import pytest
from fastapi.testclient import TestClient

import backend.main as main_mod
from backend.context.audit_check import verify_audit_integrity
from backend.schemas import PlannerOutput, SubTask


@pytest.fixture()
def api_client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "test_devswarm.db")
    monkeypatch.setattr(main_mod, "DB_PATH", db_file)
    main_mod.TASK_RUNTIME.clear()
    main_mod.PENDING_PLANS.clear()
    main_mod._ensure_tables(db_file)
    with TestClient(main_mod.app) as client:
        yield client, db_file


def test_health_check(api_client):
    client, _ = api_client
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_get_tasks_empty_returns_expected_shape(api_client):
    client, _ = api_client
    res = client.get("/api/tasks")
    assert res.status_code == 200
    body = res.json()
    assert body["tasks"] == []
    telemetry = body["telemetry"]
    assert telemetry["tokens_before"] > 0
    assert telemetry["tokens_after"] > 0
    assert telemetry["tokens_saved"] >= 0
    assert "percent_saved" in telemetry
    assert telemetry["model_primary"]
    assert telemetry["model_reviewer"]


def test_create_task_rejects_empty_prompt(api_client):
    client, _ = api_client
    res = client.post("/api/tasks", json={"prompt": "   "})
    assert res.status_code == 422


def test_full_swarm_pipeline_and_merge_flow(api_client, monkeypatch):
    client, db_file = api_client

    class FakeOrchestrator:
        def run_planner(self, user_prompt, repo_skeleton=""):
            assert len(repo_skeleton) > 0
            return PlannerOutput(
                subtasks=[
                    SubTask(
                        task_id="task-1",
                        role="BACKEND_DATA",
                        description="Add math helper",
                        target_file="backend/utils/math_helper.py",
                    )
                ]
            )

        def execute_subtask_pipeline(self, subtask, on_status_change=None):
            on_status_change(subtask.task_id, "Generating Tests", {})
            on_status_change(subtask.task_id, "Coding", {"attempt": 1, "retry_count": 0})
            on_status_change(
                subtask.task_id,
                "Testing",
                {
                    "attempt": 1,
                    "retry_count": 1,
                    "pytest_status": "running",
                    "explainability_log": {
                        "step_number": 1,
                        "human_explanation": "Implemented add(a, b) with type annotations.",
                        "why_this_decision": "Keeps helper pure and testable.",
                    },
                },
            )
            diff = "--- a/backend/utils/math_helper.py\n+++ b/backend/utils/math_helper.py\n@@ -0,0 +1,2 @@\n+def add(a: int, b: int) -> int:\n+    return a + b\n"
            on_status_change(subtask.task_id, "Review", {"git_diff": diff, "pytest_status": "passed"})
            payload = {
                "task_id": subtask.task_id,
                "role": subtask.role,
                "target_file": subtask.target_file,
                "status": "Ready to Merge",
                "worktree_path": f"worktrees/{subtask.task_id}",
                "retry_count": 1,
                "max_retries": 3,
                "pytest_status": "passed",
                "git_diff": diff,
                "reviewer_verdict": {
                    "passed": True,
                    "risk_score": "LOW",
                    "notes": "Clean implementation with passing tests.",
                },
            }
            on_status_change(subtask.task_id, "Ready to Merge", payload)
            return payload

    merged_ids = []

    class FakeWorktreeMgr:
        def merge_worktree(self, task_id):
            merged_ids.append(task_id)
            return True, f"Successfully merged swarm/{task_id} into main."

        def reject_worktree(self, task_id):
            return True, f"Rejected {task_id}"

    monkeypatch.setattr(main_mod, "_get_orchestrator", lambda: FakeOrchestrator())
    monkeypatch.setattr(main_mod, "_get_worktree_manager", lambda: FakeWorktreeMgr())

    res = client.post("/api/tasks", json={"prompt": "Add math helper"})
    assert res.status_code == 202

    tasks_res = client.get("/api/tasks")
    assert tasks_res.status_code == 200
    tasks = tasks_res.json()["tasks"]
    assert len(tasks) == 1

    task = tasks[0]
    task_id = task["task_id"]
    assert task["status"] == "ready_to_merge"
    assert task["risk_score"] == "LOW"
    assert task["pytest_status"] == "passed"
    assert task["role"] == "BACKEND_DATA"
    assert task["target_file"] == "backend/utils/math_helper.py"
    assert "def add" in task["git_diff"]
    assert task["reviewer_verdict"]["passed"] is True
    assert len(task["thought_logs"]) >= 3
    assert any(t["human_explanation"] == "Implemented add(a, b) with type annotations." for t in task["thought_logs"])

    audit = verify_audit_integrity(db_file)
    assert audit["passed"] is True, audit["problems"]

    merge_res = client.post(f"/api/tasks/{task_id}/merge")
    assert merge_res.status_code == 200
    assert merged_ids == [task_id]

    after_merge = client.get("/api/tasks").json()["tasks"]
    assert after_merge == []


def test_merge_conflict_and_reject_cleanup(api_client, monkeypatch):
    client, db_file = api_client
    main_mod.create_task("t-conflict-1", "Conflicting change", branch_name="swarm/t-conflict-1", db_path=db_file)

    class ConflictWorktreeMgr:
        def merge_worktree(self, task_id):
            return False, "Merge conflict detected:\nCONFLICT (content): Merge conflict in app.py"

        def reject_worktree(self, task_id):
            return True, f"Rejected and discarded branch swarm/{task_id}."

    monkeypatch.setattr(main_mod, "_get_worktree_manager", lambda: ConflictWorktreeMgr())

    conflict_res = client.post("/api/tasks/t-conflict-1/merge")
    assert conflict_res.status_code == 409
    assert "Merge conflict" in conflict_res.json()["detail"]

    tasks = client.get("/api/tasks").json()["tasks"]
    assert tasks[0]["status"] == "needs_human_help"

    reject_res = client.post("/api/tasks/t-conflict-1/reject")
    assert reject_res.status_code == 200
    assert reject_res.json()["status"] == "rejected"
    assert client.get("/api/tasks").json()["tasks"] == []


def test_unknown_task_merge_or_reject_returns_404(api_client):
    client, _ = api_client
    assert client.post("/api/tasks/nonexistent/merge").status_code == 404
    assert client.post("/api/tasks/nonexistent/reject").status_code == 404
