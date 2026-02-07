#!/usr/bin/env python3
"""Render dashboard to text for display."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from config import load_config, get_enabled_widgets, check_api_config
from data import DataCollectorManager
from agents import SynthesisAgent, WidgetAgent
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text
from rich.layout import Layout
from rich import box


def render_dashboard():
    console = Console()
    config = load_config()
    plan_dir = Path(__file__).parent.parent / "plan" / "v1"

    # Check API status
    api_status = check_api_config(config)

    # Collect data
    collector = DataCollectorManager(config, plan_dir)

    # Initialize agent
    llm_config = config.get("api", {}).get("llm", {})
    agent = SynthesisAgent(
        endpoint=llm_config.get("endpoint", ""),
        model=llm_config.get("model", ""),
        max_tokens=llm_config.get("max_tokens", 1500),
    )
    widget_agent = WidgetAgent(agent)

    # Create layout
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="main"),
        Layout(name="footer", size=3),
    )

    # Header
    header_text = Text()
    header_text.append("Prem App Dashboard", style="bold cyan")
    header_text.append(" | ")
    header_text.append(
        f"Linear: {'✓' if api_status['linear'] else '✗'} ",
        style="green" if api_status["linear"] else "red",
    )
    header_text.append(
        f"GitHub: {'✓' if api_status['github'] else '✗'} ",
        style="green" if api_status["github"] else "red",
    )
    header_text.append(
        f"LLM: {'✓' if api_status['llm'] else '✗'}",
        style="green" if api_status["llm"] else "red",
    )
    layout["header"].update(Panel(header_text, border_style="cyan"))

    # Main content - create grid
    main_layout = Layout()
    main_layout.split_row(
        Layout(name="left", ratio=1),
        Layout(name="right", ratio=1),
    )

    # Left column
    left_content = []

    # Project Health Widget
    local_data = collector.local.collect()
    total_checkboxes = sum(len(f.get("checkboxes", [])) for f in local_data["files"])
    checked = sum(
        sum(1 for c in f.get("checkboxes", []) if c.get("checked"))
        for f in local_data["files"]
    )
    progress = int(checked / total_checkboxes * 100) if total_checkboxes > 0 else 0

    health_table = Table(box=box.ROUNDED, show_header=False, border_style="green")
    health_table.add_column("Metric", style="bold")
    health_table.add_column("Value")
    health_table.add_row(
        "Status",
        "[yellow]Starting[/yellow]" if progress == 0 else "[green]In Progress[/green]",
    )
    health_table.add_row("Progress", f"{progress}% ({checked}/{total_checkboxes})")
    health_table.add_row("Files", str(len(local_data["files"])))
    left_content.append(
        Panel(health_table, title="[bold]Project Health[/bold]", border_style="green")
    )

    # Active Work Widget (Linear)
    if api_status["linear"]:
        linear_data = collector.linear.collect()
        issues = linear_data.get("issues", [])

        work_table = Table(box=box.ROUNDED, show_header=False, border_style="cyan")
        work_table.add_column("Status", width=3)
        work_table.add_column("Task", max_width=35)
        work_table.add_column("Assignee", width=15)

        for issue in issues[:5]:
            state = issue.get("state", "Unknown")
            title = issue.get("title", "No title")[:35]
            assignee = issue.get("assignee", "Unassigned") or "Unassigned"

            if state == "Todo":
                icon = "[cyan]⚡[/cyan]"
            elif state == "In Progress":
                icon = "[yellow]🔄[/yellow]"
            elif state == "Done":
                icon = "[green]✓[/green]"
            else:
                icon = "[white]○[/white]"

            work_table.add_row(icon, title, assignee[:15])

        left_content.append(
            Panel(work_table, title="[bold]Active Work[/bold]", border_style="cyan")
        )

    # Combine left content
    left_layout = Layout()
    left_layout.split_column(*[Layout(content) for content in left_content])
    main_layout["left"].update(left_layout)

    # Right column
    right_content = []

    # GitHub Activity Widget
    if api_status["github"]:
        github_data = collector.github.collect()
        repo_stats = github_data.get("repo_stats", {})

        github_table = Table(box=box.ROUNDED, show_header=False, border_style="magenta")
        github_table.add_column("Repo", style="bold")
        github_table.add_column("PRs", justify="right")
        github_table.add_column("Commits", justify="right")

        for repo, stats in list(repo_stats.items())[:4]:
            repo_name = repo.split("/")[-1][:15]
            github_table.add_row(repo_name, str(stats["pulls"]), str(stats["commits"]))

        right_content.append(
            Panel(
                github_table,
                title="[bold]GitHub Activity[/bold]",
                border_style="magenta",
            )
        )

    # Stakeholders Widget
    if api_status["github"]:
        commits = github_data.get("commits", [])
        authors = {}
        for c in commits:
            author = c.get("author", "Unknown")
            authors[author] = authors.get(author, 0) + 1

        stake_table = Table(box=box.ROUNDED, show_header=False, border_style="blue")
        stake_table.add_column("Team Member", style="bold")
        stake_table.add_column("Activity", width=20)

        for name, count in sorted(authors.items(), key=lambda x: -x[1])[:4]:
            bar = "█" * min(count, 10) + "░" * (10 - min(count, 10))
            stake_table.add_row(name[:20], f"{bar} {count}")

        right_content.append(
            Panel(stake_table, title="[bold]Stakeholders[/bold]", border_style="blue")
        )

    # Combine right content
    right_layout = Layout()
    right_layout.split_column(*[Layout(content) for content in right_content])
    main_layout["right"].update(right_layout)

    layout["main"].update(main_layout)

    # Footer
    footer_text = Text()
    footer_text.append("[r] Refresh  ", style="dim")
    footer_text.append("[a] Auto-refresh  ", style="dim")
    footer_text.append("[1-6] Toggle widgets  ", style="dim")
    footer_text.append("[?] Help  ", style="dim")
    footer_text.append("[q] Quit", style="dim")
    layout["footer"].update(Panel(footer_text, border_style="dim"))

    # Print the layout
    console.print(layout)

    # Cleanup
    collector.close()
    agent.close()


if __name__ == "__main__":
    render_dashboard()
