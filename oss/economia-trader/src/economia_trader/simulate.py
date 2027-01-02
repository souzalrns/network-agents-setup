"""Play one trade idea out thousands of times on shuffled pieces of the symbol's own past moves (paper, offline).

It answers "how often does this entry/stop/target lose, how much, and how many times in a row", before the
idea is proposed. It is a measure of risk, not a forecast: by default the recent trend is taken out, so a symbol
that just rallied does not make every trade look good, and most trades then come out even or slightly behind,
which is what costs do. ``if_the_trend_repeats`` shows the other version.

Pessimistic on purpose: when one bar touches both the stop and the target, the stop counts; a bar that opens
below the stop fills at that open. It knows nothing about news, a gap larger than any in the history, or
liquidity. Spot, long-only, like the risk engine. Nothing here trades.
"""

from __future__ import annotations

import math
import random
from collections.abc import Sequence
from decimal import Decimal
from itertools import pairwise
from statistics import fmean, stdev
from typing import Any

from .backtest import size_for_risk
from .contracts import TradeProposal, dec
from .exchanges.base import Kline
from .risk import PortfolioState, RiskLimits, assess

MIN_BARS = 100
SEQUENCES = 2000  # how many "100 trades in a row" are drawn
Move = tuple[float, float, float, float]  # open, high, low, close as log moves from the previous close
STOP, TARGET, TIME = "stop", "target", "time"


def moves(bars: Sequence[Kline], *, keep_trend: bool = False) -> list[Move]:
    """Each bar as log moves from the close before it. Without the trend, the average close move is zero."""
    out: list[Move] = []
    for prev, b in pairwise(bars):
        if min(prev.close, b.open, b.high, b.low, b.close) <= 0:
            raise ValueError(f"bar {b.open_time_ms} has a price <= 0")
        base = float(prev.close)
        o, h, lo, c = (math.log(float(v) / base) for v in (b.open, b.high, b.low, b.close))
        out.append((o, h, lo, c))
    if keep_trend or not out:
        return out
    drift = math.log(fmean(math.exp(m[3]) for m in out))
    return [(o - drift, h - drift, lo - drift, c - drift) for o, h, lo, c in out]


def average_range(bars: Sequence[Kline], n: int = 14) -> Decimal:
    """Mean true range of the last ``n`` bars: a normal amount of room for a stop."""
    last = list(bars)[-n - 1 :]
    ranges = [max(b.high - b.low, abs(b.high - p.close), abs(b.low - p.close)) for p, b in pairwise(last)]
    return sum(ranges, Decimal(0)) / len(ranges)


def play(
    rng: random.Random,
    history: Sequence[Move],
    *,
    entry: float,
    stop: float,
    target: float,
    horizon: int,
    runs: int,
    block: int,
) -> list[tuple[str, float]]:
    """``runs`` outcomes as (how it ended, exit price), before costs. Blocks keep calm and wild spells together."""
    n, results = len(history), []
    for _ in range(runs):
        price, step, end = entry, 0, None
        while end is None:
            start = rng.randrange(n - block + 1)
            for o, h, lo, c in history[start : start + min(block, horizon - step)]:
                step += 1
                opened = price * math.exp(o)
                if opened <= stop:
                    end = (STOP, opened)
                elif price * math.exp(lo) <= stop:
                    end = (STOP, stop)
                elif opened >= target:
                    end = (TARGET, opened)
                elif price * math.exp(h) >= target:
                    end = (TARGET, target)
                if end:
                    break
                price *= math.exp(c)
            if end is None and step >= horizon:
                end = (TIME, price)
        results.append(end)
    return results


def _pct(values: Sequence[float], q: float) -> float:
    """The value at quantile ``q`` of an already sorted sequence."""
    return values[min(len(values) - 1, max(0, math.ceil(q * len(values)) - 1))]


def _streaks(rng: random.Random, pnl: Sequence[float], trades: int = 100) -> dict[str, Any]:
    totals, longest = [], []
    for _ in range(SEQUENCES):
        run = worst = 0
        seq = rng.choices(pnl, k=trades)
        for x in seq:
            run = run + 1 if x < 0 else 0
            worst = max(worst, run)
        totals.append(sum(seq))
        longest.append(worst)
    totals.sort()
    longest.sort()
    return {
        "total_typical": round(_pct(totals, 0.5), 2),
        "total_bad_1_in_20": round(_pct(totals, 0.05), 2),
        "total_good_1_in_20": round(_pct(totals, 0.95), 2),
        "ended_losing_pct": round(100 * sum(t < 0 for t in totals) / len(totals), 1),
        "losing_streak_typical": _pct(longest, 0.5),
        "losing_streak_bad_1_in_20": _pct(longest, 0.95),
    }


def _net(results: Sequence[tuple[str, float]], entry: float, qty: float, fee: float, slip: float) -> list[float]:
    """Money per run after fees on both sides and slippage (none on the target: it is a resting limit order)."""
    paid = entry * (1 + slip)
    out = []
    for how, price in results:
        got = price if how == TARGET else price * (1 - slip)
        out.append(qty * (got - paid - fee * (got + paid)))
    return out


def _tidy(price: Decimal) -> Decimal:
    return Decimal(f"{price:.8g}")


def simulate_trade(
    bars: Sequence[Kline],
    *,
    symbol: str,
    limits: RiskLimits,
    entry: Decimal | str | None = None,
    stop: Decimal | str | None = None,
    target: Decimal | str | None = None,
    qty: Decimal | str | None = None,
    horizon: int = 24,
    runs: int = 10_000,
    block: int = 6,
    slippage_bps: Decimal | str = "5",
    seed: int = 0,
) -> dict[str, Any]:
    """Defaults: enter at the last close, stop two average ranges below, target twice the risk, sized by ``limits``."""
    if len(bars) < MIN_BARS:
        raise ValueError(f"{len(bars)} bars are too few (need >= {MIN_BARS})")
    if horizon < 1 or runs < 100 or not 1 <= block < len(bars):
        raise ValueError("need horizon >= 1, runs >= 100 and 1 <= block < number of bars")
    last = bars[-1].close
    entry_ = dec(entry) if entry is not None else last
    stop_ = dec(stop) if stop is not None else _tidy(entry_ - 2 * average_range(bars))
    target_ = dec(target) if target is not None else _tidy(entry_ + 2 * (entry_ - stop_))
    if not 0 < stop_ < entry_ < target_:
        raise ValueError(f"need 0 < stop < entry < target (got {stop_}, {entry_}, {target_}); spot is long-only")
    slip_ = dec(slippage_bps) / 10_000
    if not 0 <= slip_ < 1:
        raise ValueError("slippage_bps must be between 0 and 10000")
    qty_ = dec(qty) if qty is not None else size_for_risk(entry_, stop_, limits)
    if qty_ <= 0:
        raise ValueError("quantity must be > 0 (the risk limits may leave no room for this trade)")

    e, s, t, q = float(entry_), float(stop_), float(target_), float(qty_)
    fee, slip = float(limits.fee_rate), float(slip_)

    def run(keep_trend: bool) -> tuple[list[tuple[str, float]], list[float]]:
        res = play(
            random.Random(seed),  # noqa: S311 - a reproducible simulation, not a secret
            moves(bars, keep_trend=keep_trend),
            entry=e,
            stop=s,
            target=t,
            horizon=horizon,
            runs=runs,
            block=block,
        )
        return res, _net(res, e, q, fee, slip)

    results, pnl = run(False)
    trend_results, trend_pnl = run(True)
    wins, losses = [x for x in pnl if x > 0], [x for x in pnl if x < 0]
    ordered = sorted(pnl)
    # More runs shrink ``error`` but not ``history_error``: the past only holds so many separate trades of this
    # length. A gain must clear both; a loss only the first, because the costs behind it are certain.
    mean, spread = fmean(pnl), 1.96 * stdev(pnl)
    error, history_error = spread / math.sqrt(runs), spread / math.sqrt(max(1, len(bars) / horizon))
    verdict = "about_even"
    if mean + error < 0:
        verdict = "loses_on_average"
    elif mean - max(error, history_error) > 0:
        verdict = "gains_on_average"

    def share(res: Sequence[tuple[str, float]], how: str) -> float:
        return round(100 * sum(r[0] == how for r in res) / runs, 1)

    risk = assess(
        TradeProposal(symbol.upper(), "buy", qty_, stop_loss=stop_, entry_price=entry_, take_profit=target_),
        mark_price=last,
        limits=limits,
        state=PortfolioState(),
    )
    notes = ["measures risk on past moves; it is not a forecast and knows nothing about news"]
    if entry_ != last:
        notes.append(
            f"the last price is {last}, not {entry_}: the trade may never start; these odds begin at the entry"
        )
    if len(bars) < 20 * horizon:
        notes.append(f"short history for this horizon: {len(bars)} bars for trades of up to {horizon}")
    return {
        "symbol": symbol.upper(),
        "trade": {
            "entry": str(entry_),
            "stop": str(stop_),
            "target": str(target_),
            "qty": str(qty_),
            "planned_loss": str(risk.loss_at_stop.quantize(Decimal("0.01"))),
        },
        "risk_engine": {"approved": risk.approved, "reasons": list(risk.reasons)},
        "runs": runs,
        "horizon_bars": horizon,
        "history_bars": len(bars),
        "verdict": verdict,
        "won_pct": round(100 * len(wins) / runs, 1),
        "ended_pct": {k: share(results, k) for k in (TARGET, STOP, TIME)},
        "average": round(mean, 4),
        "average_error": round(error, 4),
        "history_error": round(history_error, 4),
        "average_win": round(fmean(wins), 2) if wins else None,
        "average_loss": round(fmean(losses), 2) if losses else None,
        "worst_1_in_100": round(_pct(ordered, 0.01), 2),
        "worst": round(ordered[0], 2),
        "stop_skipped_pct": round(100 * sum(h == STOP and p < s for h, p in results) / runs, 1),
        "hundred_in_a_row": _streaks(random.Random(seed + 1), pnl),  # noqa: S311
        "if_the_trend_repeats": {
            "won_pct": round(100 * sum(x > 0 for x in trend_pnl) / runs, 1),
            "ended_pct": {k: share(trend_results, k) for k in (TARGET, STOP, TIME)},
            "average": round(fmean(trend_pnl), 4),
        },
        "seed": seed,
        "notes": notes,
    }
