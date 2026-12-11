from pathlib import Path

import yaml

INTENT = Path(__file__).parent.parent / "intent" / "fabric.yaml"


def test_intent_loads():
    data = yaml.safe_load(INTENT.read_text())
    assert {"fabric", "devices", "links", "vlans"} <= data.keys()


def test_loopbacks_unique():
    devices = yaml.safe_load(INTENT.read_text())["devices"]
    loopbacks = [d["loopback"] for d in devices.values()]
    assert len(loopbacks) == len(set(loopbacks))
