"""Prem App Dashboard - LLM Agent for synthesis."""

import httpx
import json
from typing import Any


class SynthesisAgent:
    """Agent that uses LLM to synthesize data into insights."""

    def __init__(self, endpoint: str, model: str, max_tokens: int = 4000):
        self.endpoint = endpoint
        self.model = model
        self.max_tokens = max_tokens
        self.client = httpx.Client(timeout=90.0)

    def synthesize(self, data: dict[str, Any], widget_type: str) -> dict[str, Any]:
        """Synthesize raw data into widget content using LLM."""
        prompt = self._build_prompt(data, widget_type)

        try:
            response = self.client.post(
                self.endpoint,
                json={
                    "model": self.model,
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": self.max_tokens,
                },
                headers={"Content-Type": "application/json"},
            )
            response.raise_for_status()
            result = response.json()

            # This model outputs reasoning in reasoning_content, not content
            # We need to extract JSON from reasoning
            message = result.get("choices", [{}])[0].get("message", {})
            content = message.get("content")
            if not content:
                content = message.get("reasoning_content", "")
            if not content:
                content = message.get("reasoning", "")

            return self._parse_response(content, widget_type)

        except Exception as e:
            return {"error": str(e), "raw_data": data}

    def _build_prompt(self, data: dict[str, Any], widget_type: str) -> str:
        """Build prompt for LLM based on widget type."""
        # Truncate data to avoid token limits
        data_str = json.dumps(data, indent=2)
        if len(data_str) > 2000:
            data_str = data_str[:2000] + "..."

        base_instruction = "You are a sprint analyst. Analyze the ACTUAL project data below and return ONLY valid JSON. Do NOT use placeholder or example values — every field must reflect the real data provided."

        prompts = {
            "project_health": f"""{base_instruction}

ACTUAL PROJECT DATA:
{data_str}

Return JSON with these fields (use real values from the data above):
- "overall_status": one of "healthy", "at_risk", "critical" based on actual progress
- "progress_percent": actual percentage calculated from the data
- "velocity_current": actual completed count
- "velocity_target": actual total count
- "trend": "up", "down", or "stable" based on data patterns
- "summary": a specific sentence about this project's real state""",
            "deviation_analysis": f"""{base_instruction}

ACTUAL PROJECT DATA:
{data_str}

IMPORTANT: The data includes sprint_timeline with start_date, end_date, elapsed_days, remaining_days, and percent_elapsed. Use this to contextualize your analysis — if the sprint just started (low percent_elapsed), it is NORMAL for most items to be in "Todo" and only a few people to have started work. Do NOT flag early-sprint patterns as deviations. Only flag things that are genuinely off-track relative to where the sprint should be at this point in time.

Analyze deviations between planned and actual progress relative to the sprint timeline. Consider: are we where we should be given how much time has elapsed?

Return JSON with these fields (all based on the real data above):
- "status": one of "on_track", "at_risk", "off_track" — relative to sprint timeline position
- "sprint_progress": object with "elapsed_pct", "remaining_days", "sprint_name" from the data
- "deviations": array of {{"area": "<specific area>", "expected": "<what was planned>", "actual": "<what is happening>", "impact": "<concrete impact>"}} — only include genuine deviations, not early-sprint norms
- "root_causes": array of strings identifying why deviations exist
- "recommendations": array of specific actionable steps for this team""",
            "active_work": f"""{base_instruction}

ACTUAL PROJECT DATA:
{data_str}

Return JSON with these fields (use real issue titles and assignees from the data):
- "in_progress": array of {{"title": "<real title>", "assignee": "<real name>", "due_date": "<real date or null>"}}
- "blocked": array of {{"title": "<real title>", "blocker": "<real reason>"}}
- "review": array of {{"title": "<real title>", "assignee": "<real name>"}}""",
            "stakeholders": f"""{base_instruction}

ACTUAL PROJECT DATA:
{data_str}

Return JSON with these fields (use real names and activity from the data):
- "team": array of {{"name": "<real name>", "role": "<inferred role>", "load_percent": <0-100 based on activity>, "recent_activity": "<real summary>"}}
- "external": array of {{"name": "<real name>", "last_contact": "<real date>", "pending_items": "<real items>"}}""",
            "github_activity": f"""{base_instruction}

ACTUAL PROJECT DATA:
{data_str}

Count the real items from the data above and return JSON:
- "commits_7d": actual commit count from data
- "prs_open": actual open PR count
- "prs_merged_7d": actual merged PR count
- "issues_closed_7d": actual closed issue count
- "branch_health": object mapping branch names to "passing" or "failing" """,
            "decisions_risks": f"""{base_instruction}

ACTUAL PROJECT DATA:
{data_str}

Identify real pending decisions and risks from the data above. Return JSON:
- "pending_decisions": array of {{"title": "<real decision>", "blocking_count": <number>, "owner": "<real person>", "due": "<timeframe>"}}
- "active_risks": array of {{"title": "<real risk>", "severity": "high"|"medium"|"low", "probability": "high"|"medium"|"low", "mitigation": "<specific action>"}}""",
        }

        return prompts.get(widget_type, f"{base_instruction}\nSummarize: {data_str}")

    def _parse_response(self, content: str, widget_type: str) -> dict[str, Any]:
        """Parse LLM response into structured data."""
        if not content:
            return {"error": "Empty response from LLM"}

        # Strip markdown code fences
        text = content.strip()
        if text.startswith("```"):
            # Remove opening fence (```json or ```)
            text = text.split("\n", 1)[-1] if "\n" in text else text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()

        # Try to extract JSON from response
        try:
            start = text.find("{")
            end = text.rfind("}") + 1
            if start != -1 and end > start:
                json_str = text[start:end]
                return json.loads(json_str)
        except json.JSONDecodeError:
            pass

        # Return raw content if parsing fails
        return {"raw_content": content[:500], "parse_error": True}

    def close(self):
        """Close the HTTP client."""
        self.client.close()


class WidgetAgent:
    """Agent that generates widget content."""

    def __init__(self, synthesis_agent: SynthesisAgent):
        self.synthesis_agent = synthesis_agent

    def generate_widget_content(
        self, widget_config: dict[str, Any], raw_data: dict[str, Any]
    ) -> dict[str, Any]:
        """Generate content for a widget based on its type and raw data."""
        widget_id = widget_config.get("id", "unknown")

        # If widget uses agent synthesis, call LLM
        if widget_config.get("agent_synthesis", False):
            return self.synthesis_agent.synthesize(raw_data, widget_id)

        # Otherwise, just pass through the raw data
        return raw_data
