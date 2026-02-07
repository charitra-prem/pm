"""Prem App Dashboard - Main application with loading screen."""

from textual.app import App, ComposeResult
from textual.containers import Container, Horizontal, Vertical, VerticalScroll, Grid, Center
from textual.widgets import Header, Footer, Static, Label, ProgressBar
from textual.binding import Binding
from textual.timer import Timer
from textual import work
from textual.screen import Screen
from rich.text import Text
from rich.panel import Panel
from pathlib import Path
import asyncio

import sys

from .config import load_config, save_config, toggle_widget, get_enabled_widgets
from .widgets import create_widget, BaseWidget, WIDGET_REGISTRY
from .data import DataCollectorManager
from .agents import SynthesisAgent, WidgetAgent

# Add dashboard root to path for task_mapper_enhanced
sys.path.insert(0, str(Path(__file__).parent.parent))


class LoadingScreen(Screen):
    """Loading screen shown while dashboard initializes."""

    CSS = """
    LoadingScreen {
        align: center middle;
        background: $surface;
    }
    
    #loading-container {
        width: 60;
        height: auto;
        border: solid $primary;
        padding: 1 2;
    }
    
    #loading-title {
        text-align: center;
        text-style: bold;
        color: $primary;
    }
    
    #loading-status {
        text-align: center;
        margin: 1 0;
        color: $text;
    }
    
    #loading-progress {
        width: 100%;
        margin-top: 1;
    }
    """

    def compose(self) -> ComposeResult:
        with Container(id="loading-container"):
            yield Label("Prem App Dashboard", id="loading-title")
            yield Label("Initializing...", id="loading-status")
            yield ProgressBar(total=100, id="loading-progress")

    def update_status(self, message: str, progress: int | None = None) -> None:
        """Update loading status."""
        try:
            self.query_one("#loading-status", Label).update(message)
            if progress is not None:
                self.query_one("#loading-progress", ProgressBar).update(progress=progress)
        except Exception:
            pass


class StatusBar(Static):
    """Status bar showing sync status and controls."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.last_sync = "Never"
        self.auto_refresh = True
        self.syncing = False

    def render(self) -> Text:
        text = Text()
        text.append("Last Sync: ", style="dim")
        text.append(self.last_sync, style="bold")
        text.append(" | ", style="dim")
        text.append("Auto-refresh: ", style="dim")
        text.append(
            "ON" if self.auto_refresh else "OFF",
            style="green bold" if self.auto_refresh else "red bold",
        )
        if self.syncing:
            text.append(" | ", style="dim")
            text.append("Syncing...", style="yellow bold")
        return text

    def set_syncing(self, syncing: bool) -> None:
        self.syncing = syncing
        self.refresh()

    def set_last_sync(self, time_str: str) -> None:
        self.last_sync = time_str
        self.refresh()

    def toggle_auto_refresh(self) -> bool:
        self.auto_refresh = not self.auto_refresh
        self.refresh()
        return self.auto_refresh


class DashboardApp(App):
    """Main dashboard application."""

    CSS = """
    Screen {
        background: $surface;
    }

    #status-bar {
        dock: top;
        height: 1;
        background: $primary-background;
        padding: 0 1;
    }

    #widget-container {
        padding: 1;
    }

    #top-row {
        height: auto;
        min-height: 8;
    }

    .widget {
        height: auto;
        min-height: 8;
    }

    .widget-half {
        width: 1fr;
    }

    #help-panel {
        dock: bottom;
        height: 3;
        background: $primary-background;
        padding: 0 1;
    }
    """

    BINDINGS = [
        Binding("q", "quit", "Quit"),
        Binding("r", "refresh", "Refresh"),
        Binding("a", "toggle_auto", "Auto-refresh"),
        Binding("1", "toggle_widget('project_health')", "Toggle Health"),
        Binding("2", "toggle_widget('active_work')", "Toggle Work"),
        Binding("3", "toggle_widget('deviation_analysis')", "Toggle Deviation"),
        Binding("4", "toggle_widget('stakeholders')", "Toggle Stakeholders"),
        Binding("5", "toggle_widget('github_activity')", "Toggle GitHub"),
        Binding("6", "toggle_widget('decisions_risks')", "Toggle Decisions"),
        Binding("w", "toggle_widget('work_alignment')", "Toggle Work Alignment"),
        Binding("?", "show_help", "Help"),
    ]

    def __init__(self, plan_dir: Path | None = None):
        super().__init__()
        self.config = load_config()
        self.plan_dir = plan_dir or Path(__file__).parent.parent.parent / "plan" / "v1"
        self.widgets: dict[str, BaseWidget] = {}
        self.data_collector: DataCollectorManager | None = None
        self.synthesis_agent: SynthesisAgent | None = None
        self.widget_agent: WidgetAgent | None = None
        self.refresh_timer: Timer | None = None

    def compose(self) -> ComposeResult:
        """Create child widgets."""
        yield Header()
        yield StatusBar(id="status-bar")

        enabled = get_enabled_widgets(self.config)
        wide_ids = {"deviation_analysis", "work_alignment"}

        # Separate half-width and full-width widgets
        half_widgets = []
        full_widgets = []
        for wc in enabled:
            widget = create_widget(wc)
            self.widgets[wc["id"]] = widget
            widget.add_class("widget")
            if wc["id"] in wide_ids:
                full_widgets.append(widget)
            else:
                half_widgets.append(widget)
                widget.add_class("widget-half")

        with VerticalScroll(id="widget-container"):
            # Top row: pair half-width widgets side by side
            for i in range(0, len(half_widgets), 2):
                with Horizontal(id=f"row-{i // 2}"):
                    yield half_widgets[i]
                    if i + 1 < len(half_widgets):
                        yield half_widgets[i + 1]

            # Full-width widgets below
            for widget in full_widgets:
                yield widget

        yield Footer()

    async def on_mount(self) -> None:
        """Initialize on mount with loading screen."""
        # Show loading screen
        loading = LoadingScreen()
        self.push_screen(loading)

        # Initialize in background
        await self._initialize_dashboard(loading)

    async def _initialize_dashboard(self, loading_screen: LoadingScreen) -> None:
        """Initialize dashboard components with progress updates."""
        try:
            # Step 1: Load configuration
            loading_screen.update_status("Loading configuration...", progress=10)
            await asyncio.sleep(0.1)

            # Step 2: Initialize data collectors
            loading_screen.update_status("Connecting to Linear API...", progress=25)
            self.data_collector = DataCollectorManager(self.config, self.plan_dir)
            await asyncio.sleep(0.1)

            # Step 3: Initialize LLM agent
            loading_screen.update_status("Initializing AI agent...", progress=40)
            llm_config = self.config.get("api", {}).get("llm", {})
            self.synthesis_agent = SynthesisAgent(
                endpoint=llm_config.get("endpoint", ""),
                model=llm_config.get("model", ""),
                max_tokens=llm_config.get("max_tokens", 1000),
            )
            self.widget_agent = WidgetAgent(self.synthesis_agent)
            await asyncio.sleep(0.1)

            # Step 4: Set title
            loading_screen.update_status("Setting up dashboard...", progress=60)
            self.title = self.config.get("dashboard", {}).get(
                "title", "Prem App Dashboard"
            )
            await asyncio.sleep(0.1)

            # Step 5: Initial data fetch
            loading_screen.update_status("Fetching project data...", progress=75)
            await self._refresh_all_widgets_async()
            await asyncio.sleep(0.1)

            # Step 6: Start auto-refresh timer
            loading_screen.update_status("Starting auto-refresh...", progress=90)
            refresh_interval = self.config.get("dashboard", {}).get(
                "refresh_interval", 300
            )
            self.refresh_timer = self.set_interval(
                refresh_interval, self.auto_refresh_widgets
            )
            await asyncio.sleep(0.1)

            # Complete
            loading_screen.update_status("Ready!", progress=100)
            await asyncio.sleep(0.3)

            # Pop loading screen
            self.pop_screen()

        except Exception as e:
            loading_screen.update_status(f"Error: {e}", progress=100)
            await asyncio.sleep(2)
            self.pop_screen()
            self.notify(f"Initialization error: {e}", severity="error")

    @work(exclusive=True)
    async def refresh_all_widgets(self) -> None:
        """Refresh all widgets with new data."""
        await self._refresh_all_widgets_async()

    async def _refresh_all_widgets_async(self) -> None:
        """Async implementation of widget refresh."""
        status_bar = self.query_one("#status-bar", StatusBar)
        status_bar.set_syncing(True)

        try:
            for widget_id, widget in self.widgets.items():
                widget_config = next(
                    (w for w in self.config.get("widgets", []) if w["id"] == widget_id),
                    {},
                )

                # Collect data for this widget
                raw_data = self.data_collector.collect_for_widget(widget_config)

                # Use agent if widget requires synthesis
                if widget_config.get("agent_synthesis", False):
                    data = self.widget_agent.generate_widget_content(
                        widget_config, raw_data
                    )
                else:
                    # Transform raw data for non-agent widgets
                    data = self._transform_raw_data(widget_id, raw_data)

                # Update widget
                widget.update_data(data)

            # Update status
            from datetime import datetime

            status_bar.set_last_sync(datetime.now().strftime("%H:%M:%S"))

        except Exception as e:
            self.notify(f"Error refreshing: {e}", severity="error")
        finally:
            status_bar.set_syncing(False)

    def _transform_raw_data(self, widget_id: str, raw_data: dict) -> dict:
        """Transform raw data for non-agent widgets."""
        if widget_id == "project_health":
            local = raw_data.get("local", {})
            files = local.get("files", [])

            # Count checkboxes across all files
            total = 0
            checked = 0
            for f in files:
                for cb in f.get("checkboxes", []):
                    total += 1
                    if cb.get("checked"):
                        checked += 1

            progress = int(checked / total * 100) if total > 0 else 0

            return {
                "overall_status": "healthy"
                if progress > 50
                else "at_risk"
                if progress > 25
                else "critical",
                "progress_percent": progress,
                "velocity_current": checked,
                "velocity_target": total,
                "trend": "stable",
                "summary": f"{checked}/{total} items completed across {len(files)} files",
            }

        elif widget_id == "active_work":
            linear = raw_data.get("linear", {})
            issues = linear.get("issues", [])

            in_progress = [
                {"title": i["title"], "assignee": i.get("assignee", "Unassigned")}
                for i in issues
                if i.get("state_type") == "started"
            ]

            return {
                "in_progress": in_progress[:5],
                "blocked": [],
                "review": [],
            }

        elif widget_id == "github_activity":
            github = raw_data.get("github", {})

            return {
                "commits_7d": len(github.get("commits", [])),
                "prs_open": len(github.get("pulls", [])),
                "prs_merged_7d": 0,
                "issues_closed_7d": 0,
                "branch_health": {"main": "passing"},
            }

        elif widget_id == "stakeholders":
            github = raw_data.get("github", {})
            commits = github.get("commits", [])

            # Group by author
            authors = {}
            for c in commits:
                author = c.get("author", "Unknown")
                authors[author] = authors.get(author, 0) + 1

            team = [
                {"name": name, "load_percent": min(count * 10, 100)}
                for name, count in sorted(authors.items(), key=lambda x: -x[1])[:4]
            ]

            return {"team": team, "external": []}

        elif widget_id == "work_alignment":
            try:
                from task_mapper_enhanced import EnhancedTaskCommitMapper

                api_config = self.config.get("api", {})
                linear_key = api_config.get("linear", {}).get("api_key", "")
                github_token = api_config.get("github", {}).get("token", "")

                mapper = EnhancedTaskCommitMapper(linear_key, github_token)
                issues = mapper.fetch_linear_issues()
                prs = mapper.fetch_github_prs(days=30)
                commits = mapper.fetch_github_commits(days=30)
                mappings = mapper.map_work(issues, prs, commits)

                mapped_ids = {m["issue_id"] for m in mappings}
                unmapped = [i for i in issues if i["identifier"] not in mapped_ids]
                alerts = mapper.generate_alerts(mappings, unmapped)

                return {"mappings": mappings, "alerts": alerts}
            except Exception as e:
                return {"error": f"Work alignment: {e}"}

        return raw_data

    async def auto_refresh_widgets(self) -> None:
        """Auto-refresh if enabled."""
        status_bar = self.query_one("#status-bar", StatusBar)
        if status_bar.auto_refresh:
            await self._refresh_all_widgets_async()

    def action_refresh(self) -> None:
        """Manual refresh action."""
        self.refresh_all_widgets()
        self.notify("Refreshing...")

    def action_toggle_auto(self) -> None:
        """Toggle auto-refresh."""
        status_bar = self.query_one("#status-bar", StatusBar)
        enabled = status_bar.toggle_auto_refresh()
        self.notify(f"Auto-refresh {'enabled' if enabled else 'disabled'}")

    def action_toggle_widget(self, widget_id: str) -> None:
        """Toggle a widget's visibility."""
        self.config = toggle_widget(self.config, widget_id)
        save_config(self.config)
        self.notify(f"Toggled {widget_id}")
        # Note: Would need to rebuild UI for full effect

    def action_show_help(self) -> None:
        """Show help."""
        self.notify(
            "Keys: [r] Refresh | [a] Auto-refresh | [1-6,w] Toggle widgets | [q] Quit",
            timeout=5,
        )

    async def on_unmount(self) -> None:
        """Cleanup on unmount."""
        if self.refresh_timer:
            self.refresh_timer.stop()
        if self.data_collector:
            self.data_collector.close()
        if self.synthesis_agent:
            self.synthesis_agent.close()


def main():
    """Entry point."""
    import sys

    # Allow passing plan directory as argument
    plan_dir = None
    if len(sys.argv) > 1:
        plan_dir = Path(sys.argv[1])

    app = DashboardApp(plan_dir=plan_dir)
    app.run()


if __name__ == "__main__":
    main()
