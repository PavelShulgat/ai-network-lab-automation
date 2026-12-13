"""Post-deploy checks: does the network actually work the way the intent says?"""
from __future__ import annotations

import subprocess
from dataclasses import dataclass

from netauto.client import SRLClient
from netauto.intent import device_context, remote_subnets


@dataclass
class CheckResult:
    name: str
    ok: bool
    detail: str = ""


def check_bgp(intent: dict, name: str, client: SRLClient) -> list[CheckResult]:
    """Every BGP neighbor that the intent implies must be 'established'."""
    results = []
    for n in device_context(intent, name)["neighbors"]:
        path = (f"/network-instance[name=default]/protocols/bgp/"
                f"neighbor[peer-address={n['ip']}]/session-state")
        try:
            state = client.get(path)
        except Exception as e:  # noqa: BLE001 - report any failure as a failed check
            state = f"error: {e}"
        results.append(CheckResult(f"{name}: BGP to {n['peer']} ({n['ip']})",
                                   state == "established", str(state)))
    return results


def check_routes(intent: dict, name: str, client: SRLClient) -> list[CheckResult]:
    """Host subnets of the other leafs must be in this device's route table."""
    results = []
    if intent["devices"][name]["role"] != "leaf":
        return results
    for prefix in remote_subnets(intent, name):
        path = f"/network-instance[name=default]/route-table/ipv4-unicast/route[ipv4-prefix={prefix}]"
        try:
            routes = client.get(path).get("route", [])
            active = [r for r in routes if r.get("active")]
            ok, detail = bool(active), (active[0]["route-type"] if active else "missing")
        except Exception as e:  # noqa: BLE001
            ok, detail = False, f"error: {e}"
        results.append(CheckResult(f"{name}: route to {prefix}", ok, detail))
    return results


def check_ping(intent: dict, src: str, dst_ip: str, count: int = 3) -> CheckResult:
    """Ping from a lab host container (docker exec), e.g. h1 -> 192.168.20.10."""
    container = f"clab-{intent['fabric']['name']}-{src}"
    cmd = ["docker", "exec", container, "ping", "-c", str(count), "-W", "1", dst_ip]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        summary = next((l for l in p.stdout.splitlines() if "packet loss" in l), p.stderr.strip())
        return CheckResult(f"ping {src} -> {dst_ip}", p.returncode == 0, summary)
    except (OSError, subprocess.TimeoutExpired) as e:
        return CheckResult(f"ping {src} -> {dst_ip}", False, str(e))


def run_checks(intent: dict, clients: dict[str, SRLClient]) -> list[CheckResult]:
    """Run the checks listed under 'checks:' in the intent."""
    results: list[CheckResult] = []
    for check in intent.get("checks", []):
        kind = check["type"]
        if kind == "bgp_established":
            for name, client in clients.items():
                results += check_bgp(intent, name, client)
        elif kind == "routes_present":
            for name, client in clients.items():
                results += check_routes(intent, name, client)
        elif kind == "ping":
            results.append(check_ping(intent, check["from"], check["to"]))
        else:
            results.append(CheckResult(f"unknown check type '{kind}'", False))
    return results
