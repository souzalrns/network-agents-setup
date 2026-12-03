"""Decision cards: validation, standing rules, deferral, autonomy, CLI and the local page."""

from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest
from jsonschema import Draft202012Validator

from hitlwright import pending_request, read_decision, schema_path
from hitlwright.cards import (
    active_rules,
    add_rule,
    autonomy,
    build_card,
    decide_card,
    defer_card,
    informed_decisions,
    pending_cards,
    write_card_request,
)
from hitlwright.cli import main
from hitlwright.web import make_handler

OPTIONS = [
    {"key": "a", "label": "So a equipa hoje"},
    {"key": "b", "label": "Tudo junto hoje"},
    {"key": "c", "label": "Adiar tudo"},
]


def _card(run, topic="publication-night", **kw):
    return write_card_request(
        run,
        topic=topic,
        title="Noite de publicacao",
        options=OPTIONS,
        recommended="a",
        rationale="Protege as alunas.",
        **kw,
    )


def test_card_request_is_valid_v1_and_pending(tmp_path):
    rid, decision = _card(tmp_path)
    assert decision is None
    req = pending_request(tmp_path)
    assert req["id"] == rid
    Draft202012Validator(json.loads(schema_path().read_text())).validate(req)
    assert [c["id"] for c in pending_cards(tmp_path)] == [rid]


@pytest.mark.parametrize(
    "kw",
    [
        {"options": OPTIONS[:1]},
        {"options": OPTIONS * 2},
        {"recommended": "zzz"},
        {"rationale": "  "},
        {"topic": ""},
        {"options": [{"key": "a", "label": ""}, {"key": "b", "label": "x"}]},
    ],
)
def test_invalid_cards_are_refused(kw):
    base = {"topic": "t", "options": OPTIONS, "recommended": "a", "rationale": "porque"}
    with pytest.raises(ValueError):
        build_card(**{**base, **kw})


def test_choose_records_option_once(tmp_path):
    rid, _ = _card(tmp_path)
    rec = decide_card(tmp_path, rid, option="b", responder_id="user:luiz")
    assert rec["option"] == "b" and read_decision(tmp_path)["option"] == "b"
    assert pending_cards(tmp_path) == []
    with pytest.raises(ValueError, match="already has a decision"):
        decide_card(tmp_path, rid, option="a")


def test_choose_rejects_unknown_option_and_non_card(tmp_path):
    rid, _ = _card(tmp_path)
    with pytest.raises(ValueError, match="option must be one of"):
        decide_card(tmp_path, rid, option="x")
    with pytest.raises(ValueError, match="not a decision card"):
        decide_card(tmp_path, "hitl_deadbeef", option="a")


def test_standing_rule_decides_next_card_with_recommended(tmp_path):
    add_rule(tmp_path, "publication-night", mode="auto")
    _, decision = _card(tmp_path)
    assert decision["option"] == "a" and decision["responder_id"].startswith("rule:")
    assert pending_cards(tmp_path) == []
    assert informed_decisions(tmp_path) == []


def test_inform_rule_is_flagged_and_other_topics_unaffected(tmp_path):
    add_rule(tmp_path, "publication-night", mode="inform")
    _card(tmp_path)
    _, other = _card(tmp_path, topic="another-topic")
    assert other is None
    assert len(informed_decisions(tmp_path)) == 1


def test_latest_rule_wins_and_off_revokes(tmp_path):
    add_rule(tmp_path, "t", mode="auto")
    add_rule(tmp_path, "t", mode="inform")
    assert active_rules(tmp_path)["t"]["mode"] == "inform"
    add_rule(tmp_path, "t", mode="off")
    assert active_rules(tmp_path) == {}
    with pytest.raises(ValueError):
        add_rule(tmp_path, "t", mode="always")


def test_defer_hides_until_date(tmp_path):
    rid, _ = _card(tmp_path)
    defer_card(tmp_path, rid, days=1)
    assert pending_cards(tmp_path) == []
    assert [c["id"] for c in pending_cards(tmp_path, include_deferred=True)] == [rid]


def test_autonomy_counts_rule_decisions_only(tmp_path):
    assert autonomy(tmp_path) == {"decided": 0, "by_rule": 0, "by_human": 0, "percent": 0}
    r1, _ = _card(tmp_path)
    decide_card(tmp_path, r1, option="a", responder_id="user:luiz")
    add_rule(tmp_path, "publication-night", mode="auto")
    _card(tmp_path)
    _card(tmp_path)
    _card(tmp_path, topic="open")  # still pending: not counted
    assert autonomy(tmp_path) == {"decided": 3, "by_rule": 2, "by_human": 1, "percent": 67}


def test_cli_roundtrip(tmp_path, capsys):
    run = str(tmp_path)
    assert (
        main(
            [
                "card",
                run,
                "--topic",
                "t",
                "--title",
                "Titulo",
                "--option",
                "a=Sim",
                "--option",
                "b=Nao",
                "--recommended",
                "a",
                "--why",
                "porque sim",
            ]
        )
        == 0
    )
    rid = capsys.readouterr().out.strip()
    assert main(["cards", run]) == 0 and rid in capsys.readouterr().out
    assert main(["choose", run, rid, "--option", "a"]) == 0
    capsys.readouterr()
    assert main(["autonomy", run]) == 0 and json.loads(capsys.readouterr().out)["decided"] == 1
    assert main(["choose", run, rid, "--option", "a"]) == 2  # already decided: clear error, not a crash
    assert main(["rule", run, "t", "--mode", "auto"]) == 0


@pytest.fixture
def server(tmp_path):
    srv = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(tmp_path, "tok"))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield tmp_path, f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def _call(base, path, token="tok", body=None):
    req = urllib.request.Request(  # noqa: S310
        f"{base}{path}?t={token}",
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req) as r:  # noqa: S310
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()


def test_web_requires_token_everywhere(server):
    _, base = server
    for path in ("/", "/api/cards"):
        assert _call(base, path, token="bad")[0] == 403
    assert _call(base, "/api/decide", token="bad", body={"id": "x", "option": "a"})[0] == 403


def test_web_flow_decide_and_rule(server):
    run, base = server
    rid, _ = _card(run)
    status, body = _call(base, "/api/cards")
    data = json.loads(body)
    assert status == 200 and data["cards"][0]["id"] == rid and data["cards"][0]["card"]["recommended"] == "a"
    assert _call(base, "/api/rule", body={"id": rid, "mode": "inform"})[0] == 200
    assert active_rules(run)["publication-night"]["mode"] == "inform"
    assert read_decision(run)["option"] == "a" and read_decision(run)["inform"] is True
    _, auto = _card(run)
    assert auto is not None  # the new rule decided it
    rid3, _ = _card(run, topic="other")
    assert _call(base, "/api/defer", body={"id": rid3})[0] == 200
    assert json.loads(_call(base, "/api/cards")[1])["cards"] == []


def test_web_rejects_bad_input_cleanly(server):
    run, base = server
    rid, _ = _card(run)
    assert _call(base, "/api/decide", body={"id": rid, "option": "zzz"})[0] == 400
    assert _call(base, "/api/rule", body={"id": rid, "mode": "off"})[0] == 400
    assert _call(base, "/api/decide", body={"option": "a"})[0] == 400
    assert _call(base, "/api/nope", body={"id": rid})[0] == 400
    page = _call(base, "/")[1].decode()
    assert "Decidem sozinhos" in page and "Adiar" in page and "Decidem e informam" in page
