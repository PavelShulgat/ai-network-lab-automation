"""Load the network intent (intent/fabric.yaml) and derive per-device data from it.

The intent only says *what* the network should look like (devices, links, VLANs).
Everything else, such as the /31 address on each link or the BGP neighbor list,
is computed here, so it can never get out of sync with the intent.
"""
from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from pathlib import Path

import yaml

DEFAULT_INTENT = Path(__file__).parent.parent / "intent" / "fabric.yaml"


@dataclass
class Link:
    """A point-to-point fabric link between a leaf and a spine, with its /31."""
    leaf: str
    leaf_if: str
    spine: str
    spine_if: str
    subnet: ipaddress.IPv4Network

    @property
    def spine_ip(self) -> str:  # convention: spine gets the even (first) address
        return str(self.subnet[0])

    @property
    def leaf_ip(self) -> str:   # leaf gets the odd (second) address
        return str(self.subnet[1])


def load_intent(path: str | Path = DEFAULT_INTENT) -> dict:
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def srl_ifname(short: str) -> str:
    """Containerlab short name -> SR Linux name: 'e1-49' -> 'ethernet-1/49'."""
    slot, port = short.removeprefix("e").split("-")
    return f"ethernet-{slot}/{port}"


def p2p_links(intent: dict) -> list[Link]:
    """Assign a /31 from the p2p pool to every link, in the order they are listed."""
    pool = ipaddress.ip_network(intent["fabric"]["p2p_pool"])
    subnets = pool.subnets(new_prefix=31)
    devices = intent["devices"]
    links = []
    for a, b in intent["links"]:
        a_dev, a_if = a.split(":")
        b_dev, b_if = b.split(":")
        if devices[a_dev]["role"] == "spine":  # normalise to (leaf, spine)
            a_dev, a_if, b_dev, b_if = b_dev, b_if, a_dev, a_if
        links.append(Link(a_dev, srl_ifname(a_if), b_dev, srl_ifname(b_if), next(subnets)))
    return links


def device_context(intent: dict, name: str) -> dict:
    """Everything a template needs to render the config of one device."""
    dev = intent["devices"][name]
    devices = intent["devices"]
    fabric_ifs, neighbors = [], []
    for link in p2p_links(intent):
        if link.leaf == name:
            fabric_ifs.append({"name": link.leaf_if, "ip": f"{link.leaf_ip}/31",
                               "description": f"to {link.spine} {link.spine_if}"})
            neighbors.append({"ip": link.spine_ip, "peer": link.spine,
                              "peer_as": devices[link.spine]["asn"]})
        elif link.spine == name:
            fabric_ifs.append({"name": link.spine_if, "ip": f"{link.spine_ip}/31",
                               "description": f"to {link.leaf} {link.leaf_if}"})
            neighbors.append({"ip": link.leaf_ip, "peer": link.leaf,
                              "peer_as": devices[link.leaf]["asn"]})

    vlans = []
    for v in intent.get("vlans", []):
        if v["leaf"] == name:
            gw = ipaddress.ip_interface(v["gateway"])
            vlans.append({**v, "port_if": srl_ifname(v["port"]), "subnet": str(gw.network)})

    spine_asns = {d["asn"] for d in devices.values() if d["role"] == "spine"}
    return {
        "name": name,
        "role": dev["role"],
        "asn": dev["asn"],
        "loopback": dev["loopback"],
        "fabric_ifs": fabric_ifs,
        "neighbors": neighbors,
        "vlans": vlans,
        # all spines share one AS, so a leaf can set peer-as once on its BGP group
        "spine_asn": spine_asns.pop() if len(spine_asns) == 1 else None,
    }


def remote_subnets(intent: dict, name: str) -> list[str]:
    """Host subnets that live on *other* leafs: these must be in this device's route table."""
    return [str(ipaddress.ip_interface(v["gateway"]).network)
            for v in intent.get("vlans", []) if v["leaf"] != name]
