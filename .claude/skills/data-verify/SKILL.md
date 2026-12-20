---
name: data-verify
description: >
  Ingest and verify a market dataset under the repo's Data Verification SOP
  (docs/guides/data_verification_sop.md) — verified Databento batch backfills
  (sha256, month coverage, record counts, vendor condition, manifest), review of
  the record-hygiene anomaly log (ts_ref regression, deletes, final conflicts,
  sentinels), known-answer (golden) tests, and the PASS / WARN / FAIL sign-off.
  Use whenever the user says "backfill / ingest <dataset>", "pull Databento …",
  "verify / validate the data", "is this data correct", "check the manifest or
  anomalies", or before a new dataset is used in research or a backtest.
---

# data-verify

Data accuracy is the top priority in this repo. This skill turns the SOP into
steps. It is not a data-query skill — for reading data use `data_fetcher`.

## Non-negotiables

1. **Nothing unverified is used.** A dataset version needs a PASS, or a WARN the
   user acknowledged, before research or `review` may read it.
2. **No silent handling.** Never "take the latest", drop records you don't
   understand, or widen a tolerance to make a check pass. Flag, isolate, ask.
3. **Verify before deleting raw.** L0 (hash, size, coverage, record count) runs
   before any raw file is removed — the option pipeline deletes raw by design.
4. **Every new anomaly becomes a golden test** (raw records saved as a fixture).
5. **The user signs off** on the first ingest of any dataset.

## 1. Before ingesting

| Check | How |
|---|---|
| Cost | `client.metadata.get_cost(...)`. The Databento account has **no usage budget**: only plan-included CME (GLBX.MDP3) L0 schemas work; anything paid returns 402. Free alternatives are listed in memory `data-sources`. |
| Disk | `df -h ~`. Futures keep raw (~GBs); options use month-by-month delete (peak ≈ one month of raw). |
| Scope | Futures: `ROOT:depth` (continuous `ROOT.c.N`, never `.FUT`). Options: parent (`ES.OPT` = quarterly only; monthly/weekly are `EW`, `EW1–4`, `E1A…`). |
| Dry run | Run the pipeline first on 1–3 months into a scratch lake (below) and read the manifest. |

Scratch-lake dry run (does not touch `data_lake/`):

```bash
mkdir -p "$SCRATCH/lake_test"
DATA_LAKE_ROOT="$SCRATCH/lake_test" QDATA_META_DB_URL="sqlite:///$SCRATCH/lake_test/meta.db" \
PYTHONPATH=. python -m alpha_research.quant_data.pipelines.ingest_futures_chain \
  --roots CL:2 --start 2026-08-01 --end 2026-09-26
```

## 2. Run the ingest

```bash
# CME futures chain (keeps raw DBN; reuse jobs to rebuild without re-downloading)
PYTHONPATH=. python -m alpha_research.quant_data.pipelines.ingest_futures_chain \
  --dataset GLBX.MDP3 --universe cme --start 2010-06-06 --end <YYYY-MM-DD> \
  [--stats-job GLBX-… --defs-job GLBX-…]

# CME options chain (month by month; raw deleted only after L0 passes; resumable)
PYTHONPATH=. python -m alpha_research.quant_data.pipelines.ingest_option_chain \
  --parent ES.OPT --universe cme_es --start 2010-06-06 --end <YYYY-MM-DD> \
  [--stats-job … --defs-job …]
```

Hand-downloaded files (pysystemtrade, Ken French, AQR, Cboe; G106) have no download step in code: a person puts
them in `data_lake/inbox/<source>/` on the owner's yes, then

```bash
PYTHONPATH=. python -m alpha_research.quant_data.pipelines.ingest_<source>   # pysystemtrade | ken_french | aqr | cboe
PYTHONPATH=. python -m alpha_research.quant_data.verify_<source>             # PASS / WARN / FAIL per check, report + tracker event
```

Guide, file names and licences (AQR and Cboe: never committed, aggregate numbers only): `docs/guides/local_file_ingest.md`.
The six VIX ETPs (G117) come from Yahoo into their own dataset: `pipelines.ingest_etf_bars --universe vix_etp`, then
`verify_vix_etp`, which compares them with the index rebuilt from the VX settles.

Long runs go in the background with output to `logs/`. Batch jobs queue on
Databento's side first; a stopped process can be relaunched with the same job
ids without losing server-side progress.

## 3. Review L0 — the manifest

Read `{lake}/clean/databento/<kind>/<universe>/1d/_ingest_manifest.json`:

| Field | Must be |
|---|---|
| `status` | `success` (anything else: the version is unusable) |
| `files[*]` | every data month present, each with `hash`, `size`, `n_records` |
| `record_counts` | sums equal Databento's job / per-file counts (the pipeline fails otherwise) |
| `condition.not_available` | list every `degraded` date in the report; `missing` / `pending` = FAIL |
| `code.git_dirty` | if `true`, note it — results come from uncommitted code |

## 4. Review the anomaly log

Futures: `_anomalies.parquet`; options: `_anomalies/year=/month=/`.

| `kind` | Meaning | Action |
|---|---|---|
| `ts_ref_regression` | settle with an earlier session date than already received AND contradicting that session's final-actual settle (excluded) | Count by root/year; spot-check against neighbouring sessions (raw `statistics` by `raw_symbol`). Known case: CLK0 −37.63, 2020-04-20, labelled 04-17. |
| `final_conflict_resolved` | conflicting finals where one agrees with the session's preliminary settle — the others are excluded | Info; known event days: ES options 2016-08-22, 2024-02-01. |
| `zero_pair_placeholder` | option call AND put at the same strike both 0.00 (impossible) — dropped | Info. |
| `final_conflict` | several different final-*actual* settles, none corroborated by a preliminary (latest kept, `settle_conflict=True`) | Each needs a decision: exchange correction (→ exception entry) or data error (→ vendor log). Verification fails until resolved. |
| `late_revision` | late value for an earlier session (OI / volume re-published, agreeing settle) — kept | Info. Expect bursts around holidays (e.g. Juneteenth). |
| `prior_settle_carry` | settle received the evening before its session, or before 12:00 ET and superseded later that day (excluded) | Info. Expiry-morning final settlements (SOQ) are NOT carries — nothing follows them. |
| `inferred_session` | legacy-feed (pre-2015-11) OI/volume without ts_ref, mapped to the latest settle session received before it | Info; ~566k in the 2010–2015 futures history. |
| `theoretical_only` | only a theoretical (`stat_flags` bit1 = 0) settle exists → `settle` NaN | Info; in E1D all were 0.00 placeholders. On a liquid futures rank → investigate. |
| `unmapped_instrument` / `identity_ambiguous` | no / several definitions valid on that session for a (possibly recycled) instrument id (dropped) | Should be small; ambiguous > 0 → investigate definitions. |
| `delete_applied` | vendor retracted a value; it was applied | Count; spot-check that the surviving value is the later add. |
| `sentinel` | UNDEF value converted to NaN | Count; any on a liquid contract → WARN. |
| `missing_ts_ref` | record without a session date (dropped) | Should be ~0; investigate if not. |

Instrument ids are recycled by CME: never join terms on `instrument_id` alone —
identities are (instrument_id, raw_symbol, expiration) with [activation, expiration].
Do not use `metadata.get_record_count` to check parent-symbol batches (it misses
instruments listed inside the window); compare with the job's `record_count`.

Also check chain-level signals: rows with NaN `settle` inside the depth
(missing contract, not a rank shift), share of `settle_final == False` outside
the last session, and negative settles (only legal ones, e.g. CL 2020-04-20).

## 5. Golden tests

```bash
PYTHONPATH=. pytest tests/unit/test_databento_futures_connector.py tests/unit/test_databento_batch_integrity.py -q
```

For a new anomaly: dump the raw records (stat types 3/6/9 plus the definitions)
of the affected contracts ±3 sessions to `tests/fixtures/databento/<name>.csv`
and add a parametrized known-answer test next to `TestGoldenCL202004`.

## 6. Report and sign-off

Until the `quant_data/verify` CLI exists (SOP phase P1), write the report by
hand in this shape and show it to the user:

```
[DATA VERIFICATION] <dataset slug> version <tag>   status: PASS | WARN | FAIL
L0  files <n>/<n> verified · records match · degraded dates: <list or none>
Hygiene  ts_ref_regression <n> · final_conflict <n> · delete_applied <n> · sentinel <n>
Chain  rows <n> · roots <…> · sessions <start>→<end> · NaN settles in depth <n>
Golden  <n> passed
Open items  <each WARN / FAIL with the proposed resolution>
```

Then record everything in the data tracker (`docs/data/DATA_TRACKER.md`, generated —
never edit it or `docs/data/ledger.jsonl` by hand; ingests and verifications record
themselves):

```bash
T="python -m alpha_research.quant_data.tracker"
$T signoff <dataset> --status WARN --by user --report <report.json>   # only after the user says so
$T issue   <dataset> FUT-KI-5 "what" --workaround "..." --fix "..." --ref config/data_exceptions.yaml
$T vendor  <dataset> VA-007 "what" --status "ticket draft" --ref docs/data/vendor_anomalies.md
$T resolve <dataset> FUT-KI-5 "how it was fixed"
$T note    <dataset> "text" [--ref docs/data/history/<file>.md]
```

After the sign-off of a tradable product outside the core pool, or of a futures root, add its row to
`config/universe/signed_off_products.yaml` (a leveraged or inverse product with its `leverage`): a spec
under universe version 2 can name it only then (G184, DX163).

Legitimate anomalies also go to `config/data_exceptions.yaml` (dataset, key, check_id,
justification, evidence, reviewer, date); suspected vendor errors to
`docs/data/vendor_anomalies.md` with the raw record. Never file a vendor ticket
from the user's account without asking.

## Verification script

```bash
PYTHONPATH=. python scripts/verify_futures_chain.py   # L1–L6 incl. ZQ identity vs FRED + Yahoo
```

Writes `data/verification/databento/futures_chain/cme/<date>/report.{json,md}`.
Rules learned the hard way (all in the SOP evidence table): the legacy feed
(< 2015-11) has different flag semantics; settles come in clearing- and
trading-tick variants (we use clearing); CME revises expiration timestamps;
vendor-degraded dates can have no settlements at all (known gaps, not zeros).

## Pitfalls

- Never `rm -rf` a clean output dir without the manifest history copy (`{raw}/_manifests/`); an API-key change can move you to another Databento user whose account cannot see earlier jobs.

- GLBX `ohlcv-1d` is cut on the UTC date (includes the evening session) — never a daily price.
- OI / volume for session t publish the next UTC day (Friday's on Monday): use `*_available_at`.
- The first session of a window can be partial (late records only); pipelines trim it.
- The Databento SDK only *warns* on checksum mismatch; always go through `io/databento_batch.download_verified`.
- The vendor re-processes history (degraded dates get new `last_modified_date`) — re-verify on revision.

## Maintaining this skill

Update this file when an SOP phase lands (P1 verify CLI, P2 identities vs FRED,
P3 option no-arbitrage checks, P4 review gating) or a new anomaly kind appears.
