#!/usr/bin/env python3
"""Strands + LaunchDarkly AI SDK 1.x example."""

import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from launchdarkly_ai_server import (
    create_handler,
    execute_and_track,
    init_client,
    inspect_config,
    shutdown,
)
from strands import Agent
from strands.models.anthropic import AnthropicModel

load_dotenv(Path(__file__).parent.parent / ".env")


async def run_strands_agent(prompt: str):
    sdk_key = os.environ.get("LD_CHEATSHEET_SDK_KEY") or os.environ.get("LD_SDK_KEY")
    await init_client({"sdkKey": sdk_key})

    context = {"kind": "user", "key": "strands-user", "orchestrator": "strands"}
    inspected = await inspect_config("orchestrator-config", context)
    if not inspected.get("enabled") or not inspected.get("config"):
        print("Config not enabled")
        await shutdown()
        return None

    cfg = inspected["config"]
    system_prompt = cfg.get("instructions") or (cfg.get("messages") or [{}])[0].get("content", "")
    model_name = (cfg.get("model") or {}).get("name") or "claude-haiku-5-5"
    provider_name = (cfg.get("provider") or {}).get("name") or "anthropic"
    print(f"System prompt from LD: {system_prompt}")

    async def _run(_cfg, user_input, _tools, _vars, _history):
        model = AnthropicModel(model_id=model_name)
        agent = Agent(model=model, system_prompt=system_prompt)
        response = agent(user_input)
        return {"output": str(response), "usage": {}}

    tracked = await execute_and_track(
        config_key="orchestrator-config",
        config=cfg,
        meta=inspected.get("meta") or {},
        user_context=context,
        handler=create_handler((provider_name, "agent"), _run),
        user_input=prompt,
    )
    await shutdown()
    return tracked["response"]


if __name__ == "__main__":
    print("=" * 60)
    print("STRANDS + LAUNCHDARKLY 1.x TEST")
    print("=" * 60)
    print(f"\nResponse: {asyncio.run(run_strands_agent('What is 2+2? Reply in one word.'))}")
