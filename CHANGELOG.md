# Changelog

## Unreleased

- Offline demo (`demo/`), de-duplication benchmark (`bench/`) and roadmap.
- `plan()` no longer scales quadratically: 10k listings 8.57 s -> 0.62 s.
- Package layout: code in `career_radar/`, tests in `tests/`, documents in `docs/`; run modules with `python -m career_radar.<module>`.
- MIT license.

## v0.1.0-alpha

- Initial sanitized single-operator V1 source snapshot: discovery and writing skills, Excel-compatible Sheets column contracts, scoring standards, offline fixtures and verification tools.
- Deterministic opportunity identity and aliases, deadline math and ATS estimate arithmetic. Scoped Sheets client and private Telegram sender require explicit runtime configuration.
- Live installation data, credentials, historical records, original CVs and actual scheduler state excluded. No installer or V2 migration.
