# Career Radar

[![CI](https://github.com/iil-0/career-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/iil-0/career-radar/actions/workflows/ci.yml)

**A data-processing and automation pipeline that turns noisy job and training listings into a clean, de-duplicated, reviewable tracker.**

Job boards repeat the same posting under different URLs, tracking parameters and IDs; postings move between applicant-tracking systems; deadlines are written in mixed formats and time zones. Career Radar takes structured research output, normalizes it, gives every opportunity a stable identity and plans exactly which rows a spreadsheet needs, so that re-running a scan never creates duplicates and nothing is published before it is checked.

> Status: `v0.1.0-alpha`, single operator. This repository is a sanitized source package: no credentials, personal documents or live history.

## Try it in 30 seconds (offline, no API keys)

```bash
python -m pip install -r requirements.txt
python demo/run_demo.py
```

The demo plays three synthetic scan days through the same planner the live pipeline uses, with an in-memory sheet and a temporary SQLite alias store:

```text
=== Day 1: first scan (duplicate URL, ineligible and closed listings) ===
input listings: 5  ->  new opportunities: 2, new matches: 2, scan logs: 1, held for review: 2
  + CR-7b1017ae2ad955dd2bc9999f39968009  Junior Data Engineer @ Northwind Analytics (fictional), 21 days left
  ...
  ! review: Senior Platform Engineer: not eligible
  ! review: Backend Developer: opening not verified

=== Day 1 replay: same batch processed again (idempotency) ===
input listings: 5  ->  new opportunities: 0, new matches: 0, scan logs: 0, held for review: 2

=== Day 3: employer moved the posting to a new ATS URL ===
input listings: 1  ->  new opportunities: 0, new matches: 0, scan logs: 0, held for review: 0
  = same opportunity, original ID kept: CR-7b1017ae2ad955dd2bc9999f39968009

Sheet after 3 days: 2 opportunity rows from 5 + 2 + 1 listings. No network calls were made.
```

## Architecture

```mermaid
flowchart LR
    A[Research skills<br/>job / education listings] -->|structured JSON handoff| B[radar_data.py<br/>processing engine]
    S[(Sheet snapshot<br/>read-only)] --> B
    K[(SQLite alias store)] <--> B
    B -->|planned rows| W[Designated writer<br/>career_sheets.py]
    B -->|Review queue| R[Manual review]
    W -->|write + read-back check| G[(Google Sheets)]
    W --> T[telegram_delivery.py<br/>private notification]
    C[ats.py<br/>weighted estimate] --> B
```

The core is the Python processing engine in the middle. Research sources and tools can change; normalization, identity, validation and consistency are the parts that have to be right.

## What the engine does

| Problem | How it is handled | Where |
|---|---|---|
| Same posting under different URLs | URL canonicalization: scheme, `www.`, ports, trailing slash, sorted query, tracking parameters (`utm_*`, `gclid`, ...) removed; credentials in URLs rejected | `canonical_url` |
| Stable identity across runs | Deterministic ID: SHA-256 over normalized provider, URL, listing ID, requisition number and cohort | `Identity.id` |
| Posting moves to another site | Alias keys (URL, source ID, requisition number) bound to the first ID in a local SQLite store; an alias is never re-bound to a different ID | `AliasStore` |
| Re-running the same scan | Idempotent planning against the current sheet snapshot: existing IDs, matches and scan logs are not planned again | `plan` |
| Ambiguous matches | Never merged silently: missing cohort, colliding IDs, historical IDs or upstream doubts go to a review queue | `plan` → `Review` |
| Deadlines in mixed formats | ISO dates and offset timestamps converted to Europe/Istanbul calendar days; naive timestamps rejected | `days_left` |
| Fit estimate | Reviewed requirements weighted must=3, nice=1, gate=0; no estimate without verified eligibility | `ats.estimate` |
| Writes that silently fail | Writer limited to one configured workbook and fixed tabs, `RAW` input, read-back verification of exact values | `career_sheets.py` |
| Credential storage | Service-account key encrypted at rest with Windows DPAPI (current user) | `career_sheets.py` |

## Design decisions

- **Deterministic IDs instead of auto-increment.** Any run, on any machine, computes the same ID for the same opportunity, so a crash between planning and writing can be recovered by simply planning again.
- **SQLite only for aliases.** The spreadsheet remains the system of record; SQLite stores just the durable "this URL / requisition number belongs to that ID" bindings, inside one `BEGIN IMMEDIATE` transaction.
- **Plan, then write.** `radar_data.py` never writes. It outputs a plan (new rows plus a review list), which keeps the risky part small and testable.
- **Prefer review over guessing.** When identity is uncertain the item is held for a human instead of minting a second ID or merging two different editions.

## Tests

```bash
python -m unittest discover -v     # 40 tests; PostgreSQL ones need CAREER_RADAR_TEST_PG_DSN; the DPAPI test is skipped outside Windows
python scripts/verify_examples.py  # offline acceptance of contracts and scoring arithmetic
```

CI runs them on Linux and Windows with Python 3.11 and 3.13, plus a PostgreSQL job and a Docker job. Tests cover randomized URL-noise invariance, URL normalization, the Istanbul deadline boundary, cohort-aware identity, in-batch and replay de-duplication, partial-write recovery (opportunity written but match missing), ID stability when a posting changes URL, scan-log replay, legacy-envelope rejection, per-item validation, requisition and listing-ID scope, multi-row collisions, alias-store transactions on SQLite and PostgreSQL, read retries and never-retried writes, write scope limits and the offline demo itself. No test contacts Google, Telegram or job boards.

## Performance

`python bench/benchmark.py` generates N unique synthetic listings plus N/5 URL-noise duplicates and times a first ingest, a replay against the written sheet, and replays with the SQLite alias store. Every run is checked: ingest creates exactly N rows, replays create 0.

| unique listings | ingest | replay | SQLite, transaction per listing | SQLite, one transaction per run |
|---:|---:|---:|---:|---:|
| 1,000 | 0.05 s | 0.06 s | 1.34 s | 0.12 s |
| 10,000 | 0.54 s | 0.57 s | 10.75 s | 1.24 s |
| 100,000 | 7.10 s | 7.28 s | 114.59 s | 13.70 s |

Python 3.13, Linux x86_64. Two optimizations, both measured:

1. **Quadratic scans removed from `plan()`.** Profiling showed that the "known edition without cohort" check scanned every alias for each listing and `set - dict.keys()` iterated over every existing row. Both became per-alias lookups. 10k listings: 8.57 s → 0.54 s; 20k: 27.5 s → 1.1 s; 100k was impractical before.
2. **One SQLite transaction per run.** Each binding used to be its own `BEGIN IMMEDIATE` commit; the CLI now wraps a run in one transaction (8 to 9 times faster). The no-rebind check still sees every earlier binding, and a crash leaves the store unchanged because planning is idempotent. Lookups use the primary-key index (asserted with `EXPLAIN QUERY PLAN` in the tests).

## Reliability and observability

- **Per-item validation:** a listing with missing required fields goes to the review queue; the rest of the batch is still planned.
- **Retries:** Sheets reads retry 429, 5xx and network failures with capped exponential backoff and honour `Retry-After`. Writes are never retried automatically: a timed-out append may already have written the row, so it is reconciled by read-back first.
- **Structured logs:** one JSON object per line on stderr (`plan.start`, `plan.done`, `sheets.request`) with counts, attempts, status codes and durations, never cell values or credentials. `CAREER_RADAR_LOG_LEVEL=WARNING` keeps only failures.

```json
{"ts":"2026-12-15T21:31:24.643+00:00","level":"info","event":"plan.done","run_id":"RUN-DEMO-DAY1","duration_ms":2.0,"opportunities":2,"matches":2,"scan_logs":1,"review":2}
```

## PostgreSQL and Docker

The alias store has two implementations behind one interface and one shared contract test: SQLite (default, local file) and PostgreSQL (`career_radar/pg_store.py`, selected by `CAREER_RADAR_ALIAS_DSN`). In PostgreSQL the primary key enforces the no-rebind rule and an advisory lock serializes writers.

```bash
docker compose run --rm demo        # offline demo
docker compose run --rm tests       # all tests, PostgreSQL store included
docker compose run --rm benchmark   # 1k / 10k / 100k benchmark
```

## Verified / not yet verified

| Claim | Status |
|---|---|
| Normalization, identity, de-duplication, deadline and ATS arithmetic | Verified by offline tests and the demo |
| Sheets read / append / update / read-back, manual live scan, private Telegram delivery | Verified earlier on the separately deployed V1; credentials and receipts are not part of this package |
| Fresh network acceptance test of this sanitized package | Not done |
| Fully unattended recurring scan and notification | Not claimed |
| Fuzzy matching (similar titles from different sources) | Not implemented; matching is exact after normalization |

## Repository layout

```text
career_radar/
  radar_data.py        processing engine: normalization, identity, aliases, planning
  pg_store.py          optional PostgreSQL alias store
  logs.py              structured JSON logging
  ats.py               weighted ATS estimate
  career_sheets.py     scoped Google Sheets client with read-back verification
  telegram_delivery.py one-message private delivery with delivery-key receipts
tests/                 unit tests (no network)
demo/                  offline demo and synthetic data
bench/                 de-duplication benchmark
scripts/               offline acceptance check of contracts and scoring
docs/                  architecture, data contracts, third-party notices
skills/                research and writing procedures that produce the JSON handoffs
examples/              synthetic profile and scheduler example
```

## Running against real services (opt-in)

Keep private inputs outside the repository. Export settings from `.env.example` as process environment variables; it is a template, not an automatically loaded file. Give a dedicated Google service account permission on exactly one workbook. On Windows run `python -m career_radar.career_sheets import-key <external-path>`; the working copy is encrypted with DPAPI CurrentUser. Keep both the original JSON and the encrypted copy out of Git. `python -m career_radar.career_sheets read "Scan Logs" A1:J1` is read-only; `integration-test` appends one marked test row, re-reads it, updates only its status cell and re-reads again, so use a test workbook.

The Telegram helper requires a dedicated private bot and an exact private chat. `python -m career_radar.telegram_delivery <delivery-key> < <reviewed-message-file>` sends one real message and writes a local receipt outside the project; an ambiguous receipt must be reconciled before any retry.

Limits: public-source coverage is partial (logins, throttling and dynamic pages can block verification); no automatic applications; one writer per workbook; a local scheduler runs only while its computer is on. See [Architecture](docs/ARCHITECTURE.md), [data contracts](docs/contracts.md), [scoring policy](skills/career-radar/references/job-fit.md), [learning rubric](skills/education-opportunity-research/references/scoring.md) and [notices](docs/THIRD_PARTY_NOTICES.md).

## Roadmap

See [ROADMAP.md](ROADMAP.md). Open items: an anonymized real-usage demo and an optional FastAPI endpoint.

## License

MIT, see [LICENSE](LICENSE). Adapted skills keep their upstream notices; see [third-party notices](docs/THIRD_PARTY_NOTICES.md).
