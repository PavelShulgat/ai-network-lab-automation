"""Thin JSON-RPC client for Nokia SR Linux.

Docs: https://learn.srlinux.dev/ (JSON-RPC management interface)
"""
import requests


class SRLClient:
    def __init__(self, host: str, user: str = "admin", password: str = "NokiaSrl1!"):
        self.url = f"http://{host}/jsonrpc"
        self.auth = (user, password)
        self._id = 0

    def _call(self, method: str, params: dict) -> dict:
        self._id += 1
        payload = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params}
        r = requests.post(self.url, json=payload, auth=self.auth, timeout=10)
        r.raise_for_status()
        data = r.json()
        if "error" in data:
            raise RuntimeError(data["error"])
        return data["result"]

    def get(self, path: str, datastore: str = "state") -> dict:
        """Read data, e.g. get('/network-instance[name=default]/protocols/bgp')."""
        return self._call("get", {"commands": [{"path": path, "datastore": datastore}]})

    def cli(self, *commands: str) -> dict:
        """Run CLI commands (handy for 'show' commands)."""
        return self._call("cli", {"commands": list(commands)})

    def validate(self, updates: list[dict]) -> dict:
        """Dry-run: device checks the config without committing.

        TODO (Day 4): use method 'validate' with the same params as set().
        """
        raise NotImplementedError

    def set(self, updates: list[dict]) -> dict:
        """Commit config. updates = [{"action": "update", "path": ..., "value": ...}]

        TODO (Day 3)
        """
        raise NotImplementedError
