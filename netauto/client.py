"""Thin JSON-RPC client for Nokia SR Linux.

Docs: https://learn.srlinux.dev/ (JSON-RPC management interface)

Every call is an HTTP POST to http://<mgmt-ip>/jsonrpc with a JSON-RPC 2.0 body.
Config changes are lists of {"action": "update"|"replace"|"delete", "path": ..., "value": ...}.
"""
from __future__ import annotations

import os

import requests


class SRLError(RuntimeError):
    """The device rejected a request (e.g. invalid config). The message is SR Linux's own error."""


class SRLClient:
    def __init__(self, host: str, user: str | None = None, password: str | None = None,
                 timeout: int = 30):
        self.host = host
        self.url = f"http://{host}/jsonrpc"
        self.auth = (user or os.getenv("SRL_USER", "admin"),
                     password or os.getenv("SRL_PASSWORD", "NokiaSrl1!"))
        self.timeout = timeout
        self._id = 0

    def _call(self, method: str, params: dict) -> list:
        self._id += 1
        payload = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params}
        r = requests.post(self.url, json=payload, auth=self.auth, timeout=self.timeout)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise SRLError(data["error"].get("message", data["error"]))
        return data["result"]

    # --- read ---
    def get(self, path: str, datastore: str = "state"):
        """Read one path, e.g. get('/network-instance[name=default]/protocols/bgp')."""
        return self._call("get", {"commands": [{"path": path, "datastore": datastore}]})[0]

    def get_running(self) -> dict:
        """The full running configuration (used for backups and rollback)."""
        return self.get("/", datastore="running")

    def cli(self, *commands: str) -> list:
        """Run CLI commands (handy for 'show' commands)."""
        return self._call("cli", {"commands": list(commands)})

    # --- write ---
    def validate(self, commands: list[dict]) -> None:
        """Dry-run: the device checks the change against its full config without committing.

        Raises SRLError with the device's reason if the change would be rejected.
        """
        self._call("validate", {"commands": commands})

    def set(self, commands: list[dict]) -> None:
        """Apply and commit a change. All commands commit together or not at all."""
        self._call("set", {"commands": commands})

    def replace_running(self, config: dict) -> None:
        """Rollback: replace the whole running config with a saved copy."""
        self.set([{"action": "replace", "path": "/", "value": config}])
