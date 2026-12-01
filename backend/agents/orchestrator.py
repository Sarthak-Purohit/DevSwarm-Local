import ollama
from typing import Optional, Dict, Any, List, Callable
from backend.schemas import PlannerOutput, CoderStep, ReviewerVerdict, SubTask, TestSuiteStep
from backend.systems.worktree import WorktreeManager

PRIMARY_MODEL = "qwen2.5-coder:3b"
REVIEWER_MODEL = "qwen2.5-coder:1.5b"


class AgentOrchestrator:
    def __init__(self, primary_model: str = PRIMARY_MODEL, reviewer_model: str = REVIEWER_MODEL):
        self.primary_model = primary_model
        self.reviewer_model = reviewer_model
        self.worktree_mgr = WorktreeManager()

    def run_planner(self, user_prompt: str, repo_skeleton: str = "") -> PlannerOutput:
        """Breaks a feature request into unique, one-file-per-subtask coding tasks."""
        system_prompt = (
            "You are the Lead Software Planner for DevSwarm Local. "
            "Break the user's request into independent, non-overlapping coding subtasks. "
            "CRITICAL RULE: Every subtask MUST target a unique file path (one file per subtask). "
            "NEVER create two subtasks with the same target_file—if a file needs multiple functions, "
            "combine them into a single subtask. Assign each subtask a unique task_id (e.g., 'task-1'), "
            "a strict role ('BACKEND_DATA' or 'FRONTEND_UI'), a clear description, and an exact target_file path. "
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
        plan = PlannerOutput.model_validate_json(response["message"]["content"])

        # Deduplicate subtasks by target_file so parallel worktrees never cause merge conflicts
        merged_by_file: Dict[str, SubTask] = {}
        for task in plan.subtasks:
            clean_path = task.target_file.strip()
            if clean_path in merged_by_file:
                merged_by_file[clean_path].description += f" Also: {task.description}"
            else:
                task.task_id = f"task-{len(merged_by_file) + 1}"
                task.target_file = clean_path
                merged_by_file[clean_path] = task

        return PlannerOutput(subtasks=list(merged_by_file.values()))

    def run_test_writer(self, subtask: SubTask) -> TestSuiteStep:
        """Generates a standalone pytest suite for a subtask before coding starts."""
        system_prompt = (
            "You are an autonomous QA Test Engineer for DevSwarm Local. "
            "Given a coding subtask and its target_file, write a clean, runnable pytest unit test file "
            "placed inside 'tests/' (e.g., 'tests/test_<module>.py') that imports from the target_file "
            "and tests normal cases plus at least one edge case. "
            "Respond ONLY with valid JSON matching the requested schema."
        )
        user_message = (
            f"Task ID: {subtask.task_id}\n"
            f"Target File to Test: {subtask.target_file}\n"
            f"Specification: {subtask.description}"
        )

        response = ollama.chat(
            model=self.primary_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_message}
            ],
            format=TestSuiteStep.model_json_schema(),
            options={"temperature": 0.1}
        )
        return TestSuiteStep.model_validate_json(response["message"]["content"])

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
        auto_generate_tests: bool = True,
        max_retries: int = 3,
        on_status_change: Optional[Callable[[str, str, Dict[str, Any]], None]] = None
    ) -> Dict[str, Any]:
        """Runs Worktree -> Auto Test-Writer -> 3-Retry Self-Healing Coder -> Reviewer."""
        def _notify(status: str, extra: Optional[Dict[str, Any]] = None):
            if on_status_change:
                on_status_change(subtask.task_id, status, extra or {})

        wt_path = self.worktree_mgr.create_worktree(subtask.task_id)

        # Auto-generate pytest suite if none was manually supplied
        if not (test_file_path and test_code_content) and auto_generate_tests:
            _notify("Generating Tests")
            generated_tests = self.run_test_writer(subtask)
            test_file_path = generated_tests.test_file
            test_code_content = generated_tests.test_code

        if test_file_path and test_code_content:
            self.worktree_mgr.write_code(subtask.task_id, test_file_path, test_code_content)

        current_code = ""
        last_error = None
        thought_history = []
        tests_passed = False

        # Retry coding and testing up to 3 times if pytest fails
        for attempt in range(1, max_retries + 1):
            _notify("Coding", {"attempt": attempt, "retry_count": attempt - 1, "last_error": last_error})
            coder_step = self.run_coder(
                subtask=subtask,
                step_number=attempt,
                existing_code=current_code,
                error_traceback=last_error
            )
            log_dict = coder_step.explainability_log.model_dump()
            thought_history.append(log_dict)

            self.worktree_mgr.write_code(
                task_id=subtask.task_id,
                relative_file_path=subtask.target_file,
                content=coder_step.code_content
            )
            current_code = coder_step.code_content

            _notify(
                "Testing",
                {
                    "attempt": attempt,
                    "retry_count": attempt,
                    "explainability_log": log_dict,
                    "pytest_status": "running",
                },
            )
            passed, test_output = self.worktree_mgr.run_tests(subtask.task_id)
            if passed:
                tests_passed = True
                break
            else:
                last_error = test_output

        git_diff = self.worktree_mgr.get_diff(subtask.task_id)

        if tests_passed:
            _notify("Review", {"git_diff": git_diff, "pytest_status": "passed"})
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
            "generated_test_file": test_file_path,
            "status": final_status,
            "worktree_path": str(wt_path),
            "attempts_used": len(thought_history),
            "retry_count": len(thought_history),
            "max_retries": max_retries,
            "pytest_status": "passed" if tests_passed else "failed",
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

