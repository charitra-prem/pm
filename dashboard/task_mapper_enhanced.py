#!/usr/bin/env python3
"""Enhanced Task-to-Commits Mapping Agent

Maps Linear issues to GitHub commits using:
1. Branch name matching (feat/PRE-123-description)
2. PR description/body mentions
3. Commit message keywords
4. Author correlation with merge commit resolution
5. Cross-repo work tracking
"""

import httpx
import json
import os
import re
from datetime import datetime, timedelta
from typing import Any
from collections import defaultdict


class EnhancedTaskCommitMapper:
    """Maps Linear tasks to GitHub commits with enhanced accuracy."""

    def __init__(self, linear_key: str, github_token: str):
        self.linear_key = linear_key
        self.github_token = github_token
        self.repos = [
            "premAI-io/premapp",
            "premAI-io/chronograph",
            "premAI-io/prem-agents",
            "premAI-io/premapp-connectors",
        ]
        self.headers = {
            "Authorization": f"token {self.github_token}",
            "Accept": "application/vnd.github.v3+json",
        }

    def fetch_linear_issues(self) -> list[dict]:
        """Fetch Linear issues scoped to prem-app/v1 project only."""
        query = """
        query {
            issues(
                first: 100,
                filter: {
                    team: { id: { eq: \"4afca29a-7733-45fb-b58f-d3822525de47\" } }
                    project: { slugId: { eq: \"9c8601beb8c4\" } }
                }
            ) {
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
                    url
                    project { name slugId }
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
                "assignee_email": i.get("assignee", {}).get("email")
                if i.get("assignee")
                else None,
                "priority": i.get("priority", 0),
                "created": i["createdAt"],
                "updated": i["updatedAt"],
                "description": i.get("description", ""),
                "url": i.get("url", ""),
            }
            for i in issues
        ]

    def fetch_github_prs(self, days: int = 30) -> list[dict]:
        """Fetch PRs from all repos with branch info."""
        all_prs = []
        since = (datetime.now() - timedelta(days=days)).isoformat()

        for repo in self.repos:
            try:
                # Get recent PRs (both open and merged)
                resp = httpx.get(
                    f"https://api.github.com/repos/{repo}/pulls",
                    params={
                        "state": "all",
                        "sort": "updated",
                        "direction": "desc",
                        "per_page": 50,
                    },
                    headers=self.headers,
                    timeout=30.0,
                )
                resp.raise_for_status()

                for pr in resp.json():
                    # Get PR commits to find original author
                    commits_resp = httpx.get(
                        f"https://api.github.com/repos/{repo}/pulls/{pr['number']}/commits",
                        headers=self.headers,
                        timeout=10.0,
                    )

                    authors = set()
                    commit_shas = []
                    if commits_resp.status_code == 200:
                        for c in commits_resp.json():
                            authors.add(c["commit"]["author"]["name"])
                            commit_shas.append(c["sha"][:7])

                    all_prs.append(
                        {
                            "number": pr["number"],
                            "repo": repo,
                            "title": pr["title"],
                            "body": pr.get("body", ""),
                            "user": pr["user"]["login"],
                            "head_branch": pr["head"]["ref"],
                            "state": pr["state"],
                            "created_at": pr["created_at"][:10],
                            "merged_at": pr.get("merged_at", ""),
                            "authors": list(authors),
                            "commit_shas": commit_shas,
                        }
                    )

            except Exception as e:
                print(f"Error fetching PRs from {repo}: {e}")
                continue

        return all_prs

    def fetch_github_commits(self, days: int = 30) -> list[dict]:
        """Fetch commits from all repos."""
        all_commits = []
        since = (datetime.now() - timedelta(days=days)).isoformat()

        for repo in self.repos:
            try:
                resp = httpx.get(
                    f"https://api.github.com/repos/{repo}/commits",
                    params={"since": since, "per_page": 100},
                    headers=self.headers,
                    timeout=30.0,
                )
                resp.raise_for_status()

                for c in resp.json():
                    commit = {
                        "sha": c["sha"][:7],
                        "repo": repo,
                        "full_repo": repo,
                        "message": c["commit"]["message"],
                        "author": c["commit"]["author"]["name"],
                        "author_email": c["commit"]["author"]["email"],
                        "date": c["commit"]["author"]["date"][:10],
                        "is_merge": c["commit"]["message"].startswith(
                            "Merge pull request"
                        ),
                    }
                    all_commits.append(commit)

            except Exception as e:
                print(f"Error fetching commits from {repo}: {e}")
                continue

        return sorted(all_commits, key=lambda x: x["date"], reverse=True)

    def extract_issue_id_from_branch(self, branch: str) -> str | None:
        """Extract issue ID from branch name like feat/PRE-123-description."""
        match = re.search(r"(PRE-\d+)", branch.upper())
        return match.group(1) if match else None

    def extract_issue_mentions(self, text: str) -> list[str]:
        """Extract issue mentions from text like PRE-123."""
        if not text:
            return []
        return re.findall(r"PRE-\d+", text.upper())

    def extract_keywords(self, text: str) -> set[str]:
        """Extract meaningful keywords from text."""
        # Remove common words, keep technical terms
        stop_words = {
            "the",
            "and",
            "for",
            "with",
            "from",
            "into",
            "add",
            "fix",
            "update",
            "remove",
            "support",
            "via",
            "using",
            "to",
            "in",
            "on",
            "as",
            "of",
            "a",
            "an",
        }
        text = re.sub(r"[^\w\s]", " ", text.lower())
        words = [w for w in text.split() if len(w) > 2 and w not in stop_words]
        return set(words)

    def calculate_match_score(
        self, issue: dict, pr: dict | None, commits: list[dict]
    ) -> tuple[float, list[dict], str]:
        """Calculate confidence score for issue-commit mapping."""
        score = 0.0
        reasons = []
        matched_commits = []

        # 1. Branch name match (highest confidence)
        if pr:
            branch_issue = self.extract_issue_id_from_branch(pr["head_branch"])
            if branch_issue == issue["identifier"]:
                score += 100
                reasons.append(f"Branch name {pr['head_branch']}")
                matched_commits.extend(
                    [
                        {"sha": sha, "source": "branch", "pr": pr["number"]}
                        for sha in pr["commit_shas"]
                    ]
                )

        # 2. PR body/title mentions issue
        if pr:
            pr_text = (pr.get("body") or "") + " " + pr.get("title", "")
            mentions = self.extract_issue_mentions(pr_text)
            if issue["identifier"] in mentions:
                score += 50
                reasons.append(f"Mentioned in PR #{pr['number']}")

        # 3. Author correlation with commit messages
        desc = issue.get("description") or ""
        issue_keywords = self.extract_keywords(issue["title"] + " " + desc)

        for commit in commits:
            commit_score = 0

            # Author matches assignee
            if issue["assignee"] and (
                commit["author"].lower() in issue["assignee"].lower()
                or issue["assignee"].lower() in commit["author"].lower()
            ):
                commit_score += 20

            # Email matches
            if issue["assignee_email"] and commit["author_email"]:
                if issue["assignee_email"].lower() == commit["author_email"].lower():
                    commit_score += 30

            # Keyword overlap
            commit_keywords = self.extract_keywords(commit["message"])
            overlap = issue_keywords & commit_keywords
            if len(overlap) >= 3:
                commit_score += len(overlap) * 5
            elif len(overlap) >= 1:
                commit_score += len(overlap) * 2

            if commit_score >= 10:
                matched_commits.append(
                    {
                        "sha": commit["sha"],
                        "message": commit["message"][:60],
                        "author": commit["author"],
                        "date": commit["date"],
                        "repo": commit["repo"],
                        "score": commit_score,
                    }
                )
                score += commit_score

        # Remove duplicate commits
        seen_shas = set()
        unique_commits = []
        for c in matched_commits:
            if c["sha"] not in seen_shas:
                seen_shas.add(c["sha"])
                unique_commits.append(c)

        return (
            score,
            unique_commits,
            "; ".join(reasons) if reasons else "Keyword matching",
        )

    def map_work(
        self, issues: list[dict], prs: list[dict], commits: list[dict]
    ) -> list[dict]:
        """Map all work items with confidence scores."""
        mappings = []

        for issue in issues:
            # Find best matching PR
            best_pr = None
            best_pr_score = 0

            for pr in prs:
                # Check branch name
                branch_issue = self.extract_issue_id_from_branch(pr["head_branch"])
                if branch_issue == issue["identifier"]:
                    best_pr = pr
                    best_pr_score = 100
                    break

                # Check mentions
                pr_text = (pr.get("body") or "") + " " + pr.get("title", "")
                mentions = self.extract_issue_mentions(pr_text)
                if issue["identifier"] in mentions:
                    if best_pr_score < 50:
                        best_pr = pr
                        best_pr_score = 50

            # Calculate overall score
            score, matched_commits, reason = self.calculate_match_score(
                issue, best_pr, commits
            )

            # Only include if we have some confidence
            if score >= 10 or best_pr:
                # Determine progress
                if issue["state"] == "Done":
                    progress = "complete"
                elif issue["state"] == "In Progress":
                    progress = "in_progress"
                elif best_pr and best_pr["state"] == "closed":
                    progress = "complete"
                elif len(matched_commits) > 0:
                    progress = "in_progress"
                else:
                    progress = "not_started"

                # Calculate staleness
                last_activity = None
                if matched_commits:
                    last_activity = max(c["date"] for c in matched_commits)
                elif best_pr:
                    last_activity = (
                        best_pr["updated_at"]
                        if "updated_at" in best_pr
                        else best_pr["created_at"]
                    )

                days_since_activity = 0
                if last_activity:
                    try:
                        last_date = datetime.strptime(last_activity, "%Y-%m-%d")
                        days_since_activity = (datetime.now() - last_date).days
                    except:
                        pass

                mappings.append(
                    {
                        "issue_id": issue["identifier"],
                        "issue_title": issue["title"],
                        "assignee": issue["assignee"],
                        "state": issue["state"],
                        "progress": progress,
                        "confidence_score": score,
                        "confidence_level": "high"
                        if score >= 100
                        else "medium"
                        if score >= 50
                        else "low",
                        "matched_commits": matched_commits,
                        "commit_count": len(matched_commits),
                        "pr": best_pr,
                        "reasoning": reason,
                        "last_activity": last_activity,
                        "days_stale": days_since_activity,
                        "is_stale": days_since_activity > 7,
                    }
                )

        return sorted(
            mappings,
            key=lambda x: (x["confidence_score"], x["commit_count"]),
            reverse=True,
        )

    def generate_alerts(
        self, mappings: list[dict], unmapped_issues: list[dict]
    ) -> list[dict]:
        """Generate alerts for problematic items."""
        alerts = []

        # Alert 1: Stale in-progress work
        for m in mappings:
            if m["progress"] == "in_progress" and m["is_stale"]:
                alerts.append(
                    {
                        "type": "stale_work",
                        "severity": "warning",
                        "issue_id": m["issue_id"],
                        "message": f"{m['issue_id']} no activity for {m['days_stale']} days",
                        "assignee": m["assignee"],
                        "suggestion": "Check if blocked or needs reassignment",
                    }
                )

        # Alert 2: Issues marked "In Progress" but no commits
        for issue in unmapped_issues:
            if issue["state"] == "In Progress":
                alerts.append(
                    {
                        "type": "no_activity",
                        "severity": "error",
                        "issue_id": issue["identifier"],
                        "message": f"{issue['identifier']} marked In Progress but no commits found",
                        "assignee": issue["assignee"],
                        "suggestion": "Update Linear status or check if work is happening elsewhere",
                    }
                )

        # Alert 3: High confidence mapping to completed PR but issue still open
        for m in mappings:
            if m["pr"] and m["pr"]["state"] == "closed" and m["progress"] != "complete":
                if m["confidence_score"] >= 50:
                    alerts.append(
                        {
                            "type": "pr_merged_not_closed",
                            "severity": "info",
                            "issue_id": m["issue_id"],
                            "message": f"PR merged but issue still open: {m['issue_id']}",
                            "assignee": m["assignee"],
                            "suggestion": "Close the Linear issue",
                        }
                    )

        # Alert 4: Multiple issues sharing same commits (overcounting)
        commit_to_issues = defaultdict(list)
        for m in mappings:
            for c in m["matched_commits"]:
                commit_to_issues[c["sha"]].append(m["issue_id"])

        for commit_sha, issue_ids in commit_to_issues.items():
            if len(issue_ids) > 2:
                alerts.append(
                    {
                        "type": "overcounting",
                        "severity": "warning",
                        "message": f"Commit {commit_sha[:7]} mapped to {len(issue_ids)} issues",
                        "issues": issue_ids,
                        "suggestion": "Commits may be too generic or issues need better scoping",
                    }
                )

        return sorted(
            alerts, key=lambda x: {"error": 0, "warning": 1, "info": 2}[x["severity"]]
        )

    def generate_ascii_report(
        self, mappings: list[dict], unmapped_issues: list[dict], alerts: list[dict]
    ) -> str:
        """Generate comprehensive ASCII report."""
        lines = []
        lines.append("=" * 90)
        lines.append("ENHANCED TASK TO COMMITS MAPPING REPORT")
        lines.append("=" * 90)
        lines.append("")

        # Summary
        total_mapped = len(mappings)
        total_unmapped = len(unmapped_issues)
        in_progress = len([m for m in mappings if m["progress"] == "in_progress"])
        complete = len([m for m in mappings if m["progress"] == "complete"])
        high_confidence = len([m for m in mappings if m["confidence_level"] == "high"])

        lines.append(
            f"📊 Summary: {total_mapped} mapped | {total_unmapped} unmapped | {high_confidence} high confidence"
        )
        lines.append(f"   Progress: {in_progress} in progress | {complete} complete")
        lines.append(
            f"   Alerts: {len([a for a in alerts if a['severity'] == 'error'])} errors | "
            f"{len([a for a in alerts if a['severity'] == 'warning'])} warnings"
        )
        lines.append("")

        # Alerts Section
        if alerts:
            lines.append("🚨 ALERTS")
            lines.append("-" * 90)
            for alert in alerts[:10]:  # Show first 10
                icon = {"error": "🔴", "warning": "🟡", "info": "🔵"}[alert["severity"]]
                lines.append(f"{icon} {alert['message']}")
                if "assignee" in alert and alert["assignee"]:
                    lines.append(f"   Assignee: {alert['assignee']}")
                lines.append(f"   💡 {alert['suggestion']}")
                lines.append("")
            lines.append("")

        # High Confidence Mappings (In Progress)
        high_conf_in_progress = [
            m
            for m in mappings
            if m["confidence_level"] == "high" and m["progress"] == "in_progress"
        ]
        if high_conf_in_progress:
            lines.append("✅ HIGH CONFIDENCE: Active Work")
            lines.append("-" * 90)

            for m in high_conf_in_progress[:5]:
                stale_icon = "⚠️" if m["is_stale"] else ""
                lines.append(f"\n{m['issue_id']} {stale_icon}")
                lines.append(f"  Title: {m['issue_title'][:65]}")
                lines.append(
                    f"  Assignee: {m['assignee'] or 'Unassigned'} | Commits: {m['commit_count']} | Score: {m['confidence_score']}"
                )

                if m["pr"]:
                    lines.append(
                        f"  PR: #{m['pr']['number']} ({m['pr']['state']}) - {m['pr']['head_branch']}"
                    )

                for c in m["matched_commits"][:2]:
                    lines.append(
                        f"    • {c['sha']} {c['message'][:45]} ({c['author']})"
                    )

                if len(m["matched_commits"]) > 2:
                    lines.append(f"    ... and {len(m['matched_commits']) - 2} more")

            lines.append("")

        # Medium Confidence Mappings
        med_conf = [
            m
            for m in mappings
            if m["confidence_level"] == "medium" and m["progress"] == "in_progress"
        ][:5]
        if med_conf:
            lines.append("⚡ MEDIUM CONFIDENCE: Likely Related")
            lines.append("-" * 90)

            for m in med_conf:
                stale_icon = "⚠️ STALE" if m["is_stale"] else ""
                lines.append(
                    f"{m['issue_id']}: {m['issue_title'][:50]}... ({m['commit_count']} commits) {stale_icon}"
                )

            lines.append("")

        # Completed Work
        completed = [m for m in mappings if m["progress"] == "complete"][:5]
        if completed:
            lines.append("✓ RECENTLY COMPLETED")
            lines.append("-" * 90)
            for m in completed:
                lines.append(
                    f"{m['issue_id']}: {m['issue_title'][:60]} ({m['commit_count']} commits)"
                )
            lines.append("")

        # Unmapped Issues (No Activity)
        no_activity = [
            i for i in unmapped_issues if i["state"] in ["In Progress", "Todo"]
        ][:8]
        if no_activity:
            lines.append("○ NO ACTIVITY FOUND (Potential Stale/Blocked)")
            lines.append("-" * 90)
            for issue in no_activity:
                state_icon = "🔄" if issue["state"] == "In Progress" else "📋"
                lines.append(
                    f"{state_icon} {issue['identifier']}: {issue['title'][:55]} ({issue['state']})"
                )
            lines.append("")

        lines.append("=" * 90)

        return "\n".join(lines)


def main():
    """Run the enhanced mapping agent."""
    mapper = EnhancedTaskCommitMapper(
        linear_key=os.environ.get("LINEAR_API_KEY", ""),
        github_token=os.environ.get("GITHUB_TOKEN", ""),
    )

    print("Fetching Linear issues...")
    issues = mapper.fetch_linear_issues()

    print("Fetching GitHub PRs...")
    prs = mapper.fetch_github_prs(days=30)

    print("Fetching GitHub commits...")
    commits = mapper.fetch_github_commits(days=30)

    print(f"Found {len(issues)} issues, {len(prs)} PRs, {len(commits)} commits")
    print("Mapping work items...")

    mappings = mapper.map_work(issues, prs, commits)

    # Find unmapped issues
    mapped_ids = {m["issue_id"] for m in mappings}
    unmapped = [i for i in issues if i["identifier"] not in mapped_ids]

    # Generate alerts
    print("Generating alerts...")
    alerts = mapper.generate_alerts(mappings, unmapped)

    # Generate report
    report = mapper.generate_ascii_report(mappings, unmapped, alerts)
    print(report)

    # Return data for widget integration
    return {
        "mappings": mappings,
        "unmapped": unmapped,
        "alerts": alerts,
    }


if __name__ == "__main__":
    result = main()
