"""Tests for dashboard."""

import pytest
from pathlib import Path
import sys

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))


class TestConfig:
    """Test configuration loading."""

    def test_load_config(self):
        from config import load_config

        config = load_config()
        assert "api" in config
        assert "widgets" in config

    def test_get_enabled_widgets(self):
        from config import get_enabled_widgets

        config = {
            "widgets": [
                {"id": "w1", "enabled": True},
                {"id": "w2", "enabled": False},
                {"id": "w3", "enabled": True},
            ]
        }
        enabled = get_enabled_widgets(config)
        assert len(enabled) == 2
        assert enabled[0]["id"] == "w1"
        assert enabled[1]["id"] == "w3"


class TestLocalDataCollector:
    """Test local data collection."""

    def test_collect_from_plan_dir(self, tmp_path):
        from data import LocalDataCollector

        # Create test markdown file
        test_md = tmp_path / "test.md"
        test_md.write_text("""
# Test File

- [x] Done item
- [ ] Todo item

| Name | Status |
|------|--------|
| Task1 | Done |
| Task2 | WIP |
""")

        collector = LocalDataCollector(tmp_path)
        data = collector.collect()

        assert len(data["files"]) == 1
        file_data = data["files"][0]
        assert len(file_data["checkboxes"]) == 2
        assert file_data["checkboxes"][0]["checked"] == True
        assert file_data["checkboxes"][1]["checked"] == False


class TestSynthesisAgent:
    """Test LLM synthesis agent."""

    def test_build_prompt(self):
        from agents import SynthesisAgent

        agent = SynthesisAgent(
            endpoint="http://test",
            model="test-model",
        )

        prompt = agent._build_prompt({"test": "data"}, "project_health")
        assert "project data" in prompt.lower()
        assert "overall_status" in prompt

    def test_parse_response_json(self):
        from agents import SynthesisAgent

        agent = SynthesisAgent(
            endpoint="http://test",
            model="test-model",
        )

        response = 'Some text {"key": "value"} more text'
        result = agent._parse_response(response, "test")
        assert result == {"key": "value"}

    def test_parse_response_invalid(self):
        from agents import SynthesisAgent

        agent = SynthesisAgent(
            endpoint="http://test",
            model="test-model",
        )

        response = "No JSON here"
        result = agent._parse_response(response, "test")
        assert "raw_content" in result


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
