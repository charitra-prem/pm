"""Work Alignment Widget - Shows task-to-commit mapping with alerts."""

from rich.panel import Panel
from rich.text import Text
from rich import box
from typing import Any

from . import BaseWidget


class WorkAlignmentWidget(BaseWidget):
    """Widget showing work alignment between Linear issues and GitHub commits."""

    def render(self) -> Panel:
        """Render the work alignment widget."""
        if self.error:
            return self.render_error()

        if not self.data:
            return self.render_loading()

        return self._render_content()

    def _render_content(self) -> Panel:
        """Render the main content."""
        mappings = self.data.get("mappings", [])
        alerts = self.data.get("alerts", [])

        # Calculate stats
        total_mapped = len(mappings)
        high_conf = len([m for m in mappings if m.get("confidence_level") == "high"])
        in_progress = len([m for m in mappings if m.get("progress") == "in_progress"])
        errors = len([a for a in alerts if a.get("severity") == "error"])
        warnings = len([a for a in alerts if a.get("severity") == "warning"])

        # Build content
        content = Text()

        # Header stats
        content.append(f"Mapped: {total_mapped}  ", style="cyan")
        content.append(f"Active: {in_progress}  ", style="yellow")
        content.append(f"High Conf: {high_conf}  ", style="green")
        if errors:
            content.append(f"Errors: {errors}  ", style="red bold")
        if warnings:
            content.append(f"Warnings: {warnings}", style="yellow")
        content.append("\n\n")

        # Critical alerts (first 2)
        critical_alerts = [
            a for a in alerts if a.get("severity") in ["error", "warning"]
        ][:2]
        if critical_alerts:
            for alert in critical_alerts:
                icon = "!" if alert.get("severity") == "error" else "~"
                content.append(
                    f"[{icon}] {alert.get('message', '')}\n",
                    style="red" if alert.get("severity") == "error" else "yellow",
                )
            content.append("\n")

        # Top active work
        active_work = [
            m
            for m in mappings
            if m.get("confidence_level") == "high"
            and m.get("progress") == "in_progress"
        ][:3]

        if active_work:
            content.append("Active Work:\n", style="bold cyan")
            for m in active_work:
                stale_marker = " [STALE]" if m.get("is_stale") else ""
                content.append(
                    f"{m.get('issue_id', 'N/A')}{stale_marker}\n", style="cyan"
                )
                content.append(
                    f"  {m.get('issue_title', 'No title')[:55]}\n", style="white"
                )
                content.append(
                    f"  {m.get('assignee') or 'Unassigned'} | {m.get('commit_count', 0)} commits\n",
                    style="dim",
                )
                content.append("\n")

        # Recently completed
        completed = [m for m in mappings if m.get("progress") == "complete"][:2]
        if completed:
            content.append("Recently Completed:\n", style="bold green")
            for m in completed:
                content.append(
                    f"  {m.get('issue_id', 'N/A')}: {m.get('issue_title', 'No title')[:45]}\n",
                    style="green",
                )

        return Panel(
            content,
            title=self.widget_name,
            border_style="cyan",
            box=box.ROUNDED,
        )
