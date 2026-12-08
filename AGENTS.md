# AGENTS.md

Comparative evaluation of multi-agent AI orchestrators (LangGraph, Strands, OpenAI Swarm, AutoGen) backed by LaunchDarkly AI SDK 1.x (`launchdarkly-ai-server>=1.1.0`, Python 3.12+).

## Names are contracts

- LaunchDarkly project key default: `orchestrator-agents` (`LD_AGENTS_PROJECT_KEY` / `LAUNCHDARKLY_PROJECT_KEY`).
- Agent AI config keys (defined in `config/research_gap_manifest.yaml`):
  - `approach-analyzer`
  - `contradiction-detector`
  - `gap-synthesizer`
- Context targeting attribute: `orchestrator` (`langgraph`, `strands`, `openai_swarm`, `autogen`).
- Shared LaunchDarkly integration module: `shared/launchdarkly.py` (`init_launchdarkly_client`, `inspect_agent_configs`, `record_agent_execution`, `pick_model_parameters`).
- Custom metrics (`shared/metrics.py`): `ai.generation.count`, `ai.generation.duration_ms`, `ai.tokens.total`, `ai.tokens.input`, `ai.tokens.output`, `ai.calculated_cost`.

## Branch map

- `main`: multi-orchestrator swarm comparison tutorial (`Compare LangGraph, Strands, and OpenAI Swarm with LaunchDarkly AI configs`).
- `tutorial/graph-experiments`: agent-graph experiment comparison branch (`launchdarkly-ai-server` 1.x).

## Setup and verification

- Python `>=3.12` with `uv`:
  - `uv sync`
  - `cp .env.example .env` (`LD_SDK_KEY`, `LD_API_KEY`, `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`).
- Offline tests (no API keys required):
  - `uv run pytest tests/ -v`
  - `uv run ruff check shared orchestrators cheatsheets tests`
- Bootstrap agents into LaunchDarkly:
  - `uv run python scripts/launchdarkly/bootstrap.py config/research_gap_manifest.yaml`
- Run an orchestrator:
  - `uv run python orchestrators/langgraph/run_gap_analysis.py --papers-json data/combined_ai_agent_papers.json`
  - `uv run python orchestrators/strands/run_gap_analysis.py --papers-json data/combined_ai_agent_papers.json`
  - `uv run python orchestrators/openai_swarm/run_gap_analysis.py --papers-json data/combined_ai_agent_papers.json`

## SDK 1.x guardrails

- Do not reintroduce `ldai` or `launchdarkly-server-sdk-ai` 0.x imports.
- Do not hardcode `temperature` in manifests or runner model constructors (`MODEL_PARAM_ALLOWLIST` in `shared/launchdarkly.py` omits `temperature` to keep runs comparable across orchestrators).
- Filter `model.parameters` through `pick_model_parameters()` rather than spreading raw config dicts into provider constructors.
- Extract LangChain message text via `AIMessage.text` before falling back to `content`.
- OpenTelemetry span content capture defaults to `True`; call `configure(options=SDKOptions(capture_content=False))` to suppress prompt and response text on spans.
