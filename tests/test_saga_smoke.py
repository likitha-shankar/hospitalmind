"""Smoke test: SAGA imports, ActionsAgent runs against Ollama per bridge_config.yaml.
Skips when Ollama isn't running — it's a live integration check, not a unit test."""

import socket
from pathlib import Path

import pytest
import yaml


def _ollama_up() -> bool:
    try:
        with socket.create_connection(("localhost", 11434), timeout=1):
            return True
    except OSError:
        return False


pytestmark = pytest.mark.skipif(not _ollama_up(), reason="Ollama not running")
from fable_saga.actions import ActionsAgent, Skill
from langchain_community.chat_models import ChatOllama

CONFIG = yaml.safe_load(
    (Path(__file__).parent.parent / "config" / "bridge_config.yaml").read_text()
)["llm"]


@pytest.mark.asyncio
async def test_actions_agent_generates_actions():
    assert CONFIG["provider"] == "ollama"
    llm = ChatOllama(
        model=CONFIG["model"],
        base_url=CONFIG["base_url"],
        temperature=CONFIG["temperature"],
        format=CONFIG["format"],
    )
    agent = ActionsAgent(llm=llm)
    skills = [
        Skill(
            name="wait",
            description="Do nothing this tick",
            parameters={"reason": "<str: why waiting>"},
        )
    ]
    result = await agent.generate_actions(
        context="You are a triage nurse. The waiting room is empty.",
        skills=skills,
        max_tries=2,
    )
    assert result.error is None, f"SAGA error: {result.error}"
    assert result.options, "SAGA returned no actions"
    assert result.options[0].skill
    # llama3.2 may invent skill names outside the provided list — SAGA does not
    # validate them, so ActionExecutor must reject unknown skills at execution time
