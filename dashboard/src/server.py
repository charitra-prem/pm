"""Prem App Dashboard - Flask web server."""

import sys
import threading
import time
from datetime import datetime
from pathlib import Path

from flask import Flask, jsonify, render_template, request

from .config import load_config, save_config, toggle_widget, get_enabled_widgets
from .data import DataCollectorManager
from .agents import SynthesisAgent, WidgetAgent

# Add dashboard root to path for task_mapper_enhanced
sys.path.insert(0, str(Path(__file__).parent.parent))

app = Flask(__name__)

# Global state
_state = {
    "config": None,
    "data_collector": None,
    "widget_agent": None,
    "synthesis_agent": None,
    "widget_data": {},       # widget_id -> {data, last_sync, syncing, error}
}

# Lock per widget to prevent concurrent refreshes of the same widget
_widget_locks = {}


def _get_lock(widget_id: str) -> threading.Lock:
    if widget_id not in _widget_locks:
        _widget_locks[widget_id] = threading.Lock()
    return _widget_locks[widget_id]


def _init():
    """Initialize data collectors and agents."""
    config = load_config()
    plan_dir = Path(__file__).parent.parent.parent / "plan" / "v1"

    data_collector = DataCollectorManager(config, plan_dir)

    llm_config = config.get("api", {}).get("llm", {})
    synthesis_agent = SynthesisAgent(
        endpoint=llm_config.get("endpoint", ""),
        model=llm_config.get("model", ""),
        max_tokens=llm_config.get("max_tokens", 4096),
    )
    widget_agent = WidgetAgent(synthesis_agent)

    _state["config"] = config
    _state["data_collector"] = data_collector
    _state["synthesis_agent"] = synthesis_agent
    _state["widget_agent"] = widget_agent

    # Initialize per-widget state
    for wc in config.get("widgets", []):
        wid = wc["id"]
        _state["widget_data"][wid] = {
            "data": {},
            "last_sync": None,
            "syncing": False,
            "error": None,
        }


def _transform_raw_data(widget_id: str, raw_data: dict) -> dict:
    """Transform raw data for non-agent widgets."""
    if widget_id == "project_health":
        local = raw_data.get("local", {})
        files = local.get("files", [])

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

        authors = {}
        for c in commits:
            author = c.get("author", "Unknown")
            authors[author] = authors.get(author, 0) + 1

        team = [
            {"name": name, "load_percent": min(count * 10, 100)}
            for name, count in sorted(authors.items(), key=lambda x: -x[1])[:4]
        ]

        return {"team": team, "external": []}

    elif widget_id == "deviation_analysis":
        linear = raw_data.get("linear", {})
        local = raw_data.get("local", {})
        issues = linear.get("issues", [])

        in_progress = [i for i in issues if i.get("state_type") == "started"]
        overdue = [i for i in in_progress if i.get("due_date") and i["due_date"] < datetime.now().strftime("%Y-%m-%d")]

        files = local.get("files", [])
        total_cb = sum(len(f.get("checkboxes", [])) for f in files)
        checked_cb = sum(1 for f in files for cb in f.get("checkboxes", []) if cb.get("checked"))
        progress = int(checked_cb / total_cb * 100) if total_cb > 0 else 0

        # Sprint timeline from project
        timeline = _fetch_project_timeline()
        elapsed_pct = timeline.get("percent_elapsed", 0)
        sprint_progress = {}
        if timeline:
            sprint_progress["sprint_name"] = timeline.get("sprint_name")
            sprint_progress["elapsed_pct"] = elapsed_pct
            sprint_progress["remaining_days"] = timeline.get("remaining_days")
            sprint_progress["total_days"] = timeline.get("total_days")
            sprint_progress["elapsed_days"] = timeline.get("elapsed_days")

        # Adjust status assessment based on sprint timeline
        # Early sprint (< 30% elapsed): be lenient
        if elapsed_pct < 30:
            if len(overdue) >= 3:
                status = "at_risk"
            else:
                status = "on_track"
        else:
            if len(overdue) >= 3 or (progress < 20 and elapsed_pct > 50):
                status = "off_track"
            elif len(overdue) >= 1 or progress < elapsed_pct * 0.5:
                status = "at_risk"
            else:
                status = "on_track"

        deviations = []
        if overdue:
            deviations.append({
                "area": "Timeline",
                "expected": "On schedule",
                "actual": f"{len(overdue)} overdue items",
                "impact": f"{len(overdue)} tasks past due date",
            })

        # Only flag WIP concentration as deviation if sprint is past early phase
        if elapsed_pct > 30:
            stale = [i for i in in_progress if i.get("priority", 0) >= 2]
            if stale:
                deviations.append({
                    "area": "High-Priority Work",
                    "expected": "Progressing",
                    "actual": f"{len(stale)} high-priority items in progress",
                    "impact": "Potential bottleneck on critical path",
                })

            if progress < elapsed_pct * 0.5 and total_cb > 0:
                deviations.append({
                    "area": "Plan Completion",
                    "expected": f"~{int(elapsed_pct * 0.5)}% by now",
                    "actual": f"{progress}% complete ({checked_cb}/{total_cb})",
                    "impact": "Sprint scope may not be fully delivered",
                })

        root_causes = []
        if overdue:
            root_causes.append(f"{len(overdue)} tasks overdue — possible underestimation or blockers")
        if len(in_progress) > 5:
            root_causes.append(f"{len(in_progress)} items in progress — too much WIP")
        if not root_causes and not deviations:
            root_causes.append("No significant issues detected at this point in the sprint")

        recommendations = []
        if overdue:
            recommendations.append("Review overdue items and update due dates or re-prioritize")
        if len(in_progress) > 5:
            recommendations.append("Reduce work-in-progress — focus on finishing before starting new work")
        if elapsed_pct > 50 and progress < 30:
            recommendations.append("Consider descoping lower-priority items to hit sprint goals")
        if not recommendations:
            recommendations.append("Continue current pace — sprint is on track")

        summary = f"{len(in_progress)} active, {len(overdue)} overdue, {progress}% plan complete"
        if sprint_progress.get("remaining_days") is not None:
            summary += f", {sprint_progress['remaining_days']} days left"

        return {
            "status": status,
            "sprint_progress": sprint_progress,
            "deviations": deviations,
            "root_causes": root_causes,
            "recommendations": recommendations,
            "summary": summary,
        }

    elif widget_id == "work_alignment":
        try:
            from task_mapper_enhanced import EnhancedTaskCommitMapper

            api_config = _state["config"].get("api", {})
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


def _fetch_project_timeline() -> dict:
    """Get sprint timeline from config."""
    config = _state["config"]
    sprint = config.get("sprint", {})
    start = sprint.get("start_date", "")
    end = sprint.get("end_date", "")
    name = sprint.get("name", "Sprint")

    if not start or not end:
        return {}

    try:
        start_dt = datetime.strptime(start, "%Y-%m-%d")
        end_dt = datetime.strptime(end, "%Y-%m-%d")
        now = datetime.now()
        total_days = (end_dt - start_dt).days or 1
        elapsed_days = (now - start_dt).days
        remaining_days = (end_dt - now).days

        return {
            "sprint_name": name,
            "start_date": start,
            "end_date": end,
            "total_days": total_days,
            "elapsed_days": elapsed_days,
            "remaining_days": remaining_days,
            "percent_elapsed": round(elapsed_days / total_days * 100, 1),
            "today": now.strftime("%Y-%m-%d"),
        }
    except ValueError:
        return {}


def _enrich_for_llm(widget_id: str, raw_data: dict) -> dict:
    """Pre-compute real metrics and add them to raw data so the LLM has concrete numbers."""
    if widget_id == "deviation_analysis":
        linear = raw_data.get("linear", {})
        local = raw_data.get("local", {})
        issues = linear.get("issues", [])

        in_progress = [i for i in issues if i.get("state_type") == "started"]
        not_started = [i for i in issues if i.get("state_type") == "unstarted"]
        today = datetime.now().strftime("%Y-%m-%d")
        overdue = [i for i in in_progress if i.get("due_date") and i["due_date"] < today]

        files = local.get("files", [])
        total_cb = sum(len(f.get("checkboxes", [])) for f in files)
        checked_cb = sum(1 for f in files for cb in f.get("checkboxes", []) if cb.get("checked"))

        sprint_timeline = _fetch_project_timeline()

        return {
            "sprint_timeline": sprint_timeline,
            "sprint_metrics": {
                "total_issues": len(issues),
                "in_progress": len(in_progress),
                "not_started": len(not_started),
                "overdue_count": len(overdue),
                "overdue_items": [{"title": i["title"], "assignee": i.get("assignee"), "due_date": i.get("due_date")} for i in overdue],
                "in_progress_items": [{"title": i["title"], "assignee": i.get("assignee"), "priority": i.get("priority")} for i in in_progress],
                "plan_checkboxes_total": total_cb,
                "plan_checkboxes_done": checked_cb,
                "plan_completion_pct": int(checked_cb / total_cb * 100) if total_cb > 0 else 0,
            },
            "linear_issues": [{"title": i["title"], "state": i.get("state"), "assignee": i.get("assignee"), "due_date": i.get("due_date"), "priority": i.get("priority")} for i in issues[:20]],
        }

    return raw_data


def _refresh_widget(widget_id: str):
    """Refresh a single widget. Thread-safe."""
    lock = _get_lock(widget_id)
    if not lock.acquire(blocking=False):
        # Already refreshing this widget
        return

    try:
        config = _state["config"]
        wc = next((w for w in config.get("widgets", []) if w["id"] == widget_id), None)
        if not wc:
            return

        ws = _state["widget_data"].setdefault(widget_id, {"data": {}, "last_sync": None, "syncing": False, "error": None})
        ws["syncing"] = True
        ws["error"] = None

        raw_data = _state["data_collector"].collect_for_widget(wc)

        if wc.get("agent_synthesis", False):
            enriched = _enrich_for_llm(widget_id, raw_data)
            data = _state["widget_agent"].generate_widget_content(wc, enriched)
            if data.get("error") or data.get("parse_error"):
                # LLM failed — use local transform as fallback
                ws["error"] = data.get("error", "LLM parse error")
                data = _transform_raw_data(widget_id, raw_data)
        else:
            data = _transform_raw_data(widget_id, raw_data)

        ws["data"] = data
        ws["last_sync"] = datetime.now().strftime("%H:%M:%S")

    except Exception as e:
        ws = _state["widget_data"].setdefault(widget_id, {"data": {}, "last_sync": None, "syncing": False, "error": None})
        ws["error"] = str(e)
        print(f"Error refreshing {widget_id}: {e}")
    finally:
        _state["widget_data"].setdefault(widget_id, {})["syncing"] = False
        lock.release()


def _refresh_all_parallel():
    """Refresh all enabled widgets in parallel threads."""
    config = _state["config"]
    enabled = [wc for wc in config.get("widgets", []) if wc.get("enabled", True)]

    threads = []
    for wc in enabled:
        t = threading.Thread(target=_refresh_widget, args=(wc["id"],), daemon=True)
        threads.append(t)
        t.start()

    for t in threads:
        t.join()


def _background_refresh():
    """Background thread for auto-refresh of all enabled widgets."""
    interval = _state["config"].get("dashboard", {}).get("refresh_interval", 300)
    while True:
        time.sleep(interval)
        try:
            _refresh_all_parallel()
        except Exception as e:
            print(f"Background refresh error: {e}")


# --- Routes ---

@app.route("/")
def index():
    """Serve the dashboard page."""
    config = _state["config"]
    title = config.get("dashboard", {}).get("title", "Prem App Dashboard")
    return render_template("dashboard.html", title=title)


@app.route("/api/widgets")
def api_widgets():
    """Return all widget data as JSON."""
    config = _state["config"]
    widgets = []

    for wc in config.get("widgets", []):
        widget_id = wc["id"]
        ws = _state["widget_data"].get(widget_id, {})
        widgets.append({
            "id": widget_id,
            "name": wc.get("name", widget_id),
            "enabled": wc.get("enabled", True),
            "data": ws.get("data", {}),
            "last_sync": ws.get("last_sync"),
            "syncing": ws.get("syncing", False),
            "error": ws.get("error"),
        })

    return jsonify({"widgets": widgets})


@app.route("/api/refresh", methods=["POST"])
def api_refresh():
    """Refresh all enabled widgets in parallel."""
    _refresh_all_parallel()
    return api_widgets()


@app.route("/api/refresh/<widget_id>", methods=["POST"])
def api_refresh_widget(widget_id):
    """Refresh a single widget."""
    config = _state["config"]
    wc = next((w for w in config.get("widgets", []) if w["id"] == widget_id), None)
    if not wc:
        return jsonify({"error": f"Unknown widget: {widget_id}"}), 404

    # Run in background thread so the response returns immediately with syncing=True
    _state["widget_data"].setdefault(widget_id, {"data": {}, "last_sync": None, "syncing": False, "error": None})["syncing"] = True
    t = threading.Thread(target=_refresh_widget, args=(widget_id,), daemon=True)
    t.start()
    t.join()  # Wait for this single widget

    ws = _state["widget_data"].get(widget_id, {})
    return jsonify({
        "id": widget_id,
        "name": wc.get("name", widget_id),
        "enabled": wc.get("enabled", True),
        "data": ws.get("data", {}),
        "last_sync": ws.get("last_sync"),
        "syncing": ws.get("syncing", False),
        "error": ws.get("error"),
    })


@app.route("/api/toggle/<widget_id>", methods=["POST"])
def api_toggle(widget_id):
    """Toggle widget enabled state."""
    config = toggle_widget(_state["config"], widget_id)
    save_config(config)
    _state["config"] = config

    wc = next((w for w in config.get("widgets", []) if w["id"] == widget_id), None)
    enabled = wc.get("enabled", True) if wc else False
    return jsonify({"id": widget_id, "enabled": enabled})


def main():
    """Entry point."""
    print("Initializing dashboard...")
    _init()

    # Start serving immediately — don't block on data fetch
    # Kick off initial refresh in background
    t = threading.Thread(target=_refresh_all_parallel, daemon=True)
    t.start()

    # Start background auto-refresh thread
    bg = threading.Thread(target=_background_refresh, daemon=True)
    bg.start()

    title = _state["config"].get("dashboard", {}).get("title", "Prem App Dashboard")
    print(f"\n  {title}")
    print("  http://localhost:5001\n")

    app.run(host="0.0.0.0", port=5001, debug=True, use_reloader=True)


if __name__ == "__main__":
    main()
