# Changelog

All notable changes to `hitlwright` are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses
[Semantic Versioning](https://semver.org/).

## [0.2.0] - 2026-12-03

### Added
- **Decision cards** (`hitlwright.cards`): a request that carries 2-5 options, one
  recommended and the reason, stored in `metadata.decision_card` (the `hitl-request-v1`
  contract and schema are unchanged). A card without a recommendation and a reason is refused.
- **Standing rules** (`hitl-rules.jsonl`): `auto` (decide alone) or `inform` (decide and
  tell me), per topic; the latest wins and `off` revokes. A new card on a covered topic is
  decided at once with the recommended option, as `rule:<id>`.
- **Deferral** (`hitl-deferrals.jsonl`) and **autonomy** (share of cards decided by rules).
- CLI: `card`, `cards`, `choose`, `defer`, `rule`, `autonomy`, `serve`.
- `hitlwright serve`: a thin local page (stdlib only), bound to 127.0.0.1 with a random
  token required on every request.

## [0.1.0] - 2026-10-11

### Added
- First release. Extracted from the governed runner (`runner/plan_runner/hitl.py`
  in network-agents-setup) as a standalone, store-light approval contract.
- Typed `hitl-request-v1` request/decision records; `build_request`, `write_request`,
  `read_decision`, `build_decision`, `write_decision`, `latest_request`,
  `pending_request`. Append-only JSONL (`hitl-requests.jsonl` / `hitl-decisions.jsonl`).
- Shipped JSON Schema (`schema_path()`), validated in the test suite with jsonschema
  (a test-only dependency); zero runtime dependencies.
- `hitlwright` CLI: `request`, `decide`, `pending`, `decision`.
