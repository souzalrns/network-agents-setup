import json
import math
import random
from decimal import Decimal as D

import pytest

from economia_trader.cli import main
from economia_trader.exchanges.base import Kline
from economia_trader.risk import RiskLimits
from economia_trader.simulate import _net, average_range, moves, play, simulate_trade

HOUR = 3_600_000
RAW = {
    "max_order_notional": "100",
    "max_loss_per_trade": "5",
    "max_daily_loss": "10",
    "allowed_symbols": ["BTCUSDT"],
}


def _bars(n=800, drift=0.0, seed=3):
    """A random walk with intrabar paths, so highs and lows are consistent with the closes."""
    rng = random.Random(seed)  # noqa: S311
    price, out = 100.0, []
    for i in range(n):
        path = [price]
        for _ in range(20):
            path.append(path[-1] * math.exp(rng.gauss(drift / 20, 0.01 / math.sqrt(20))))
        o, h, lo, c = (D(f"{v:.6f}") for v in (path[0], max(path), min(path), path[-1]))
        out.append(Kline(i * HOUR, o, h, lo, c, D(10)))
        price = path[-1]
    return out


def _sim(limits, bars=None, **kw):
    return simulate_trade(bars or _bars(), symbol="btcusdt", limits=limits, **{"runs": 4000, **kw})


def _play(history, **kw):
    args = {"entry": 100.0, "stop": 95.0, "target": 110.0, "horizon": 3, "runs": 100, "block": 1, **kw}
    return {(how, round(price, 6)) for how, price in play(random.Random(0), history, **args)}  # noqa: S311


def test_each_way_a_trade_can_end():
    up, down = math.log(1.2), math.log(0.9)
    touch_up, touch_down = math.log(1.11), math.log(0.94)
    assert _play([(0.0, touch_up, 0.0, 0.0)]) == {("target", 110.0)}
    assert _play([(0.0, 0.0, touch_down, 0.0)]) == {("stop", 95.0)}
    # both touched in the same bar: the loss counts
    assert _play([(0.0, touch_up, touch_down, 0.0)]) == {("stop", 95.0)}
    # the bar opens past the stop: filled at the open, worse than planned
    assert _play([(down, down, down, down)]) == {("stop", 90.0)}
    assert _play([(up, up, up, up)]) == {("target", 120.0)}
    assert _play([(0.0, 0.0, 0.0, 0.0)]) == {("time", 100.0)}


def test_the_trade_is_closed_exactly_at_the_horizon():
    step = math.log(1.01)
    for block in (1, 2, 5):
        assert _play([(0.0, step, 0.0, step)] * 9, block=block, horizon=7) == {("time", round(100 * 1.01**7, 6))}


def test_the_trend_is_taken_out_and_can_be_kept():
    bars = _bars(drift=0.004)
    flat, kept = moves(bars), moves(bars, keep_trend=True)
    assert sum(math.exp(m[3]) for m in flat) / len(flat) == pytest.approx(1)
    assert sum(math.exp(m[3]) for m in kept) / len(kept) > 1.003
    assert len(flat) == len(bars) - 1


def test_removing_the_trend_shifts_the_whole_bar():
    bars = _bars(drift=0.004)
    shifts = [
        [k - f for k, f in zip(a, b, strict=True)]
        for a, b in zip(moves(bars, keep_trend=True), moves(bars), strict=True)
    ]
    assert all(x == pytest.approx(shifts[0][0]) and x > 0.003 for row in shifts for x in row)


def test_costs_of_each_ending():
    # entry 100 with 1% slippage costs 101; the target is a limit order, the stop and the clock pay slippage again
    got = _net([("target", 110.0), ("stop", 95.0), ("time", 100.0)], 100.0, 2.0, 0.001, 0.01)
    want = [2 * (110 - 101 - 0.211), 2 * (94.05 - 101 - 0.19505), 2 * (99 - 101 - 0.2)]
    assert got == pytest.approx(want)


def test_without_costs_a_trendless_trade_is_about_even_and_costs_make_it_lose(limits):
    free = RiskLimits.from_mapping({**RAW, "fee_rate": "0"})
    idea = {"qty": "1", "entry": "100", "stop": "97", "target": "106"}
    # one history leans a little by chance; over several the engine itself must add no edge (3.00 at risk)
    reps = [_sim(free, _bars(seed=s), slippage_bps="0", **idea) for s in range(12)]
    assert abs(sum(r["average"] for r in reps) / len(reps)) < 0.1
    # and that lean is never sold as a winning trade
    assert all(r["verdict"] != "gains_on_average" and abs(r["average"]) < r["history_error"] for r in reps)
    costly = [_sim(limits, _bars(seed=s), **idea) for s in range(12)]
    cost = 100 * 2 * (0.001 + 0.0005)
    gap = sum(a["average"] - b["average"] for a, b in zip(reps, costly, strict=True)) / 12
    assert gap == pytest.approx(cost, rel=0.1)


def test_a_rally_only_helps_the_version_that_says_so(limits):
    rep = _sim(limits, _bars(drift=0.004))
    assert rep["verdict"] != "gains_on_average"
    assert rep["if_the_trend_repeats"]["average"] > 0 > rep["average"]


def test_report_adds_up_and_repeats_with_the_seed(limits):
    rep = _sim(limits)
    assert rep == _sim(limits) and rep != _sim(limits, seed=1)
    assert sum(rep["ended_pct"].values()) == pytest.approx(100, abs=0.2)
    assert rep["worst"] <= rep["worst_1_in_100"] <= rep["average_loss"] < 0 < rep["average_win"]
    row = rep["hundred_in_a_row"]
    assert row["total_bad_1_in_20"] < row["total_typical"] < row["total_good_1_in_20"]
    assert 1 <= row["losing_streak_typical"] <= row["losing_streak_bad_1_in_20"] <= 100
    assert rep["symbol"] == "BTCUSDT" and rep["risk_engine"]["approved"] is True
    assert D(rep["trade"]["planned_loss"]) <= limits.max_loss_per_trade


def test_defaults_and_notes(limits):
    bars = _bars()
    t = _sim(limits, bars)["trade"]
    entry, stop, target = D(t["entry"]), D(t["stop"]), D(t["target"])
    assert entry == bars[-1].close and float(entry - stop) == pytest.approx(float(2 * average_range(bars)), rel=1e-4)
    assert float(target - entry) == pytest.approx(float(2 * (entry - stop)), rel=1e-4)
    away = _sim(limits, bars, entry=str(entry * D("1.1")), stop=str(entry))
    assert any("may never start" in n for n in away["notes"])
    assert away["risk_engine"]["approved"] is False  # too far from the market for the risk engine


@pytest.mark.parametrize(
    "bad",
    [
        {"stop": "101", "entry": "100"},
        {"target": "99", "entry": "100", "stop": "98"},
        {"qty": "0"},
        {"horizon": 0},
        {"runs": 10},
        {"block": 0},
        {"slippage_bps": "-1"},
    ],
)
def test_bad_input_is_refused(limits, bad):
    with pytest.raises(ValueError):
        _sim(limits, **bad)


def test_too_little_history_is_refused(limits):
    with pytest.raises(ValueError, match="too few"):
        _sim(limits, _bars(99))


def test_cli_simulate(tmp_path, capsys):
    k, lim = tmp_path / "k.json", tmp_path / "l.json"
    k.write_text(
        json.dumps([[b.open_time_ms, *(str(v) for v in (b.open, b.high, b.low, b.close, b.volume))] for b in _bars()])
    )
    lim.write_text(json.dumps(RAW))
    args = ["simulate", "--symbol", "BTCUSDT", "--limits", str(lim), "--klines-file", str(k), "--runs", "500"]
    assert main(args) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["runs"] == 500 and out["verdict"] in ("loses_on_average", "about_even", "gains_on_average")
    assert main([*args, "--entry", "100", "--stop", "200"]) == 1
