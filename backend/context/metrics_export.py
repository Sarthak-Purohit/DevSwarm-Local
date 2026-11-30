"""
metrics_export.py  –  Week 4: summarise telemetry and write a report folder.

Uses only csv, json, and sqlite3 from the standard library (no pandas/matplotlib).
The bar chart is inline SVG inside chart.html so it opens by double-clicking.
"""

import csv
import html
import json
from pathlib import Path

try:
    from ast_db import get_connection
except ImportError:
    from .ast_db import get_connection


def summarize_metrics(db_path="devswarm.db"):
    """Aggregate telemetry with SQL SUM/AVG/MIN/MAX/COUNT. Safe on an empty DB."""

    conn = get_connection(db_path)
    try:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        if "telemetry" not in tables:
            return _empty_summary()

        row = conn.execute("""
            SELECT
                COUNT(*) AS n_runs,
                COALESCE(SUM(tokens_before), 0) AS total_before,
                COALESCE(SUM(tokens_after), 0) AS total_after,
                COALESCE(SUM(tokens_before - tokens_after), 0) AS total_saved,
                AVG(
                    CASE
                        WHEN tokens_before > 0
                        THEN (tokens_before - tokens_after) * 100.0 / tokens_before
                    END
                ) AS avg_pct,
                AVG(execution_seconds) AS avg_sec,
                MAX(execution_seconds) AS max_sec,
                MIN(execution_seconds) AS min_sec
            FROM telemetry
        """).fetchone()
    finally:
        conn.close()

    n_runs, total_before, total_after, total_saved, avg_pct, avg_sec, max_sec, min_sec = row
    return {
        "n_runs": int(n_runs),
        "total_tokens_before": int(total_before or 0),
        "total_tokens_after": int(total_after or 0),
        "total_tokens_saved": int(total_saved or 0),
        "avg_percent_saved": round(float(avg_pct), 1) if avg_pct is not None else 0.0,
        "avg_execution_seconds": float(avg_sec) if avg_sec is not None else 0.0,
        "max_execution_seconds": float(max_sec) if max_sec is not None else 0.0,
        "min_execution_seconds": float(min_sec) if min_sec is not None else 0.0,
    }


def _empty_summary():
    return {
        "n_runs": 0,
        "total_tokens_before": 0,
        "total_tokens_after": 0,
        "total_tokens_saved": 0,
        "avg_percent_saved": 0.0,
        "avg_execution_seconds": 0.0,
        "max_execution_seconds": 0.0,
        "min_execution_seconds": 0.0,
    }


def _fetch_joined_rows(db_path):
    """One dict per telemetry row, joined with its task description and status."""

    conn = get_connection(db_path)
    try:
        conn.row_factory = lambda cursor, row: {
            col[0]: row[idx] for idx, col in enumerate(cursor.description)
        }
        rows = conn.execute("""
            SELECT
                te.id AS telemetry_id,
                te.task_id,
                t.description,
                t.status,
                te.tokens_before,
                te.tokens_after,
                te.execution_seconds,
                te.created_at
            FROM telemetry te
            LEFT JOIN tasks t ON t.id = te.task_id
            ORDER BY te.id ASC
        """).fetchall()
    finally:
        conn.close()
    return rows


def _write_report_md(path, summary, rows, source_note):
    n = summary["n_runs"]
    lines = [
        "# DevSwarm context metrics",
        "",
        source_note,
        "",
        "Token counts are **estimates** (characters divided by 4), not a real tokenizer.",
        f"The numbers below come from **{n} run(s)** in the telemetry table.",
        "",
        "## Summary",
        "",
        f"- Runs: {n}",
        f"- Total tokens before: {summary['total_tokens_before']:,}",
        f"- Total tokens after: {summary['total_tokens_after']:,}",
        f"- Total tokens saved: {summary['total_tokens_saved']:,}",
        f"- Average percent saved: {summary['avg_percent_saved']}%",
        f"- Average execution seconds: {summary['avg_execution_seconds']:.4f}",
        f"- Maximum execution seconds: {summary['max_execution_seconds']:.4f}",
        "",
        "## Per-run table",
        "",
        "| task_id | status | tokens_before | tokens_after | seconds |",
        "|---|---|---:|---:|---:|",
    ]
    for row in rows:
        seconds = row["execution_seconds"]
        sec_txt = f"{seconds:.4f}" if seconds is not None else ""
        lines.append(
            f"| {row['task_id']} | {row['status'] or ''} | "
            f"{row['tokens_before']} | {row['tokens_after']} | {sec_txt} |"
        )
    if not rows:
        lines.append("| *(none)* | | | | |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_chart_html(path, rows):
    """Standalone HTML + inline SVG. No CDNs, so file:// double-click works."""

    max_tokens = 1
    for row in rows:
        for key in ("tokens_before", "tokens_after"):
            val = row[key] or 0
            if val > max_tokens:
                max_tokens = val

    bar_h = 200
    left = 50
    pair_w = 90
    width = max(left + 40 + max(len(rows), 1) * pair_w, 360)
    height = 300

    bars = []
    for i, row in enumerate(rows):
        before = row["tokens_before"] or 0
        after = row["tokens_after"] or 0
        x0 = left + i * pair_w
        h_b = int(before / max_tokens * bar_h)
        h_a = int(after / max_tokens * bar_h)
        label = html.escape(str(row["task_id"]))
        bars.append(
            f'<rect x="{x0}" y="{40 + bar_h - h_b}" width="28" height="{h_b}" '
            f'fill="#3b6ea5"/>'
            f'<rect x="{x0 + 32}" y="{40 + bar_h - h_a}" width="28" height="{h_a}" '
            f'fill="#3fa66b"/>'
            f'<text x="{x0 + 30}" y="{40 + bar_h + 16}" text-anchor="middle" '
            f'font-size="10">{label}</text>'
            f'<text x="{x0 + 14}" y="{36 + bar_h - h_b}" text-anchor="middle" '
            f'font-size="9">{before}</text>'
            f'<text x="{x0 + 46}" y="{36 + bar_h - h_a}" text-anchor="middle" '
            f'font-size="9">{after}</text>'
        )

    inner = "\n".join(bars) if bars else (
        '<text x="180" y="140" text-anchor="middle">No telemetry runs to chart.</text>'
    )
    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>DevSwarm token chart</title>
<style>
  body {{ font-family: sans-serif; margin: 24px; }}
  .legend span {{ display: inline-block; width: 14px; height: 14px; margin-right: 6px; }}
</style>
</head>
<body>
<h1>Tokens before vs after (per run)</h1>
<p class="legend">
  <span style="background:#3b6ea5"></span> tokens before
  <span style="background:#3fa66b; margin-left:12px"></span> tokens after
</p>
<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">
  <line x1="{left - 10}" y1="40" x2="{left - 10}" y2="{40 + bar_h}" stroke="#333"/>
  <line x1="{left - 10}" y1="{40 + bar_h}" x2="{width - 20}" y2="{40 + bar_h}" stroke="#333"/>
  {inner}
</svg>
<p>Token counts are estimates (characters / 4), not a real tokenizer.</p>
</body>
</html>
"""
    path.write_text(page, encoding="utf-8")


def export_metrics(db_path, out_dir, source_note=None):
    """Write telemetry.csv, summary.json, report.md and chart.html into out_dir."""

    out = Path(out_dir)
    # exist_ok so a second export into the same reports/ folder overwrites cleanly.
    out.mkdir(parents=True, exist_ok=True)

    if source_note is None:
        source_note = (
            "These numbers come from the telemetry table. They may mix live "
            "orchestrator runs and local tests, depending on which database you passed."
        )

    summary = summarize_metrics(db_path)
    rows = _fetch_joined_rows(db_path)

    csv_path = out / "telemetry.csv"
    fieldnames = [
        "telemetry_id", "task_id", "description", "status",
        "tokens_before", "tokens_after", "execution_seconds", "created_at",
    ]
    with csv_path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for row in rows:
            writer.writerow(row)

    (out / "summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )
    _write_report_md(out / "report.md", summary, rows, source_note)
    _write_chart_html(out / "chart.html", rows)
    return {
        "out_dir": str(out),
        "files": ["telemetry.csv", "summary.json", "report.md", "chart.html"],
        "summary": summary,
    }
