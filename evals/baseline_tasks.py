from typing import List, Dict

PATH_HEADER = (
    "import sys\n"
    "from pathlib import Path\n"
    "sys.path.insert(0, str(Path(__file__).resolve().parents[1]))\n\n"
)

BASELINE_TASKS: List[Dict[str, str]] = [
    # --- Category A: Core Algorithms & Edge Cases ---
    {
        "task_id": "eval-01",
        "category": "Algorithms",
        "target_file": "eval_sandbox/string_ops.py",
        "description": (
            "Create eval_sandbox/string_ops.py with two functions: "
            "1) is_palindrome(s: str) -> bool that ignores case, spaces, and punctuation (alphanumeric only). "
            "2) count_vowels(s: str) -> int that counts a, e, i, o, u (case-insensitive)."
        ),
        "test_file": "tests/test_eval_01.py",
        "test_code": PATH_HEADER + """import pytest
from eval_sandbox.string_ops import is_palindrome, count_vowels

def test_palindrome_cases():
    assert is_palindrome("A man, a plan, a canal: Panama") is True
    assert is_palindrome("racecar") is True
    assert is_palindrome("hello") is False
    assert is_palindrome("") is True

def test_count_vowels():
    assert count_vowels("DevSwarm Local") == 4
    assert count_vowels("AEIOUaeiou") == 10
    assert count_vowels("rhythm") == 0
"""
    },
    {
        "task_id": "eval-02",
        "category": "Algorithms",
        "target_file": "eval_sandbox/math_utils.py",
        "description": (
            "Create eval_sandbox/math_utils.py with: "
            "1) is_prime(n: int) -> bool returning True if n is prime, False for n <= 1 or composite numbers. "
            "2) fibonacci(n: int) -> list[int] returning the first n Fibonacci numbers starting at 0, 1 (empty list if n <= 0)."
        ),
        "test_file": "tests/test_eval_02.py",
        "test_code": PATH_HEADER + """from eval_sandbox.math_utils import is_prime, fibonacci

def test_is_prime():
    assert is_prime(-5) is False
    assert is_prime(0) is False
    assert is_prime(1) is False
    assert is_prime(2) is True
    assert is_prime(29) is True
    assert is_prime(100) is False

def test_fibonacci():
    assert fibonacci(0) == []
    assert fibonacci(-3) == []
    assert fibonacci(1) == [0]
    assert fibonacci(6) == [0, 1, 1, 2, 3, 5]
"""
    },
    {
        "task_id": "eval-03",
        "category": "Algorithms",
        "target_file": "eval_sandbox/list_ops.py",
        "description": (
            "Create eval_sandbox/list_ops.py with: "
            "1) flatten_list(nested: list) -> list that recursively flattens arbitrarily nested lists into a single flat list. "
            "2) chunk_list(items: list, size: int) -> list[list] that splits items into chunks of length size, raising ValueError if size <= 0."
        ),
        "test_file": "tests/test_eval_03.py",
        "test_code": PATH_HEADER + """import pytest
from eval_sandbox.list_ops import flatten_list, chunk_list

def test_flatten():
    assert flatten_list([1, [2, [3, 4], 5], [], 6]) == [1, 2, 3, 4, 5, 6]
    assert flatten_list([]) == []

def test_chunk():
    assert chunk_list([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]
    assert chunk_list([], 3) == []
    with pytest.raises(ValueError):
        chunk_list([1, 2], 0)
"""
    },

    # --- Category B: Data Parsing & Validation ---
    {
        "task_id": "eval-04",
        "category": "Parsing",
        "target_file": "eval_sandbox/validators.py",
        "description": (
            "Create eval_sandbox/validators.py with: "
            "1) validate_email(email: str) -> bool checking basic valid format (no spaces, single '@', non-empty local part, domain with at least one '.' and non-empty TLD). "
            "2) mask_phone(phone: str) -> str replacing all digits except the last 4 with '*' while preserving non-digit characters (if fewer than 4 digits, return unchanged)."
        ),
        "test_file": "tests/test_eval_04.py",
        "test_code": PATH_HEADER + """from eval_sandbox.validators import validate_email, mask_phone

def test_validate_email():
    assert validate_email("user@example.com") is True
    assert validate_email("first.last@sub.domain.in") is True
    assert validate_email("bad-email") is False
    assert validate_email("a@b") is False
    assert validate_email("a b@c.com") is False

def test_mask_phone():
    assert mask_phone("9876543210") == "******3210"
    assert mask_phone("+91-98765-43210") == "+**-*****-*3210" or mask_phone("+91-98765-43210").endswith("3210")
    assert mask_phone("123") == "123"
"""
    },
    {
        "task_id": "eval-05",
        "category": "Parsing",
        "target_file": "eval_sandbox/csv_parser.py",
        "description": (
            "Create eval_sandbox/csv_parser.py with: "
            "1) parse_csv_line(line: str) -> list[str] that parses a single CSV line handling double-quoted fields containing commas. "
            "2) rows_to_dicts(headers: list[str], rows: list[list[str]]) -> list[dict] mapping each row to a dict using headers."
        ),
        "test_file": "tests/test_eval_05.py",
        "test_code": PATH_HEADER + """from eval_sandbox.csv_parser import parse_csv_line, rows_to_dicts

def test_parse_csv_line():
    assert parse_csv_line('a,"b,c",d') == ["a", "b,c", "d"]
    assert parse_csv_line("1,2,3") == ["1", "2", "3"]

def test_rows_to_dicts():
    res = rows_to_dicts(["name", "role"], [["Alice", "dev"], ["Bob", "qa"]])
    assert res == [{"name": "Alice", "role": "dev"}, {"name": "Bob", "role": "qa"}]
"""
    },
    {
        "task_id": "eval-06",
        "category": "Parsing",
        "target_file": "eval_sandbox/log_parser.py",
        "description": (
            "Create eval_sandbox/log_parser.py with: "
            "1) parse_log_line(line: str) -> dict | None that parses lines formatted as '[LEVEL] YYYY-MM-DD: message' "
            "into {'level': LEVEL, 'date': 'YYYY-MM-DD', 'message': message}, returning None if malformed. "
            "2) filter_by_level(lines: list[str], level: str) -> list[dict] returning parsed dicts matching level (case-insensitive)."
        ),
        "test_file": "tests/test_eval_06.py",
        "test_code": PATH_HEADER + """from eval_sandbox.log_parser import parse_log_line, filter_by_level

def test_parse_log_line():
    assert parse_log_line("[ERROR] 2026-12-01: Disk full") == {
        "level": "ERROR", "date": "2026-12-01", "message": "Disk full"
    }
    assert parse_log_line("invalid log line") is None

def test_filter_by_level():
    logs = [
        "[INFO] 2026-12-01: Started",
        "[ERROR] 2026-12-01: Crash",
        "garbage",
        "[error] 2026-12-02: Retry failed"
    ]
    res = filter_by_level(logs, "ERROR")
    assert len(res) == 2
    assert res[0]["message"] == "Crash"
"""
    },

    # --- Category C: Stateful Classes & Data Structures ---
    {
        "task_id": "eval-07",
        "category": "Data Structures",
        "target_file": "eval_sandbox/lru_cache.py",
        "description": (
            "Create eval_sandbox/lru_cache.py with a class LRUCache(capacity: int) implementing: "
            "get(key) -> returns value or -1 if missing (marks key as recently used); "
            "put(key, value) -> inserts/updates key and evicts the least recently used key when capacity is exceeded."
        ),
        "test_file": "tests/test_eval_07.py",
        "test_code": PATH_HEADER + """from eval_sandbox.lru_cache import LRUCache

def test_lru_cache():
    cache = LRUCache(2)
    cache.put("a", 1)
    cache.put("b", 2)
    assert cache.get("a") == 1
    cache.put("c", 3)  # evicts 'b'
    assert cache.get("b") == -1
    assert cache.get("c") == 3
    cache.put("a", 10)
    assert cache.get("a") == 10
"""
    },
    {
        "task_id": "eval-08",
        "category": "Data Structures",
        "target_file": "eval_sandbox/rate_limiter.py",
        "description": (
            "Create eval_sandbox/rate_limiter.py with a sliding-window class RateLimiter(max_requests: int, window_seconds: float) "
            "and method allow(user_id: str, timestamp: float) -> bool that returns True if the user has fewer than max_requests "
            "in the interval (timestamp - window_seconds, timestamp], recording the request only when allowed."
        ),
        "test_file": "tests/test_eval_08.py",
        "test_code": PATH_HEADER + """from eval_sandbox.rate_limiter import RateLimiter

def test_rate_limiter():
    rl = RateLimiter(max_requests=2, window_seconds=10.0)
    assert rl.allow("u1", 1.0) is True
    assert rl.allow("u1", 5.0) is True
    assert rl.allow("u1", 9.0) is False
    assert rl.allow("u2", 9.0) is True
    assert rl.allow("u1", 11.5) is True
"""
    },
    {
        "task_id": "eval-09",
        "category": "Data Structures",
        "target_file": "eval_sandbox/task_queue.py",
        "description": (
            "Create eval_sandbox/task_queue.py with class PriorityTaskQueue having: "
            "push(task_id: str, priority: int), pop() -> str | None (returns task_id with lowest priority integer, "
            "breaking ties in FIFO order; returns None if empty), and size() -> int."
        ),
        "test_file": "tests/test_eval_09.py",
        "test_code": PATH_HEADER + """from eval_sandbox.task_queue import PriorityTaskQueue

def test_priority_queue():
    q = PriorityTaskQueue()
    assert q.pop() is None
    q.push("t1", 2)
    q.push("t2", 1)
    q.push("t3", 1)
    assert q.size() == 3
    assert q.pop() == "t2"
    assert q.pop() == "t3"
    assert q.pop() == "t1"
    assert q.size() == 0
"""
    },

    # --- Category D: DevSwarm-Specific Security & Git Utilities ---
    {
        "task_id": "eval-10",
        "category": "DevSwarm Systems",
        "target_file": "eval_sandbox/path_guard.py",
        "description": (
            "Create eval_sandbox/path_guard.py with is_safe_subpath(base_dir: str, target_path: str) -> bool "
            "using pathlib.Path.resolve() to return True only if target_path resolves inside (or equal to) base_dir, "
            "blocking '../' directory traversal escapes."
        ),
        "test_file": "tests/test_eval_10.py",
        "test_code": PATH_HEADER + """from eval_sandbox.path_guard import is_safe_subpath

def test_safe_subpath(tmp_path):
    base = str(tmp_path / "worktrees")
    assert is_safe_subpath(base, str(tmp_path / "worktrees" / "task-1" / "app.py")) is True
    assert is_safe_subpath(base, str(tmp_path / "worktrees" / ".." / "secret.env")) is False
    assert is_safe_subpath(base, "/etc/passwd") is False
"""
    },
    {
        "task_id": "eval-11",
        "category": "DevSwarm Systems",
        "target_file": "eval_sandbox/secret_scanner.py",
        "description": (
            "Create eval_sandbox/secret_scanner.py with find_secrets(code: str) -> list[str] that scans source code "
            "and returns a list of matched suspicious secret strings such as GitHub PATs (starting with 'ghp_' followed by 20+ alphanumerics), "
            "AWS access keys (starting with 'AKIA' followed by 16 uppercase alphanumerics), or hardcoded assignments like API_KEY = '...'."
        ),
        "test_file": "tests/test_eval_11.py",
        "test_code": PATH_HEADER + """from eval_sandbox.secret_scanner import find_secrets

def test_find_secrets():
    sample = '''
    token = "ghp_1234567890abcdef1234567890"
    aws = "AKIAIOSFODNN7EXAMPLE"
    API_KEY = "supersecret123"
    '''
    matches = find_secrets(sample)
    assert len(matches) >= 3
    assert find_secrets("x = 1 + 2\\nprint(x)") == []
"""
    },
    {
        "task_id": "eval-12",
        "category": "DevSwarm Systems",
        "target_file": "eval_sandbox/diff_stats.py",
        "description": (
            "Create eval_sandbox/diff_stats.py with summarize_diff(diff_text: str) -> dict that parses a unified git diff string "
            "and returns {'added': int, 'removed': int, 'files': list[str]} counting lines starting with '+' (excluding '+++') "
            "and '-' (excluding '---'), and collecting file paths from '+++ b/<path>' headers."
        ),
        "test_file": "tests/test_eval_12.py",
        "test_code": PATH_HEADER + """from eval_sandbox.diff_stats import summarize_diff

def test_summarize_diff():
    diff = '''diff --git a/app.py b/app.py
--- a/app.py
+++ b/app.py
@@ -1,2 +1,3 @@
-old_line = 1
+new_line = 2
+extra = 3
'''
    res = summarize_diff(diff)
    assert res["added"] == 2
    assert res["removed"] == 1
    assert res["files"] == ["app.py"]
"""
    },

    # --- Category E: Bug-Prone Real-World Logic ---
    {
        "task_id": "eval-13",
        "category": "Real-World Logic",
        "target_file": "eval_sandbox/semver.py",
        "description": (
            "Create eval_sandbox/semver.py with compare_versions(v1: str, v2: str) -> int returning -1 if v1 < v2, "
            "0 if equal, and 1 if v1 > v2. Handle numeric comparison ('1.10.0' > '1.2.0') and trailing zeros ('1.2' == '1.2.0')."
        ),
        "test_file": "tests/test_eval_13.py",
        "test_code": PATH_HEADER + """from eval_sandbox.semver import compare_versions

def test_compare_versions():
    assert compare_versions("1.10.0", "1.2.0") == 1
    assert compare_versions("1.2", "1.2.0") == 0
    assert compare_versions("0.9.9", "1.0.0") == -1
    assert compare_versions("2.0.1", "2.0.1") == 0
"""
    },
    {
        "task_id": "eval-14",
        "category": "Real-World Logic",
        "target_file": "eval_sandbox/interval_merger.py",
        "description": (
            "Create eval_sandbox/interval_merger.py with merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]] "
            "that sorts and merges all overlapping or touching intervals (e.g., [(1, 3), (3, 5)] -> [(1, 5)]), handling empty input."
        ),
        "test_file": "tests/test_eval_14.py",
        "test_code": PATH_HEADER + """from eval_sandbox.interval_merger import merge_intervals

def test_merge_intervals():
    assert merge_intervals([]) == []
    assert merge_intervals([(8, 10), (1, 3), (2, 6), (15, 18)]) == [(1, 6), (8, 10), (15, 18)]
    assert merge_intervals([(1, 3), (3, 5)]) == [(1, 5)]
"""
    },
    {
        "task_id": "eval-15",
        "category": "Real-World Logic",
        "target_file": "eval_sandbox/json_patch.py",
        "description": (
            "Create eval_sandbox/json_patch.py with deep_merge(base: dict, override: dict) -> dict that recursively merges "
            "nested dictionaries (values in override win on conflicts) without mutating either base or override."
        ),
        "test_file": "tests/test_eval_15.py",
        "test_code": PATH_HEADER + """from eval_sandbox.json_patch import deep_merge

def test_deep_merge():
    base = {"a": 1, "cfg": {"timeout": 30, "retries": 3}}
    override = {"cfg": {"retries": 5, "debug": True}, "b": 2}
    merged = deep_merge(base, override)
    assert merged == {"a": 1, "b": 2, "cfg": {"timeout": 30, "retries": 5, "debug": True}}
    assert base["cfg"]["retries"] == 3  # ensure base was not mutated
"""
    },
]
