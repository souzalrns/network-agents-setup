"""Look-ahead check: does a backtested strategy decide with information it could not have had yet?

The bars after a cut are replaced by an invented future and the backtest is run again. A strategy that only
uses what was known decides exactly the same way up to the cut; one that peeks does not. Each cut is tried with
a future that opens sharply higher and one that opens sharply lower, and the cuts include bars on which the
strategy did propose a trade, so a peek of a single bar shows up too.

The check takes a *factory*, called with the whole series, because that is where the future usually leaks in: a
parameter fitted, normalised or looked up on all the bars before the replay starts. ``run_backtest`` already
hides future bars from the strategy call itself.

What it cannot see: data that does not come from ``bars`` (a file, a network call, a model trained on that
period). A pass means "no peek found at these cuts", never "this strategy is good". Nothing here trades.
"""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from .backtest import Strategy, run_backtest
from .contracts import TradeProposal
from .exchanges.base import Kline
from .risk import PortfolioState, RiskLimits

StrategyFactory = Callable[[list[Kline]], Strategy]

PASS, LEAK, NOT_REPEATABLE, INCONCLUSIVE = "pass", "leak", "not_repeatable", "inconclusive"
MIN_BARS = 20
JUMP = 0.2  # the first invented bar opens this far up / down
Decision = tuple[Any, ...] | None


@dataclass(frozen=True)
class LookaheadReport:
    verdict: str
    detail: str
    cuts: tuple[int, ...] = ()
    decisions: int = 0  # proposals made in the original run
    first_difference: int | None = None  # bar index of the earliest decision (or equity) that changed

    def summary(self) -> dict[str, Any]:
        return {
            "verdict": self.verdict,
            "detail": self.detail,
            "cuts_tested": len(self.cuts),
            "decisions": self.decisions,
            "first_difference_bar": self.first_difference,
        }


def _decision(p: TradeProposal | None) -> Decision:
    return None if p is None else (p.symbol, p.side, p.qty, p.stop_loss, p.entry_price, p.take_profit)


def invented_future(bars: Sequence[Kline], cut: int, direction: int, seed: int = 0) -> list[Kline]:
    """The same bars up to and including ``cut``; afterwards a random walk that opens up (+1) or down (-1)."""
    rng = random.Random(f"{seed}:{cut}:{direction}")  # noqa: S311 - invented prices, not secrets
    price = float(bars[cut].close) * (1 + direction * JUMP)
    out = list(bars[: cut + 1])
    for b in bars[cut + 1 :]:
        close = price * (1 + rng.uniform(-0.03, 0.03))
        high, low = max(price, close) * (1 + rng.uniform(0, 0.01)), min(price, close) * (1 - rng.uniform(0, 0.01))
        o, h, lo, c = (Decimal(f"{v:.8g}") for v in (price, high, low, close))
        volume = b.volume * Decimal(f"{rng.uniform(0.2, 3):.3f}")
        out.append(Kline(b.open_time_ms, o, max(h, o, c), min(lo, o, c), c, volume))
        price = close
    return out


def _pick(items: Sequence[int], n: int) -> list[int]:
    """``n`` items spread evenly over the sequence."""
    if len(items) <= n:
        return list(items)
    return [items[round(k * (len(items) - 1) / max(n - 1, 1))] for k in range(n)]


def check_lookahead(
    factory: StrategyFactory,
    bars: Sequence[Kline],
    *,
    symbol: str,
    limits: RiskLimits,
    cash: Decimal | str = "1000",
    cuts: int = 16,
    seed: int = 0,
) -> LookaheadReport:
    """Replay ``factory(bars)`` with the future replaced after several cuts and compare what was decided before them."""
    if cuts < 2:
        raise ValueError("cuts must be >= 2")
    series = list(bars)
    if len(series) < MIN_BARS:
        return LookaheadReport(INCONCLUSIVE, f"{len(series)} bars are too few (need >= {MIN_BARS})")

    def replay(data: list[Kline], until: int) -> tuple[list[Decision], list[Decimal]]:
        """Decisions on bars 0..until and the equity up to there. The factory sees all of ``data``."""
        strategy = factory(list(data))
        made: list[Decision] = []

        def recorder(seen: list[Kline], state: PortfolioState, lim: RiskLimits, sym: str) -> TradeProposal | None:
            proposal = strategy(seen, state, lim, sym)
            made.append(_decision(proposal))
            return proposal

        # one bar past ``until``: the last bar of a replay is never decided on
        run = run_backtest(data[: until + 2], recorder, symbol=symbol, limits=limits, cash=cash)
        return made, run.equity_curve[: until + 1]

    last = len(series) - 2
    original, equity = replay(series, last)
    proposals = [i for i, d in enumerate(original) if d is not None]
    if replay(series, last) != (original, equity):
        return LookaheadReport(
            NOT_REPEATABLE,
            "two runs on the same bars decided differently (unseeded randomness?), so the check cannot tell",
            decisions=len(proposals),
        )

    half = cuts // 2
    spread = _pick(range(MIN_BARS // 2, last + 1), cuts - half)
    tested = tuple(sorted({*_pick(proposals, half), *spread}))
    first: int | None = None
    for cut in tested:
        for direction in (1, -1):
            decided, value = replay(invented_future(series, cut, direction, seed), cut)
            for i in range(cut + 1):
                if decided[i] != original[i] or value[i] != equity[i]:
                    first = i if first is None else min(first, i)
                    break
    if first is not None:
        return LookaheadReport(
            LEAK,
            f"changing only bars that had not happened yet changed what was decided by bar {first}: "
            "the strategy uses future data, so its result is not evidence",
            tested,
            len(proposals),
            first,
        )
    if not proposals:
        return LookaheadReport(
            INCONCLUSIVE, "the strategy never proposed a trade on these bars, so there is little to compare", tested
        )
    return LookaheadReport(
        PASS,
        "no use of future bars found at the tested cuts (this says nothing about future returns)",
        tested,
        len(proposals),
    )
