"""LLM factory. All LLM config comes from config/bridge_config.yaml — never
hardcode model names or keys in code."""

import os
from pathlib import Path

import yaml

CONFIG_PATH = Path(__file__).parent.parent / "config" / "bridge_config.yaml"


def make_llm(config_path: Path = CONFIG_PATH, api_key: str | None = None):
    cfg = yaml.safe_load(config_path.read_text())["llm"]
    # env overrides let cloud deploys flip to openai without touching the file
    provider = os.environ.get("LLM_PROVIDER", cfg["provider"])
    cfg["model"] = os.environ.get("LLM_MODEL", cfg["model"])
    if provider == "ollama":
        from langchain_community.chat_models import ChatOllama

        return ChatOllama(
            model=cfg["model"],
            base_url=cfg["base_url"],
            temperature=cfg["temperature"],
            format=cfg.get("format", ""),
        )
    if provider == "openai":
        from langchain_openai import ChatOpenAI

        # visitor-supplied key wins; falls back to the server's own key.
        # Keys live only in this client object — never logged, never stored.
        return ChatOpenAI(
            model=cfg["model"],
            temperature=cfg["temperature"],
            api_key=api_key or os.environ["OPENAI_API_KEY"],
        )
    raise ValueError(f"unknown llm provider {provider!r} in {config_path}")
