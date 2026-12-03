"""Decision cards: options, a recommended option, standing rules and autonomy.

A *card* is an ordinary ``hitl-request-v1`` request whose ``metadata`` carries
``decision_card``: a topic, 2-5 options, which one is recommended and why. The
v1 contract and schema are untouched (``metadata`` is "source-specific extras").

Three extra append-only JSONL files sit next to the v1 files:

- ``hitl-rules.jsonl``: standing rules ("decide this topic alone, or decide and
  tell me"). The latest rule per topic wins; ``mode: off`` revokes it.
- ``hitl-deferrals.jsonl``: "not now" notes; a deferred card is hidden until
  its ``until`` date.
- the decisions file gains an optional ``option`` key (the chosen option).

Autonomy = share of decided cards that a rule decided, not a human. Nothing here
is interpreted by an LLM; it is plain data and stdlib.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from . import (
    DECISIONS_FILE,
    REQUESTS_FILE,
    _append_jsonl,
    _now,
    _read_jsonl,
    build_decision,
    write_request,
)

CARD_KEY = "decision_card"
RULES_FILE = "hitl-rules.jsonl"
DEFERRALS_FILE = "hitl-deferrals.jsonl"
RULE_MODES = frozenset({"auto", "inform", "off"})
RULE_PREFIX = "rule:"


def build_card(
    *,
    topic: str,
    options: list[dict[str, str]],
    recommended: str,
    rationale: str,
) -> dict[str, Any]:
    """Validate and build the ``decision_card`` metadata block."""
    if not topic or not topic.strip():
        raise ValueError("topic is required")
    if not 2 <= len(options) <= 5:
        raise ValueError("a card needs 2 to 5 options")
    keys = [o.get("key") for o in options]
    if any(not k or not o.get("label") for k, o in zip(keys, options, strict=True)):
        raise ValueError("every option needs a non-empty key and label")
    if len(set(keys)) != len(keys):
        raise ValueError("option keys must be unique")
    if recommended not in keys:
        raise ValueError(f"recommended must be one of {keys}, got {recommended!r}")
    if not rationale or not rationale.strip():
        raise ValueError("rationale is required: a recommendation without a reason is not ready")
    return {
        "topic": topic.strip(),
        "options": [{"key": o["key"], "label": o["label"]} for o in options],
        "recommended": recommended,
        "rationale": rationale.strip(),
    }


def card_of(request: dict[str, Any]) -> dict[str, Any] | None:
    card = (request.get("metadata") or {}).get(CARD_KEY)
    return card if isinstance(card, dict) else None


def add_rule(run_dir: str | Path, topic: str, *, mode: str, by: str = "cli") -> dict[str, Any]:
    """Append a standing rule for ``topic``. ``mode``: auto | inform | off."""
    if mode not in RULE_MODES:
        raise ValueError(f"mode must be one of {sorted(RULE_MODES)}, got {mode!r}")
    rule = {"id": f"rule_{uuid4().hex[:12]}", "topic": topic, "mode": mode, "created_at": _now(), "created_by": by}
    _append_jsonl(Path(run_dir) / RULES_FILE, rule)
    return rule


def active_rules(run_dir: str | Path) -> dict[str, dict[str, Any]]:
    """Latest rule per topic, with revoked (``off``) topics removed."""
    latest: dict[str, dict[str, Any]] = {}
    for rule in _read_jsonl(Path(run_dir) / RULES_FILE):
        if rule.get("topic") and rule.get("mode") in RULE_MODES:
            latest[rule["topic"]] = rule
    return {t: r for t, r in latest.items() if r["mode"] != "off"}


def _decided_ids(run_dir: Path) -> set[str]:
    return {d.get("id") for d in _read_jsonl(run_dir / DECISIONS_FILE) if d.get("response")}


def decide_card(
    run_dir: str | Path,
    request_id: str,
    *,
    option: str,
    responder_id: str = "cli",
    comment: str | None = None,
    inform: bool = False,
) -> dict[str, Any]:
    """Record the choice of one option (stored as ``approve`` + ``option``)."""
    run = Path(run_dir)
    request = next((r for r in _read_jsonl(run / REQUESTS_FILE) if r.get("id") == request_id), None)
    card = card_of(request) if request else None
    if card is None:
        raise ValueError(f"{request_id} is not a decision card")
    if request_id in _decided_ids(run):
        raise ValueError(f"{request_id} already has a decision")
    if option not in {o["key"] for o in card["options"]}:
        raise ValueError(f"option must be one of {[o['key'] for o in card['options']]}, got {option!r}")
    record = build_decision(request_id, response="approve", responder_id=responder_id, comment=comment)
    record["option"] = option
    if inform:
        record["inform"] = True
    _append_jsonl(run / DECISIONS_FILE, record)
    return record


def write_card_request(
    run_dir: str | Path,
    *,
    topic: str,
    options: list[dict[str, str]],
    recommended: str,
    rationale: str,
    step_id: str | None = None,
    title: str,
    **kwargs: Any,
) -> tuple[str, dict[str, Any] | None]:
    """Write a card; if a standing rule covers its topic, decide it at once.

    Returns ``(request_id, decision)``; ``decision`` is ``None`` when a human is owed one.
    """
    card = build_card(topic=topic, options=options, recommended=recommended, rationale=rationale)
    metadata = dict(kwargs.pop("metadata", None) or {})
    metadata[CARD_KEY] = card
    request_id = write_request(run_dir, step_id=step_id, title=title, metadata=metadata, **kwargs)
    rule = active_rules(run_dir).get(card["topic"])
    if rule is None:
        return request_id, None
    decision = decide_card(
        run_dir,
        request_id,
        option=card["recommended"],
        responder_id=f"{RULE_PREFIX}{rule['id']}",
        comment=f"decided by standing rule ({rule['mode']})",
        inform=rule["mode"] == "inform",
    )
    return request_id, decision


def defer_card(run_dir: str | Path, request_id: str, *, days: int = 1, by: str = "cli") -> dict[str, Any]:
    """Hide a card until ``days`` from now. The request stays pending."""
    until = (datetime.now(timezone.utc) + timedelta(days=days)).isoformat()
    record = {"id": request_id, "until": until, "deferred_at": _now(), "deferred_by": by}
    _append_jsonl(Path(run_dir) / DEFERRALS_FILE, record)
    return record


def pending_cards(run_dir: str | Path, *, include_deferred: bool = False) -> list[dict[str, Any]]:
    """Cards still awaiting a human, oldest first (deferred ones hidden by default)."""
    run = Path(run_dir)
    decided = _decided_ids(run)
    now = datetime.now(timezone.utc)
    hidden: set[str] = set()
    if not include_deferred:
        for d in _read_jsonl(run / DEFERRALS_FILE):
            try:
                if datetime.fromisoformat(d["until"]) > now:
                    hidden.add(d["id"])
            except (KeyError, ValueError):
                continue
    return [
        r
        for r in _read_jsonl(run / REQUESTS_FILE)
        if card_of(r) is not None and r.get("id") not in decided and r.get("id") not in hidden
    ]


def informed_decisions(run_dir: str | Path) -> list[dict[str, Any]]:
    """Decisions a rule took in ``inform`` mode: what the human should be told about."""
    return [d for d in _read_jsonl(Path(run_dir) / DECISIONS_FILE) if d.get("inform")]


def autonomy(run_dir: str | Path) -> dict[str, Any]:
    """How much the cards decided themselves: ``{decided, by_rule, by_human, percent}``."""
    run = Path(run_dir)
    card_ids = {r["id"] for r in _read_jsonl(run / REQUESTS_FILE) if card_of(r) is not None and "id" in r}
    latest: dict[str, dict[str, Any]] = {}
    for d in _read_jsonl(run / DECISIONS_FILE):
        if d.get("id") in card_ids and d.get("response"):
            latest[d["id"]] = d
    by_rule = sum(1 for d in latest.values() if str(d.get("responder_id", "")).startswith(RULE_PREFIX))
    decided = len(latest)
    return {
        "decided": decided,
        "by_rule": by_rule,
        "by_human": decided - by_rule,
        "percent": round(100 * by_rule / decided) if decided else 0,
    }


__all__ = [
    "CARD_KEY",
    "DEFERRALS_FILE",
    "RULES_FILE",
    "active_rules",
    "add_rule",
    "autonomy",
    "build_card",
    "card_of",
    "decide_card",
    "defer_card",
    "informed_decisions",
    "pending_cards",
    "write_card_request",
]
