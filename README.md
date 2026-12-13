# Career Radar V1 — v0.1.0-alpha

Single-operator workflow for researching job and training opportunities, screening eligibility and reviewing source evidence before writing or notifying. This is a sanitized source package, **not** the installed agent profile or a one-command deployment.

## Local validation

Run `python -m pip install -r requirements.txt`, then `python -m unittest discover -v` and `python scripts/verify_examples.py` from the repository root. Tests and fixtures do not contact Google, Telegram or live job boards. Windows DPAPI is required for the included encrypted Google credential storage; ATS and planning are otherwise platform-independent. See [Architecture](ARCHITECTURE.md), [data contracts](contracts/README.md), [scoring policy](skills/career-radar/references/job-fit.md), [learning rubric](skills/education-opportunity-research/references/scoring.md) and [notices](THIRD_PARTY_NOTICES.md).

## Verified / not yet verified

- Offline examples cover fixed ATS weights, deterministic IDs, same-record aliases, deadline calculation, partial scores and repeat planning. Eligibility, interpretation and evidence quality still require review; this is not an employer ATS result. See the local test commands for results on your checkout.
- The separate deployed V1 previously verified Google Sheets read/append/update/readback, a manually initiated live scan and private Telegram delivery, plus a scheduled Telegram probe. This **sanitized package** does not ship those credentials, receipts or launch records and has not undergone a fresh network acceptance test. A full real recurring scan and unattended notification are not asserted as verified.
- Public-source coverage is partial; login, throttling and dynamic content can prevent verification. No automatic applications, paid service activation or multi-user support. Do not run multiple writers on the same workbook. `radar_data.py` plans rather than publishes; unresolved identity and eligibility must be reviewed.
- A local Routine runs only while its computer is **on** and its agent gateway is running. Closing Desktop is distinct from shutting down the computer. The example does not install or start Routines.

## Opt-in configuration

Keep private inputs outside the repository. Export settings from `.env.example` as process environment variables; it is a template, not an automatically loaded file. Give a dedicated Google service account permission on exactly one workbook. On Windows run `python career_sheets.py import-key <external-path>` using that account's JSON; the working copy is encrypted with DPAPI CurrentUser. Keep both the original JSON and encrypted copy out of Git. Set the workbook ID explicitly. `python career_sheets.py read "Scan Logs" A1:J1` is read-only; `integration-test` **appends one marked test row**, rereads it, updates only its status cell and rereads again. Use a test workbook for acceptance.

The Telegram helper requires a dedicated private bot and exact private chat, explicitly configured. It accepts reviewed text on stdin and a per-delivery key; `python telegram_delivery.py <delivery-key> < <reviewed-message-file>` sends one real message and writes a local receipt outside the project. An ambiguous receipt must be reconciled before any retry. Never add actual environments, profiles, CVs, documents or access identifiers to Git.
