import json
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import pytest

from economia_trader import ExecutionBlocked, Journal, KillSwitch, Mode, OrderIntent, TradeProposal, authorize, safety
from economia_trader.cli import main
from economia_trader.contracts import canonical
from economia_trader.risk import PortfolioState, assess
from economia_trader.risk_pass import find_pass, limits_fingerprint, record_review

ORDER = {"qty": D("0.5"), "entry_price": D("100"), "stop_loss": D("98"), "take_profit": D("104")}
CHANGES = {
    "symbol": "ETHUSDT",
    "side": "sell",
    "qty": D("0.50001"),
    "entry_price": D("100.01"),
    "stop_loss": D("97.99"),
    "take_profit": D("104.01"),
}


def _proposal(**kw):
    args = {"symbol": "BTCUSDT", "side": "buy", **ORDER, **kw}
    return TradeProposal(args.pop("symbol"), args.pop("side"), **args)


def _intent(p, **kw):
    fields = {"symbol": p.symbol, "side": p.side, "qty": p.qty, "price": p.entry_price}
    return OrderIntent(
        **{**fields, "stop_loss": p.stop_loss, "take_profit": p.take_profit, "proposal_id": p.id, **kw},
        order_type="limit",
    )


def _gate(intent, assessment, tmp_path):
    authorize(Mode.PAPER, intent, assessment, kill_switch=KillSwitch(tmp_path / "KILL", env={}), env={})


def _code(fn):
    with pytest.raises(ExecutionBlocked) as e:
        fn()
    return e.value.code


def test_the_spelling_of_a_number_does_not_matter_but_every_digit_does():
    assert [canonical(D(x)) for x in ("0.10", "100", "1E+2", "0", "0.00", "10.0")] == [
        "0.1",
        "100",
        "100",
        "0",
        "0",
        "10",
    ]
    long = "1." + "0" * 35 + "1"
    assert canonical(D(long)) == long
    assert _proposal().fingerprint == _proposal(symbol="btcusdt", stop_loss=D("98.00")).fingerprint
    assert _proposal(entry_price=None).fingerprint != _proposal().fingerprint


def test_the_gate_takes_only_the_order_that_was_approved(limits, tmp_path):
    p = _proposal()
    a = assess(p, mark_price=D(100), limits=limits, state=PortfolioState())
    assert a.approved
    _gate(_intent(p), a, tmp_path)
    for field, value in CHANGES.items():
        name = "price" if field == "entry_price" else field
        assert _code(lambda: _gate(_intent(p, **{name: value}), a, tmp_path)) == "risk_changed", field  # noqa: B023
    assert _code(lambda: _gate(_intent(p), replace(a, fingerprint=""), tmp_path)) == "risk_changed"


def test_yesterdays_assessment_is_refused(limits, tmp_path, monkeypatch):
    p = _proposal()
    a = assess(p, mark_price=D(100), limits=limits, state=PortfolioState())
    tomorrow = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    monkeypatch.setattr(safety, "now_iso", lambda: tomorrow)
    assert _code(lambda: _gate(_intent(p), a, tmp_path)) == "risk_expired"


def test_a_review_covers_the_same_order_until_something_changes(limits, tmp_path):
    j = Journal(tmp_path / "j.jsonl")
    assert find_pass(_proposal(), limits=limits, journal=j)[0] is False
    record_review(_proposal(), mark_price=D(100), limits=limits, journal=j)
    assert find_pass(_proposal(), limits=limits, journal=j) == (True, "reviewed today, unchanged")
    for field, value in CHANGES.items():
        assert find_pass(_proposal(**{field: value}), limits=limits, journal=j)[0] is False, field
    later = datetime.now(timezone.utc) + timedelta(days=1)
    assert "not today" in find_pass(_proposal(), limits=limits, journal=j, now=later)[1]
    looser = replace(limits, max_loss_per_trade=D("6"))
    assert "limits changed" in find_pass(_proposal(), limits=looser, journal=j)[1]


def test_the_latest_review_wins_and_a_refusal_never_covers(limits, tmp_path):
    j = Journal(tmp_path / "j.jsonl")
    record_review(_proposal(), mark_price=D(100), limits=limits, journal=j)
    record_review(_proposal(), mark_price=D(200), limits=limits, journal=j)  # now far from the market
    assert "did not approve" in find_pass(_proposal(), limits=limits, journal=j)[1]


def test_an_edited_journal_covers_nothing(limits, tmp_path):
    j = Journal(tmp_path / "j.jsonl")
    record_review(_proposal(), mark_price=D(200), limits=limits, journal=j)
    j.append("note", {})
    j.path.write_text(j.path.read_text().replace('"approved": false', '"approved": true'))
    assert "altered" in find_pass(_proposal(), limits=limits, journal=j)[1]


def test_limits_fingerprint_ignores_spelling_and_order(limits):
    same = replace(limits, max_loss_per_trade=D("5.00"), allowed_symbols=frozenset(["ETHUSDT", "BTCUSDT"]))
    assert limits_fingerprint(same) == limits_fingerprint(limits)
    assert limits_fingerprint(replace(limits, allowed_symbols=frozenset(["*"]))) != limits_fingerprint(limits)


def test_cli_review_then_trade(tmp_path, monkeypatch, capsys):
    from conftest import offline_ccxt

    from economia_trader import cli
    from economia_trader.exchanges import CcxtSpot

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("ECONOMIA_TRADER_KILL", raising=False)
    monkeypatch.setattr(cli, "make_exchange", lambda name, mode: CcxtSpot("bybit", client=offline_ccxt("bybit")))
    raw = {"max_order_notional": "100", "max_loss_per_trade": "5", "max_daily_loss": "10"}
    (tmp_path / "l.json").write_text(json.dumps({**raw, "allowed_symbols": ["BTCUSDT"]}))
    order = ["--symbol", "BTCUSDT", "--side", "buy", "--qty", "0.001", "--stop", "49000", "--limits", "l.json"]
    strict = ["trade", *order, "--target", "53000", "--require-review"]

    def run(args):
        rc = main(args)
        return rc, json.loads(capsys.readouterr().out)

    rc, out = run(strict)
    assert rc == 1 and out["status"] == "blocked" and out["reasons"][0] == "no_valid_review"
    rc, out = run(["risk-check", *order, "--target", "53000"])
    assert rc == 0 and out["approved"] is True and len(out["fingerprint"]) == 64
    kinds = [e["kind"] for e in Journal(tmp_path / ".economia-trader" / "journal.jsonl").entries()]
    assert kinds == ["risk_review"]  # nothing was proposed or sent
    assert run([*strict[:-3], "--target", "53001", "--require-review"])[0] == 1
    rc, out = run(strict)
    assert rc == 0 and out["status"] == "filled"
    assert run(["risk-check", *order[:-4], "--stop", "10", "--limits", "l.json"])[0] == 1
    assert run(["trade", *order])[0] == 0  # without the flag, as before
