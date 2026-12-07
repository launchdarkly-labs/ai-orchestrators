# AI Orchestrator Comparison

Comparative evaluation of AI orchestrator frameworks (LangGraph, Strands, OpenAI Swarm, and AutoGen) sharing centralized [LaunchDarkly AI configs](https://launchdarkly.com/docs/home/agentcontrol?utm_source=github&utm_medium=referral&utm_campaign=devrel_fy27&utm_content=scarlett_ai_orchestrators) via `launchdarkly-ai-server` 1.x (Python 3.12+). Need an account? [Sign up for LaunchDarkly](https://app.launchdarkly.com/signup?utm_source=github&utm_medium=referral&utm_campaign=devrel_fy27&utm_content=scarlett_ai_orchestrators).

## Repository Structure

- **orchestrators/** - Framework-specific implementations (Strands, LangGraph, AutoGen, OpenAI Swarm)
- **shared/** - Code shared across all orchestrators (LaunchDarkly AI SDK 1.x client & telemetry, metadata, pricing, tools, prompts)
- **config/** - Static configuration manifests (`config/research_gap_manifest.yaml`)
- **data/** - Input paper datasets
- **scripts/** - Executable scripts (bootstrap, download, PDF generation)
- **cheatsheets/** - Minimal single-file framework examples using `launchdarkly-ai-server` 1.x
- **reports/** - Sample comparison outputs

## Setup

### 1. Install Dependencies (Python 3.12+)

```bash
uv sync
```

Or with pip:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure Environment

Create `.env` with your API keys:

```bash
# LaunchDarkly (required)
LD_SDK_KEY=sdk-key-xxxxx
LD_API_KEY=api-key-xxxxx
LAUNCHDARKLY_PROJECT_KEY=orchestrator-agents

# Model Provider API Keys (at least one required)
ANTHROPIC_API_KEY=sk-ant-xxxxx
OPENAI_API_KEY=sk-xxxxx

# AWS (optional - for Bedrock models)
AWS_PROFILE=your-profile
AWS_REGION=us-east-1
```

By default, `launchdarkly-ai-server` 1.x captures prompt and response content on OpenTelemetry spans. To disable content capture, call `configure(options=SDKOptions(capture_content=False))` during startup.

### 3. Bootstrap LaunchDarkly Agents

```bash
uv run python scripts/launchdarkly/bootstrap.py config/research_gap_manifest.yaml
```

Verify that the three agents are enabled in **Agent management** > **Agents** in the LaunchDarkly UI:
- `approach-analyzer`
- `contradiction-detector`
- `gap-synthesizer`

### 4. Download Papers (Optional)

```bash
uv run python scripts/download_papers.py
```

Pre-downloaded datasets are also included under `data/` (for example, `data/combined_ai_agent_papers.json`).

## Running Gap Analysis

All orchestrator runners accept `--papers-json` and load all agent prompts, models, and tools dynamically from LaunchDarkly via `shared/launchdarkly.py`:

### With Strands

```bash
uv run python orchestrators/strands/run_gap_analysis.py --papers-json data/combined_ai_agent_papers.json
```

### With LangGraph

```bash
uv run python orchestrators/langgraph/run_gap_analysis.py --papers-json data/combined_ai_agent_papers.json
```

### With OpenAI Swarm

```bash
uv run python orchestrators/openai_swarm/run_gap_analysis.py --papers-json data/combined_ai_agent_papers.json
```

### With AutoGen

```bash
uv run python orchestrators/autogen/run_gap_analysis.py --papers-json data/combined_ai_agent_papers.json
```

## Verification

Run the offline unit test suite (no API keys required):

```bash
uv run pytest tests/ -v
```
