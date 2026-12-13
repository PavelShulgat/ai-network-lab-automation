# CLAUDE.md — AI-Assisted Network Lab Automation

## Purpose
A 1-week portfolio project. It shows hands-on skills in **IP routing/switching, Python and network APIs** for an internship on
"AI-assisted lab operations": using AI, APIs and scripting to speed up the deployment, maintenance and documentation of networking labs.

The owner (Pavel) is strong in Python, APIs, cloud and ML, and is **new to routing/switching**. He has to be able to explain
every part of this project in an interview.

## How to work with me
- **Teach while you build.** When you write or change network config (OSPF, BGP, VLAN, interfaces), explain in 2–4 sentences
  what it does and why. Point out the concepts an interviewer might ask about.
- Prefer small, reviewable steps. Propose a plan before multi-file changes.
- Speed matters: Claude writes the code and network config; Pavel reviews and prepares for the interview from the docs.
- The repo must match Pavel's CV: Containerlab + Nokia SR Linux, OSPF underlay, eBGP leaf-spine, VLANs, LLM-drafted
  configs, device-side dry-run validation, deploy via JSON-RPC/gNMI, auto verify + rollback, generated docs.
- Keep code simple and readable over clever. This is a portfolio project.
- Never commit secrets. `.env` is gitignored, so use `.env.example` for placeholders.

## What the project does
A YAML **intent** describes the network. A Python CLI (`netauto`) then:
1. **generate**: renders Jinja2 templates and/or asks an LLM for a draft config per device
2. **validate**: schema check + device-side dry-run (SR Linux JSON-RPC `validate`)
3. **deploy**: backs up the running config, pushes via JSON-RPC (`set`) or gNMI, rolls back on failure
4. **verify**: post-deploy checks from the intent (BGP sessions established, routes present, host-to-host ping)
5. **docs**: writes `docs/generated/` (topology, IP plan, neighbor tables, config diffs, LLM change summary)
6. **backup**: saves running configs to `backups/` and commits them to git

Core design rule: **the LLM only writes drafts and never has the final say.** All LLM output must pass validate + verify, or it is rejected and rolled back.

## Lab topology
Containerlab spine-leaf lab on Nokia SR Linux (`lab/topology.clab.yml`):
- spine1 (10.0.0.1, AS 65000), spine2 (10.0.0.2, AS 65000)
- leaf1 (10.0.0.11, AS 65101), leaf2 (10.0.0.12, AS 65102)
- Each leaf connects to both spines (e1-49 → spine1, e1-50 → spine2). /31s: leaf1–spine1 10.1.0.0, leaf1–spine2 10.1.0.2,
  leaf2–spine1 10.1.0.4, leaf2–spine2 10.1.0.6 (spine = even address, leaf = odd)
- h1 on leaf1 e1-1, VLAN 10, 192.168.10.0/24 (gw .1)
- h2 on leaf2 e1-1, VLAN 20, 192.168.20.0/24 (gw .1)
- Underlay: OSPF area 0 on point-to-point /31 links from 10.1.0.0/24
- Overlay/routing: eBGP leaf ↔ spine
- Management network: 172.20.20.0/24 (spines .11/.12, leafs .21/.22)
- Default SR Linux login: admin / NokiaSrl1!

The source of truth is `intent/fabric.yaml`. Configs and docs are generated from it and never edited by hand.

## Repo structure
```
lab/topology.clab.yml   Containerlab topology
lab/configs/*.cli       baseline SR Linux CLI configs, loaded as startup-config at deploy
intent/fabric.yaml      network intent (source of truth)
netauto/__main__.py     CLI entrypoint: generate | validate | deploy | verify | docs | backup
netauto/client.py       SR Linux JSON-RPC client (get/cli work; set/validate are TODO)
netauto/llm.py          LLM config drafting + change summaries (TODO)
templates/*.j2          Jinja2 config templates (SR Linux JSON-RPC update format)
tests/                  pytest
docs/generated/         auto-generated documentation output
build/, backups/        generated, gitignored
```

## Environment & commands
Runs in **GitHub Codespaces** (`.devcontainer/`, 4-core/16 GB machine). Pavel's laptop (8 GB RAM) cannot run the SR Linux lab
locally. Claude drives the codespace with `"C:\Program Files\GitHub CLI\gh.exe" codespace ssh -c <name> -- <cmd>`.

```bash
containerlab deploy -t lab/topology.clab.yml     # start lab
containerlab inspect -t lab/topology.clab.yml    # list nodes + IPs
containerlab destroy -t lab/topology.clab.yml    # stop lab
ssh admin@clab-ai-netlab-leaf1                        # SR Linux CLI

python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q
python -m netauto <command>
```

Useful SR Linux show commands for verification:
`show network-instance default protocols bgp neighbor`, `show network-instance default route-table`,
`show network-instance default protocols ospf neighbor`, `show interface brief`.

## Conventions
- Python 3.11+, type hints, small functions, `requests` for JSON-RPC, `pygnmi` for gNMI.
- Config changes are expressed as lists of `{"action": "update"|"replace"|"delete", "path": <YANG path>, "value": ...}`.
- Always back up the running config before `deploy`.
- Each new feature gets at least one pytest test. Tests that need the live lab are marked `@pytest.mark.lab`.
- LLM key from `OPENAI_API_KEY` or `AZURE_OPENAI_API_KEY` (via `.env`).

## Roadmap (tick off in README too)
- Day 1: lab up; networking basics (subnetting, VLAN, OSPF, BGP)
- Day 2: baseline OSPF/BGP/VLAN config (`lab/configs/`), h1 ↔ h2 ping
- Day 3: `SRLClient.set()`, Jinja2 templates from the intent, `backup` command
- Day 4: LLM `generate`, `validate` (dry-run), `verify` checks, rollback
- Day 5: `docs` generation with LLM change summaries
- Day 6: Streamlit UI; failure test (shut a link → detect → explain impact)
- Day 7: README polish, architecture diagram, demo GIF
