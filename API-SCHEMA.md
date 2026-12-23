# API schema

## `POST /v1/qualify`

Request fields are optional so early qualification can explicitly identify missing information. Unknown JSON fields are rejected with HTTP 422 and numeric fields cannot be negative.

Fields include `country_state`, `available_mw`, `power_ready_now`, `energization_rfs_date`, `voltage`, `utility_interconnection_status`, `grid_or_gas_to_power`, `power_price_usd_kwh`, `land_size_acres`, `lease_sale_jv`, `fiber_availability`, `water_availability`, `gas_availability`, `permitting_status`, `expansion_capacity_mw`, and `intended_use`.

Response fields are `bitcoin_mining_readiness`, `ai_data_center_readiness`, `key_positives`, `missing_information`, `major_blockers`, `recommended_next_questions`, `classification`, `intended_use`, and `method`.

Scores are weighted heuristics, not financial, legal, utility, engineering, or investment advice.

## Evidence-first readiness (0.2)

The free and paid API paths and the v1 index are unchanged. The qualification
result preserves `classification`, both existing score objects, positives, missing
information, major blockers and next questions. Each score object also reports its
own classification, factor breakdown, hard gates and evidence coverage.

`READY` is screening-ready on **reported** information only. No classification is
an engineering or utility certification. Hard gates take priority over score:
power explicitly available now, positive **current net MW** sufficient for any
stated target load, reported operational supply status and source, nonfuture RFS
date, and permitting status. Gas-powered sites also require reported fuel availability;
AI sites require reported fiber and water pathways. Explicit failure caps the
classification at NEEDS DEVELOPMENT; an unresolved/contradictory gate caps it at
NEAR READY even when the candidate scores ≥80. Past RFS dates and signed
interconnection agreements alone do not demonstrate present deliverability.

New optional inputs:

- `required_mw`: target customer load; current net `available_mw` must meet it.
  `expansion_capacity_mw` is deliberately excluded from current deliverable MW.
- `as_of`: ISO assessment date; default UTC today. Supply it for reproducible
  evaluations.
- `power_price_usd_mwh`: alternative input; divide by 1,000 for USD/kWh.
  Supplying both prices requires consistency.
- `price_scope`: `unknown`, `power_only`, `all_in` (reported, not verified).
- `evidence`: at most 48 non-confidential reference objects. Each has
  `field` (internal factor key), `reference` (human-readable label, ≤240 chars),
  `observed_on` (ISO date), and optional `claimed_value`. Unknown future
  evidence cannot add coverage; a source older than 180 days is labelled stale.
  Contradictions on hard-gate inputs withhold READY. References are not downloaded,
  authenticated, or independently verified; coverage is not a confidence score.

Example: `{"field":"available_mw","reference":"Synthetic utility letter","observed_on":"2026-12-20","claimed_value":10}`.
Never include private contracts, credentials, personal data or proprietary source
material. Inputs are screened only; the service does not broker or transact.

The API validates finite nonnegative quantities and a positive optional target
load, rejects unknown fields, invalid assessment dates, inconsistent electricity
units, and unsupported intended uses. Unknown utility status or malformed RFS
text receives no credit. The browser clears a previous result on an error instead
of showing a stale score.
