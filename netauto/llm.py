"""LLM helpers: config drafting and change summaries.

The LLM output is only a draft. Every result must still go through validate + verify.
"""
import os

SYSTEM_PROMPT = """You are a network engineer generating Nokia SR Linux configuration.
Return ONLY JSON: a list of {"action": "update", "path": <yang path>, "value": <object>}.
Do not invent interfaces, IPs or ASNs that are not in the intent."""


def draft_config(device: str, intent: dict) -> list[dict]:
    # TODO (Day 4): call OpenAI / Azure OpenAI with SYSTEM_PROMPT + device intent,
    # parse JSON, reject anything that doesn't match the intent
    raise NotImplementedError


def summarize_change(diff: str) -> str:
    # TODO (Day 5): plain-English explanation of a config diff for the docs
    raise NotImplementedError


def api_key() -> str:
    key = os.getenv("OPENAI_API_KEY") or os.getenv("AZURE_OPENAI_API_KEY")
    if not key:
        raise RuntimeError("Set OPENAI_API_KEY or AZURE_OPENAI_API_KEY in .env")
    return key
