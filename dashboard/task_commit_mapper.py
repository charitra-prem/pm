#!/usr/bin/env python3
"""Task-to-Commits Mapping Agent

Maps Linear issues to GitHub commits using LLM analysis.
Handles:
- Feature branch detection from commit messages
- Merge commit attribution (finds original author)
- Partial completion detection
- Cross-repo work tracking
"""

import httpx
import json
import os
from datetime import datetime, timedelta
from typing import Any
from collections import defaultdict


class TaskCommitMapper:
    """Maps Linear tasks to GitHub commits using LLM analysis."""

    def __init__(
        self, linear_key: str, github_token: str, llm_endpoint: str, llm_model: str
    ):
        self.linear_key = linear_key
        self.github_token = github_token
        self.llm_endpoint = llm_endpoint
        self.llm_model = llm_model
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
                    description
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
                "identifier": i["identifier"],  # e.g., "PRE-123"
                "title": i["title"],
                "state": i["state"]["name"],
                "state_type": i["state"]["type"],
                "assignee": i.get("assignee", {}).get("name")
                if i.get("assignee")
                else None,
                "priority": i.get("priority", 0),
                "created": i["createdAt"],
                "updated": i["updatedAt"],
                "description": i.get("description", ""),
            }
            for i in issues
        ]

    def fetch_github_commits(self, days: int = 14) -> list[dict]:
        """Fetch commits from all repos with detailed info."""
        headers = {
            "Authorization": f"token {self.github_token}",
            "Accept": "application/vnd.github.v3+json",
        }

        all_commits = []
        since = (datetime.now() - timedelta(days=days)).isoformat()

        for repo in self.repos:
            try:
                # Get commits with details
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
                        "author_email": c["commit"]["author"]["email"],
                        "date": c["commit"]["author"]["date"],
                        "is_merge": c["commit"]["message"].startswith(
                            "Merge pull request"
                        ),
                        "pr_number": None,
                    }

                    # Extract PR number from merge commits
                    if commit["is_merge"]:
                        import re

                        match = re.search(r"#(\d+)", commit["message"])
                        if match:
                            commit["pr_number"] = int(match.group(1))

                    all_commits.append(commit)

            except Exception as e:
                print(f"Error fetching {repo}: {e}")
                continue

        return sorted(all_commits, key=lambda x: x["date"], reverse=True)

    def fetch_pr_details(self, repo: str, pr_number: int) -> dict | None:
        """Fetch PR details to find original author."""
        headers = {
            "Authorization": f"token {self.github_token}",
            "Accept": "application/vnd.github.v3+json",
        }

        try:
            # Get PR info
            resp = httpx.get(
                f"https://api.github.com/repos/{repo}/pulls/{pr_number}",
                headers=headers,
                timeout=10.0,
            )
            resp.raise_for_status()
            pr = resp.json()

            # Get PR commits to find original author
            commits_resp = httpx.get(
                f"https://api.github.com/repos/{repo}/pulls/{pr_number}/commits",
                headers=headers,
                timeout=10.0,
            )
            commits_resp.raise_for_status()
            pr_commits = commits_resp.json()

            # Find most active author in PR
            authors = defaultdict(int)
            for c in pr_commits:
                authors[c["commit"]["author"]["name"]] += 1

            original_author = (
                max(authors.items(), key=lambda x: x[1])[0]
                if authors
                else pr["user"]["login"]
            )

            return {
                "number": pr_number,
                "title": pr["title"],
                "user": pr["user"]["login"],
                "original_author": original_author,
                "state": pr["state"],
                "created_at": pr["created_at"],
                "merged_at": pr.get("merged_at"),
                "head_branch": pr["head"]["ref"],
                "body": pr.get("body", ""),
            }

        except Exception as e:
            print(f"Error fetching PR #{pr_number}: {e}")
            return None

    def analyze_mapping(
        self, issues: list[dict], commits: list[dict]
    ) -> dict[str, Any]:
        """Use LLM to analyze which commits map to which issues."""

        # Prepare data for LLM
        issues_summary = [
            {
                "id": i["identifier"],
                "title": i["title"],
                "assignee": i["assignee"],
                "state": i["state"],
            }
            for i in issues
        ]

        commits_summary = [
            {
                "sha": c["sha"],
                "repo": c["repo"],
                "message": c["message"][:100]
                if not c["is_merge"]
                else f"[MERGE] {c['message'][:80]}",
                "author": c["author"],
                "date": c["date"][:10],
                "is_merge": c["is_merge"],
            }
            for c in commits[:30]  # Last 30 commits
        ]

        prompt = f"""Map these GitHub commits to Linear issues.

LINEAR ISSUES:
{json.dumps(issues_summary, indent=2)}

RECENT COMMITS:
{json.dumps(commits_summary, indent=2)}

For each issue, identify which commits (by sha) are related to it based on:
1. Commit message mentions issue title or keywords
2. Branch names in merge commits
3. Author matching assignee (even for merge commits)
4. Logical grouping of related commits

Output JSON format:
{{"mappings": [
  {{
    "issue_id": "PRE-123",
    "issue_title": "...",
    "related_commits": ["abc1234", "def5678"],
    "confidence": "high|medium|low",
    "progress": "not_started|in_progress|complete",
    "reasoning": "brief explanation"
  }}
]}}

Only include issues with at least one related commit."""

        try:
            response = httpx.post(
                self.llm_endpoint,
                json={
                    "model": self.llm_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 2000,
                },
                headers={"Content-Type": "application/json"},
                timeout=60.0,
            )
            response.raise_for_status()
            result = response.json()

            content = result.get("choices", [{}])[0].get("message", {}).get("content")
            if not content:
                content = (
                    result.get("choices", [{}])[0]
                    .get("message", {})
                    .get("reasoning_content", "")
                )

            # Extract JSON
            start = content.find("{")
            end = content.rfind("}") + 1
            if start != -1 and end > start:
                return json.loads(content[start:end])

            return {"error": "Could not parse LLM response", "raw": content[:500]}

        except Exception as e:
            return {"error": str(e)}

    def generate_report(self) -> dict[str, Any]:
        """Generate full mapping report."""
        print("Fetching Linear issues...")
        issues = self.fetch_linear_issues()

        print("Fetching GitHub commits...")
        commits = self.fetch_github_commits(days=14)

        print(f"Found {len(issues)} issues and {len(commits)} commits")
        print("Analyzing mappings with LLM...")

        mapping = self.analyze_mapping(issues, commits)

        # Calculate statistics
        stats = {
            "total_issues": len(issues),
            "total_commits": len(commits),
            "mapped_issues": len(mapping.get("mappings", [])),
            "unmapped_issues": len(issues) - len(mapping.get("mappings", [])),
        }

        return {
            "stats": stats,
            "issues": issues,
            "commits": commits,
            "mapping": mapping,
        }


def main():
    """Run the mapping agent."""
    mapper = TaskCommitMapper(
        linear_key=os.environ.get("LINEAR_API_KEY", ""),
        github_token=os.environ.get("GITHUB_TOKEN", ""),
        llm_endpoint="https://sgl-b24c14f6a157.prem.io/v1/chat/completions",
        llm_model="zai-org/GLM-4.7",
    )

    report = mapper.generate_report()

    print("\n" + "=" * 60)
    print("TASK TO COMMITS MAPPING REPORT")
    print("=" * 60)

    stats = report["stats"]
    print(f"\nStatistics:")
    print(f"  Total Issues: {stats['total_issues']}")
    print(f"  Total Commits (14d): {stats['total_commits']}")
    print(f"  Mapped Issues: {stats['mapped_issues']}")
    print(f"  Unmapped Issues: {stats['unmapped_issues']}")

    print("\n" + "-" * 60)
    print("MAPPINGS:")
    print("-" * 60)

    if "mappings" in report["mapping"]:
        for m in report["mapping"]["mappings"]:
            print(f"\n{m['issue_id']}: {m['issue_title'][:50]}")
            print(
                f"  Progress: {m.get('progress', 'unknown')} | Confidence: {m.get('confidence', 'unknown')}"
            )
            print(f"  Commits: {', '.join(m.get('related_commits', []))}")
            print(f"  Reason: {m.get('reasoning', 'N/A')[:80]}")
    else:
        print("No mappings found")
        print(f"Error: {report['mapping'].get('error', 'Unknown')}")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    main()
