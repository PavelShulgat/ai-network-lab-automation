# AI-Assisted Network Lab Automation

Using AI, APIs and Python scripting to deploy, maintain and document a routed/switched network lab.

A virtual **spine-leaf** lab (Containerlab + Nokia SR Linux) runs **OSPF** in the underlay, **eBGP** between leafs and spines, and **VLANs** toward the hosts. A Python tool takes a high-level YAML *intent*, uses an **LLM** to draft device configs, **validates** them, **deploys** them over the devices' **JSON-RPC / gNMI APIs** with automatic rollback, and **generates documentation**.

> Status: 🚧 work in progress

## Architecture

```
 intent/*.yaml ──► netauto generate ──► LLM (draft config) ──┐
                                                             ▼
                              Jinja2 templates ──► candidate configs
                                                             │
                                  netauto validate ◄─────────┘
                       (schema + commit dry-run on device)
                                                             │
                                  netauto deploy ──► JSON-RPC / gNMI ──► SR Linux nodes
                                                             │
                                  netauto verify  (BGP up, routes, ping) ──► rollback on fail
                                                             │
                                  netauto docs ──► docs/generated/*.md (topology, IP plan, diffs, AI summary)
```

## Topology

| Node   | Role  | Loopback      |
|--------|-------|---------------|
| spine1 | spine | 10.0.0.1/32   |
| spine2 | spine | 10.0.0.2/32   |
| leaf1  | leaf  | 10.0.0.11/32  |
| leaf2  | leaf  | 10.0.0.12/32  |
| h1, h2 | Linux hosts (VLAN 10 / VLAN 20) |

See [`lab/topology.clab.yml`](lab/topology.clab.yml) and [`intent/fabric.yaml`](intent/fabric.yaml).

## Quick start

Requirements: Linux or WSL2, Docker, [Containerlab](https://containerlab.dev), Python 3.11+.

```bash
# 1. Start the lab
sudo containerlab deploy -t lab/topology.clab.yml

# 2. Python environment
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # add your LLM API key

# 3. Run the pipeline
python -m netauto generate intent/fabric.yaml
python -m netauto validate
python -m netauto deploy
python -m netauto verify
python -m netauto docs

# Tear down
sudo containerlab destroy -t lab/topology.clab.yml
```

## Roadmap

- [x] Day 1 – Lab up, networking basics (subnetting, VLAN, OSPF, BGP)
- [x] Day 2 – Baseline OSPF/BGP/VLAN config (`lab/configs/`), host-to-host ping
- [x] Day 3 – Python: read/push config via JSON-RPC, Jinja2 templates, config backup to Git, deploy with dry-run, verify and automatic rollback
- [ ] Day 4 – LLM config generation (validation, post-checks and rollback are already in place)
- [ ] Day 5 – Auto-documentation (topology, IP plan, neighbor tables, diffs, AI change summary)
- [ ] Day 6 – Streamlit UI, failure test (link down → detection → explanation)
- [ ] Day 7 – Demo GIF, final docs

## Design choices

- **The LLM only writes drafts and never has the final say.** Generated config must pass a schema check, a device-side commit validation and post-deploy health checks. Anything that fails is rolled back.
- **The API comes before the CLI.** Devices are managed through structured, YANG-modelled APIs rather than by screen-scraping.
- **Intent is the source of truth.** Configs and docs are generated from `intent/*.yaml`, so the documentation stays up to date.

## Tech

Python · Containerlab · Nokia SR Linux · JSON-RPC · gNMI · Jinja2 · OpenAI/Azure OpenAI API · Streamlit · pytest
