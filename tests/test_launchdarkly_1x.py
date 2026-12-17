"""Offline unit tests for shared LaunchDarkly AI SDK 1.x helpers and manifest."""

from __future__ import annotations

from pathlib import Path
import ast
import shutil
import subprocess
from unittest.mock import AsyncMock, MagicMock, patch

import yaml

from shared import launchdarkly as ld_shared
from shared.pricing import calculate_cost

REPO_ROOT = Path(__file__).parent.parent


def test_pick_model_parameters_filters_unlisted_keys() -> None:
    raw = {
        "max_tokens": 2048,
        "temperature": 0.2,
        "top_p": 0.9,
        "top_k": 40,
        "tools": [{"name": "cluster_approaches"}],
        "custom_knob": "drop-me",
    }
    assert ld_shared.pick_model_parameters(raw) == {"max_tokens": 2048}


def test_inspected_agent_config_extracts_model_and_tools() -> None:
    inspected = ld_shared.InspectedAgentConfig(
        key="approach-analyzer",
        name="Research Approach Analyzer",
        enabled=True,
        config={
            "model": {
                "name": "anthropic/claude-sonnet-5-5",
                "parameters": {"max_tokens": 4096},
            },
            "provider": {"name": "anthropic"},
            "instructions": "Analyze approaches.",
            "tools": {
                "cluster_approaches": {"name": "cluster_approaches"},
                "handoff_to_agent": {"name": "handoff_to_agent"},
            },
        },
        meta={"variationKey": "analyzer-claude", "version": 2},
    )
    assert inspected.model_name == "claude-sonnet-5-5"
    assert inspected.provider_name == "anthropic"
    assert inspected.variation_key == "analyzer-claude"
    assert inspected.tool_names == ["cluster_approaches", "handoff_to_agent"]


def test_record_agent_execution_emits_ai_monitoring_events() -> None:
    fake_client = MagicMock()
    inspected = ld_shared.InspectedAgentConfig(
        key="approach-analyzer",
        name="Research Approach Analyzer",
        enabled=True,
        config={
            "model": {"name": "claude-sonnet-5-5"},
            "provider": {"name": "anthropic"},
        },
        meta={"variationKey": "analyzer-claude", "version": 1},
    )
    ctx_dict = ld_shared.create_context_dict("run-123", orchestrator="langgraph", agent="approach-analyzer")

    track_data = ld_shared.record_agent_execution(
        fake_client,
        config_key="approach-analyzer",
        inspected=inspected,
        context_dict=ctx_dict,
        input_tokens=100,
        output_tokens=50,
        duration_seconds=1.5,
        errored=False,
    )

    assert track_data["variationKey"] == "analyzer-claude"
    event_keys = [call.args[0] for call in fake_client.track.call_args_list]
    assert event_keys == [
        "$ld:ai:duration:total",
        "$ld:ai:tokens:total",
        "$ld:ai:tokens:input",
        "$ld:ai:tokens:output",
        "$ld:ai:generation:success",
    ]


def test_manifest_has_no_hardcoded_temperature_and_uses_current_models() -> None:
    manifest_path = REPO_ROOT / "config" / "research_gap_manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text())
    for agent in manifest["project"]["ai_config"]:
        for variation in agent["variations"]:
            custom = variation.get("customParameters") or {}
            assert "temperature" not in custom
            model_id = variation["modelConfig"]["modelId"]
            assert model_id in {"claude-sonnet-5-5", "gpt-6-luna"}


def test_pricing_supports_current_models() -> None:
    assert calculate_cost("claude-sonnet-5-5", 1000, 1000) > 0
    assert calculate_cost("gpt-6-luna", 1000, 1000) > 0


def test_inspect_agent_configs_evaluates_all_items() -> None:
    items = [{"key": "approach-analyzer", "name": "Research Approach Analyzer"}]
    ctx_dict = ld_shared.create_context_dict("run-1", orchestrator="strands")

    with patch.object(
        ld_shared,
        "inspect_config",
        new=AsyncMock(
            return_value={
                "enabled": True,
                "config": {
                    "model": {"name": "claude-sonnet-5-5"},
                    "provider": {"name": "anthropic"},
                    "instructions": "Hello",
                },
                "meta": {"variationKey": "analyzer-claude", "version": 1},
            }
        ),
    ):
        inspected_map, metadata = ld_shared.inspect_agent_configs_sync(items, ctx_dict)

    assert metadata == {"approach-analyzer": "Research Approach Analyzer"}
    assert inspected_map["approach-analyzer"].enabled is True
    assert inspected_map["approach-analyzer"].model_name == "claude-sonnet-5-5"


def test_orchestrator_runners_have_no_undefined_names() -> None:
    ruff_bin = shutil.which("ruff")
    assert ruff_bin is not None, "ruff must be installed in the test environment"

    targets = [
        str(REPO_ROOT / "orchestrators" / "langgraph" / "run_gap_analysis.py"),
        str(REPO_ROOT / "orchestrators" / "openai_swarm" / "run_gap_analysis.py"),
        str(REPO_ROOT / "orchestrators" / "strands" / "run_gap_analysis.py"),
        str(REPO_ROOT / "orchestrators" / "autogen" / "run_gap_analysis.py"),
    ]
    proc = subprocess.run(
        [ruff_bin, "check", "--select", "F821,E9", *targets],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Undefined names or syntax errors found:\n{proc.stdout}\n{proc.stderr}"


def test_openai_swarm_passes_launchdarkly_model_to_agent() -> None:
    from orchestrators.openai_swarm import run_gap_analysis as swarm_runner

    agent_specs = [
        {
            "key": "approach-analyzer",
            "name": "Research Approach Analyzer",
            "model": "gpt-6-luna",
            "instructions": "Analyze paper approaches.",
            "tools": [],
        }
    ]

    with patch("swarm.Swarm", return_value=MagicMock()):
        _, entry_agent, agent_dict = swarm_runner.create_swarm_from_launchdarkly(
            agent_specs=agent_specs,
            entry_point_key="approach-analyzer",
        )

    assert entry_agent.model == "gpt-6-luna"
    assert agent_dict["approach-analyzer"].model == "gpt-6-luna"

    source = (REPO_ROOT / "orchestrators" / "openai_swarm" / "run_gap_analysis.py").read_text()
    tree = ast.parse(source)
    agent_calls = [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "Agent"
    ]
    assert agent_calls, "Expected Agent(...) call in OpenAI Swarm runner"
    assert any(
        any(kw.arg == "model" for kw in call.keywords)
        for call in agent_calls
    ), "OpenAI Swarm Agent(...) call must pass model= from LaunchDarkly config"
