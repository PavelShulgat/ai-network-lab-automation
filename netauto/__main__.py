"""netauto CLI: generate | validate | deploy | verify | docs | backup

Typical flow:
    python -m netauto generate     # intent -> build/<device>.json
    python -m netauto validate     # schema check + device-side dry-run
    python -m netauto deploy       # backup -> validate -> set -> verify -> rollback on failure
    python -m netauto verify       # BGP / routes / ping checks from the intent
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from netauto.client import SRLClient, SRLError
from netauto.intent import DEFAULT_INTENT, load_intent
from netauto.render import check_schema, write_build
from netauto.verify import CheckResult, run_checks

ROOT = Path(__file__).parent.parent
BUILD = ROOT / "build"
BACKUPS = ROOT / "backups"


# --- helpers -------------------------------------------------------------------------------

def ok(msg: str) -> None:
    print(f"  [ OK ] {msg}")


def fail(msg: str) -> None:
    print(f"  [FAIL] {msg}")


def clients_for(intent: dict, only: list[str] | None = None) -> dict[str, SRLClient]:
    names = only or list(intent["devices"])
    return {n: SRLClient(intent["devices"][n]["mgmt"]) for n in names}


def load_build(names: list[str]) -> dict[str, list[dict]]:
    configs = {}
    for n in names:
        path = BUILD / f"{n}.json"
        if not path.exists():
            sys.exit(f"{path} not found - run 'python -m netauto generate' first")
        configs[n] = json.loads(path.read_text(encoding="utf-8"))
    return configs


def print_results(results: list[CheckResult]) -> bool:
    for r in results:
        (ok if r.ok else fail)(f"{r.name}: {r.detail}")
    return all(r.ok for r in results)


def save_backups(clients: dict[str, SRLClient], message: str) -> dict[str, dict]:
    """Save each device's running config to backups/<device>.json and commit it.

    backups/ is its own small git repo (ignored by the project repo), so every
    backup is a commit and 'git log -p' shows how the config changed over time.
    """
    BACKUPS.mkdir(exist_ok=True)
    if not (BACKUPS / ".git").exists():
        subprocess.run(["git", "init", "-q"], cwd=BACKUPS, check=True)
    configs = {}
    for name, client in clients.items():
        configs[name] = client.get_running()
        (BACKUPS / f"{name}.json").write_text(
            json.dumps(configs[name], indent=2, sort_keys=True) + "\n", encoding="utf-8")
        ok(f"{name}: running config saved")
    subprocess.run(["git", "add", "-A"], cwd=BACKUPS, check=True)
    subprocess.run(["git", "-c", "user.name=netauto", "-c", "user.email=netauto@lab",
                    "commit", "-q", "--allow-empty", "-m", message], cwd=BACKUPS, check=True)
    return configs


def wait_for_checks(intent: dict, clients: dict[str, SRLClient], timeout: int) -> list[CheckResult]:
    """Protocols need a few seconds to converge after a change, so retry until all pass."""
    deadline = time.time() + timeout
    while True:
        results = run_checks(intent, clients)
        if all(r.ok for r in results) or time.time() > deadline:
            return results
        time.sleep(5)


# --- commands ------------------------------------------------------------------------------

def cmd_generate(args):
    intent = load_intent(args.intent)
    if args.llm:
        # TODO (Day 4): ask the LLM for a draft, then validate it like any other config
        raise NotImplementedError("LLM drafting is not implemented yet")
    for path in write_build(intent, BUILD):
        ok(f"rendered {path.relative_to(ROOT)}")


def cmd_validate(args):
    intent = load_intent(args.intent)
    clients = clients_for(intent, args.only)
    configs = load_build(list(clients))
    all_ok = True
    for name, commands in configs.items():
        problems = check_schema(commands)
        if problems:
            all_ok = False
            fail(f"{name}: schema: " + "; ".join(problems))
            continue
        try:
            clients[name].validate(commands)
            ok(f"{name}: device accepted the change (dry-run, nothing committed)")
        except SRLError as e:
            all_ok = False
            fail(f"{name}: device rejected the change:\n         {e}")
    sys.exit(0 if all_ok else 1)


def cmd_backup(args):
    intent = load_intent(args.intent)
    save_backups(clients_for(intent, args.only), f"manual backup {datetime.now():%Y-%m-%d %H:%M:%S}")


def cmd_deploy(args):
    intent = load_intent(args.intent)
    clients = clients_for(intent, args.only)
    configs = load_build(list(clients))

    print("1. Schema check")
    for name, commands in configs.items():
        if problems := check_schema(commands):
            fail(f"{name}: " + "; ".join(problems))
            sys.exit(1)
    ok("all configs are well-formed")

    print("2. Backup running configs")
    backups = save_backups(clients, f"pre-deploy backup {datetime.now():%Y-%m-%d %H:%M:%S}")

    print("3. Dry-run on every device (nothing is changed if any device rejects)")
    for name, commands in configs.items():
        try:
            clients[name].validate(commands)
            ok(f"{name}: valid")
        except SRLError as e:
            fail(f"{name}: {e}")
            sys.exit("Aborted: no device was changed.")

    print("4. Apply")
    applied = []
    try:
        for name, commands in configs.items():
            clients[name].set(commands)
            applied.append(name)
            ok(f"{name}: committed")
    except (SRLError, OSError) as e:
        fail(f"{name}: {e}")
        rollback(clients, backups, applied)
        sys.exit(1)

    if args.no_verify:
        return
    print(f"5. Verify (waiting up to {args.wait}s for the network to converge)")
    if print_results(wait_for_checks(intent, clients_for(intent), args.wait)):
        print("Deploy successful.")
        return
    rollback(clients, backups, applied)
    print(f"6. Re-verify after rollback (waiting up to {args.wait}s)")
    restored = wait_for_checks(intent, clients_for(intent), args.wait)
    state = "network is healthy again" if all(r.ok for r in restored) else "network is STILL BROKEN"
    print_results([r for r in restored if not r.ok])
    sys.exit(f"Verification failed: changes were rolled back, {state}.")


def rollback(clients: dict[str, SRLClient], backups: dict[str, dict], names: list[str]) -> None:
    print("Rolling back to the pre-deploy backup")
    for name in names:
        try:
            clients[name].replace_running(backups[name])
            ok(f"{name}: restored")
        except (SRLError, OSError) as e:
            fail(f"{name}: rollback failed: {e} (backup is in backups/{name}.json)")


def cmd_verify(args):
    intent = load_intent(args.intent)
    sys.exit(0 if print_results(run_checks(intent, clients_for(intent))) else 1)


def cmd_docs(args):
    # TODO (Day 5): write docs/generated/ with IP plan, neighbor tables, diffs, LLM summary
    raise NotImplementedError


def main():
    p = argparse.ArgumentParser(prog="netauto", description="Intent-based automation for the SR Linux lab")
    p.add_argument("--intent", default=DEFAULT_INTENT, help="intent YAML (default: intent/fabric.yaml)")
    sub = p.add_subparsers(dest="cmd", required=True)

    g = sub.add_parser("generate", help="render device configs from the intent into build/")
    g.add_argument("--llm", action="store_true", help="let an LLM draft the config (Day 4)")
    g.set_defaults(func=cmd_generate)

    for name, fn, help_ in [("validate", cmd_validate, "schema check + device-side dry-run"),
                            ("backup", cmd_backup, "save running configs to backups/ (git)"),
                            ("deploy", cmd_deploy, "backup, validate, apply, verify, rollback on failure")]:
        s = sub.add_parser(name, help=help_)
        s.add_argument("--only", nargs="+", metavar="DEVICE", help="limit to these devices")
        s.set_defaults(func=fn)
        if name == "deploy":
            s.add_argument("--wait", type=int, default=60, help="seconds to wait for convergence")
            s.add_argument("--no-verify", action="store_true", help="skip post-deploy checks")

    sub.add_parser("verify", help="check BGP, routes and ping").set_defaults(func=cmd_verify)
    sub.add_parser("docs", help="generate documentation (Day 5)").set_defaults(func=cmd_docs)

    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
