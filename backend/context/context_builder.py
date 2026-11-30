"""
context_builder.py  –  Week 3: pick a token-budgeted subset of file skeletons.

The full-repo skeleton from get_repo_summary() can still be too large for a
4,096-token model window.  This module ranks files by how well they match the
task description and packs whole skeletons until a 2,500-token budget is full.
"""

import re
import time
from pathlib import Path

# Tests run this folder as a script (sys.path has backend/context/).
# The orchestrator imports us as backend.context.context_builder.
try:
    from ast_db import log_telemetry, log_thought
    from skeletonizer import (
        _should_skip,       # reuse skip folders; do not copy the set or the walk
        estimate_tokens,
        skeleton_of_file,
    )
except ImportError:
    from .ast_db import log_telemetry, log_thought
    from .skeletonizer import (
        _should_skip,
        estimate_tokens,
        skeleton_of_file,
    )


# Default budget.  2500 (not 4096) leaves room for the system prompt, the
# user's task text, and the model's reply inside a 4,096-token window.
DEFAULT_MAX_TOKENS = 2500

# Tiny built-in list so we stay on the standard library (no NLTK).
_STOP_WORDS = {
    "a", "an", "the", "and", "or", "but", "if", "of", "to", "in", "on",
    "at", "by", "for", "from", "with", "as", "is", "it", "its", "be",
    "are", "was", "were", "been", "being", "this", "that", "these",
    "those", "not", "no", "so", "than", "then", "too", "very", "can",
    "will", "just", "into", "over", "after", "before", "about", "also",
    "do", "does", "did", "has", "have", "had", "you", "your", "we",
    "our", "they", "their", "how", "what", "when", "which", "who",
    "why", "all", "any", "both", "each", "few", "more", "most", "other",
    "some", "such", "only", "own", "same", "via", "per",
}


def extract_keywords(text):
    """Return unique lowercase words of 3+ letters, stop words removed, order kept."""

    # Lowercase first so "User" and "user" count as the same keyword later.
    words = re.findall(r"[a-z]{3,}", text.lower())

    seen = set()
    keywords = []
    for word in words:
        # Skip stop words and duplicates; first occurrence keeps the order.
        if word in _STOP_WORDS or word in seen:
            continue
        seen.add(word)
        keywords.append(word)
    return keywords


def score_file(rel_path, skeleton, keywords):
    """Score one file: +3 per keyword in the path, +1 per keyword in the skeleton."""

    path_l = str(rel_path).lower()
    skel_l = skeleton.lower()
    score = 0
    for kw in keywords:
        # Path hits are worth more because the filename is a strong signal
        # of what the file is for (e.g. "login" in auth/login.py).
        if kw in path_l:
            score += 3
        # Skeleton hits are weaker: a docstring mention is less specific.
        if kw in skel_l:
            score += 1
    return score


def _validate_repo_path(repo_path):
    """Raise FileNotFoundError the same way get_repo_summary does."""

    repo_path = Path(repo_path)
    if not repo_path.exists():
        raise FileNotFoundError(
            f"build_context: path does not exist: {repo_path}"
        )
    if not repo_path.is_dir():
        raise FileNotFoundError(
            f"build_context: path is not a folder: {repo_path}"
        )
    return repo_path


def _file_block(rel, skeleton):
    """One file's contribution: a '# path' header plus its skeleton body."""

    return f"# {rel}\n{skeleton}" if skeleton else f"# {rel}"


def _truncate_to_budget(text, max_tokens):
    """Cut text at the character budget and mark it as truncated.

    estimate_tokens is len(text) // 4, so max_tokens * 4 characters is the
    cut point.  The marker line may push the estimate slightly over budget;
    that is the one allowed exception in the tests.
    """

    max_chars = max_tokens * 4
    cut = text[:max_chars].rstrip("\n")
    return cut + "\n# ...truncated"


def _collect_py_files(repo_path):
    """Walk .py files using the skeletonizer skip rules; return (rel, skel, source)."""

    items = []
    py_files = sorted(repo_path.rglob("*.py"))
    for py_file in py_files:
        if _should_skip(py_file, repo_path):
            continue

        # as_posix() keeps headers stable on Windows (forward slashes).
        rel = py_file.relative_to(repo_path).as_posix()

        try:
            source = py_file.read_text(encoding="utf-8")
        except (UnicodeDecodeError, PermissionError):
            # Still list the file so files_total matches the walk; skip its tokens.
            items.append((rel, "# (could not parse)", ""))
            continue

        try:
            skeleton = skeleton_of_file(py_file)
        except (SyntaxError, UnicodeDecodeError):
            # Same fallback as skeleton_of_folder: do not crash the whole build.
            skeleton = "# (could not parse)"

        items.append((rel, skeleton, source))
    return items


def build_context(repo_path, task_description, max_tokens=DEFAULT_MAX_TOKENS):
    """Rank file skeletons by task keywords and pack them into a token budget.

    2500 leaves room for the system prompt, task text and the model's reply
    inside a 4,096-token prompt.
    """

    t0 = time.perf_counter()
    repo_path = _validate_repo_path(repo_path)
    keywords = extract_keywords(task_description)
    items = _collect_py_files(repo_path)
    files_total = len(items)

    # tokens_before is ALL original .py source, not just the files we keep.
    tokens_before = 0
    for _rel, _skel, source in items:
        if source:
            tokens_before += estimate_tokens(source)

    scored = [
        (score_file(rel, skel, keywords), rel, skel)
        for rel, skel, _source in items
    ]

    # Highest score first; ties broken by path so the order is deterministic.
    scored.sort(key=lambda row: (-row[0], row[1]))

    any_hit = any(score > 0 for score, _rel, _skel in scored)
    if not any_hit:
        # No keyword matched any file: fall back to path order (never empty).
        scored.sort(key=lambda row: row[1])

    context_text = ""
    files_included = []

    for score, rel, skel in scored:
        block = _file_block(rel, skel)
        # Blank line between files, matching skeleton_of_folder readability.
        candidate = context_text + ("\n\n" if context_text else "") + block

        if estimate_tokens(candidate) <= max_tokens:
            context_text = candidate
            files_included.append(rel)
            continue

        if not context_text:
            # Even the first skeleton is too big: include a cut copy, then stop.
            context_text = _truncate_to_budget(candidate, max_tokens)
            files_included.append(rel)
            break

        # This skeleton does not fit: skip it whole (never cut) and try the next.
        continue

    tokens_context = estimate_tokens(context_text)
    tokens_saved = tokens_before - tokens_context
    if tokens_before == 0:
        percent_saved = 0.0
    else:
        percent_saved = round(tokens_saved / tokens_before * 100, 1)

    elapsed_seconds = time.perf_counter() - t0
    files_skipped = files_total - len(files_included)

    return {
        "context": context_text,
        "files_included": files_included,
        "files_skipped": files_skipped,
        "files_total": files_total,
        "tokens_before": tokens_before,
        "tokens_context": tokens_context,
        "tokens_saved": tokens_saved,
        "percent_saved": percent_saved,
        "elapsed_seconds": elapsed_seconds,
    }


def build_and_log_context(
    task_id,
    repo_path,
    task_description,
    max_tokens=DEFAULT_MAX_TOKENS,
    agent_role="planner",
    db_path="devswarm.db",
):
    """Build ranked context, write telemetry + one thought, return the same dict.

    sqlite3.IntegrityError from an unknown task_id is left to propagate so the
    orchestrator sees the missing task immediately.
    """

    result = build_context(repo_path, task_description, max_tokens=max_tokens)

    log_telemetry(
        task_id,
        result["tokens_before"],
        result["tokens_context"],
        execution_seconds=result["elapsed_seconds"],
        db_path=db_path,
    )

    keywords = extract_keywords(task_description)
    kw_text = ", ".join(keywords) if keywords else "(none)"
    n_inc = len(result["files_included"])
    n_tot = result["files_total"]
    # Plain English for a viva / UI: which files and how many tokens we saved.
    explanation = (
        f"Picked {n_inc} of {n_tot} files matching: {kw_text}. "
        f"Context is {result['tokens_context']:,} tokens instead of "
        f"{result['tokens_before']:,}."
    )
    log_thought(
        task_id,
        agent_role,
        explanation,
        why_this_decision=kw_text,
        db_path=db_path,
    )

    return result
