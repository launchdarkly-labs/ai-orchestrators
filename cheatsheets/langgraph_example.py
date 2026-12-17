#!/usr/bin/env python3
"""LangGraph + LaunchDarkly AI SDK 1.x example."""

import asyncio
import os
from pathlib import Path
from typing import Annotated, TypedDict

from dotenv import load_dotenv
from langchain_anthropic import ChatAnthropic
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from launchdarkly_ai_server import (
    create_handler,
    execute_and_track,
    init_client,
    inspect_config,
    shutdown,
)

load_dotenv(Path(__file__).parent.parent / ".env")


class State(TypedDict):
    messages: Annotated[list, add_messages]


async def run_langgraph_agent(prompt: str):
    sdk_key = os.environ.get("LD_CHEATSHEET_SDK_KEY") or os.environ.get("LD_SDK_KEY")
    await init_client({"sdkKey": sdk_key})

    context = {"kind": "user", "key": "langgraph-user", "orchestrator": "langgraph"}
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
        llm = ChatAnthropic(model=model_name)

        def chat(state: State):
            messages = [{"role": "system", "content": system_prompt}] + state["messages"]
            return {"messages": [llm.invoke(messages)]}

        graph = StateGraph(State)
        graph.add_node("chat", chat)
        graph.add_edge(START, "chat")
        graph.add_edge("chat", END)
        result = graph.compile().invoke({"messages": [{"role": "user", "content": user_input}]})
        last = result["messages"][-1]
        usage = getattr(last, "usage_metadata", None) or {}
        return {
            "output": last.text if hasattr(last, "text") else str(last.content),
            "usage": {
                "input_tokens": usage.get("input_tokens", 0),
                "output_tokens": usage.get("output_tokens", 0),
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
    print("LANGGRAPH + LAUNCHDARKLY 1.x TEST")
    print("=" * 60)
    print(f"\nResponse: {asyncio.run(run_langgraph_agent('What is 2+2? Reply in one word.'))}")
