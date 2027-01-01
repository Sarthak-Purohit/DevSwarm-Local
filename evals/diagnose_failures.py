import argparse
import json
from pathlib import Path

from backend.agents.orchestrator import AgentOrchestrator
from backend.schemas import SubTask
from evals.baseline_tasks import BASELINE_TASKS


def diagnose(model_name: str, task_ids: list[str]) -> None:
    orchestrator = AgentOrchestrator(primary_model=model_name)
    task_map = {t["task_id"]: t for t in BASELINE_TASKS}
    report = []

    for tid in task_ids:
        if tid not in task_map:
            print(f"[SKIP] Unknown task_id: {tid}")
            continue

        item = task_map[tid]
        subtask = SubTask(
            task_id=tid,
            role="BACKEND_DATA",
            description=item["description"],
            target_file=item["target_file"],
        )

        print("\n" + "=" * 72)
        print(f" DIAGNOSING {tid} ({item['target_file']}) on {model_name}")
        print("=" * 72)

        try:
            res = orchestrator.execute_subtask_pipeline(
                subtask=subtask,
                test_file_path=item["test_file"],
                test_code_content=item["test_code"],
                auto_generate_tests=False,
                max_retries=3,
            )

            # Re-run pytest once before cleanup to capture exact failing traceback
            test_passed, pytest_out = orchestrator.worktree_mgr.run_tests(tid)
            wt_file = Path("worktrees") / tid / item["target_file"]
            final_code = wt_file.read_text(encoding="utf-8") if wt_file.exists() else "<missing>"

            print(f"Status: {res['status']} | Attempts: {res['attempts_used']}/3 | Pytest Passed: {test_passed}")
            print("\n--- Thought Logs Across Attempts ---")
            for log in res.get("thought_logs", []):
                print(f"  Attempt {log.get('step_number')}: {log.get('human_explanation')}")
                print(f"    Why: {log.get('why_this_decision')}")

            print("\n--- Final Pytest Output ---")
            print(pytest_out.strip())

            print("\n--- Final Generated Code ---")
            print(final_code.strip())

            report.append({
                "task_id": tid,
                "model": model_name,
                "status": res["status"],
                "attempts_used": res["attempts_used"],
                "thought_logs": res.get("thought_logs", []),
                "pytest_output": pytest_out,
                "final_code": final_code,
            })
        finally:
            try:
                orchestrator.worktree_mgr.reject_worktree(tid)
            except Exception:
                pass

    out_path = Path("evals") / f"diagnostics_{model_name.replace(':', '_')}.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nSaved full diagnostic report -> {out_path}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Inspect exact pytest failures for selected eval tasks.")
    parser.add_argument("--model", default="devswarm-coder:3b", help="Ollama model name")
    parser.add_argument(
        "--tasks",
        nargs="+",
        default=["eval-04", "eval-05", "eval-08", "eval-10", "eval-14"],
        help="List of task IDs to diagnose",
    )
    args = parser.parse_args()
    diagnose(model_name=args.model, task_ids=args.tasks)
