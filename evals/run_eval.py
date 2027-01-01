import argparse
import csv
import json
import time
from pathlib import Path
from typing import Any, Dict, List

from backend.agents.orchestrator import AgentOrchestrator
from backend.schemas import SubTask
from evals.baseline_tasks import BASELINE_TASKS


def run_benchmark(
    model_name: str,
    tag: str,
    limit: int = 0,
    temperature: float = 0.0,
) -> None:
    orchestrator = AgentOrchestrator(
        primary_model=model_name,
        temperature=temperature,
    )
    tasks = BASELINE_TASKS[:limit] if limit > 0 else BASELINE_TASKS
    total = len(tasks)

    print("=" * 72)
    print(f" DevSwarm Local Eval Runner | Model: {model_name} | Tag: {tag} | Temp: {temperature}")
    print(f" Running {total} fixed golden-test tasks (max 3 retries each)")
    print("=" * 72)

    results: List[Dict[str, Any]] = []

    for idx, item in enumerate(tasks, start=1):
        task_id = item["task_id"]
        category = item.get("category", "General")
        target_file = item["target_file"]

        print(f"\n[{idx}/{total}] Running {task_id} ({category}) -> {target_file}...")

        subtask = SubTask(
            task_id=task_id,
            role="BACKEND_DATA",
            description=item["description"],
            target_file=target_file,
        )

        start_time = time.perf_counter()
        passed = False
        first_try_pass = False
        attempts_used = 3
        status = "Error"
        risk_score = "HIGH"
        error_msg = ""

        try:
            res = orchestrator.execute_subtask_pipeline(
                subtask=subtask,
                test_file_path=item["test_file"],
                test_code_content=item["test_code"],
                auto_generate_tests=False,
                max_retries=3,
            )
            status = res.get("status", "Needs Human Help")
            attempts_used = int(res.get("attempts_used", 3))
            risk_score = res.get("reviewer_verdict", {}).get("risk_score", "HIGH")
            passed = status in ("Ready to Merge", "Review")
            first_try_pass = passed and attempts_used == 1
        except Exception as exc:
            error_msg = str(exc)
            print(f"   -> [ERROR] Exception during {task_id}: {error_msg}")
        finally:
            # Always clean up the temporary worktree and swarm branch
            try:
                orchestrator.worktree_mgr.reject_worktree(task_id)
            except Exception:
                pass

        latency_sec = round(time.perf_counter() - start_time, 2)
        outcome = "PASS" if passed else "FAIL"
        print(f"   -> {outcome} | Attempts: {attempts_used}/3 | Latency: {latency_sec}s | Risk: {risk_score}")

        results.append(
            {
                "task_id": task_id,
                "category": category,
                "target_file": target_file,
                "passed": passed,
                "first_try_pass": first_try_pass,
                "attempts_used": attempts_used,
                "latency_sec": latency_sec,
                "status": status,
                "risk_score": risk_score,
                "error": error_msg,
            }
        )

    # Aggregate metrics
    pass_count = sum(1 for r in results if r["passed"])
    first_try_count = sum(1 for r in results if r["first_try_pass"])
    pass_rate = round((pass_count / total) * 100, 1) if total else 0.0
    first_try_rate = round((first_try_count / total) * 100, 1) if total else 0.0
    avg_attempts = round(sum(r["attempts_used"] for r in results) / total, 2) if total else 0.0
    avg_latency = round(sum(r["latency_sec"] for r in results) / total, 2) if total else 0.0

    evals_dir = Path("evals")
    evals_dir.mkdir(parents=True, exist_ok=True)
    csv_path = evals_dir / f"results_{tag}.csv"
    json_path = evals_dir / f"results_{tag}.json"

    fieldnames = [
        "task_id",
        "category",
        "target_file",
        "passed",
        "first_try_pass",
        "attempts_used",
        "latency_sec",
        "status",
        "risk_score",
        "error",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)

    summary_payload = {
        "model": model_name,
        "tag": tag,
        "temperature": temperature,
        "total_tasks": total,
        "pass_count": pass_count,
        "pass_rate_pct": pass_rate,
        "first_try_count": first_try_count,
        "first_try_rate_pct": first_try_rate,
        "avg_attempts": avg_attempts,
        "avg_latency_sec": avg_latency,
        "results": results,
    }
    json_path.write_text(json.dumps(summary_payload, indent=2), encoding="utf-8")

    print("\n" + "=" * 72)
    print(f" BENCHMARK SUMMARY ({tag} — {model_name} @ temp={temperature})")
    print(f" Pass Rate:           {pass_count}/{total} ({pass_rate}%)")
    print(f" First-Try Pass Rate: {first_try_count}/{total} ({first_try_rate}%)")
    print(f" Avg Attempts Used:   {avg_attempts} / 3")
    print(f" Avg Latency / Task:  {avg_latency}s")
    print(f" Saved CSV:           {csv_path}")
    print(f" Saved JSON:          {json_path}")
    print("=" * 72)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Run the 15-task DevSwarm Local golden benchmark."
    )
    parser.add_argument(
        "--model",
        default="qwen2.5-coder:3b",
        help="Ollama model name to evaluate",
    )
    parser.add_argument(
        "--tag",
        default="run",
        help="Tag for output CSV/JSON filenames",
    )
    parser.add_argument(
        "--limit",
        type=int,
        default=0,
        help="Optional limit on number of tasks (0 = all)",
    )
    parser.add_argument(
        "--temp",
        type=float,
        default=0.0,
        help="Sampling temperature (0.0 = deterministic greedy decoding)",
    )

    args = parser.parse_args()

    run_benchmark(
        model_name=args.model,
        tag=args.tag,
        limit=args.limit,
        temperature=args.temp,
    )
