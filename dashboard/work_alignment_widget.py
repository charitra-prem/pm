#!/usr/bin/env python3
"""Work Alignment Widget - Shows task-to-commit mapping with alerts

Replaces GitHub Activity + Stakeholders widgets with a unified view
of planned work vs actual development activity.
"""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from task_mapper_enhanced import EnhancedTaskCommitMapper
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich import box


def create_work_alignment_widget():
    """Create the work alignment widget display."""
    console = Console()

    # Initialize mapper
    mapper = EnhancedTaskCommitMapper(
        linear_key=os.environ.get("LINEAR_API_KEY", ""),
        github_token=os.environ.get("GITHUB_TOKEN", ""),
    )

    print("Loading data...")
    issues = mapper.fetch_linear_issues()
    prs = mapper.fetch_github_prs(days=30)
    commits = mapper.fetch_github_commits(days=30)

    mappings = mapper.map_work(issues, prs, commits)
    mapped_ids = {m["issue_id"] for m in mappings}
    unmapped = [i for i in issues if i["identifier"] not in mapped_ids]
    alerts = mapper.generate_alerts(mappings, unmapped)

    # Create widget content
    widget_content = []

    # Header stats
    high_conf = len([m for m in mappings if m["confidence_level"] == "high"])
    in_progress = len([m for m in mappings if m["progress"] == "in_progress"])
    errors = len([a for a in alerts if a["severity"] == "error"])
    warnings = len([a for a in alerts if a["severity"] == "warning"])

    stats_text = Text()
    stats_text.append(f"Mapped: {len(mappings)}  ", style="cyan")
    stats_text.append(f"Active: {in_progress}  ", style="yellow")
    stats_text.append(f"High Conf: {high_conf}  ", style="green")
    if errors:
        stats_text.append(f"Errors: {errors}  ", style="red bold")
    if warnings:
        stats_text.append(f"Warnings: {warnings}", style="yellow")

    widget_content.append(stats_text)
    widget_content.append(Text())

    # Critical alerts (first 3)
    critical_alerts = [a for a in alerts if a["severity"] in ["error", "warning"]][:3]
    if critical_alerts:
        for alert in critical_alerts:
            icon = "🔴" if alert["severity"] == "error" else "🟡"
            alert_text = Text(
                f"{icon} {alert['message']}",
                style="red" if alert["severity"] == "error" else "yellow",
            )
            widget_content.append(alert_text)
        widget_content.append(Text())

    # Top active work (high confidence, in progress)
    active_work = [
        m
        for m in mappings
        if m["confidence_level"] == "high" and m["progress"] == "in_progress"
    ][:4]

    if active_work:
        for m in active_work:
            # Issue line
            issue_text = Text()
            stale_marker = " ⚠️" if m["is_stale"] else ""
            issue_text.append(f"{m['issue_id']}{stale_marker}\n", style="bold cyan")
            issue_text.append(f"{m['issue_title'][:55]}\n", style="white")

            # Details
            details = f"  {m['assignee'] or 'Unassigned'} | {m['commit_count']} commits | Score: {int(m['confidence_score'])}"
            issue_text.append(details, style="dim")

            widget_content.append(issue_text)
            widget_content.append(Text())

    # Recently completed
    completed = [m for m in mappings if m["progress"] == "complete"][:2]
    if completed:
        widget_content.append(Text("Recently Completed:", style="bold green"))
        for m in completed:
            done_text = Text(
                f"✓ {m['issue_id']}: {m['issue_title'][:45]}", style="green"
            )
            widget_content.append(done_text)

    # Join all content
    full_content = Text("\n").join(widget_content)

    # Create panel
    panel = Panel(
        full_content,
        title="[bold]Work Alignment[/bold]",
        border_style="cyan",
        box=box.ROUNDED,
    )

    console.print(panel)

    return {
        "mappings": mappings,
        "alerts": alerts,
        "unmapped": unmapped,
    }


if __name__ == "__main__":
    create_work_alignment_widget()
