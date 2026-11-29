import ollama
from typing import Optional, Dict, Any, List, Callable
from backend.schemas import PlannerOutput, CoderStep, ReviewerVerdict, SubTask
from backend.systems.worktree import WorktreeManager

PRIMARY_MODEL = "qwen2.5-coder:3b"
REVIEWER_MODEL = "qwen2.5-coder:1.5b"


class AgentOrchestrator:
    def __init__(self, primary_model: str = PRIMARY_MODEL, reviewer_model: str = REVIEWER_MODEL):
        self.primary_model = primary_model
        self.reviewer_model = reviewer_model
        self.worktree_mgr = WorktreeManager()

    def run_planner(self, user_prompt: str, repo_skeleton: str = "") -> PlannerOutput:
        """Breaks a feature request into smaller BACKEND_DATA and FRONTEND_UI subtasks."""
        system_prompt = (
            "You are the Lead Software Planner for DevSwarm Local. "
            "Break the user's request into independent, non-overlapping coding subtasks. "
            "Assign each subtask a unique task_id (e.g., 'task-1'), a strict role "
            "('BACKEND_DATA' or 'FRONTEND_UI'), a clear description, and an exact target_file path. "
            "Respond ONLY with valid JSON matching the requested schema."
        )
        user_message = f"Repository AST Skeleton:\n{repo_skeleton}\n\nFeature Request:\n{user_prompt}"

        response = ollama.chat(
            model=self.primary_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            format=PlannerOutput.model_json_schema(),  # Enforces strict Pydantic JSON output
            options={"temperature": 0.1}
        )
        return PlannerOutput.model_validate_json(response["message"]["content"])

    def run_coder(
        self,
        subtask: SubTask,
        step_number: int = 1,
        existing_code: str = "",
        error_traceback: Optional[str] = None
    ) -> CoderStep:
        """Generates plain-English reasoning ('Terminal of Thought') and code."""
        system_prompt = (
            f"You are an autonomous {subtask.role} Engineer. "
            "Before writing code, you MUST populate the explainability_log with a clear, "
            "plain-English human_explanation of what you are doing and why_this_decision "
            "was made. Then provide the complete, working code for the target_file. "
            "Respond ONLY with valid JSON matching the requested schema."
        )

        prompt_parts = [
            f"Task ID: {subtask.task_id}",
            f"Target File: {subtask.target_file}",
            f"Task Description: {subtask.description}",
            f"Attempt Step Number: {step_number}"
        ]
        if existing_code:
            prompt_parts.append(f"Current File Content:\n{existing_code}")
        if error_traceback:
            # Feeds pytest failures back into the AI so it can fix its own bugs
            prompt_parts.append(
                f"Previous pytest execution failed with this traceback. Fix the bug:\n{error_traceback}"
            )

        response = ollama.chat(
            model=self.primary_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": "\n\n".join(prompt_parts)}
            ],
            format=CoderStep.model_json_schema(),
            options={"temperature": 0.1}
        )
        return CoderStep.model_validate_json(response["message"]["content"])

    def run_reviewer(self, git_diff: str) -> ReviewerVerdict:
        """Audits the git diff for security issues using the fast 1.5B model."""
        system_prompt = (
            "You are a Security & Code Quality Reviewer Agent. "
            "Inspect the provided git diff for security flaws (e.g., SQL injection, hardcoded secrets), "
            "unintended deletions, or syntax bugs. Output passed (true/false), risk_score "
            "('LOW', 'MEDIUM', or 'HIGH'), and brief review notes."
        )

        response = ollama.chat(
            model=self.reviewer_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": f"Git Diff to Audit:\n{git_diff}"}
            ],
            format=ReviewerVerdict.model_json_schema(),
            options={"temperature": 0.1}
        )
        return ReviewerVerdict.model_validate_json(response["message"]["content"])

    def execute_subtask_pipeline(
        self,
        subtask: SubTask,
        test_file_path: Optional[str] = None,
        test_code_content: Optional[str] = None,
        max_retries: int = 3,
        on_status_change: Optional[Callable[[str, str, Dict[str, Any]], None]] = None
    ) -> Dict[str, Any]:
        """Runs the end-to-end Worktree -> 3-Retry Self-Healing Coder -> Reviewer loop."""
        def _notify(status: str, extra: Optional[Dict[str, Any]] = None):
            # Optional hook so FastAPI/SQLite or the CLI can track live progress without coupling
            if on_status_change:
                on_status_change(subtask.task_id, status, extra or {})

        wt_path = self.worktree_mgr.create_worktree(subtask.task_id)

        if test_file_path and test_code_content:
            self.worktree_mgr.write_code(subtask.task_id, test_file_path, test_code_content)

        current_code = ""
        last_error = None
        thought_history = []
        tests_passed = False

        # Retry coding and testing up to 3 times if pytest fails
        for attempt in range(1, max_retries + 1):
            _notify("Coding", {"attempt": attempt})
            coder_step = self.run_coder(
                subtask=subtask,
                step_number=attempt,
                existing_code=current_code,
                error_traceback=last_error
            )
            thought_history.append(coder_step.explainability_log.model_dump())

            self.worktree_mgr.write_code(
                task_id=subtask.task_id,
                relative_file_path=subtask.target_file,
                content=coder_step.code_content
            )
            current_code = coder_step.code_content

            _notify("Testing", {"attempt": attempt})
            passed, test_output = self.worktree_mgr.run_tests(subtask.task_id)
            if passed:
                tests_passed = True
                break
            else:
                last_error = test_output

        git_diff = self.worktree_mgr.get_diff(subtask.task_id)

        if tests_passed:
            _notify("Review", {"git_diff": git_diff})
            review_verdict = self.run_reviewer(git_diff)
            final_status = "Ready to Merge" if review_verdict.passed else "Review"
        else:
            review_verdict = ReviewerVerdict(
                passed=False,
                risk_score="HIGH",
                notes=f"Failed unit tests after {max_retries} self-healing attempts."
            )
            final_status = "Needs Human Help"

        payload = {
            "task_id": subtask.task_id,
            "role": subtask.role,
            "target_file": subtask.target_file,
            "status": final_status,
            "worktree_path": str(wt_path),
            "attempts_used": len(thought_history),
            "thought_logs": thought_history,
            "git_diff": git_diff,
            "reviewer_verdict": review_verdict.model_dump()
        }
        _notify(final_status, payload)
        return payload

    def run_full_swarm(
        self,
        user_prompt: str,
        repo_skeleton: str = "",
        on_status_change: Optional[Callable[[str, str, Dict[str, Any]], None]] = None
    ) -> List[Dict[str, Any]]:
        """Decomposes a user prompt into subtasks and executes each in its own isolated Git worktree."""
        plan = self.run_planner(user_prompt=user_prompt, repo_skeleton=repo_skeleton)
        results = []
        for subtask in plan.subtasks:
            res = self.execute_subtask_pipeline(
                subtask=subtask,
                on_status_change=on_status_change
            )
            results.append(res)
        return results
