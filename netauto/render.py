"""Render per-device configs from the intent with Jinja2 templates."""
from __future__ import annotations

import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from netauto.intent import device_context

TEMPLATES = Path(__file__).parent.parent / "templates"
ALLOWED_ACTIONS = {"update", "replace", "delete"}

_env = Environment(loader=FileSystemLoader(TEMPLATES), undefined=StrictUndefined,
                   trim_blocks=True, lstrip_blocks=True)


def render_device(intent: dict, name: str) -> list[dict]:
    """Return the list of JSON-RPC config commands for one device."""
    ctx = device_context(intent, name)
    text = _env.get_template(f"{ctx['role']}.json.j2").render(d=ctx)
    return json.loads(text)


def check_schema(commands: list[dict]) -> list[str]:
    """Basic structure check before anything is sent to a device. Returns a list of problems."""
    problems = []
    if not isinstance(commands, list) or not commands:
        return ["config must be a non-empty list of commands"]
    for i, c in enumerate(commands):
        if not isinstance(c, dict):
            problems.append(f"command {i}: not an object")
            continue
        if c.get("action") not in ALLOWED_ACTIONS:
            problems.append(f"command {i}: action must be one of {sorted(ALLOWED_ACTIONS)}")
        if not str(c.get("path", "")).startswith("/"):
            problems.append(f"command {i}: path must start with '/'")
        if c.get("action") != "delete" and "value" not in c:
            problems.append(f"command {i}: '{c.get('action')}' needs a value")
    return problems


def write_build(intent: dict, out_dir: Path) -> list[Path]:
    """Render every device in the intent to build/<device>.json."""
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for name in intent["devices"]:
        path = out_dir / f"{name}.json"
        path.write_text(json.dumps(render_device(intent, name), indent=2) + "\n", encoding="utf-8")
        paths.append(path)
    return paths
