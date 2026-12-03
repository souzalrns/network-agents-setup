"""hitlwright CLI: write a request, record a decision, inspect what's pending.

hitlwright request <run_dir> --step STEP [--action A] [--allow approve --allow reject]
                             [--title T] [--run-id R] [--plan-id P]
hitlwright decide  <run_dir> <request_id> --response approve|reject|edit
                             [--by WHO] [--comment C]
hitlwright pending <run_dir>        # the latest request still awaiting a human (exit 0),
                                    # or nothing pending (exit 1)
hitlwright decision <run_dir>       # the latest decision as JSON (exit 0), or none (exit 1)

Decision cards (options + a recommended one + a reason):
hitlwright card    <run_dir> --topic T --title T --option key=Label ... --recommended key --why TEXT
hitlwright cards   <run_dir>        # cards still awaiting a human
hitlwright choose  <run_dir> <request_id> --option key [--by WHO]
hitlwright defer   <run_dir> <request_id> [--days N]
hitlwright rule    <run_dir> <topic> --mode auto|inform|off
hitlwright autonomy <run_dir>       # share of cards decided by standing rules
hitlwright serve   <run_dir> [--port N]   # local page, 127.0.0.1 only, token in the URL
"""

from __future__ import annotations

import argparse
import json
import sys

from . import (
    __version__,
    pending_request,
    read_decision,
    write_decision,
    write_request,
)
from .cards import (
    RULE_MODES,
    add_rule,
    autonomy,
    card_of,
    decide_card,
    defer_card,
    pending_cards,
    write_card_request,
)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="hitlwright", description=__doc__.splitlines()[0])
    ap.add_argument("--version", action="version", version=f"hitlwright {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("request", help="Write a HITL request")
    r.add_argument("run_dir")
    r.add_argument("--step", required=True)
    r.add_argument("--action")
    r.add_argument("--allow", action="append", metavar="DECISION")
    r.add_argument("--title")
    r.add_argument("--run-id")
    r.add_argument("--plan-id")

    d = sub.add_parser("decide", help="Record a decision for a request")
    d.add_argument("run_dir")
    d.add_argument("request_id")
    d.add_argument("--response", required=True, choices=sorted(["approve", "reject", "edit"]))
    d.add_argument("--by", default="cli")
    d.add_argument("--comment")

    p = sub.add_parser("pending", help="Show the latest request awaiting a human")
    p.add_argument("run_dir")

    s = sub.add_parser("decision", help="Show the latest decision")
    s.add_argument("run_dir")

    c = sub.add_parser("card", help="Write a decision card (options + recommended + reason)")
    c.add_argument("run_dir")
    c.add_argument("--topic", required=True)
    c.add_argument("--title", required=True)
    c.add_argument("--option", action="append", required=True, metavar="KEY=LABEL")
    c.add_argument("--recommended", required=True)
    c.add_argument("--why", required=True)
    c.add_argument("--step")

    cs = sub.add_parser("cards", help="List cards still awaiting a human")
    cs.add_argument("run_dir")

    ch = sub.add_parser("choose", help="Choose an option of a card")
    ch.add_argument("run_dir")
    ch.add_argument("request_id")
    ch.add_argument("--option", required=True)
    ch.add_argument("--by", default="cli")

    df = sub.add_parser("defer", help="Hide a card for N days")
    df.add_argument("run_dir")
    df.add_argument("request_id")
    df.add_argument("--days", type=int, default=1)

    ru = sub.add_parser("rule", help="Set a standing rule for a topic")
    ru.add_argument("run_dir")
    ru.add_argument("topic")
    ru.add_argument("--mode", required=True, choices=sorted(RULE_MODES))

    au = sub.add_parser("autonomy", help="Share of cards decided by standing rules")
    au.add_argument("run_dir")

    sv = sub.add_parser("serve", help="Serve the local decisions page (127.0.0.1 only)")
    sv.add_argument("run_dir")
    sv.add_argument("--port", type=int, default=0)

    args = ap.parse_args(argv)

    if args.cmd == "request":
        rid = write_request(
            args.run_dir,
            step_id=args.step,
            action=args.action,
            allow=args.allow,
            title=args.title,
            run_id=args.run_id,
            plan_id=args.plan_id,
        )
        print(rid)
        return 0
    if args.cmd == "decide":
        rec = write_decision(
            args.run_dir, args.request_id, response=args.response, responder_id=args.by, comment=args.comment
        )
        print(json.dumps(rec, ensure_ascii=False))
        return 0
    if args.cmd == "pending":
        req = pending_request(args.run_dir)
        if req is None:
            print("nothing pending", file=sys.stderr)
            return 1
        print(json.dumps(req, ensure_ascii=False, indent=2))
        return 0
    if args.cmd == "decision":
        dec = read_decision(args.run_dir)
        if dec is None:
            print("no decision yet", file=sys.stderr)
            return 1
        print(json.dumps(dec, ensure_ascii=False, indent=2))
        return 0
    return _card_commands(args)


def _card_commands(args: argparse.Namespace) -> int:
    try:
        if args.cmd == "card":
            options = [{"key": k, "label": v} for k, _, v in (o.partition("=") for o in args.option)]
            rid, decision = write_card_request(
                args.run_dir,
                topic=args.topic,
                title=args.title,
                options=options,
                recommended=args.recommended,
                rationale=args.why,
                step_id=args.step,
            )
            print(rid)
            if decision is not None:
                print(f"decided by standing rule: {decision['option']}", file=sys.stderr)
            return 0
        if args.cmd == "cards":
            for r in pending_cards(args.run_dir):
                print(json.dumps({"id": r["id"], "title": r["title"], "card": card_of(r)}, ensure_ascii=False))
            return 0
        if args.cmd == "choose":
            print(json.dumps(decide_card(args.run_dir, args.request_id, option=args.option, responder_id=args.by)))
            return 0
        if args.cmd == "defer":
            print(json.dumps(defer_card(args.run_dir, args.request_id, days=args.days)))
            return 0
        if args.cmd == "rule":
            print(json.dumps(add_rule(args.run_dir, args.topic, mode=args.mode)))
            return 0
        if args.cmd == "autonomy":
            print(json.dumps(autonomy(args.run_dir)))
            return 0
        if args.cmd == "serve":
            from .web import serve

            serve(args.run_dir, port=args.port)
            return 0
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    sys.exit(main())
