#!/usr/bin/env python3
"""AWS Bedrock + LaunchDarkly AI SDK 1.x example."""

import asyncio
import os
from pathlib import Path

import boto3
from dotenv import load_dotenv
from launchdarkly_ai_server import (
    create_handler,
    execute_and_track,
    init_client,
    inspect_config,
    shutdown,
)

load_dotenv(Path(__file__).parent.parent / ".env")


async def run_bedrock_agent(prompt: str, orchestrator: str = "bedrock"):
    sdk_key = os.environ.get("LD_CHEATSHEET_SDK_KEY") or os.environ.get("LD_SDK_KEY")
    await init_client({"sdkKey": sdk_key})

    context = {"kind": "user", "key": f"user-{orchestrator}", "orchestrator": orchestrator}
    inspected = await inspect_config("orchestrator-config", context)
    if not inspected.get("enabled") or not inspected.get("config"):
        print("Config not enabled")
        await shutdown()
        return None

    cfg = inspected["config"]
    system_prompt = cfg.get("instructions") or (cfg.get("messages") or [{}])[0].get("content", "")
    model_id = (cfg.get("model") or {}).get("name") or "us.anthropic.claude-haiku-5-5-v1:0"
    provider_name = (cfg.get("provider") or {}).get("name") or "bedrock"
    region = os.environ.get("AWS_DEFAULT_REGION", "us-west-2")
    bedrock = boto3.client("bedrock-runtime", region_name=region)

    async def _run(_cfg, user_input, _tools, _vars, _history):
        response = bedrock.converse(
            modelId=model_id,
            messages=[{"role": "user", "content": [{"text": user_input}]}],
            system=[{"text": system_prompt}],
            inferenceConfig={"maxTokens": 256},
        )
        usage = response.get("usage") or {}
        return {
            "output": response["output"]["message"]["content"][0]["text"],
            "usage": {
                "input_tokens": usage.get("inputTokens", 0),
                "output_tokens": usage.get("outputTokens", 0),
            },
        }

    tracked = await execute_and_track(
        config_key="orchestrator-config",
        config=cfg,
        meta=inspected.get("meta") or {},
        user_context=context,
        handler=create_handler((provider_name, "messages"), _run),
        user_input=prompt,
    )
    await shutdown()
    return tracked["response"]


if __name__ == "__main__":
    print("=" * 60)
    print("BEDROCK + LAUNCHDARKLY 1.x TEST")
    print("=" * 60)
    print(f"Response: {asyncio.run(run_bedrock_agent('What is 2+2? Reply in one word.'))}")
