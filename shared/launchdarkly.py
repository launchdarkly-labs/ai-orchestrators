"""Shared LaunchDarkly AI SDK 1.x initialization, config inspection, and telemetry.

Uses ``launchdarkly-ai-server`` 1.x (``init_client``, ``inspect_config``,
``make_track_data``, ``to_ld_context``, ``shutdown``) across all orchestrator
runners and cheatsheet examples.

By default, ``launchdarkly-ai-server`` 1.x captures prompt and response content
on OpenTelemetry spans. To disable span content capture, call::

    from launchdarkly_ai_server import SDKOptions, configure
    configure(options=SDKOptions(capture_content=False))
"""

from __future__ import annotations

import asyncio
import os
import uuid
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

import requests
from launchdarkly_ai_server import (
    GraphNode,
    get_client,
    init_client,
    inspect_config,
    make_track_data,
    shutdown,
    to_ld_context,
)
from ldclient import Context

# Explicit allowlist of provider model parameters (never spread raw config
# parameters into provider constructors).
MODEL_PARAM_ALLOWLIST = frozenset(
    {
        "max_tokens",
        "max_completion_tokens",
        "stop",
        "stop_sequences",
        "top_p",
        "top_k",
        "seed",
        "reasoning_effort",
    }
)


@dataclass
class InspectedAgentConfig:
    """One agent AI config resolved via ``launchdarkly_ai_server.inspect_config``."""

    key: str
    name: str
    enabled: bool
    config: dict[str, Any] = field(default_factory=dict)
    meta: dict[str, Any] = field(default_factory=dict)

    @property
    def model_name(self) -> str:
        raw = (self.config.get("model") or {}).get("name") or "claude-sonnet-5-5"
        return raw.removeprefix("anthropic/")

    @property
    def provider_name(self) -> str:
        return (self.config.get("provider") or {}).get("name") or "anthropic"

    @property
    def instructions(self) -> str:
        if self.config.get("instructions"):
            return str(self.config["instructions"])
        messages = self.config.get("messages") or []
        for msg in messages:
            if isinstance(msg, Mapping) and msg.get("role") == "system":
                return str(msg.get("content") or "")
        return ""

    @property
    def parameters(self) -> dict[str, Any]:
        return dict((self.config.get("model") or {}).get("parameters") or {})

    @property
    def custom(self) -> dict[str, Any]:
        return dict((self.config.get("model") or {}).get("custom") or {})

    @property
    def tool_names(self) -> list[str]:
        """Return all tool names attached to the active variation (SEC-9507)."""
        names: list[str] = []
        raw_tools = self.config.get("tools")
        if isinstance(raw_tools, Mapping):
            names.extend(str(k) for k in raw_tools.keys())
        elif isinstance(raw_tools, list):
            for item in raw_tools:
                if isinstance(item, Mapping) and item.get("name"):
                    names.append(str(item["name"]))
                elif isinstance(item, str):
                    names.append(item)

        param_tools = self.parameters.get("tools") or []
        if isinstance(param_tools, list):
            for item in param_tools:
                name = str(item.get("name")) if isinstance(item, Mapping) and item.get("name") else str(item)
                if name and name not in names:
                    names.append(name)
        return names

    @property
    def variation_key(self) -> str:
        return str(self.meta.get("variationKey") or "unknown")


def pick_model_parameters(
    parameters: Mapping[str, Any] | None,
    *,
    allowlist: frozenset[str] = MODEL_PARAM_ALLOWLIST,
) -> dict[str, Any]:
    """Filter model parameters through an explicit provider allowlist."""
    if not parameters:
        return {}
    return {
        key: value
        for key, value in parameters.items()
        if key in allowlist and value is not None
    }


async def init_launchdarkly_client(sdk_key: str | None = None) -> Any:
    """Initialize the LaunchDarkly AI SDK 1.x client and return the LD client.

    Raises:
        ValueError: If no SDK key is provided or set in ``LD_SDK_KEY``.
        RuntimeError: If LaunchDarkly rejects the key or times out after 10s.
    """
    resolved_key = sdk_key or os.getenv("LD_SDK_KEY") or os.getenv("LAUNCHDARKLY_SDK_KEY")
    if not resolved_key:
        raise ValueError("LD_SDK_KEY not found")

    await init_client({"sdkKey": resolved_key})
    return get_client()


def init_launchdarkly_client_sync(sdk_key: str | None = None) -> Any:
    """Synchronous wrapper around ``init_launchdarkly_client`` for sync runners."""
    return asyncio.run(init_launchdarkly_client(sdk_key=sdk_key))


async def shutdown_launchdarkly() -> None:
    """Flush pending events and close the LaunchDarkly AI SDK client."""
    await shutdown()


def shutdown_launchdarkly_sync() -> None:
    """Synchronous wrapper around ``shutdown_launchdarkly``."""
    asyncio.run(shutdown_launchdarkly())


def fetch_agent_configs_from_api(
    ld_api_key: str | None = None,
    project_key: str | None = None,
    timeout: int = 30,
) -> list[dict[str, Any]]:
    """Fetch AI config metadata from the LaunchDarkly REST API."""
    api_key = ld_api_key or os.getenv("LD_API_KEY")
    if not api_key:
        raise ValueError("LD_API_KEY not found")

    resolved_project = (
        project_key
        or os.getenv("LD_AGENTS_PROJECT_KEY")
        or os.getenv("LAUNCHDARKLY_PROJECT_KEY")
        or "orchestrator-agents"
    )
    url = f"https://app.launchdarkly.com/api/v2/projects/{resolved_project}/ai-configs"
    response = requests.get(url, headers={"Authorization": api_key}, timeout=timeout)
    response.raise_for_status()
    items = response.json().get("items", [])
    if not items:
        raise RuntimeError(f"No AI configs found in project {resolved_project}")
    return items


def create_context_dict(
    execution_id: str,
    orchestrator: str | None = None,
    agent: str | None = None,
    **additional_attrs: Any,
) -> dict[str, Any]:
    """Build a LaunchDarkly user context dict for AI SDK 1.x calls."""
    ctx: dict[str, Any] = {"kind": "user", "key": execution_id}
    if orchestrator:
        ctx["orchestrator"] = orchestrator
    if agent:
        ctx["agent"] = agent
    ctx.update(additional_attrs)
    return ctx


def create_context(
    execution_id: str,
    orchestrator: str | None = None,
    agent: str | None = None,
    **additional_attrs: Any,
) -> Context:
    """Build a LaunchDarkly ``Context`` object for custom event tracking."""
    return Context.from_dict(
        create_context_dict(
            execution_id,
            orchestrator=orchestrator,
            agent=agent,
            **additional_attrs,
        )
    )


async def inspect_agent_configs(
    items: list[dict[str, Any]],
    context_dict: dict[str, Any],
) -> tuple[dict[str, InspectedAgentConfig], dict[str, str]]:
    """Evaluate all discovered agent configs via ``inspect_config``."""
    inspected_map: dict[str, InspectedAgentConfig] = {}
    agent_metadata: dict[str, str] = {}

    for item in items:
        key = item.get("key")
        if not key:
            continue
        name = (item.get("name") or key).strip()
        agent_metadata[key] = name
        result = await inspect_config(key, context_dict)
        inspected_map[key] = InspectedAgentConfig(
            key=key,
            name=name,
            enabled=bool(result.get("enabled") and result.get("config")),
            config=result.get("config") or {},
            meta=result.get("meta") or {},
        )

    return inspected_map, agent_metadata


def inspect_agent_configs_sync(
    items: list[dict[str, Any]],
    context_dict: dict[str, Any],
) -> tuple[dict[str, InspectedAgentConfig], dict[str, str]]:
    """Synchronous wrapper around ``inspect_agent_configs``."""
    return asyncio.run(inspect_agent_configs(items, context_dict))


def record_agent_execution(
    ld_client: Any,
    *,
    config_key: str,
    inspected: InspectedAgentConfig,
    context_dict: dict[str, Any],
    input_tokens: int = 0,
    output_tokens: int = 0,
    duration_seconds: float = 0.0,
    errored: bool = False,
) -> dict[str, Any]:
    """Emit AI Config Monitoring telemetry events for one orchestrator agent run.

    Uses ``make_track_data`` and ``to_ld_context`` from ``launchdarkly-ai-server``
    1.x so duration, token counts, and success/error share one ``runId`` and
    attribute cleanly to the served variation.
    """
    track_data = make_track_data(
        GraphNode(key=config_key, config=inspected.config, meta=inspected.meta),
        "",
        str(uuid.uuid4()),
    )
    track_data.pop("graphKey", None)
    ld_ctx = to_ld_context(ld_client, context_dict)

    if duration_seconds > 0:
        ld_client.track(
            "$ld:ai:duration:total",
            ld_ctx,
            track_data,
            int(duration_seconds * 1000),
        )

    total_tokens = int(input_tokens) + int(output_tokens)
    if total_tokens > 0:
        ld_client.track("$ld:ai:tokens:total", ld_ctx, track_data, total_tokens)
    if input_tokens > 0:
        ld_client.track("$ld:ai:tokens:input", ld_ctx, track_data, int(input_tokens))
    if output_tokens > 0:
        ld_client.track("$ld:ai:tokens:output", ld_ctx, track_data, int(output_tokens))

    if errored:
        ld_client.track("$ld:ai:generation:error", ld_ctx, track_data, 1)
    else:
        ld_client.track("$ld:ai:generation:success", ld_ctx, track_data, 1)

    return track_data
