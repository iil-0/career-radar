# Changelog

## Unreleased

- Offline demo (`demo/`), de-duplication benchmark (`bench/`) and roadmap.
- `plan()` no longer scales quadratically: 10k listings 8.57 s -> 0.62 s.
- Package layout: code in `career_radar/`, tests in `tests/`, documents in `docs/`; run modules with `python -m career_radar.<module>`.
- MIT license.
- Per-item validation of job listings; duplicate-detection edge-case tests.
- GitHub Actions CI (Linux and Windows, PostgreSQL, Docker).
- Structured JSON logs; Sheets reads retry transient failures, writes never retry.
- SQLite alias store: one transaction per run (100k replay 114.6 s -> 13.7 s).
- Optional PostgreSQL alias store and Docker / Compose setup.

## v0.1.0-alpha

- Initial sanitized single-operator V1 source snapshot: discovery and writing skills, Excel-compatible Sheets column contracts, scoring standards, offline fixtures and verification tools.
- Deterministic opportunity identity and aliases, deadline math and ATS estimate arithmetic. Scoped Sheets client and private Telegram sender require explicit runtime configuration.
- Live installation data, credentials, historical records, original CVs and actual scheduler state excluded. No installer or V2 migration.
