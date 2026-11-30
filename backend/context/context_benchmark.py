"""
context_benchmark.py  –  Week 3: print how much context we save on three tasks.

No database is used.  Run from backend/context/:
    python3.15 context_benchmark.py
"""

from pathlib import Path

from context_builder import build_context

# Three different kinds of work so ranking is visibly task-dependent.
TASKS = [
    "Add a database column for user email verification",
    "Add an API endpoint that returns task history",
    "Add a UI component for the Kanban status board",
]


def main():
    # Absolute path so this script works no matter what the current folder is.
    backend = Path(__file__).resolve().parent.parent

    rows = []
    for task in TASKS:
        result = build_context(backend, task)
        rows.append((task, result))

    # Column widths chosen so a 80-ish character terminal still reads the table.
    print(
        f"{'task':<48} {'files':>10} {'before':>8} {'ctx':>8} "
        f"{'%saved':>8} {'sec':>8}"
    )
    print("-" * 94)
    for task, r in rows:
        files = f"{len(r['files_included'])}/{r['files_total']}"
        label = task if len(task) <= 46 else task[:43] + "..."
        print(
            f"{label:<48} {files:>10} {r['tokens_before']:>8} "
            f"{r['tokens_context']:>8} {r['percent_saved']:>7.1f}% "
            f"{r['elapsed_seconds']:>8.3f}"
        )


if __name__ == "__main__":
    main()
