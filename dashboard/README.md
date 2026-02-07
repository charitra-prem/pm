# Prem App Dashboard

AI-powered project management dashboard with configurable widgets that sync with Linear, GitHub, and local plan files.

## Quick Start

```bash
cd dashboard
source .venv/bin/activate

# Credentials loaded from dashboard/.env automatically
# See .env.example for required variables

# Test connections
python test_apis.py

# Run dashboard
python -m src.app ../plan/v1
```

## Features

- **Live Widgets**: Configurable widgets that auto-refresh
- **LLM Synthesis**: Uses AI to analyze project data and provide insights
- **Linear Integration**: Issues, cycles, team velocity
- **GitHub Integration**: Multiple repos - PRs, commits, issues
- **Local Files**: Parses markdown plans for progress tracking

## Connected Repos

- `premAI-io/premapp`
- `premAI-io/chronograph`
- `premAI-io/prem-agents`
- `premAI-io/premapp-connectors`

## Configuration

Edit `src/config/widgets.yaml` or use environment variables:

| Variable | Description |
|----------|-------------|
| `LINEAR_API_KEY` | Linear personal API key |
| `LINEAR_TEAM_ID` | Linear team ID |
| `GITHUB_TOKEN` | GitHub personal access token |
| `GITHUB_REPOS` | Comma-separated repo list (optional, configured in yaml) |

## Keyboard Shortcuts

| Key | Action |
|-----|--------|
| `r` | Refresh all widgets |
| `a` | Toggle auto-refresh |
| `1-6` | Toggle individual widgets |
| `?` | Show help |
| `q` | Quit |

## Widgets

| Widget | Description | Data Sources |
|--------|-------------|--------------|
| `project_health` | Overall project progress | Local files |
| `active_work` | Current tasks in progress | Linear |
| `deviation_analysis` | AI-analyzed deviations (LLM) | Linear, Local |
| `stakeholders` | Team activity | GitHub, Linear |
| `github_activity` | Commits, PRs, issues | GitHub (4 repos) |
| `decisions_risks` | Pending decisions (LLM) | Local files |

## Running in Web Mode

For easier testing (opens in browser):

```bash
textual serve "python -m src.app ../plan/v1"
```

## Architecture

```
dashboard/
├── src/
│   ├── app.py              # Main Textual TUI
│   ├── widgets/            # Widget components (6 types)
│   ├── agents/             # LLM synthesis agent
│   ├── data/               # Data collectors (Local, GitHub, Linear)
│   └── config/             # YAML config + env overrides
├── tests/                  # Unit tests
├── test_apis.py            # API connection test
└── test_components.py      # Full component test
```

## Credentials

Create a `dashboard/.env` file with your API keys (see `.env.example`):

```bash
LINEAR_API_KEY=your_linear_api_key
LINEAR_TEAM_ID=your_linear_team_id
GITHUB_TOKEN=your_github_token
```

These are loaded automatically via `python-dotenv`.
