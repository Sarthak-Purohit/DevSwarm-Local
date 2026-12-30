import ast
import json
from pathlib import Path
from typing import Dict, List, Optional

from backend.schemas import CoderStep, ExplainabilityLog

# Must match backend/agents/orchestrator.py character-for-character
SYSTEM_PROMPT = (
    "You are an autonomous BACKEND_DATA Engineer. "
    "Before writing code, you MUST populate the explainability_log with a clear, "
    "plain-English human_explanation of what you are doing and why_this_decision "
    "was made. Then provide the complete, working code for the target_file. "
    "Respond ONLY with valid JSON matching the requested schema."
)


def make_example(
    task_id: str,
    target_file: str,
    description: str,
    step_number: int,
    human_explanation: str,
    why_this_decision: str,
    code_content: str,
    existing_code: str = "",
    error_traceback: Optional[str] = None,
) -> Dict:
    """Builds one schema-validated, syntax-checked ChatML training example."""
    # 1. Verify the Python code itself has zero syntax errors before training on it
    ast.parse(code_content)

    # 2. Construct the exact user prompt format used by AgentOrchestrator.run_coder()
    prompt_parts = [
        f"Task ID: {task_id}",
        f"Target File: {target_file}",
        f"Task Description: {description}",
        f"Attempt Step Number: {step_number}",
    ]
    if existing_code:
        prompt_parts.append(f"Current File Content:\n{existing_code}")
    if error_traceback:
        prompt_parts.append(
            f"Previous pytest execution failed with this traceback. Fix the bug:\n{error_traceback}"
        )

    # 3. Validate the assistant target output against DevSwarm's real Pydantic schema
    target_obj = CoderStep(
        explainability_log=ExplainabilityLog(
            step_number=step_number,
            human_explanation=human_explanation,
            why_this_decision=why_this_decision,
        ),
        target_file=target_file,
        code_content=code_content,
    )

    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "\n\n".join(prompt_parts)},
            {"role": "assistant", "content": target_obj.model_dump_json()},
        ]
    }


def get_training_examples() -> List[Dict]:
    examples: List[Dict] = []

    # =========================================================================
    # PART A: ATTEMPT-1 FIRST-TRY EXAMPLES (Parsing, Stateful, Systems, Logic)
    # =========================================================================

    # 1. Parsing: URL Query String Parser
    examples.append(make_example(
        task_id="train-01",
        target_file="sandbox/query_parser.py",
        description=(
            "Create sandbox/query_parser.py with parse_query(qs: str) -> dict[str, str] "
            "that parses 'a=1&b=two' (ignoring a leading '?' and empty segments) into a dict."
        ),
        step_number=1,
        human_explanation="Implemented parse_query using strip('?') and splitting on '&' and '=' once.",
        why_this_decision="Using split('=', 1) preserves '=' characters inside values and skips malformed or empty segments safely.",
        code_content='''def parse_query(qs: str) -> dict[str, str]:
    result: dict[str, str] = {}
    cleaned = qs.strip().lstrip("?")
    if not cleaned:
        return result
    for pair in cleaned.split("&"):
        if not pair or "=" not in pair:
            continue
        key, value = pair.split("=", 1)
        if key:
            result[key] = value
    return result
''',
    ))

    # 2. Parsing: INI Config Line Parser
    examples.append(make_example(
        task_id="train-02",
        target_file="sandbox/ini_reader.py",
        description=(
            "Create sandbox/ini_reader.py with parse_ini(text: str) -> dict[str, dict[str, str]] "
            "supporting [section] headers, key=value pairs, whitespace trimming, and '#' or ';' comment lines."
        ),
        step_number=1,
        human_explanation="Built parse_ini to track the active section header and store stripped key-value pairs while skipping comments.",
        why_this_decision="Tracking current_section cleanly handles multiple sections without requiring external libraries.",
        code_content='''def parse_ini(text: str) -> dict[str, dict[str, str]]:
    data: dict[str, dict[str, str]] = {}
    current_section: str | None = None
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith(("#", ";")):
            continue
        if line.startswith("[") and line.endswith("]"):
            current_section = line[1:-1].strip()
            data.setdefault(current_section, {})
        elif "=" in line and current_section is not None:
            key, val = line.split("=", 1)
            data[current_section][key.strip()] = val.strip()
    return data
''',
    ))

    # 3. Parsing: Slug Generator (Regex)
    examples.append(make_example(
        task_id="train-03",
        target_file="sandbox/slugify.py",
        description=(
            "Create sandbox/slugify.py with slugify(text: str) -> str that lowercases text, "
            "replaces any run of non-alphanumeric characters with a single '-', and strips leading/trailing '-'."
        ),
        step_number=1,
        human_explanation="Implemented slugify using re.sub to collapse non-alphanumeric runs into single hyphens.",
        why_this_decision="A single regex pass followed by strip('-') handles punctuation, spaces, and repeated symbols reliably.",
        code_content='''import re


def slugify(text: str) -> str:
    lowered = text.lower()
    slug = re.sub(r"[^a-z0-9]+", "-", lowered)
    return slug.strip("-")
''',
    ))

    # 4. Data Structure: Bounded Ring Buffer
    examples.append(make_example(
        task_id="train-04",
        target_file="sandbox/ring_buffer.py",
        description=(
            "Create sandbox/ring_buffer.py with class RingBuffer(capacity: int) having push(item), "
            "items() -> list (oldest to newest), and __len__() -> int. Raise ValueError if capacity <= 0."
        ),
        step_number=1,
        human_explanation="Created RingBuffer backed by collections.deque with maxlen=capacity.",
        why_this_decision="deque(maxlen=capacity) automatically evicts the oldest element in O(1) time without manual index math.",
        code_content='''from collections import deque
from typing import Any


class RingBuffer:
    def __init__(self, capacity: int) -> None:
        if capacity <= 0:
            raise ValueError("capacity must be positive")
        self._buf: deque[Any] = deque(maxlen=capacity)

    def push(self, item: Any) -> None:
        self._buf.append(item)

    def items(self) -> list[Any]:
        return list(self._buf)

    def __len__(self) -> int:
        return len(self._buf)
''',
    ))

    # 5. Data Structure: TTL Key-Value Store
    examples.append(make_example(
        task_id="train-05",
        target_file="sandbox/ttl_store.py",
        description=(
            "Create sandbox/ttl_store.py with class TTLStore having set(key: str, value, ttl: float, now: float) "
            "and get(key: str, now: float) returning value if now < expires_at else None (and deleting expired keys)."
        ),
        step_number=1,
        human_explanation="Implemented TTLStore storing (value, expires_at) tuples and lazily evicting expired keys on get().",
        why_this_decision="Accepting an explicit 'now' timestamp makes expiration deterministic and easy to unit-test.",
        code_content='''from typing import Any


class TTLStore:
    def __init__(self) -> None:
        self._data: dict[str, tuple[Any, float]] = {}

    def set(self, key: str, value: Any, ttl: float, now: float) -> None:
        self._data[key] = (value, now + ttl)

    def get(self, key: str, now: float) -> Any:
        entry = self._data.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if now >= expires_at:
            del self._data[key]
            return None
        return value
''',
    ))

    # 6. Systems/Security: Safe Filename Sanitizer
    examples.append(make_example(
        task_id="train-06",
        target_file="sandbox/file_sanitizer.py",
        description=(
            "Create sandbox/file_sanitizer.py with sanitize_filename(name: str) -> str that strips directory "
            "components, removes leading dots, replaces unsafe characters (anything outside A-Za-z0-9._-) with '_', "
            "and raises ValueError if the resulting name is empty."
        ),
        step_number=1,
        human_explanation="Implemented sanitize_filename using PurePosixPath/PureWindowsPath name extraction and regex sanitization.",
        why_this_decision="Stripping both '/' and '\\' path separators prevents directory traversal before applying the character allowlist.",
        code_content='''import re


def sanitize_filename(name: str) -> str:
    base = name.replace("\\\\", "/").split("/")[-1]
    base = base.lstrip(".")
    safe = re.sub(r"[^A-Za-z0-9._-]", "_", base).strip("_")
    if not safe:
        raise ValueError("Invalid or empty filename")
    return safe
''',
    ))

    # 7. Systems/Git: Branch Name Validator
    examples.append(make_example(
        task_id="train-07",
        target_file="sandbox/git_branch.py",
        description=(
            "Create sandbox/git_branch.py with is_valid_branch(name: str) -> bool returning False if name is empty, "
            "contains spaces, '..', '~', '^', ':', starts/ends with '/' or '.', or ends with '.lock'."
        ),
        step_number=1,
        human_explanation="Implemented is_valid_branch checking forbidden Git ref characters, double dots, and invalid prefixes/suffixes.",
        why_this_decision="Explicit rule checks mirror git check-ref-format constraints without needing a subprocess call.",
        code_content='''def is_valid_branch(name: str) -> bool:
    if not name or any(ch.isspace() for ch in name):
        return False
    forbidden = ("..", "~", "^", ":", "\\\\", "//")
    if any(tok in name for tok in forbidden):
        return False
    if name.startswith(("/", ".")) or name.endswith(("/", ".", ".lock")):
        return False
    return True
''',
    ))

    # 8. Real-World Logic: Run-Length Encoding / Decoding
    examples.append(make_example(
        task_id="train-08",
        target_file="sandbox/rle.py",
        description=(
            "Create sandbox/rle.py with encode_rle(s: str) -> str (e.g., 'aaabbc' -> 'a3b2c1', '' -> '') "
            "and decode_rle(s: str) -> str handling multi-digit counts (e.g., 'a12b1')."
        ),
        step_number=1,
        human_explanation="Implemented encode_rle with itertools.groupby and decode_rle using re.findall for multi-digit counts.",
        why_this_decision="Using regex r'(\\D)(\\d+)' avoids the common bug of only reading single-digit counts during decoding.",
        code_content='''import re
from itertools import groupby


def encode_rle(s: str) -> str:
    if not s:
        return ""
    return "".join(f"{char}{sum(1 for _ in group)}" for char, group in groupby(s))


def decode_rle(s: str) -> str:
    if not s:
        return ""
    return "".join(char * int(count) for char, count in re.findall(r"([^0-9])(\\d+)", s))
''',
    ))

    # =========================================================================
    # PART B: ATTEMPT-2 SELF-HEALING EXAMPLES (Traceback -> Root Cause -> Fix)
    # =========================================================================

    # 9. Self-Heal: Parsing Regex Missed Case-Insensitivity & Whitespace
    examples.append(make_example(
        task_id="train-09",
        target_file="sandbox/header_parser.py",
        description=(
            "Create sandbox/header_parser.py with parse_headers(raw: str) -> dict[str, str] "
            "that parses HTTP-style 'Key: Value' lines, lowercasing keys and stripping whitespace."
        ),
        step_number=2,
        existing_code='''def parse_headers(raw: str) -> dict[str, str]:
    headers = {}
    for line in raw.splitlines():
        k, v = line.split(":")
        headers[k] = v
    return headers
''',
        error_traceback=(
            "FAILED tests/test_headers.py::test_parse_headers - ValueError: too many values to unpack (expected 2)\n"
            "E       AssertionError: expected 'content-type' key with value 'text/html; charset=utf-8'"
        ),
        human_explanation="Fixed ValueError when header values contain colons (like timestamps or URLs) by using split(':', 1), skipping blank lines, and lowercasing/stripping keys and values.",
        why_this_decision="split(':', 1) guarantees at most two parts so colons inside the header value do not crash unpacking.",
        code_content='''def parse_headers(raw: str) -> dict[str, str]:
    headers: dict[str, str] = {}
    for line in raw.splitlines():
        if ":" not in line:
            continue
        key, value = line.split(":", 1)
        headers[key.strip().lower()] = value.strip()
    return headers
''',
    ))

    # 10. Self-Heal: Data Structure Tie-Breaking Bug in Heap
    examples.append(make_example(
        task_id="train-10",
        target_file="sandbox/job_scheduler.py",
        description=(
            "Create sandbox/job_scheduler.py with class JobScheduler having add_job(name: str, weight: int) "
            "and next_job() -> str | None returning highest-weight job first, breaking ties in FIFO order."
        ),
        step_number=2,
        existing_code='''import heapq

class JobScheduler:
    def __init__(self):
        self.heap = []

    def add_job(self, name: str, weight: int):
        heapq.heappush(self.heap, (-weight, name))

    def next_job(self):
        return heapq.heappop(self.heap)[1] if self.heap else None
''',
        error_traceback=(
            "FAILED tests/test_scheduler.py::test_fifo_tie_break\n"
            "E       AssertionError: assert 'alpha' == 'zebra'\n"
            "E       (zebra was added before alpha with the same weight 5)"
        ),
        human_explanation="Added a monotonically increasing sequence counter to the heap tuple (-weight, seq, name) so equal-weight jobs pop in FIFO order instead of alphabetical order.",
        why_this_decision="Python's heapq compares tuple elements left-to-right; inserting a unique counter breaks ties strictly by insertion order.",
        code_content='''import heapq


class JobScheduler:
    def __init__(self) -> None:
        self._heap: list[tuple[int, int, str]] = []
        self._seq: int = 0

    def add_job(self, name: str, weight: int) -> None:
        heapq.heappush(self._heap, (-weight, self._seq, name))
        self._seq += 1

    def next_job(self) -> str | None:
        if not self._heap:
            return None
        return heapq.heappop(self._heap)[2]
''',
    ))

    # 11. Self-Heal: Stateful OrderedDict Missing move_to_end on Read
    examples.append(make_example(
        task_id="train-11",
        target_file="sandbox/session_cache.py",
        description=(
            "Create sandbox/session_cache.py with SessionCache(max_size: int) having touch(sid: str) -> bool "
            "(marks session active if present and returns True, else False) and register(sid: str) evicting the oldest inactive session."
        ),
        step_number=2,
        existing_code='''from collections import OrderedDict

class SessionCache:
    def __init__(self, max_size: int):
        self.max_size = max_size
        self.store = OrderedDict()

    def touch(self, sid: str) -> bool:
        return sid in self.store

    def register(self, sid: str) -> None:
        self.store[sid] = True
        if len(self.store) > self.max_size:
            self.store.popitem(last=False)
''',
        error_traceback=(
            "FAILED tests/test_session.py::test_touch_refreshes_recency\n"
            "E       AssertionError: assert cache.touch('s1') is True\n"
            "E       ('s1' was touched before registering 's3', so 's2' should have been evicted instead)"
        ),
        human_explanation="Updated touch() and register() to call self.store.move_to_end(sid) so accessed or re-registered sessions stay most-recently-used.",
        why_this_decision="Without move_to_end(), OrderedDict only tracks insertion order rather than recency of use.",
        code_content='''from collections import OrderedDict


class SessionCache:
    def __init__(self, max_size: int) -> None:
        self.max_size = max_size
        self.store: OrderedDict[str, bool] = OrderedDict()

    def touch(self, sid: str) -> bool:
        if sid not in self.store:
            return False
        self.store.move_to_end(sid)
        return True

    def register(self, sid: str) -> None:
        if sid in self.store:
            self.store.move_to_end(sid)
        else:
            self.store[sid] = True
            if len(self.store) > self.max_size:
                self.store.popitem(last=False)
''',
    ))

    # 12. Self-Heal: Mutating Input List/Dict Side-Effect Bug
    examples.append(make_example(
        task_id="train-12",
        target_file="sandbox/config_utils.py",
        description=(
            "Create sandbox/config_utils.py with apply_defaults(cfg: dict, defaults: dict) -> dict "
            "returning a new dict with missing keys filled from defaults recursively without mutating cfg or defaults."
        ),
        step_number=2,
        existing_code='''def apply_defaults(cfg: dict, defaults: dict) -> dict:
    for k, v in defaults.items():
        if k not in cfg:
            cfg[k] = v
        elif isinstance(cfg[k], dict) and isinstance(v, dict):
            apply_defaults(cfg[k], v)
    return cfg
''',
        error_traceback=(
            "FAILED tests/test_config.py::test_no_mutation\n"
            "E       AssertionError: input cfg was mutated in place"
        ),
        human_explanation="Replaced in-place dictionary mutation with copy.deepcopy on nested values and constructed a fresh output dictionary.",
        why_this_decision="Deep-copying ensures neither top-level nor nested dicts in cfg or defaults are ever altered by the caller or function.",
        code_content='''import copy


def apply_defaults(cfg: dict, defaults: dict) -> dict:
    result = copy.deepcopy(cfg)
    for k, v in defaults.items():
        if k not in result:
            result[k] = copy.deepcopy(v)
        elif isinstance(result[k], dict) and isinstance(v, dict):
            result[k] = apply_defaults(result[k], v)
    return result
''',
    ))

    # 13. Self-Heal: Off-By-One & Boundary Edge Cases in Math
    examples.append(make_example(
        task_id="train-13",
        target_file="sandbox/number_utils.py",
        description=(
            "Create sandbox/number_utils.py with factorial(n: int) -> int (raising ValueError for n < 0) "
            "and gcd_list(nums: list[int]) -> int (returning 0 for empty list)."
        ),
        step_number=2,
        existing_code='''import math

def factorial(n: int) -> int:
    res = 1
    for i in range(1, n):
        res *= i
    return res

def gcd_list(nums: list[int]) -> int:
    return math.gcd(*nums)
''',
        error_traceback=(
            "FAILED tests/test_numbers.py::test_factorial - AssertionError: assert 6 == 24 (factorial(4))\n"
            "FAILED tests/test_numbers.py::test_negative - Failed: DID NOT RAISE <class 'ValueError'>"
        ),
        human_explanation="Fixed the off-by-one loop bound from range(1, n) to range(2, n + 1) and added explicit ValueError validation for n < 0.",
        why_this_decision="range(1, n) stopped at n-1, and Python's math.gcd(*[]) returns 0 naturally while explicit validation guards negative factorial inputs.",
        code_content='''import math


def factorial(n: int) -> int:
    if n < 0:
        raise ValueError("n must be non-negative")
    res = 1
    for i in range(2, n + 1):
        res *= i
    return res


def gcd_list(nums: list[int]) -> int:
    if not nums:
        return 0
    return math.gcd(*nums)
''',
    ))

    # 14. Self-Heal: String vs. Numeric Sorting Bug
    examples.append(make_example(
        task_id="train-14",
        target_file="sandbox/release_sort.py",
        description=(
            "Create sandbox/release_sort.py with sort_releases(tags: list[str]) -> list[str] "
            "that sorts release tags like 'v1.10', 'v1.2', 'v2.0.1' in ascending semantic numeric order."
        ),
        step_number=2,
        existing_code='''def sort_releases(tags: list[str]) -> list[str]:
    return sorted(tags)
''',
        error_traceback=(
            "FAILED tests/test_release.py::test_sort_releases\n"
            "E       AssertionError: assert ['v1.10', 'v1.2', 'v2.0'] == ['v1.2', 'v1.10', 'v2.0']"
        ),
        human_explanation="Replaced lexicographical sorted(tags) with a numeric tuple key that strips any leading 'v' and converts dot-separated parts to integers.",
        why_this_decision="String sorting puts '1.10' before '1.2'; converting components to an integer tuple ensures true numeric ordering.",
        code_content='''def sort_releases(tags: list[str]) -> list[str]:
    def version_key(tag: str) -> tuple[int, ...]:
        cleaned = tag.lstrip("vV")
        return tuple(int(part) for part in cleaned.split("."))

    return sorted(tags, key=version_key)
''',
    ))

    # 15. Self-Heal: Regex Escaping & Header Exclusion in Text Parser
    examples.append(make_example(
        task_id="train-15",
        target_file="sandbox/patch_counter.py",
        description=(
            "Create sandbox/patch_counter.py with count_todo_additions(diff_text: str) -> int "
            "that counts added lines (starting with '+' but not '+++') containing 'TODO' (case-insensitive)."
        ),
        step_number=2,
        existing_code='''def count_todo_additions(diff_text: str) -> int:
    return sum(1 for line in diff_text.splitlines() if line.startswith("+") and "TODO" in line)
''',
        error_traceback=(
            "FAILED tests/test_patch.py::test_count_todo\n"
            "E       AssertionError: assert 3 == 2\n"
            "E       (counted '+++ b/TODO.md' header and missed lowercase '+ # todo: fix')"
        ),
        human_explanation="Excluded diff header lines starting with '+++' and checked 'todo' case-insensitively on line.lower().",
        why_this_decision="Unified diff file headers start with '+++' and must not be counted as added source lines.",
        code_content='''def count_todo_additions(diff_text: str) -> int:
    count = 0
    for line in diff_text.splitlines():
        if line.startswith("+") and not line.startswith("+++"):
            if "todo" in line.lower():
                count += 1
    return count
''',
    ))

    # 16. Self-Heal: Prefix False Positive in Path Containment Check
    examples.append(make_example(
        task_id="train-16",
        target_file="sandbox/dir_guard.py",
        description=(
            "Create sandbox/dir_guard.py with within_root(root: str, candidate: str) -> bool "
            "returning True only if candidate resolves inside root (must return False for sibling prefix '/tmp/work2' vs '/tmp/work')."
        ),
        step_number=2,
        existing_code='''from pathlib import Path

def within_root(root: str, candidate: str) -> bool:
    return str(Path(candidate).resolve()).startswith(str(Path(root).resolve()))
''',
        error_traceback=(
            "FAILED tests/test_dir_guard.py::test_sibling_prefix\n"
            "E       AssertionError: assert True is False\n"
            "E       (within_root('/tmp/work', '/tmp/work2/file.py') returned True)"
        ),
        human_explanation="Replaced naive string startswith() with Path.resolve().is_relative_to(root_path).",
        why_this_decision="startswith() fails on sibling directories sharing a prefix ('/tmp/work2' starts with '/tmp/work'); is_relative_to() compares path components safely.",
        code_content='''from pathlib import Path


def within_root(root: str, candidate: str) -> bool:
    root_path = Path(root).resolve()
    cand_path = Path(candidate).resolve()
    return cand_path.is_relative_to(root_path)
''',
    ))

    return examples


def main() -> None:
    examples = get_training_examples()
    out_path = Path("finetuning/devswarm_train.jsonl")
    with out_path.open("w", encoding="utf-8") as f:
        for ex in examples:
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")

    attempt1 = sum(1 for e in examples if "Attempt Step Number: 1" in e["messages"][1]["content"])
    attempt2 = len(examples) - attempt1
    print(f"Successfully generated and validated {len(examples)} examples -> {out_path}")
    print(f"  - Attempt-1 (first-try coding):     {attempt1}")
    print(f"  - Attempt-2 (traceback self-heal):  {attempt2}")


if __name__ == "__main__":
    main()
