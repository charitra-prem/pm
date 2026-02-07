"""Prem App Dashboard - Widget components."""

from textual.widgets import Static
from textual.containers import Container
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, BarColumn, TextColumn
from rich.text import Text
from typing import Any


class BaseWidget(Static):
    """Base class for dashboard widgets."""

    def __init__(self, widget_config: dict[str, Any], **kwargs):
        super().__init__(**kwargs)
        self.widget_config = widget_config
        self.widget_id = widget_config.get("id", "unknown")
        self.widget_name = widget_config.get("name", "Widget")
        self.data: dict[str, Any] = {}
        self.error: str | None = None

    def update_data(self, data: dict[str, Any]) -> None:
        """Update widget with new data."""
        if "error" in data:
            self.error = data["error"]
        else:
            self.error = None
            self.data = data
        self.refresh()

    def render_error(self) -> Panel:
        """Render error state."""
        return Panel(
            Text(f"Error: {self.error}", style="red"),
            title=self.widget_name,
            border_style="red",
        )

    def render_loading(self) -> Panel:
        """Render loading state."""
        return Panel(
            Text("Loading...", style="dim"),
            title=self.widget_name,
            border_style="dim",
        )


class ProjectHealthWidget(BaseWidget):
    """Widget showing project health metrics."""

    def render(self) -> Panel:
        if self.error:
            return self.render_error()
        if not self.data:
            return self.render_loading()

        content = Text()

        # Overall status
        status = self.data.get("overall_status", "unknown")
        status_color = {"healthy": "green", "at_risk": "yellow", "critical": "red"}.get(
            status, "white"
        )
        content.append(f"Status: ", style="bold")
        content.append(f"{status.upper()}\n", style=f"bold {status_color}")

        # Progress bar
        progress = self.data.get("progress_percent", 0)
        bar = "█" * int(progress / 10) + "░" * (10 - int(progress / 10))
        content.append(f"Progress: {bar} {progress}%\n")

        # Velocity
        velocity_current = self.data.get("velocity_current", 0)
        velocity_target = self.data.get("velocity_target", 0)
        trend = self.data.get("trend", "stable")
        trend_symbol = {"up": "↑", "down": "↓", "stable": "→"}.get(trend, "→")
        content.append(
            f"Velocity: {velocity_current}/{velocity_target} pts {trend_symbol}\n"
        )

        # Summary
        summary = self.data.get("summary", "")
        if summary:
            content.append(f"\n{summary}", style="dim")

        return Panel(
            content,
            title=self.widget_name,
            border_style="green" if status == "healthy" else "yellow",
        )


class ActiveWorkWidget(BaseWidget):
    """Widget showing active work items."""

    def render(self) -> Panel:
        if self.error:
            return self.render_error()
        if not self.data:
            return self.render_loading()

        content = Text()

        # In Progress
        in_progress = self.data.get("in_progress", [])
        if in_progress:
            content.append("IN PROGRESS\n", style="bold cyan")
            for item in in_progress[:3]:
                title = item.get("title", "Unknown")[:30]
                assignee = item.get("assignee", "?")
                content.append(f"  ⚡ {title}\n", style="white")
                content.append(f"     @{assignee}\n", style="dim")

        # Blocked
        blocked = self.data.get("blocked", [])
        if blocked:
            content.append("\nBLOCKED\n", style="bold red")
            for item in blocked[:2]:
                title = item.get("title", "Unknown")[:30]
                blocker = item.get("blocker", "Unknown")
                content.append(f"  🚫 {title}\n", style="red")
                content.append(f"     {blocker}\n", style="dim red")

        # Review
        review = self.data.get("review", [])
        if review:
            content.append("\nREVIEW\n", style="bold yellow")
            for item in review[:2]:
                title = item.get("title", "Unknown")[:30]
                content.append(f"  🔄 {title}\n", style="yellow")

        return Panel(content, title=self.widget_name, border_style="cyan")


class DeviationAnalysisWidget(BaseWidget):
    """Widget showing deviation analysis from LLM."""

    def render(self) -> Panel:
        if self.error:
            return self.render_error()
        if not self.data:
            return self.render_loading()

        content = Text()

        # Status
        status = self.data.get("status", "unknown")
        status_color = {
            "on_track": "green",
            "at_risk": "yellow",
            "off_track": "red",
        }.get(status, "white")
        status_emoji = {"on_track": "✅", "at_risk": "⚠️", "off_track": "🚨"}.get(
            status, "❓"
        )
        content.append(
            f"{status_emoji} {status.upper().replace('_', ' ')}\n\n",
            style=f"bold {status_color}",
        )

        # Deviations
        deviations = self.data.get("deviations", [])
        if deviations:
            content.append("Deviations:\n", style="bold")
            for dev in deviations[:3]:
                area = dev.get("area", "Unknown")
                impact = dev.get("impact", "")
                content.append(f"  • {area}: ", style="white")
                content.append(f"{impact}\n", style="dim")

        # Root causes
        root_causes = self.data.get("root_causes", [])
        if root_causes:
            content.append("\nRoot Causes:\n", style="bold")
            for cause in root_causes[:3]:
                content.append(f"  • {cause}\n", style="yellow")

        # Recommendations
        recommendations = self.data.get("recommendations", [])
        if recommendations:
            content.append("\nRecommendations:\n", style="bold")
            for i, rec in enumerate(recommendations[:3], 1):
                content.append(f"  {i}. {rec}\n", style="green")

        return Panel(content, title=self.widget_name, border_style=status_color)


class StakeholdersWidget(BaseWidget):
    """Widget showing stakeholder activity."""

    def render(self) -> Panel:
        if self.error:
            return self.render_error()
        if not self.data:
            return self.render_loading()

        content = Text()

        # Team
        team = self.data.get("team", [])
        if team:
            content.append("TEAM\n", style="bold")
            for member in team[:4]:
                name = member.get("name", "Unknown")
                load = member.get("load_percent", 0)
                bar = "█" * int(load / 10) + "░" * (10 - int(load / 10))
                load_color = "red" if load > 80 else "yellow" if load > 60 else "green"
                content.append(f"  👤 {name[:15]:<15} ", style="white")
                content.append(f"{bar} {load}%\n", style=load_color)

        # External
        external = self.data.get("external", [])
        if external:
            content.append("\nEXTERNAL\n", style="bold")
            for ext in external[:2]:
                name = ext.get("name", "Unknown")
                last_contact = ext.get("last_contact", "?")
                content.append(f"  👤 {name}\n", style="white")
                content.append(f"     Last: {last_contact}\n", style="dim")

        return Panel(content, title=self.widget_name, border_style="blue")


class GitHubActivityWidget(BaseWidget):
    """Widget showing GitHub activity."""

    def render(self) -> Panel:
        if self.error:
            return self.render_error()
        if not self.data:
            return self.render_loading()

        content = Text()

        # Stats
        commits = self.data.get("commits_7d", 0)
        prs_open = self.data.get("prs_open", 0)
        prs_merged = self.data.get("prs_merged_7d", 0)
        issues_closed = self.data.get("issues_closed_7d", 0)

        content.append("LAST 7 DAYS\n", style="bold")
        content.append(f"  📊 {commits} commits\n")
        content.append(f"  🔄 {prs_open} PRs open\n")
        content.append(f"  ✅ {prs_merged} PRs merged\n")
        content.append(f"  🐛 {issues_closed} issues closed\n")

        # Branch health
        branch_health = self.data.get("branch_health", {})
        if branch_health:
            content.append("\nBRANCH HEALTH\n", style="bold")
            for branch, status in list(branch_health.items())[:3]:
                status_icon = "✅" if status == "passing" else "❌"
                content.append(f"  {status_icon} {branch}: {status}\n")

        return Panel(content, title=self.widget_name, border_style="magenta")


class DecisionsRisksWidget(BaseWidget):
    """Widget showing pending decisions and active risks."""

    def render(self) -> Panel:
        if self.error:
            return self.render_error()
        if not self.data:
            return self.render_loading()

        content = Text()

        # Pending decisions
        decisions = self.data.get("pending_decisions", [])
        if decisions:
            content.append("PENDING DECISIONS\n", style="bold")
            for dec in decisions[:3]:
                title = dec.get("title", "Unknown")[:35]
                blocking = dec.get("blocking_count", 0)
                content.append(f"  ❓ {title}\n", style="white")
                if blocking > 0:
                    content.append(
                        f"     Blocking: {blocking} items\n", style="red dim"
                    )

        # Active risks
        risks = self.data.get("active_risks", [])
        if risks:
            content.append("\nACTIVE RISKS\n", style="bold")
            for risk in risks[:3]:
                title = risk.get("title", "Unknown")[:35]
                severity = risk.get("severity", "medium")
                color = {"high": "red", "medium": "yellow", "low": "green"}.get(
                    severity, "white"
                )
                icon = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(severity, "⚪")
                content.append(f"  {icon} {title}\n", style=color)

        return Panel(content, title=self.widget_name, border_style="yellow")


from .work_alignment import WorkAlignmentWidget

# Widget registry
WIDGET_REGISTRY: dict[str, type[BaseWidget]] = {
    "project_health": ProjectHealthWidget,
    "active_work": ActiveWorkWidget,
    "deviation_analysis": DeviationAnalysisWidget,
    "stakeholders": StakeholdersWidget,
    "github_activity": GitHubActivityWidget,
    "decisions_risks": DecisionsRisksWidget,
    "work_alignment": WorkAlignmentWidget,
}


def create_widget(widget_config: dict[str, Any]) -> BaseWidget:
    """Create a widget instance from config."""
    widget_id = widget_config.get("id", "unknown")
    widget_class = WIDGET_REGISTRY.get(widget_id, BaseWidget)
    return widget_class(widget_config, id=widget_id)
