"""Unit tests for the JSON-RPC client, with the HTTP layer mocked (no lab needed)."""
from unittest.mock import MagicMock, patch

import pytest

from netauto.client import SRLClient, SRLError


def fake_response(body: dict) -> MagicMock:
    r = MagicMock()
    r.json.return_value = body
    return r


@patch("netauto.client.requests.post")
def test_set_sends_jsonrpc_payload(post):
    post.return_value = fake_response({"jsonrpc": "2.0", "id": 1, "result": [{}]})
    cmds = [{"action": "update", "path": "/interface[name=ethernet-1/1]", "value": {"description": "x"}}]
    SRLClient("10.0.0.1").set(cmds)
    url = post.call_args.args[0]
    payload = post.call_args.kwargs["json"]
    assert url == "http://10.0.0.1/jsonrpc"
    assert payload["method"] == "set"
    assert payload["params"] == {"commands": cmds}


@patch("netauto.client.requests.post")
def test_validate_raises_device_error(post):
    post.return_value = fake_response({"jsonrpc": "2.0", "id": 1,
                                       "error": {"code": -1, "message": "Leafref destination does not exist"}})
    with pytest.raises(SRLError, match="Leafref"):
        SRLClient("10.0.0.1").validate([{"action": "update", "path": "/x", "value": {}}])


@patch("netauto.client.requests.post")
def test_get_returns_first_result(post):
    post.return_value = fake_response({"jsonrpc": "2.0", "id": 1, "result": ["established"]})
    assert SRLClient("10.0.0.1").get("/some/path") == "established"


@patch("netauto.client.requests.post")
def test_rollback_replaces_root(post):
    post.return_value = fake_response({"jsonrpc": "2.0", "id": 1, "result": [{}]})
    SRLClient("10.0.0.1").replace_running({"interface": []})
    cmd = post.call_args.kwargs["json"]["params"]["commands"][0]
    assert cmd == {"action": "replace", "path": "/", "value": {"interface": []}}
