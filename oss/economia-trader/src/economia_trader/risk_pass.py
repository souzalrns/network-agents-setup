"""A risk PASS is for one exact order, on one day (UTC).

``record_review`` writes the verdict of the risk engine on a proposal to the hash-chained journal.
``find_pass`` says whether that verdict still covers an order: same symbol, side, quantity, price, stop
and target, same limits, same day, latest review of that order approved, journal intact. Anything else
means a new review. A PASS opens nothing by itself: the order is still assessed again at the current price
and still goes through the kill switch and every lock of its mode.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

from .contracts import TradeProposal, canonical, to_dict
from .journal import Journal, verify
from .risk import PortfolioState, RiskLimits, assess

KIND = "risk_review"


def limits_fingerprint(limits: RiskLimits) -> str:
    """Changing any limit voids the reviews made under the old ones."""
    data = {
        k: sorted(v) if isinstance(v, frozenset) else canonical(v) if isinstance(v, Decimal) else v
        for k, v in asdict(limits).items()
    }
    return hashlib.sha256(json.dumps(data, sort_keys=True).encode()).hexdigest()


def record_review(
    proposal: TradeProposal,
    *,
    mark_price: Decimal,
    limits: RiskLimits,
    journal: Journal,
    state: PortfolioState | None = None,
) -> dict[str, Any]:
    """Assess ``proposal`` and journal the verdict. Sends nothing."""
    verdict = assess(proposal, mark_price=mark_price, limits=limits, state=state or PortfolioState())
    record = {"assessment": to_dict(verdict), "proposal": to_dict(proposal), "limits": limits_fingerprint(limits)}
    journal.append(KIND, record)
    return record


def find_pass(
    proposal: TradeProposal, *, limits: RiskLimits, journal: Journal, now: datetime | None = None
) -> tuple[bool, str]:
    """(covered, why). Fails closed: a broken journal or a malformed entry covers nothing."""
    if journal.path.exists() and verify(journal.path):
        return False, "the journal was altered: its reviews cannot be trusted"
    today = (now or datetime.now(timezone.utc)).astimezone(timezone.utc).date().isoformat()
    wanted = proposal.fingerprint
    reviews = [e["payload"] for e in journal.entries() if e.get("kind") == KIND]
    same = [r for r in reviews if r.get("assessment", {}).get("fingerprint") == wanted]
    if not same:
        return False, "this exact order was never reviewed (any change needs a new review)"
    last = same[-1]
    if last["assessment"].get("valid_on") != today:
        return False, f"the review is from {last['assessment'].get('valid_on')}, not today ({today}, UTC)"
    if last.get("limits") != limits_fingerprint(limits):
        return False, "the risk limits changed after the review"
    if last["assessment"].get("approved") is not True:
        return False, "the latest review of this order did not approve it"
    return True, "reviewed today, unchanged"
