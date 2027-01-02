# Changelog

## 0.1.0 (unreleased, incubating)

- A risk PASS covers one exact order on one UTC day: the gate compares symbol, side, quantity, price, stop and target
  with what was approved (`risk_changed`, `risk_expired`). New `risk-check` (journals the verdict, sends nothing) and
  `trade --require-review`. Idea from Jake Schincariol's day-trader-skill (MIT); own implementation.
- `economia-trader simulate` (`simulate.py`): one trade idea played 10,000 times on blocks of the symbol's own past
  moves, trend removed, after fees and slippage; odds of target / stop / neither, worst cases and losing streaks.
  Paper only. Ideas from two MIT "day-trader-skill" packs (see NOTICE); own implementation.
- Look-ahead check (`lookahead.py`, on by default in `backtest`): replays the run with an invented future after
  up to 16 cuts, two futures each, and reports `pass` / `leak` / `not_repeatable` / `inconclusive`; a leak exits
  with code 3. Paper only, no network. Idea from Risk-Aware Trading Agents (MIT); own implementation.
- Post-trade review `economia-trader review` (`review.py`): per trade, the process graded apart from
  the outcome (clean / minor / major break, by stage), the result in R and money after fees, entry and
  exit slippage against the ticket, and one finding; per ISO week, hit rate, expectancy in R, largest
  loss and fees share. Read-only, from the journal. Method adapted from HyperGrok's Trade Reviewer
  (galleonlabs/hypergrok-trading-desk, MIT).
- Bybit EU as its own venue `bybiteu` (`ccxt.bybiteu`, `bybit.eu` and its own testnet), for accounts where
  Bybit global is geo-blocked (Portugal, #201). Same V5 API, key check and exchange-side stops as `bybit`;
  keys keep the `BYBIT_API_KEY`/`BYBIT_API_SECRET` names. `bybit` (global) is unchanged.
- Data contracts v1: `EconomicEvent` (four clocks, look-ahead guard), `TradeProposal`,
  `RiskAssessment`, `OrderIntent`, `Fill`, `SimulationRun`.
- Risk engine: explicit caps (order notional, loss per trade incl. fees, daily loss,
  open positions, exposure, symbol allowlist, limit-price deviation), fail-closed.
- Execution gate: paper / testnet / live ladder, kill switch, no-withdraw key check,
  per-order human approval (`HitlApprover`, hitlwright contract).
- Adapters: Bybit V5 (spot, mainnet + testnet), MEXC Spot V3 (`/order/test` dry run),
  Alpaca (US stocks/ETFs, paper account + live, fractional DAY orders).
- `Credentials` fields are `key_id` / `signing_key`; one shared HMAC-SHA256 request signer.
- Paper broker (fees + slippage), offline backtest with no look-ahead, SMA baseline.
- Hash-chained JSONL journal + `verify-journal`.
- CLI: ticker, backtest, trade, check-key, gate, kill/unkill, verify-journal.
- Whale screen: `FlowPrint` contract + vendor-neutral JSON source; deterministic `ScreenConfig`
  (versioned) with drop reasons; earnings blocked by default; Vol/OI testable both ways.
- Autonomous loop `Runner` (`run --once | --every-min`): exits (stop / take-profit / time), entries
  on the stock, persisted state, no re-entry on the same evidence, auto-kill on drawdown or
  repeated exchange errors. `report`: results per strategy version from the journal.
- `allowed_symbols: ["*"]` explicit opt-in for a screened universe.
- **Adapters now sit on mature libraries** (decision A, `REUSE-AUDIT.md`): `CcxtSpot` (ccxt: Bybit,
  MEXC; precision/lot size, sandbox, MEXC test orders) and `AlpacaPy` (alpaca-py). The hand-written
  HTTP adapters (`bybit.py`, `mexc.py`, `alpaca.py`) are gone. Extras: `[crypto]`, `[stocks]`.
- Monitors on **OpenBB** (`[data]`): company news + BLS calendar (+ FOMC file) → `EconomicEvent`s
  in a de-duplicated `events.jsonl`; `monitor` CLI. Runner **macro block** (no new entries near
  CPI/NFP/FOMC; `macro_block_hours`).
- **TradingAgents** analyst as a confirm/veto gate (`confirm_with`), daily run cap, token usage per
  model journaled, reports kept as evidence. The analyst never orders.
- `dashboard`: static HTML (light/dark, mobile) from state/journal/events. `office`: journal →
  Star-Office-UI pixel office (join once, push states; separate process). Optional Langfuse tracing
  of the analyst (`[tracing]`, env-gated). `--openstock-url` links tickers to an OpenStock instance.
- More evidence (`signals.py`): SEC Form 4 insider trades via **edgartools** (`[sec]`) and a
  deterministic insider-cluster screen; **FinBERT** news sentiment (`[nlp]`); **Adanos** social
  sentiment (`[sentiment]`, optional). The runner merges ideas from several sources (flow, insiders),
  credits each to its source and version, and can veto on sentiment. Dashboard shows insiders,
  social sentiment and vetoes.
