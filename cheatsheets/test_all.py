#!/usr/bin/env python3
"""Test all 5 orchestrators getting their configs from LaunchDarkly AI SDK 1.x."""

import asyncio
import os
from pathlib import Path

from dotenv import load_dotenv
from launchdarkly_ai_server import init_client, inspect_config, shutdown

load_dotenv(Path(__file__).parent.parent / ".env")


async def main() -> None:
    sdk_key = os.environ.get("LD_CHEATSHEET_SDK_KEY") or os.environ.get("LD_SDK_KEY")
    await init_client({"sdkKey": sdk_key})

    print("=" * 60)
    print("LaunchDarkly Orchestrator Routing Demo (AI SDK 1.x)")
    print("=" * 60)

    for orchestrator in ["strands", "langgraph", "llamaindex", "lyzr", "bedrock"]:
        context = {"kind": "user", "key": f"user-{orchestrator}", "orchestrator": orchestrator}
        inspected = await inspect_config("orchestrator-config", context)
        cfg = inspected.get("config") or {}
        prompt = cfg.get("instructions") or (cfg.get("messages") or [{}])[0].get("content", "N/A")

        print(f"\n[{orchestrator.upper()}]")
        print(f"  Enabled: {inspected.get('enabled')}")
        print(f"  Model:   {(cfg.get('model') or {}).get('name', 'N/A')}")
        print(f"  Prompt:  {prompt}")

    await shutdown()
    print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(main())
