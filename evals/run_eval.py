import argparse
import csv
import json
import time
from pathlib import Path
from typing import Any, Dict, List

from backend.agents.orchestrator import AgentOrchestrator
from backend.schemas import SubTask
from evals.baseline_tasks import BASELINE_TASKS


def run_benchmark(model_name: str, tag: str, limit: int = 0) -> None:
    orchestrator = AgentOrchestrator(primary_model=model_name)
    tasks = BASELINE_TASKS[:limit] if limit > 0 else BASELINE_TASKS

    results: List[Dict[str, Any]] = []
    print("=" * 72)
    print(f" DevSwarm Local Eval Runner | Model: {model_name} | Tag: {tag}")
    print(f" Running {len(tasks)} fixed golden-test tasks (max 3 retries each)")
    print("=" * 72)

    for idx, item in enumerate(tasks, start=1):
        task_id = item["task_id"]
        subtask = SubTask(
            task_id=task_id,
            role="BACKEND_DATA",
            description=item["description"],
            target_file=item["target_file"],
        )
        print(f"\n[{idx}/{len(tasks)}] Running {task_id} ({item['category']}) -> {item['target_file']}...")
        start_t = time.perf_counter()

        record: Dict[str, Any] = {
            "task_id": task_id,
            "category": item["category"],
            "model": model_name,
            "passed": False,
            "first_try_pass": False,
            "attempts_used": 0,
            "latency_sec": 0.0,
            "final_status": "Exception",
            "reviewer_risk": "N/A",
            "error": "",
        }

        try:
            res = orchestrator.execute_subtask_pipeline(
                subtask=subtask,
                test_file_path=item["test_file"],
                test_code_content=item["test_code"],
                auto_generate_tests=False,
                max_retries=3,
            )
            elapsed = round(time.perf_counter() - start_t, 2)
            tests_passed = res["status"] in ("Ready to Merge", "Review")

            record["passed"] = tests_passed
            record["first_try_pass"] = tests_passed and (res["attempts_used"] == 1)
            record["attempts_used"] = res["attempts_used"]
            record["latency_sec"] = elapsed
            record["final_status"] = res["status"]
            record["reviewer_risk"] = res["reviewer_verdict"].get("risk_score", "N/A")

            status_badge = "PASS" if tests_passed else "FAIL"
            print(
                f"   -> {status_badge} | Attempts: {record['attempts_used']}/3 | "
                f"Latency: {elapsed}s | Risk: {record['reviewer_risk']}"
            )
        except Exception as exc:
            elapsed = round(time.perf_counter() - start_t, 2)
            record["latency_sec"] = elapsed
            record["error"] = f"{type(exc).__name__}: {exc}"
            print(f"   -> ERROR ({elapsed}s): {record['error']}")
        finally:
            # Always clean up the temporary worktree and branch after grading
            try:
                orchestrator.worktree_mgr.reject_worktree(task_id)
            except Exception:
                pass

        results.append(record)

    # Compute aggregate metrics for the mentor's Before vs. After tab
    total = len(results)
    passed_count = sum(1 for r in results if r["passed"])
    first_try_count = sum(1 for r in results if r["first_try_pass"])
    avg_retries = round(sum(r["attempts_used"] for r in results) / total, 2) if total else 0.0
    avg_latency = round(sum(r["latency_sec"] for r in results) / total, 2) if total else 0.0

    summary = {
        "tag": tag,
        "model": model_name,
        "total_tasks": total,
        "passed_tasks": passed_count,
        "pass_rate_pct": round((passed_count / total) * 100, 1) if total else 0.0,
        "first_try_pass_rate_pct": round((first_try_count / total) * 100, 1) if total else 0.0,
        "avg_attempts": avg_retries,
        "avg_latency_sec": avg_latency,
    }

    out_dir = Path("evals")
    csv_path = out_dir / f"results_{tag}.csv"
    json_path = out_dir / f"results_{tag}.json"

    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0].keys()))
        writer.writeheader()
        writer.writerows(results)

    with json_path.open("w", encoding="utf-8") as f:
        json.dump({"summary": summary, "results": results}, f, indent=2)

    print("\n" + "=" * 72)
    print(f" BENCHMARK SUMMARY ({tag} — {model_name})")
    print(f" Pass Rate:           {passed_count}/{total} ({summary['pass_rate_pct']}%)")
    print(f" First-Try Pass Rate: {first_try_count}/{total} ({summary['first_try_pass_rate_pct']}%)")
    print(f" Avg Attempts Used:   {summary['avg_attempts']} / 3")
    print(f" Avg Latency / Task:  {summary['avg_latency_sec']}s")
    print(f" Saved CSV:           {csv_path}")
    print(f" Saved JSON:          {json_path}")
    print("=" * 72)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run DevSwarm Local baseline eval suite.")
    parser.add_argument("--model", default="qwen2.5-coder:3b", help="Ollama model name")
    parser.add_argument("--tag", default="base_3b", help="Output filename tag (e.g., base_3b or finetuned_3b)")
    parser.add_argument("--limit", type=int, default=0, help="Run only first N tasks (0 = all 15)")
    args = parser.parse_args()
    run_benchmark(model_name=args.model, tag=args.tag, limit=args.limit)
