# LaunchDarkly + Orchestrators Cheat Sheet

Route different orchestrators to different AI config variations.

## Test It

```bash
# With Anthropic API
python test_all_with_metrics.py

# With AWS Bedrock
export AWS_ACCESS_KEY_ID="..."
export AWS_SECRET_ACCESS_KEY="..."
export AWS_SESSION_TOKEN="..."  # if using SSO
export AWS_DEFAULT_REGION="us-west-2"
python test_all_with_metrics.py
```

Output:
```
[STRANDS]   -> "You are a helpful assistant running on Strands..."
[LANGGRAPH] -> "You are a helpful assistant running on LangGraph..."
[LLAMAINDEX]-> "You are a helpful assistant running on LlamaIndex..."
[LYZR]      -> "You are a helpful assistant running on Lyzr..."
```

## How It Works

```python
from launchdarkly_ai_server import (
    create_handler,
    execute_and_track,
    init_client,
    inspect_config,
    shutdown,
)

# Initialize LaunchDarkly AI SDK 1.x
await init_client({"sdkKey": sdk_key})

# Set orchestrator in context
context = {"kind": "user", "key": "user-123", "orchestrator": "strands"}

# Inspect the targeted variation for that orchestrator
inspected = await inspect_config("orchestrator-config", context)
# -> Returns Strands variation with its system prompt and model config

# Execute and emit AI Config Monitoring telemetry
tracked = await execute_and_track(
    config_key="orchestrator-config",
    config=inspected["config"],
    meta=inspected.get("meta") or {},
    user_context=context,
    handler=create_handler(("anthropic", "agent"), run_agent),
    user_input="What is 2+2?",
)
await shutdown()
```

## Targeting Rules

| `orchestrator` | Variation |
|----------------|-----------|
| `strands` | Strands Variation |
| `langgraph` | LangGraph Variation |
| `llamaindex` | LlamaIndex Variation |
| `lyzr` | Lyzr Variation |

## Files

| File | Description |
|------|-------------|
| `test_all_with_metrics.py` | Test all orchestrators (auto-detects Bedrock vs Anthropic) |
| `bedrock_example.py` | AWS Bedrock standalone example |
| `strands_example.py` | Strands framework example |
| `langgraph_example.py` | LangGraph framework example |
| `llamaindex_example.py` | LlamaIndex framework example |
| `lyzr_example.py` | Lyzr platform example |

## Project

https://app.launchdarkly.com/projects/orchestrator-cheatsheet/ai-configs/orchestrator-config
