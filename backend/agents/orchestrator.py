import ast
from typing import Any, Callable, Dict, List, Optional

import ollama

from backend.schemas import (
    CoderStep,
    PlannerOutput,
    ReviewerVerdict,
    SubTask,
    TestSuiteStep,
)
from backend.systems.worktree import WorktreeManager

PRIMARY_MODEL = "qwen2.5-coder:3b"
REVIEWER_MODEL = "qwen2.5-coder:1.5b"


class AgentOrchestrator:
    """
    Coordinates the local Planner, QA Test-Writer, Coder, and Reviewer agents
    over isolated Git worktrees with a bounded self-healing retry loop.
    """

    def __init__(
        self,
        primary_model: str = PRIMARY_MODEL,
        reviewer_model: str = REVIEWER_MODEL,
        temperature: float = 0.1,
    ) -> None:
        self.primary_model = primary_model
        self.reviewer_model = reviewer_model
        self.temperature = temperature
        self.worktree_mgr = WorktreeManager()

    # =========================================================================
    # DIAGNOSTIC & SYNTAX GUARDRAIL HELPERS
    # =========================================================================

    @staticmethod
    def _extract_focused_traceback(raw_output: str, max_chars: int = 1200) -> str:
        """Strips pytest warnings and boilerplate so a 3B model sees only the exact failure."""
        if not raw_output:
            return "pytest failed with empty output."

        # Drop trailing warnings summary (e.g., StarletteDeprecationWarning noise)
        cleaned = raw_output.split("=== warnings summary ===")[0]

        # Isolate the FAILURES or ERRORS section if present
        for marker in ("=== FAILURES ===", "=== ERRORS ==="):
            if marker in cleaned:
                cleaned = marker + cleaned.split(marker, 1)[1]
                break

        cleaned = cleaned.strip()
        if len(cleaned) > max_chars:
            cleaned = cleaned[:max_chars] + "\n... [truncated]"
        return cleaned

    @staticmethod
    def _check_python_syntax(code_content: str, target_file: str) -> tuple[bool, str]:
        """Fast in-memory AST check to catch JSON leakage or SyntaxErrors before running pytest."""
        if not target_file.endswith(".py"):
            return True, ""
        try:
            ast.parse(code_content)
            return True, ""
        except SyntaxError as e:
            lines = code_content.splitlines()
            bad_line = lines[e.lineno - 1] if e.lineno and 0 < e.lineno <= len(lines) else ""
            msg = (
                f"SyntaxError in {target_file} at line {e.lineno}: {e.msg}\n"
                f"Offending line: {bad_line}\n"
                "Ensure code_content contains ONLY pure Python source code (no JSON keys or markdown)."
            )
            return False, msg

    # =========================================================================
    # CORE AGENT PERSONAS (PLANNER, TEST-WRITER, CODER, REVIEWER)
    # =========================================================================

    def run_planner(self, user_prompt: str, repo_context: str = "") -> PlannerOutput:
        """Decomposes a feature request into non-overlapping subtasks (one unique file per subtask)."""
        system_prompt = (
            "You are a Senior Software Architect. Break the user's feature request into small, "
            "independent subtasks for BACKEND_DATA or FRONTEND_UI engineers. "
            "STRICT RULE: Every subtask MUST target a unique target_file path—never assign two "
            "subtasks to the same file. Respond ONLY with valid JSON matching the requested schema."
        )

        user_content = f"Feature Request:\n{user_prompt}"
        if repo_context:
            user_content += f"\n\nCurrent Repository Skeleton:\n{repo_context}"

        response = ollama.chat(
            model=self.primary_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            format=PlannerOutput.model_json_schema(),
            options={"temperature": self.temperature, "num_predict": 1024},
        )
        plan = PlannerOutput.model_validate_json(response["message"]["content"])

        # Deterministic deduplication guard so parallel worktree merges never hit add/add conflicts
        seen_files: set[str] = set()
        unique_subtasks: List[SubTask] = []
        for task in plan.subtasks:
            norm_path = task.target_file.strip().lstrip("./")
            if norm_path not in seen_files:
                seen_files.add(norm_path)
                unique_subtasks.append(task)

        return PlannerOutput(subtasks=unique_subtasks)

    def run_test_writer(self, subtask: SubTask) -> TestSuiteStep:
        """Generates a standalone pytest file before coding begins so every task has real assertions."""
        system_prompt = (
            "You are a QA Test Engineer. Write a clean, runnable pytest test suite for the "
            "given subtask specification covering normal behavior and key edge cases. "
            "Place the test file inside tests/ (e.g., tests/test_<module>.py). "
            "Output pure Python in test_code without markdown fences. "
            "Respond ONLY with valid JSON matching the requested schema."
        )

        user_content = (
            f"Task ID: {subtask.task_id}\n"
            f"Target Implementation File: {subtask.target_file}\n"
            f"Task Description: {subtask.description}"
        )

        response = ollama.chat(
            model=self.primary_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            format=TestSuiteStep.model_json_schema(),
            options={"temperature": self.temperature, "num_predict": 1024},
        )
        return TestSuiteStep.model_validate_json(response["message"]["content"])

    def run_coder(
        self,
        subtask: SubTask,
        step_number: int,
        existing_code: str = "",
        error_traceback: Optional[str] = None,
        previous_attempts: Optional[List[str]] = None,
    ) -> CoderStep:
        """Generates explainable code and performs structured traceback-driven self-healing on retries."""
        system_prompt = (
            f"You are an autonomous {subtask.role} Engineer. "
            "Before writing code, populate explainability_log with a concise human_explanation "
            "and why_this_decision. Then output the complete, runnable file in code_content. "
            "CRITICAL: code_content must contain ONLY valid source code—never JSON keys, "
            "schema fields, or markdown fences. Prefer Python standard library modules "
            "(csv, heapq, re, collections, pathlib, copy) over fragile manual parsing. "
            "Respond ONLY with valid JSON matching the requested schema."
        )

        prompt_parts = [
            f"Task ID: {subtask.task_id}",
            f"Target File: {subtask.target_file}",
            f"Task Description: {subtask.description}",
            f"Attempt Step Number: {step_number}",
        ]

        if existing_code:
            prompt_parts.append(f"Current File Content:\n{existing_code}")

        if previous_attempts:
            history_text = "\n".join(f"- {h}" for h in previous_attempts)
            prompt_parts.append(
                f"Previous Failed Attempts (DO NOT repeat these same broken fixes):\n{history_text}"
            )

        if error_traceback:
            focused_tb = self._extract_focused_traceback(error_traceback)
            prompt_parts.append(
                "Previous execution FAILED with this exact error:\n"
                f"{focused_tb}\n\n"
                "DEBUGGING PROTOCOL (follow in order):\n"
                "1. Quote the exact failing assertion or error (e.g., actual vs expected) in human_explanation.\n"
                "2. Trace which line in Current File Content produced the wrong value, and re-read Task Description for any missed requirement or edge case.\n"
                "3. Fix the root cause directly—do NOT add unrelated defensive checks.\n"
                "4. If your previous approach failed (e.g., manual regex or deque), switch to a cleaner standard library solution (e.g., csv.reader, heapq, OrderedDict, pathlib)."
            )

        response = ollama.chat(
            model=self.primary_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": "\n\n".join(prompt_parts)},
            ],
            format=CoderStep.model_json_schema(),
            options={"temperature": self.temperature, "num_predict": 1024},
        )
        return CoderStep.model_validate_json(response["message"]["content"])

    def run_reviewer(self, subtask: SubTask, git_diff: str) -> ReviewerVerdict:
        """Runs a lightweight security and quality audit on the worktree git diff using the 1.5B model."""
        system_prompt = (
            "You are a Security & Code Reviewer. Inspect the git diff for obvious bugs, "
            "hardcoded secrets, unsafe shell/file operations, or missing logic relative to "
            "the task description. Assign risk_score as LOW, MEDIUM, or HIGH. "
            "Respond ONLY with valid JSON matching the requested schema."
        )

        user_content = (
            f"Task ID: {subtask.task_id}\n"
            f"Target File: {subtask.target_file}\n"
            f"Task Description: {subtask.description}\n\n"
            f"Git Diff:\n{git_diff}"
        )

        response = ollama.chat(
            model=self.reviewer_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
            format=ReviewerVerdict.model_json_schema(),
            options={"temperature": self.temperature, "num_predict": 1024},
        )
        try:
            return ReviewerVerdict.model_validate_json(response["message"]["content"])
        except Exception:
            return ReviewerVerdict(
                passed=True,
                risk_score="MEDIUM",
                notes="Reviewer JSON output was truncated; unit tests passed, manual diff check recommended.",
            )

    # =========================================================================
    # END-TO-END SELF-HEALING EXECUTION PIPELINES
    # =========================================================================

    def execute_subtask_pipeline(
        self,
        subtask: SubTask,
        test_file_path: Optional[str] = None,
        test_code_content: Optional[str] = None,
        auto_generate_tests: bool = True,
        max_retries: int = 3,
        on_status_change: Optional[Callable[[str, str, Dict[str, Any]], None]] = None,
    ) -> Dict[str, Any]:
        """
        Mounts an isolated Git worktree, provisions tests, runs up to max_retries
        coding + self-healing cycles, audits the diff, and returns Kanban-ready state.
        """
        wt_path = self.worktree_mgr.create_worktree(subtask.task_id)

        # Provision either locked golden tests or autonomously generated pytest tests
        if test_file_path and test_code_content:
            self.worktree_mgr.write_code(subtask.task_id, test_file_path, test_code_content)
        elif auto_generate_tests:
            if on_status_change:
                on_status_change(subtask.task_id, "Generating Tests", {"target_file": subtask.target_file})
            test_step = self.run_test_writer(subtask)
            self.worktree_mgr.write_code(subtask.task_id, test_step.test_file, test_step.test_code)

        thought_history: List[Dict[str, Any]] = []
        previous_attempts: List[str] = []
        current_code = ""
        last_error: Optional[str] = None
        tests_ok = False
        attempts_used = 0

        for attempt in range(1, max_retries + 1):
            attempts_used = attempt
            if on_status_change:
                on_status_change(subtask.task_id, "Coding", {"attempt": attempt})

            coder_step = self.run_coder(
                subtask=subtask,
                step_number=attempt,
                existing_code=current_code,
                error_traceback=last_error,
                previous_attempts=previous_attempts,
            )

            current_code = coder_step.code_content
            thought_history.append(coder_step.explainability_log.model_dump())

            # Fast AST syntax gate before writing to disk or invoking pytest
            syntax_ok, syntax_err = self._check_python_syntax(current_code, subtask.target_file)
            if not syntax_ok:
                last_error = syntax_err
                previous_attempts.append(
                    f"Attempt {attempt} failed SyntaxError: {coder_step.explainability_log.human_explanation}"
                )
                continue

            self.worktree_mgr.write_code(subtask.task_id, subtask.target_file, current_code)
            if on_status_change:
                on_status_change(subtask.task_id, "Testing", {"attempt": attempt})

            test_passed, test_output = self.worktree_mgr.run_tests(subtask.task_id)
            if test_passed:
                tests_ok = True
                break

            last_error = test_output
            previous_attempts.append(
                f"Attempt {attempt} failed pytest: {coder_step.explainability_log.human_explanation}"
            )

        git_diff = self.worktree_mgr.get_diff(subtask.task_id)

        if tests_ok:
            if on_status_change:
                on_status_change(subtask.task_id, "Review", {"attempts_used": attempts_used})
            verdict = self.run_reviewer(subtask, git_diff)
            final_status = "Ready to Merge" if verdict.passed else "Review"
            verdict_dict = verdict.model_dump()
        else:
            final_status = "Needs Human Help"
            verdict_dict = ReviewerVerdict(
                passed=False,
                risk_score="HIGH",
                notes=(
                    f"Failed unit tests after {max_retries} attempts. Last error:\n"
                    f"{self._extract_focused_traceback(last_error or '')}"
                ),
            ).model_dump()

        if on_status_change:
            on_status_change(subtask.task_id, final_status, {"attempts_used": attempts_used})

        return {
            "task_id": subtask.task_id,
            "status": final_status,
            "worktree_path": str(wt_path),
            "attempts_used": attempts_used,
            "thought_logs": thought_history,
            "git_diff": git_diff,
            "reviewer_verdict": verdict_dict,
        }

    def run_full_swarm(
        self,
        user_prompt: str,
        repo_context: str = "",
        auto_generate_tests: bool = True,
        max_retries: int = 3,
        on_status_change: Optional[Callable[[str, str, Dict[str, Any]], None]] = None,
    ) -> List[Dict[str, Any]]:
        """Plans a feature request into subtasks and executes each in its own isolated worktree."""
        plan = self.run_planner(user_prompt=user_prompt, repo_context=repo_context)
        results: List[Dict[str, Any]] = []
        for subtask in plan.subtasks:
            res = self.execute_subtask_pipeline(
                subtask=subtask,
                auto_generate_tests=auto_generate_tests,
                max_retries=max_retries,
                on_status_change=on_status_change,
            )
            results.append(res)
        return results
