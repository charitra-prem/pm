#!/usr/bin/env python3
"""Test the dashboard components without full TUI."""

from pathlib import Path
import sys
import json

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from config import load_config, get_enabled_widgets
from data import DataCollectorManager, LocalDataCollector
from agents import SynthesisAgent, WidgetAgent


def main():
    print("=" * 60)
    print("PREM APP DASHBOARD - Component Test")
    print("=" * 60)

    # Load config
    config = load_config()
    print(f"\nLoaded config with {len(config.get('widgets', []))} widgets")

    # Setup paths
    plan_dir = Path(__file__).parent.parent / "plan" / "v1"
    print(f"Plan directory: {plan_dir}")

    # Test local data collection
    print("\n--- LOCAL DATA ---")
    local = LocalDataCollector(plan_dir)
    local_data = local.collect()
    print(f"Files found: {len(local_data['files'])}")

    total_checkboxes = sum(len(f.get("checkboxes", [])) for f in local_data["files"])
    checked = sum(
        sum(1 for c in f.get("checkboxes", []) if c.get("checked"))
        for f in local_data["files"]
    )
    print(f"Checkboxes: {checked}/{total_checkboxes} completed")

    # Test LLM synthesis
    print("\n--- LLM SYNTHESIS ---")
    llm_config = config.get("api", {}).get("llm", {})
    agent = SynthesisAgent(
        endpoint=llm_config.get("endpoint", ""),
        model=llm_config.get("model", ""),
        max_tokens=llm_config.get("max_tokens", 500),
    )

    # Prepare summary data
    summary_data = {
        "total_files": len(local_data["files"]),
        "total_checkboxes": total_checkboxes,
        "checked_boxes": checked,
        "progress_percent": int(checked / total_checkboxes * 100)
        if total_checkboxes > 0
        else 0,
    }

    print(f"Input data: {summary_data}")
    print("Calling LLM for project_health analysis...")

    result = agent.synthesize(summary_data, "project_health")
    print(f"Result: {json.dumps(result, indent=2)}")

    # Test deviation analysis
    print("\n--- DEVIATION ANALYSIS ---")
    result2 = agent.synthesize(summary_data, "deviation_analysis")
    print(f"Result: {json.dumps(result2, indent=2)}")

    agent.close()

    print("\n" + "=" * 60)
    print("Test complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
