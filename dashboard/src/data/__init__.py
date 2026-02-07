"""Prem App Dashboard - Data collectors."""

import httpx
from pathlib import Path
from typing import Any
import re
from datetime import datetime


class LocalDataCollector:
    """Collect data from local markdown files."""

    def __init__(self, plan_dir: Path):
        self.plan_dir = plan_dir

    def collect(self) -> dict[str, Any]:
        """Collect data from local plan files."""
        data = {
            "files": [],
            "features": [],
            "roadmap": [],
            "decisions": [],
            "last_updated": None,
        }

        if not self.plan_dir.exists():
            return data

        # Scan all markdown files
        for md_file in self.plan_dir.glob("**/*.md"):
            file_data = self._parse_file(md_file)
            data["files"].append(file_data)

            # Extract specific content based on filename
            if "feature" in md_file.name.lower():
                data["features"].extend(file_data.get("tables", []))
            elif "roadmap" in md_file.name.lower():
                data["roadmap"].extend(file_data.get("checkboxes", []))
            elif md_file.parent.name == "decisions":
                data["decisions"].append(file_data)

        data["last_updated"] = datetime.now().isoformat()
        return data

    def _parse_file(self, file_path: Path) -> dict[str, Any]:
        """Parse a markdown file for useful data."""
        content = file_path.read_text()

        return {
            "name": file_path.name,
            "path": str(file_path.relative_to(self.plan_dir)),
            "checkboxes": self._extract_checkboxes(content),
            "tables": self._extract_tables(content),
            "headers": self._extract_headers(content),
            "modified": datetime.fromtimestamp(file_path.stat().st_mtime).isoformat(),
        }

    def _extract_checkboxes(self, content: str) -> list[dict[str, Any]]:
        """Extract checkbox items from markdown."""
        checkboxes = []
        for match in re.finditer(r"- \[([ xX])\] (.+)", content):
            checkboxes.append(
                {
                    "checked": match.group(1).lower() == "x",
                    "text": match.group(2).strip(),
                }
            )
        return checkboxes

    def _extract_tables(self, content: str) -> list[dict[str, Any]]:
        """Extract table data from markdown."""
        tables = []
        lines = content.split("\n")

        i = 0
        while i < len(lines):
            line = lines[i]
            if "|" in line and i + 1 < len(lines) and "---" in lines[i + 1]:
                # Found a table header
                headers = [h.strip() for h in line.split("|") if h.strip()]
                rows = []
                i += 2  # Skip header and separator

                while i < len(lines) and "|" in lines[i]:
                    row_data = [c.strip() for c in lines[i].split("|") if c.strip()]
                    if row_data:
                        rows.append(dict(zip(headers, row_data)))
                    i += 1

                if rows:
                    tables.append({"headers": headers, "rows": rows})
            else:
                i += 1

        return tables

    def _extract_headers(self, content: str) -> list[str]:
        """Extract headers from markdown."""
        headers = []
        for match in re.finditer(r"^#+\s+(.+)$", content, re.MULTILINE):
            headers.append(match.group(1).strip())
        return headers


class GitHubDataCollector:
    """Collect data from GitHub API - supports multiple repos."""

    def __init__(self, token: str, repos: list[str] | str):
        self.token = token
        # Support both single repo (string) and multiple repos (list)
        if isinstance(repos, str):
            self.repos = [repos] if repos else []
        else:
            self.repos = repos or []
        self.client = httpx.Client(
            base_url="https://api.github.com",
            headers={
                "Authorization": f"token {token}" if token else "",
                "Accept": "application/vnd.github.v3+json",
            },
            timeout=30.0,
        )

    def collect(self) -> dict[str, Any]:
        """Collect data from all GitHub repos."""
        if not self.token or not self.repos:
            return {"error": "GitHub not configured", "configured": False}

        try:
            all_pulls = []
            all_commits = []
            all_issues = []
            repo_stats = {}

            for repo in self.repos:
                pulls = self._get_pulls(repo)
                commits = self._get_commits(repo)
                issues = self._get_issues(repo)

                all_pulls.extend(pulls)
                all_commits.extend(commits)
                all_issues.extend(issues)

                repo_stats[repo] = {
                    "pulls": len(pulls),
                    "commits": len(commits),
                    "issues": len(issues),
                }

            return {
                "configured": True,
                "repos": self.repos,
                "repo_stats": repo_stats,
                "pulls": all_pulls,
                "commits": all_commits,
                "issues": all_issues,
            }
        except Exception as e:
            return {"error": str(e), "configured": True}

    def _get_pulls(self, repo: str) -> list[dict[str, Any]]:
        """Get open pull requests for a repo."""
        try:
            response = self.client.get(f"/repos/{repo}/pulls", params={"state": "open"})
            response.raise_for_status()
            return [
                {
                    "repo": repo,
                    "number": pr["number"],
                    "title": pr["title"],
                    "user": pr["user"]["login"],
                    "state": pr["state"],
                    "created_at": pr["created_at"],
                }
                for pr in response.json()[:10]
            ]
        except Exception:
            return []

    def _get_commits(self, repo: str) -> list[dict[str, Any]]:
        """Get recent commits for a repo."""
        try:
            response = self.client.get(
                f"/repos/{repo}/commits", params={"per_page": 10}
            )
            response.raise_for_status()
            return [
                {
                    "repo": repo,
                    "sha": c["sha"][:7],
                    "message": c["commit"]["message"].split("\n")[0][:50],
                    "author": c["commit"]["author"]["name"],
                    "date": c["commit"]["author"]["date"],
                }
                for c in response.json()
            ]
        except Exception:
            return []

    def _get_issues(self, repo: str) -> list[dict[str, Any]]:
        """Get open issues for a repo."""
        try:
            response = self.client.get(
                f"/repos/{repo}/issues", params={"state": "open", "per_page": 10}
            )
            response.raise_for_status()
            return [
                {
                    "repo": repo,
                    "number": i["number"],
                    "title": i["title"],
                    "labels": [l["name"] for l in i.get("labels", [])],
                    "assignee": i.get("assignee", {}).get("login")
                    if i.get("assignee")
                    else None,
                }
                for i in response.json()
                if "pull_request" not in i  # Exclude PRs
            ]
        except Exception:
            return []

    def close(self):
        """Close the HTTP client."""
        self.client.close()


class LinearDataCollector:
    """Collect data from Linear API."""

    def __init__(self, api_key: str, team_id: str):
        self.api_key = api_key
        self.team_id = team_id
        self.client = httpx.Client(
            base_url="https://api.linear.app",
            headers={
                "Authorization": api_key if api_key else "",
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )

    def collect(self) -> dict[str, Any]:
        """Collect data from Linear."""
        if not self.api_key:
            return {"error": "Linear not configured", "configured": False}

        try:
            data = {
                "configured": True,
                "issues": self._get_issues(),
                "cycles": self._get_cycles(),
            }
            return data
        except Exception as e:
            return {"error": str(e), "configured": True}

    def _graphql(self, query: str) -> dict[str, Any]:
        """Execute a GraphQL query."""
        response = self.client.post("/graphql", json={"query": query})
        response.raise_for_status()
        return response.json()

    def _get_issues(self) -> list[dict[str, Any]]:
        """Get issues from Linear."""
        query = """
        query {
            issues(first: 20, filter: { state: { type: { in: ["started", "unstarted"] } } }) {
                nodes {
                    id
                    title
                    state { name type }
                    assignee { name }
                    dueDate
                    priority
                }
            }
        }
        """
        try:
            result = self._graphql(query)
            issues = result.get("data", {}).get("issues", {}).get("nodes", [])
            return [
                {
                    "id": i["id"],
                    "title": i["title"],
                    "state": i["state"]["name"],
                    "state_type": i["state"]["type"],
                    "assignee": i.get("assignee", {}).get("name")
                    if i.get("assignee")
                    else None,
                    "due_date": i.get("dueDate"),
                    "priority": i.get("priority"),
                }
                for i in issues
            ]
        except Exception:
            return []

    def _get_cycles(self) -> list[dict[str, Any]]:
        """Get cycles from Linear."""
        query = """
        query {
            cycles(first: 3, filter: { isActive: { eq: true } }) {
                nodes {
                    id
                    name
                    startsAt
                    endsAt
                    progress
                    scopeProgress
                }
            }
        }
        """
        try:
            result = self._graphql(query)
            cycles = result.get("data", {}).get("cycles", {}).get("nodes", [])
            return [
                {
                    "id": c["id"],
                    "name": c["name"],
                    "starts_at": c["startsAt"],
                    "ends_at": c["endsAt"],
                    "progress": c.get("progress", 0),
                    "scope_progress": c.get("scopeProgress", 0),
                }
                for c in cycles
            ]
        except Exception:
            return []

    def close(self):
        """Close the HTTP client."""
        self.client.close()


class DataCollectorManager:
    """Manage all data collectors."""

    def __init__(self, config: dict[str, Any], plan_dir: Path):
        api_config = config.get("api", {})

        self.local = LocalDataCollector(plan_dir)

        github_config = api_config.get("github", {})
        # Support both 'repo' (single) and 'repos' (multiple)
        repos = github_config.get("repos", [])
        if not repos and github_config.get("repo"):
            repos = [github_config.get("repo")]
        self.github = GitHubDataCollector(
            token=github_config.get("token", ""),
            repos=repos,
        )

        linear_config = api_config.get("linear", {})
        self.linear = LinearDataCollector(
            api_key=linear_config.get("api_key", ""),
            team_id=linear_config.get("team_id", ""),
        )

    def collect_for_widget(self, widget_config: dict[str, Any]) -> dict[str, Any]:
        """Collect data for a specific widget based on its data sources."""
        sources = widget_config.get("data_sources", [])
        data = {}

        if "local_files" in sources:
            data["local"] = self.local.collect()

        if "github" in sources:
            data["github"] = self.github.collect()

        if "linear" in sources:
            data["linear"] = self.linear.collect()

        return data

    def collect_all(self) -> dict[str, Any]:
        """Collect data from all sources."""
        return {
            "local": self.local.collect(),
            "github": self.github.collect(),
            "linear": self.linear.collect(),
        }

    def close(self):
        """Close all HTTP clients."""
        self.github.close()
        self.linear.close()
