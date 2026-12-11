"""netauto CLI: generate | validate | deploy | verify | docs | backup"""
import argparse


def cmd_generate(args):
    # TODO (Day 4): load intent YAML, build prompt (see netauto/llm.py),
    # render Jinja2 templates + LLM draft into build/<device>.json
    raise NotImplementedError


def cmd_validate(args):
    # TODO (Day 4): schema check + SRLClient.validate() per device
    raise NotImplementedError


def cmd_deploy(args):
    # TODO (Day 3-4): backup running config, SRLClient.set(), rollback on failure
    raise NotImplementedError


def cmd_verify(args):
    # TODO (Day 4): run checks from intent (BGP established, ping)
    raise NotImplementedError


def cmd_docs(args):
    # TODO (Day 5): write docs/generated/ with IP plan, neighbor tables, diffs, LLM summary
    raise NotImplementedError


def cmd_backup(args):
    # TODO (Day 3): save running configs to backups/ and git commit
    raise NotImplementedError


def main():
    p = argparse.ArgumentParser(prog="netauto")
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("generate"); g.add_argument("intent"); g.set_defaults(func=cmd_generate)
    for name, fn in [("validate", cmd_validate), ("deploy", cmd_deploy),
                     ("verify", cmd_verify), ("docs", cmd_docs), ("backup", cmd_backup)]:
        sub.add_parser(name).set_defaults(func=fn)
    args = p.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
