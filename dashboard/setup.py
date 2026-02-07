#!/usr/bin/env python3
"""Setup script for Prem App Dashboard - helps configure API credentials."""

import os
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from config import load_config, check_api_config


def print_header(title: str):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def print_step(step: int, title: str):
    print(f"\n[Step {step}] {title}")
    print("-" * 40)


def main():
    print_header("PREM APP DASHBOARD - Setup Guide")

    # Check current config
    config = load_config()
    api_status = check_api_config(config)

    print("\nCurrent API Configuration Status:")
    print(f"  LLM:    {'✓ Configured' if api_status['llm'] else '✗ Not configured'}")
    print(f"  Linear: {'✓ Configured' if api_status['linear'] else '✗ Not configured'}")
    print(f"  GitHub: {'✓ Configured' if api_status['github'] else '✗ Not configured'}")

    # Guide for Linear
    print_step(1, "Linear API Setup")
    print("""
To get your Linear API key:

1. Go to: https://linear.app/settings/api
2. Under "Personal API keys", click "Create key"
3. Name it "Dashboard" and click "Create"
4. Copy the key (starts with "lin_api_")

To get your Team ID:
- Look at your team URL: https://linear.app/WORKSPACE/team/TEAM-ID
- The TEAM-ID is the last part (e.g., "ENG" or a UUID)

Then set environment variables:
    export LINEAR_API_KEY="lin_api_xxxxx"
    export LINEAR_TEAM_ID="your-team-id"
""")

    # Guide for GitHub
    print_step(2, "GitHub API Setup")
    print("""
To get your GitHub Personal Access Token:

1. Go to: https://github.com/settings/tokens
2. Click "Generate new token" → "Generate new token (classic)"
3. Name: "Dashboard"
4. Select scopes:
   - [x] repo (Full control of private repositories)
5. Click "Generate token"
6. Copy the token (starts with "ghp_")

Then set environment variables:
    export GITHUB_TOKEN="ghp_xxxxx"
    export GITHUB_REPO="owner/repo-name"
""")

    # Quick setup
    print_step(3, "Quick Setup")
    print("""
Add these to your ~/.zshrc or ~/.bashrc:

# Prem Dashboard Config
export LINEAR_API_KEY="your-linear-api-key"
export LINEAR_TEAM_ID="your-team-id"
export GITHUB_TOKEN="your-github-token"
export GITHUB_REPO="owner/repo-name"

Then run: source ~/.zshrc (or ~/.bashrc)
""")

    # Test command
    print_step(4, "Test Your Configuration")
    print("""
After setting environment variables, test with:

    cd dashboard
    source .venv/bin/activate
    python test_apis.py
""")

    # Create test_apis.py
    test_script = Path(__file__).parent / "test_apis.py"
    test_script.write_text('''#!/usr/bin/env python3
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
    print("\\n[Linear API]")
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
    print("\\n[GitHub API]")
    if api_status["github"]:
        github_config = config["api"]["github"]
        collector = GitHubDataCollector(
            token=github_config["token"],
            repo=github_config["repo"],
        )
        data = collector.collect()
        if "error" in data:
            print(f"  ✗ Error: {data['error']}")
        else:
            pulls = data.get("pulls", [])
            commits = data.get("commits", [])
            issues = data.get("issues", [])
            print(f"  ✓ Connected to {github_config['repo']}!")
            print(f"    Open PRs: {len(pulls)}")
            print(f"    Recent commits: {len(commits)}")
            print(f"    Open issues: {len(issues)}")
            if commits:
                print(f"    Latest commit: {commits[0].get('message', 'N/A')[:50]}")
        collector.close()
    else:
        print("  ⚠ Not configured (GITHUB_TOKEN or GITHUB_REPO not set)")
    
    # Test LLM
    print("\\n[LLM API]")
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
    
    print("\\n" + "=" * 50)
    print("Done!")


if __name__ == "__main__":
    main()
''')

    print(f"\nCreated: {test_script}")
    print("\nSetup guide complete!")


if __name__ == "__main__":
    main()
