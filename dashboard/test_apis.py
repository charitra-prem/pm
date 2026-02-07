#!/usr/bin/env python3
"""Test API connections."""

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from config import load_config, check_api_config
from data import GitHubDataCollector, LinearDataCollector


def main():
    print("Testing API Connections...")
    print("=" * 50)

    config = load_config()
    api_status = check_api_config(config)

    # Test Linear
    print("\n[Linear API]")
    if api_status["linear"]:
        linear_config = config["api"]["linear"]
        collector = LinearDataCollector(
            api_key=linear_config["api_key"],
            team_id=linear_config.get("team_id", ""),
        )
        data = collector.collect()
        if "error" in data:
            print(f"  ✗ Error: {data['error']}")
        else:
            issues = data.get("issues", [])
            cycles = data.get("cycles", [])
            print(f"  ✓ Connected!")
            print(f"    Issues found: {len(issues)}")
            print(f"    Active cycles: {len(cycles)}")
            if issues:
                print(f"    Sample issue: {issues[0].get('title', 'N/A')[:50]}")
        collector.close()
    else:
        print("  ⚠ Not configured (LINEAR_API_KEY not set)")

    # Test GitHub
    print("\n[GitHub API]")
    if api_status["github"]:
        github_config = config["api"]["github"]
        repos = github_config.get("repos", [])
        if not repos and github_config.get("repo"):
            repos = [github_config.get("repo")]

        collector = GitHubDataCollector(
            token=github_config["token"],
            repos=repos,
        )
        data = collector.collect()
        if "error" in data:
            print(f"  ✗ Error: {data['error']}")
        else:
            pulls = data.get("pulls", [])
            commits = data.get("commits", [])
            issues = data.get("issues", [])
            repo_stats = data.get("repo_stats", {})
            print(f"  ✓ Connected to {len(repos)} repos!")
            for repo, stats in repo_stats.items():
                print(f"    [{repo}]")
                print(
                    f"      PRs: {stats['pulls']}, Commits: {stats['commits']}, Issues: {stats['issues']}"
                )
            print(
                f"    Total: {len(pulls)} PRs, {len(commits)} commits, {len(issues)} issues"
            )
        collector.close()
    else:
        print("  ⚠ Not configured (GITHUB_TOKEN or GITHUB_REPOS not set)")

    # Test LLM
    print("\n[LLM API]")
    if api_status["llm"]:
        from agents import SynthesisAgent

        llm_config = config["api"]["llm"]
        agent = SynthesisAgent(
            endpoint=llm_config["endpoint"],
            model=llm_config["model"],
            max_tokens=100,
        )
        result = agent.synthesize({"test": "data"}, "project_health")
        if "error" in result:
            print(f"  ✗ Error: {result['error']}")
        else:
            print(f"  ✓ Connected!")
            print(f"    Model: {llm_config['model']}")
        agent.close()
    else:
        print("  ⚠ Not configured")

    print("\n" + "=" * 50)
    print("Done!")


if __name__ == "__main__":
    main()
