#!/usr/bin/env python3
"""Task-to-Commits Mapping Agent - Simplified Version

Maps Linear issues to GitHub commits using keyword matching and author correlation.
"""

import httpx
import json
import os
import re
from datetime import datetime, timedelta
from typing import Any
from collections import defaultdict


class SimpleTaskCommitMapper:
    """Maps Linear tasks to GitHub commits using simple heuristics."""

    def __init__(self, linear_key: str, github_token: str):
        self.linear_key = linear_key
        self.github_token = github_token
        self.repos = [
            "premAI-io/premapp",
            "premAI-io/chronograph",
            "premAI-io/prem-agents",
            "premAI-io/premapp-connectors",
        ]

    def fetch_linear_issues(self) -> list[dict]:
        """Fetch all Linear issues."""
        query = """
        query {
            issues(first: 50, filter: { team: { id: { eq: \"4afca29a-7733-45fb-b58f-d3822525de47\" } } }) {
                nodes {
                    id
                    identifier
                    title
                    state { name type }
                    assignee { name email }
                    priority
                    createdAt
                    updatedAt
                }
            }
        }
        """

        response = httpx.post(
            "https://api.linear.app/graphql",
            json={"query": query},
            headers={
                "Authorization": self.linear_key,
                "Content-Type": "application/json",
            },
            timeout=30.0,
        )
        response.raise_for_status()

        data = response.json()
        issues = data.get("data", {}).get("issues", {}).get("nodes", [])

        return [
            {
                "id": i["id"],
                "identifier": i["identifier"],
                "title": i["title"],
                "state": i["state"]["name"],
                "state_type": i["state"]["type"],
                "assignee": i.get("assignee", {}).get("name")
                if i.get("assignee")
                else None,
                "priority": i.get("priority", 0),
                "created": i["createdAt"],
                "updated": i["updatedAt"],
            }
            for i in issues
        ]

    def fetch_github_commits(self, days: int = 14) -> list[dict]:
        """Fetch commits from all repos."""
        headers = {
            "Authorization": f"token {self.github_token}",
            "Accept": "application/vnd.github.v3+json",
        }

        all_commits = []
        since = (datetime.now() - timedelta(days=days)).isoformat()

        for repo in self.repos:
            try:
                resp = httpx.get(
                    f"https://api.github.com/repos/{repo}/commits",
                    params={"since": since, "per_page": 50},
                    headers=headers,
                    timeout=30.0,
                )
                resp.raise_for_status()

                for c in resp.json():
                    commit = {
                        "sha": c["sha"][:7],
                        "repo": repo.split("/")[-1],
                        "message": c["commit"]["message"],
                        "author": c["commit"]["author"]["name"],
                        "date": c["commit"]["author"]["date"][:10],
                        "is_merge": c["commit"]["message"].startswith(
                            "Merge pull request"
                        ),
                    }
                    all_commits.append(commit)

            except Exception as e:
                print(f"Error fetching {repo}: {e}")
                continue

        return sorted(all_commits, key=lambda x: x["date"], reverse=True)

    def extract_keywords(self, text: str) -> set[str]:
        """Extract keywords from text."""
        # Convert to lowercase, remove special chars
        text = re.sub(r"[^\w\s]", " ", text.lower())
        # Split and filter short words
        words = [w for w in text.split() if len(w) > 2]
        return set(words)

    def map_commits_to_issues(
        self, issues: list[dict], commits: list[dict]
    ) -> list[dict]:
        """Map commits to issues using keyword matching and author correlation."""
        mappings = []

        for issue in issues:
            issue_keywords = self.extract_keywords(issue["title"])
            related_commits = []

            for commit in commits:
                # Skip pure merge commits for keyword matching
                if commit["is_merge"]:
                    # For merge commits, check if author matches issue assignee
                    if (
                        issue["assignee"]
                        and commit["author"].lower() in issue["assignee"].lower()
                    ):
                        related_commits.append(
                            {
                                "sha": commit["sha"],
                                "message": commit["message"][:50],
                                "author": commit["author"],
                                "date": commit["date"],
                                "match_type": "author",
                            }
                        )
                    continue

                # Extract keywords from commit message
                commit_keywords = self.extract_keywords(commit["message"])

                # Calculate overlap
                overlap = issue_keywords & commit_keywords

                # If significant overlap or author matches
                if len(overlap) >= 2 or (
                    issue["assignee"]
                    and commit["author"].lower() in issue["assignee"].lower()
                ):
                    related_commits.append(
                        {
                            "sha": commit["sha"],
                            "message": commit["message"][:50],
                            "author": commit["author"],
                            "date": commit["date"],
                            "match_type": "keywords" if len(overlap) >= 2 else "author",
                            "keywords": list(overlap) if overlap else None,
                        }
                    )

            if related_commits:
                # Determine progress based on state and commits
                if issue["state"] == "Done":
                    progress = "complete"
                elif issue["state"] == "In Progress":
                    progress = "in_progress"
                elif len(related_commits) > 0:
                    progress = "in_progress"
                else:
                    progress = "not_started"

                mappings.append(
                    {
                        "issue_id": issue["identifier"],
                        "issue_title": issue["title"],
                        "assignee": issue["assignee"],
                        "state": issue["state"],
                        "related_commits": related_commits,
                        "commit_count": len(related_commits),
                        "progress": progress,
                        "last_activity": related_commits[0]["date"]
                        if related_commits
                        else None,
                    }
                )

        return sorted(mappings, key=lambda x: x["commit_count"], reverse=True)

    def generate_ascii_report(
        self, mappings: list[dict], unmapped_issues: list[dict]
    ) -> str:
        """Generate ASCII report."""
        lines = []
        lines.append("=" * 80)
        lines.append("TASK TO COMMITS MAPPING REPORT")
        lines.append("=" * 80)
        lines.append("")

        # Summary
        total_mapped = len(mappings)
        total_unmapped = len(unmapped_issues)
        in_progress = len([m for m in mappings if m["progress"] == "in_progress"])
        complete = len([m for m in mappings if m["progress"] == "complete"])

        lines.append(f"Mapped Issues: {total_mapped} | Unmapped: {total_unmapped}")
        lines.append(f"In Progress: {in_progress} | Complete: {complete}")
        lines.append("")
        lines.append("-" * 80)

        # Active work (in progress)
        lines.append("ACTIVE WORK (In Progress):")
        lines.append("-" * 80)

        for m in mappings:
            if m["progress"] == "in_progress":
                lines.append(f"\n{m['issue_id']}: {m['issue_title'][:60]}")
                lines.append(f"  Assignee: {m['assignee'] or 'Unassigned'}")
                lines.append(
                    f"  Commits: {m['commit_count']} | Last: {m['last_activity']}"
                )

                for c in m["related_commits"][:3]:  # Show top 3
                    match_icon = "🔗" if c["match_type"] == "keywords" else "👤"
                    lines.append(
                        f"    {match_icon} {c['sha']} {c['message'][:40]} ({c['author']})"
                    )

                if len(m["related_commits"]) > 3:
                    lines.append(f"    ... and {len(m['related_commits']) - 3} more")

        # Recently completed
        lines.append("")
        lines.append("-" * 80)
        lines.append("RECENTLY COMPLETED:")
        lines.append("-" * 80)

        for m in mappings:
            if m["progress"] == "complete":
                lines.append(
                    f"✓ {m['issue_id']}: {m['issue_title'][:50]} ({m['commit_count']} commits)"
                )

        # Unmapped issues (no commits found)
        if unmapped_issues:
            lines.append("")
            lines.append("-" * 80)
            lines.append("NO ACTIVITY FOUND:")
            lines.append("-" * 80)

            for issue in unmapped_issues[:10]:  # Show first 10
                lines.append(
                    f"○ {issue['identifier']}: {issue['title'][:50]} ({issue['state']})"
                )

            if len(unmapped_issues) > 10:
                lines.append(f"... and {len(unmapped_issues) - 10} more")

        lines.append("")
        lines.append("=" * 80)

        return "\n".join(lines)


def main():
    """Run the mapping agent."""
    mapper = SimpleTaskCommitMapper(
        linear_key=os.environ.get("LINEAR_API_KEY", ""),
        github_token=os.environ.get("GITHUB_TOKEN", ""),
    )

    print("Fetching Linear issues...")
    issues = mapper.fetch_linear_issues()

    print("Fetching GitHub commits...")
    commits = mapper.fetch_github_commits(days=14)

    print(f"Found {len(issues)} issues and {len(commits)} commits")
    print("Mapping commits to issues...")

    mappings = mapper.map_commits_to_issues(issues, commits)

    # Find unmapped issues
    mapped_ids = {m["issue_id"] for m in mappings}
    unmapped = [i for i in issues if i["identifier"] not in mapped_ids]

    # Generate report
    report = mapper.generate_ascii_report(mappings, unmapped)
    print(report)


if __name__ == "__main__":
    main()
