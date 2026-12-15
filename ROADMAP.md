# Career Radar Roadmap

Focus: Career Radar is a **data-processing and automation** project. The research layer can change; the engine that validates, de-duplicates and plans writes is what this roadmap invests in. Every item ends with something measurable or demonstrable.

Status: ✅ done · 🔄 in progress · ⬜ not started

## Target architecture

```mermaid
flowchart TD
    R[Research workers<br/>job / education listings] --> H[Structured JSON handoff]
    H --> E
    subgraph E[Python processing engine]
        V[Validation & normalization] --> I[Identity resolution & de-duplication]
        I --> S[Eligibility & weighted scoring]
        S --> P[Write planning]
    end
    E <--> K[(SQLite identity store)]
    E --> G[(Google Sheets<br/>verified writes)]
    G --> T[Telegram notification]
```

## Priority 1 — Presentation and reproducibility

| # | Item | Skill learned | Status | Done when |
|---|---|---|---|---|
| 1.1 | Professional README | Technical documentation | ✅ | Problem, architecture, design decisions, tests and a verified / not verified table on the front page |
| 1.2 | Offline demo without API keys | Reproducibility | ✅ | `python demo/run_demo.py` shows dedupe, replay and moved-posting ID stability; covered by a test |
| 1.3 | Cross-platform test run | Portability | ✅ | Windows-only DPAPI test is skipped elsewhere; suite passes on Linux |
| 1.4 | Anonymized real-usage demo | System demonstration | ⬜ | A real scan output with companies, URLs and personal data replaced; anonymization checklist documented |
| 1.5 | Neutral naming in code and docs | Professional presentation | ✅ | Components named by role (coordinator, research worker) |

## Priority 2 — Reliability, measurement and automation

| # | Item | Skill learned | Status | Done when |
|---|---|---|---|---|
| 2.1 | Benchmark de-duplication on 1k / 10k / 100k synthetic listings | Performance testing | ✅ | `bench/` script and a results table in the README (time, new rows on replay = 0) |
| 2.2 | Fix quadratic scans in `plan()` | Algorithms, profiling | ✅ | Edition index and per-alias membership tests; 10k ingest 8.57 s → 0.62 s, 100k ingest 6.29 s; before/after in README |
| 2.3 | Per-item validation | Data integrity | ⬜ | One listing without `canonical_url` goes to Review; the rest of the batch is still planned (today the whole batch is rejected) |
| 2.4 | Advanced duplicate-detection tests | Data integrity | ⬜ | Tests for language variants, cohort editions, requisition reuse, alias conflicts and property-based URL normalization |
| 2.5 | GitHub Actions CI | CI/CD | ⬜ | Tests, offline demo and example verification run on Linux and Windows for every push; badge in README |
| 2.6 | Structured logging | Observability | ⬜ | JSON log lines per run with run ID, counts (input, new, replayed, review) and durations |
| 2.7 | API error scenarios and controlled retry | Reliability | ⬜ | Read calls retry with backoff on 429/5xx; writes never auto-retry and ambiguous results are reconciled by read-back; tests with a fake transport |
| 2.8 | SQLite query and transaction review | Database basics | ⬜ | Replay with the alias store takes 93 s for 100k (one transaction per listing); batch lookups and bindings without weakening the no-rebind guarantee; measured effect |

## Priority 3 — Infrastructure

| # | Item | Skill learned | Status | Done when |
|---|---|---|---|---|
| 3.1 | PostgreSQL identity store | Database engineering | ⬜ | Same `AliasStore` interface backed by PostgreSQL with a unique constraint; tests run against both |
| 3.2 | Docker | Infrastructure | ⬜ | `docker compose up` runs the demo and tests without local Python setup |

## Optional / later

| # | Item | Skill learned | Status | Note |
|---|---|---|---|---|
| 4.1 | FastAPI endpoint for planning | Backend development | ⬜ | Optional: `POST /plan` returns the same plan as the CLI |
| 4.2 | Web dashboard | Frontend development | — | Not needed for now |

## Suggested order

1.4 → 2.3 → 2.5 → 2.4 → 2.6 → 2.7 → 2.8 → 3.x

2.1 and 2.2 are done; rerun `python bench/benchmark.py` after every engine change.
