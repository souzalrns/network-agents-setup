import json
import math
import random
from decimal import Decimal as D

import pytest

from economia_trader import TradeProposal, cli
from economia_trader.backtest import run_backtest, size_for_risk, sma_cross
from economia_trader.exchanges.base import Kline
from economia_trader.grid import GridConfig, grid_strategy
from economia_trader.lookahead import check_lookahead, invented_future

HOUR = 3_600_000


def _bars(n=200):
    closes = [round(100 + 15 * math.sin(i / 9) + 4 * math.sin(i / 2.3), 4) for i in range(n)]
    out = []
    for i, c in enumerate(closes):
        o = closes[i - 1] if i else c
        out.append(Kline(i * HOUR, D(str(o)), D(str(max(o, c))) + 1, D(str(min(o, c))) - 1, D(str(c)), D(10 + i % 5)))
    return out


def _trade(price, want_long, state, limits, symbol):
    """Be long exactly when ``want_long``."""
    held = state.positions.get(symbol)
    if want_long and not held:
        stop = price * D("0.9")
        return TradeProposal(symbol, "buy", size_for_risk(price, stop, limits), stop_loss=stop)
    if not want_long and held:
        return TradeProposal(symbol, "sell", held.qty)
    return None


def _peek(ahead):
    """Long when the close ``ahead`` bars later is higher: the classic leak."""

    def factory(all_bars):
        def strategy(bars, state, limits, symbol):
            i = len(bars) - 1
            future = all_bars[min(i + ahead, len(all_bars) - 1)].close
            return _trade(bars[-1].close, future > bars[-1].close, state, limits, symbol)

        return strategy

    return factory


def _check(factory, limits, bars=None, **kw):
    return check_lookahead(factory, bars or _bars(), symbol="BTCUSDT", limits=limits, **kw)


@pytest.mark.parametrize("ahead", [1, 2, 5, 20])
def test_reading_later_bars_is_caught(limits, ahead):
    bars = _bars()
    # the cheat does look wonderful in a plain backtest, which is the point
    if ahead == 5:
        run = run_backtest(bars, _peek(5)(bars), symbol="BTCUSDT", limits=limits)
        assert D(run.summary()["return_pct"]) > 0
    rep = _check(_peek(ahead), limits, bars)
    assert rep.verdict == "leak" and rep.first_difference is not None
    assert "not evidence" in rep.summary()["detail"]


@pytest.mark.parametrize("up", [True, False])
def test_a_single_one_bar_peek_is_caught(limits, up):
    bars = _bars()
    at = next(i for i in range(83, 199) if (bars[i + 1].close > bars[i].close) is up)

    def factory(all_bars):
        def strategy(seen, state, lim, sym):
            i = len(seen) - 1
            if i != at or (all_bars[i + 1].close > all_bars[i].close) is not up:
                return None
            return _trade(seen[-1].close, True, state, lim, sym)

        return strategy

    rep = _check(factory, limits, bars)
    assert (rep.verdict, rep.first_difference, rep.decisions) == ("leak", at, 1)


def test_a_parameter_fitted_on_the_whole_series_is_caught(limits):
    def factory(all_bars):
        mean = sum(b.close for b in all_bars) / len(all_bars)  # includes the future
        return lambda bars, state, lim, sym: _trade(bars[-1].close, bars[-1].close < mean, state, lim, sym)

    assert _check(factory, limits).verdict == "leak"


def test_the_same_rule_on_past_bars_only_passes(limits):
    def factory(_all):
        def strategy(bars, state, lim, sym):
            mean = sum(b.close for b in bars) / len(bars)
            return _trade(bars[-1].close, bars[-1].close < mean, state, lim, sym)

        return strategy

    rep = _check(factory, limits)
    assert rep.verdict == "pass" and rep.decisions > 0 and rep.first_difference is None


def test_built_in_strategies_pass(limits):
    assert _check(lambda _b: sma_cross(5, 20), limits).verdict == "pass"
    cfg = GridConfig.from_mapping({"symbol": "BTCUSDT", "range_pct": "0.3", "levels": 6, "order_notional": "8"})
    rep = _check(lambda b: grid_strategy(cfg.anchor(b[0].close), limits), limits)
    assert rep.verdict == "pass" and rep.decisions > 0


def test_a_grid_anchored_on_the_last_bar_is_caught(limits):
    cfg = GridConfig.from_mapping({"symbol": "BTCUSDT", "range_pct": "0.3", "levels": 6, "order_notional": "8"})
    assert _check(lambda b: grid_strategy(cfg.anchor(b[-1].close), limits), limits).verdict == "leak"


def test_randomness_is_reported_not_called_a_leak(limits):
    rng = random.Random(1)  # noqa: S311
    rep = _check(lambda _b: lambda bars, s, lim, sym: _trade(bars[-1].close, rng.random() > 0.5, s, lim, sym), limits)
    assert rep.verdict == "not_repeatable"


def test_no_evidence_is_never_a_pass(limits):
    assert _check(lambda _b: lambda *_a: None, limits).verdict == "inconclusive"
    assert _check(lambda _b: sma_cross(5, 20), limits, _bars(19)).verdict == "inconclusive"
    with pytest.raises(ValueError):
        _check(lambda _b: sma_cross(5, 20), limits, cuts=1)


def test_invented_future_keeps_the_past_and_makes_valid_bars():
    bars = _bars(60)
    up, down = invented_future(bars, 30, 1), invented_future(bars, 30, -1)
    assert up[:31] == bars[:31] == down[:31] and len(up) == len(down) == 60
    assert up[31].open > bars[30].close > down[31].open
    for b in (*up[31:], *down[31:]):
        assert 0 < b.low <= min(b.open, b.close) <= max(b.open, b.close) <= b.high
    assert [b.open_time_ms for b in up] == [b.open_time_ms for b in bars]
    assert invented_future(bars, 30, 1) == up


def _files(tmp_path):
    k, lim = tmp_path / "k.json", tmp_path / "l.json"
    k.write_text(
        json.dumps([[b.open_time_ms, *(str(v) for v in (b.open, b.high, b.low, b.close, b.volume))] for b in _bars()])
    )
    lim.write_text(
        json.dumps(
            {
                "max_order_notional": "100",
                "max_loss_per_trade": "5",
                "max_daily_loss": "10",
                "allowed_symbols": ["BTCUSDT"],
            }
        )
    )
    return ["backtest", "--symbol", "BTCUSDT", "--limits", str(lim), "--klines-file", str(k), "--fast", "5"]


def test_cli_backtest_reports_the_check_and_can_skip_it(tmp_path, capsys):
    args = _files(tmp_path)
    assert cli.main(args) == 0
    assert json.loads(capsys.readouterr().out)["lookahead"]["verdict"] == "pass"
    assert cli.main([*args, "--no-lookahead-check"]) == 0
    assert json.loads(capsys.readouterr().out)["lookahead"]["verdict"] == "not_run"


def test_cli_exits_3_when_the_strategy_peeks(tmp_path, capsys, monkeypatch):
    args = _files(tmp_path)
    monkeypatch.setattr(cli, "_sma_factory", lambda fast, slow: _peek(3))
    assert cli.main(args) == 3
    out = json.loads(capsys.readouterr().out)
    assert out["lookahead"]["verdict"] == "leak" and "return_pct" in out
