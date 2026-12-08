#!/usr/bin/env python3
"""Lyzr + LaunchDarkly AI SDK 1.x example."""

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

load_dotenv(Path(__file__).parent.parent / ".env")


async def run_lyzr_agent(prompt: str):
    sdk_key = os.environ.get("LD_CHEATSHEET_SDK_KEY") or os.environ.get("LD_SDK_KEY")
    await init_client({"sdkKey": sdk_key})

    context = {"kind": "user", "key": "lyzr-user", "orchestrator": "lyzr"}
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
        if os.environ.get("AWS_ACCESS_KEY_ID"):
            import boto3

            bedrock = boto3.client(
                "bedrock-runtime",
                region_name=os.environ.get("AWS_DEFAULT_REGION", "us-west-2"),
            )
            response = bedrock.converse(
                modelId=model_name,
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

        import anthropic

        client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        response = client.messages.create(
            model=model_name,
            max_tokens=256,
            system=system_prompt,
            messages=[{"role": "user", "content": user_input}],
        )
        return {
            "output": response.content[0].text,
            "usage": {
                "input_tokens": response.usage.input_tokens,
                "output_tokens": response.usage.output_tokens,
            },
        }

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
    print("LYZR + LAUNCHDARKLY 1.x TEST")
    print("=" * 60)
    print(f"\nResponse: {asyncio.run(run_lyzr_agent('What is 2+2? Reply in one word.'))}")
