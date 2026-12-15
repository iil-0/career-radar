---
name: career-radar
description: Use when running Career Radar. Verify and dedupe leads.
version: 1.0.0
author: Career Radar
license: MIT
metadata:
  catalog:
    tags: [Career Radar, research, Google Sheets]
    related_skills: [google-workspace, blocked-page-recovery]
---

# Career Radar

## When to Use

Apply this preflight on every Career Radar scan, including manual, scheduled, partial and watchlist scans. Follow the user's latest explicit scope. Do not start a scan merely because this skill was loaded.

## Preflight: read current records before searching

1. Read the current operator-configured protocol, known-status, career, education and study-plan documents. Do not commit those documents or their identifiers.
2. Read History, Applications, Opportunities, Watchlist, Matches and Scan Logs from the configured workbook before scanning. Incomplete retrieval blocks new-opportunity notifications; never retry uncertain writes blindly.

## Classify and deduplicate

- Compare by source listing ID, employer requisition ID, canonical URL and exact program/cohort or period; do not match solely on employer name. Check duplicates across both documents and the live sheet before recording or notifying.
- Keep previously reported, applied, rejected/excluded, ongoing participation, and expected-to-open separate. Unconfirmed past applications stay unconfirmed. Don't repeat previously reported or applied items as new; do not re-recommend excluded or ongoing items. A watchlist item becomes reportable only once an actual opening and live application path are verified. A materially changed status or confirmed reopening goes in a separate `Durumu değişenler` section, not a new-opportunity list. Do not repeat routine bumps or old closures as recommendations.
- Historical entries are not proof a listing is open. For anything reported as open, verify the current original listing, dates, relevant eligibility, and a live application path. Log access constraints and distinguish no results after verification from unable to verify.

## Operate Career Radar V1

- Use the repository Routine example and an external local mapping of role to CV version. Verify Sheets writes and Telegram receipts independently. A local gateway cannot execute while the machine is powered off.

## Score jobs and internships

- Apply [Job Fit v1.0](references/job-fit.md) before accepting a scored job or internship handoff. Check hard eligibility first, keep remote country scope/work authorization/visa sponsorship separate, and never use ATS estimates as Job Fit inputs. Keep partial and gate-blocked scores out of numeric ranking cells.

## Normalize research handoffs before writing

- Use `career_radar/radar_data.py` (`python -m career_radar.radar_data`) to plan, not publish. Refresh the private known-status index and workbook first. Incomplete identities go to manual review.
- Use a deterministic ID from the normalized identity and reconcile aliases (source host/listing ID, employer/requisition ID, canonical URL and cohort) against existing records. Keep cohort in the identity, do not strip locale path segments, reuse the stored ID for known aliases, and review conflicting identities. Use the live planner's local SQLite alias store to retain new identifiers attached to one existing Sheets ID; never overwrite an ID or rebind an alias. A missing cohort that may correspond to a known edition goes to review, not automatic merge or append. Never mark unconfirmed applications Applied or score an unverified conditional voucher as guaranteed. Partial scores stay out of numeric ranking columns. Rerun the planner after a write to confirm it proposes no duplicate rows; use readback before notifying.
- For any future Routine explicitly set `timezone: Europe/Istanbul`; this is also the coordinator's profile default and the Career Radar workbook timezone. Do not create or activate a Routine without the user's instruction.

## Apply an approved historical reconciliation

- For historical reconciliation, append only independently reviewed gaps to History or Watchlist; never mark an uncertain application Applied or send a historical alert.
- Verify exact appended rows and original row prefixes, then rerun the planner against the resulting snapshot and require zero pending rows. Read formula cells as formulas when checking unchanged content: Dashboard counts can legitimately recalculate after new History and Watchlist rows. Do not replay the write merely because post-write verification reported an error; reconcile with read-only evidence first.

## Dynamic sources and dates

- An empty `web_extract` on Youthall or another JavaScript-heavy listing is not evidence of absence. Use the authorized browser to inspect the rendered live list and detail pages as needed; on Youthall don't rely on the possibly empty `Yeni Mezun` filter or stale summary pages—check `/tr/is-ilanlari/` and the pages relevant to the run. Open details to distinguish jobs and internships from education programs. Don't bypass login, CAPTCHA or access controls; record unresolved blocks in `Scan Logs` when authorized.
- Use Python or another calculation tool with `Europe/Istanbul` for both calendar dates. For an explicit timestamp, convert it to Istanbul before taking `.date()`; for a date-only deadline use the verified calendar date. Calculate `(deadline_date - datetime.now(ZoneInfo('Europe/Istanbul')).date()).days`. Same date is `0`; a negative value is past, not a new open opportunity without fresh evidence. No verified date means unknown; no 24-hour rounding or invented deadline. Verify live status separately, especially on the deadline date.
