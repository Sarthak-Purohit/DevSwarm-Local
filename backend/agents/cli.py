from pathlib import Path
from typing import Dict, Any
from backend.agents.orchestrator import AgentOrchestrator
from backend.context.context_builder import build_context


def live_terminal_logger(task_id: str, status: str, meta: Dict[str, Any]):
    """Prints real-time Kanban state changes to the terminal."""
    attempt_info = f" (Attempt {meta['attempt']})" if "attempt" in meta else ""
    print(f"  -> [{task_id}] Status: {status}{attempt_info}")


def run_interactive_cli():
    print("==================================================")
    print("   DevSwarm Local — Autonomous Orchestrator CLI   ")
    print("==================================================\n")

    orchestrator = AgentOrchestrator()
    user_prompt = input("Enter your feature request (or press Enter for demo task): ").strip()

    if not user_prompt:
        user_prompt = (
            "Create a Python module backend/utils/string_helpers.py with a "
            "reverse_text(s: str) function and an is_palindrome(s: str) function."
        )
        print(f"\nUsing demo prompt:\n'{user_prompt}'\n")

    print("\n[Stage 1] Scanning AST Context & Running Planner Agent...")
    backend_dir = str(Path(__file__).resolve().parent.parent)
    repo_skeleton = build_context(backend_dir, user_prompt)["context"]
    results = orchestrator.run_full_swarm(
        user_prompt=user_prompt,
        repo_skeleton=repo_skeleton,
        on_status_change=live_terminal_logger
    )

    # Human-in-the-Loop Approval Gate for each generated subtask
    for res in results:
        task_id = res["task_id"]
        print("\n" + "=" * 55)
        print(f"TASK SUMMARY: {task_id} ({res['role']}) -> {res['target_file']}")
        print(f"Final Kanban State: {res['status']} | Attempts Used: {res['attempts_used']}")
        print("=" * 55)

        print("\n--- Terminal of Thought (Explainability Log) ---")
        for log in res["thought_logs"]:
            print(f"Step {log['step_number']}: {log['human_explanation']}")
            print(f"Why: {log['why_this_decision']}\n")

        print("--- Reviewer Security Verdict ---")
        verdict = res["reviewer_verdict"]
        print(f"Passed: {verdict['passed']} | Risk: {verdict['risk_score']} | Notes: {verdict['notes']}")

        print("\n--- Git Diff Preview ---")
        print(res["git_diff"] or "(No diff generated)")

        # Human Approval Prompt
        choice = input(f"\nApprove and merge '{task_id}' into main? [y/N]: ").strip().lower()
        if choice == "y":
            ok, msg = orchestrator.worktree_mgr.merge_worktree(task_id)
            print(f"Result: {msg}")
        else:
            ok, msg = orchestrator.worktree_mgr.reject_worktree(task_id)
            print(f"Result: {msg}")


if __name__ == "__main__":
    run_interactive_cli()
