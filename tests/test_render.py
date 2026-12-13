"""Unit tests for intent -> config rendering (no lab needed)."""
from netauto.intent import device_context, load_intent, p2p_links, remote_subnets, srl_ifname
from netauto.render import check_schema, render_device

INTENT = load_intent()


def by_path(commands: list[dict]) -> dict[str, dict]:
    return {c["path"]: c["value"] for c in commands}


def test_srl_ifname():
    assert srl_ifname("e1-49") == "ethernet-1/49"


def test_p2p_addressing_matches_lab_plan():
    # Same /31 plan as lab/configs/*.cli: spine = even address, leaf = odd address
    links = {(l.leaf, l.spine): (l.leaf_ip, l.spine_ip) for l in p2p_links(INTENT)}
    assert links[("leaf1", "spine1")] == ("10.1.0.1", "10.1.0.0")
    assert links[("leaf1", "spine2")] == ("10.1.0.3", "10.1.0.2")
    assert links[("leaf2", "spine1")] == ("10.1.0.5", "10.1.0.4")
    assert links[("leaf2", "spine2")] == ("10.1.0.7", "10.1.0.6")


def test_p2p_subnets_unique():
    subnets = [l.subnet for l in p2p_links(INTENT)]
    assert len(subnets) == len(set(subnets))


def test_leaf_neighbors_are_the_spines():
    ctx = device_context(INTENT, "leaf1")
    assert {(n["peer"], n["ip"]) for n in ctx["neighbors"]} == {("spine1", "10.1.0.0"), ("spine2", "10.1.0.2")}
    assert ctx["spine_asn"] == 65000


def test_remote_subnets():
    assert remote_subnets(INTENT, "leaf1") == ["192.168.20.0/24"]


def test_every_device_renders_valid_commands():
    for name in INTENT["devices"]:
        commands = render_device(INTENT, name)
        assert check_schema(commands) == [], name


def test_leaf1_config():
    cfg = by_path(render_device(INTENT, "leaf1"))
    uplink = cfg["/interface[name=ethernet-1/49]"]
    assert uplink["subinterface"][0]["ipv4"]["address"][0]["ip-prefix"] == "10.1.0.1/31"
    assert cfg["/interface[name=irb0]"]["subinterface"][0]["ipv4"]["address"][0]["ip-prefix"] == "192.168.10.1/24"
    assert "/network-instance[name=vlan10]" in cfg
    bgp = cfg["/network-instance[name=default]"]["protocols"]["srl_nokia-bgp:bgp"]
    assert bgp["autonomous-system"] == 65101
    assert [n["peer-address"] for n in bgp["neighbor"]] == ["10.1.0.0", "10.1.0.2"]
    prefixes = cfg["/routing-policy"]["prefix-set"][0]["prefix"]
    assert prefixes == [{"ip-prefix": "192.168.10.0/24", "mask-length-range": "exact"}]


def test_spine_peers_with_each_leaf_as():
    cfg = by_path(render_device(INTENT, "spine1"))
    bgp = cfg["/network-instance[name=default]"]["protocols"]["srl_nokia-bgp:bgp"]
    assert {(n["peer-address"], n["peer-as"]) for n in bgp["neighbor"]} == {("10.1.0.1", 65101), ("10.1.0.5", 65102)}


def test_check_schema_catches_bad_commands():
    assert check_schema([]) != []
    assert check_schema([{"action": "merge", "path": "/x", "value": 1}]) != []
    assert check_schema([{"action": "update", "path": "x", "value": 1}]) != []
    assert check_schema([{"action": "update", "path": "/x"}]) != []
    assert check_schema([{"action": "delete", "path": "/x"}]) == []
