#!/usr/bin/env python3
"""Test all orchestrators with AI SDK 1.x metrics tracking (Anthropic or Bedrock)."""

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


async def main() -> None:
    sdk_key = os.environ.get("LD_CHEATSHEET_SDK_KEY") or os.environ.get("LD_SDK_KEY")
    await init_client({"sdkKey": sdk_key})

    use_bedrock = os.environ.get("AWS_ACCESS_KEY_ID") is not None
    if use_bedrock:
        import boto3

        region = os.environ.get("AWS_DEFAULT_REGION", "us-west-2")
        bedrock = boto3.client("bedrock-runtime", region_name=region)
        print(f"Using AWS Bedrock (region: {region})")
    else:
        import anthropic

        anthropic_client = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        print("Using Anthropic API")

    print("=" * 60)
    print("LaunchDarkly Orchestrator Routing + Metrics Demo (AI SDK 1.x)")
    print("=" * 60)

    for orchestrator in ["strands", "langgraph", "llamaindex", "lyzr", "bedrock"]:
        context = {"kind": "user", "key": f"user-{orchestrator}", "orchestrator": orchestrator}
        inspected = await inspect_config("orchestrator-config", context)
        cfg = inspected.get("config") or {}
        system_prompt = cfg.get("instructions") or (cfg.get("messages") or [{}])[0].get("content", "")
        model_name = (cfg.get("model") or {}).get("name") or "claude-haiku-5-5"
        provider_name = (cfg.get("provider") or {}).get("name") or "anthropic"

        print(f"\n[{orchestrator.upper()}]")
        print(f"  Prompt: {system_prompt[:50]}...")
        if not inspected.get("enabled") or not cfg:
            continue

        async def _run(_cfg, user_input, _tools, _vars, _history):
            if use_bedrock:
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

            response = anthropic_client.messages.create(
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

        try:
            tracked = await execute_and_track(
                config_key="orchestrator-config",
                config=cfg,
                meta=inspected.get("meta") or {},
                user_context=context,
                handler=create_handler((provider_name, "messages"), _run),
                user_input="What is 2+2? Reply in one word.",
            )
            usage = tracked["usage"]
            print(f"  Response: {tracked['response']}")
            print(f"  Tokens: {usage['input']} in / {usage['output']} out")
            print("  [Metrics tracked]")
        except Exception as exc:
            print(f"  Error: {exc}")

    await shutdown()
    print("\n" + "=" * 60)
    print("Metrics sent to LaunchDarkly!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
