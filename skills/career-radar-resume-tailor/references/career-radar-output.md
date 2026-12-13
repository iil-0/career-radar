# Career Radar output (Matches)

## Authority
Eligibility, Job fit, ATS estimate, `Matched evidence` content and `Notification status` follow **the coordinator's `job-fit.md`**, the sole authoritative Career Radar Job Fit standard:
See [the authoritative Job Fit standard](../../career-radar/references/job-fit.md).

- Read it at the start of every evaluation and record its SHA-256 prefix in `Matched evidence` as `contract=job-fit.md@<first 8 hex>`.
- This skill defines **no** gate, scoring, ATS or status rule of its own. If anything here or elsewhere in this skill seems to conflict with `job-fit.md`, `job-fit.md` wins; report the conflict.
- If `job-fit.md` cannot be read: still return the requirement table and gaps, but leave `Job fit /100` and `ATS estimate /100` empty, write `JOB_FIT v1.0; JOB_FIT_NOT_SCORED reason=contract unavailable`, and set `Notification status = withheld: review required` (an unreadable contract does not mean the candidate is ineligible or unverified).

## What this skill supplies to the contract
- The requirement table (SKILL.md steps 2–4): each posting item with its source wording, type (Must / Nice / Implicit / gate condition), weight and evidence strength. Gate conditions are identified at item level from the posting wording (see `turkish-postings.md` for Turkish cues); the gate outcome rules are in `job-fit.md`.
- Inputs: the posting, the actual CV version (`cv_version` = file reference or hash), the user's profile documents. The original CV is read-only.
- Optional: the tailored CV copy and change log (to the user only) and, on request, a letter from `career-radar-cover-letter`.

## Delivery to the coordinator (`cr-job-match-1`, accepted handoff)
```json
{
  "envelope_version": "cr-job-match-1",
  "profile_id": "<from the user's records>",
  "run_id": "<supplied by the coordinator or the test manifest; null otherwise>",
  "items": [
    {
      "identity": {"provider": "<Provider / Company>", "source_id": null, "provider_ref": null, "canonical_url": "<normalized posting URL or null>", "cohort": null},
      "dedupe": "new | in_history | in_applications | in_watchlist | previously_reported | status_changed | incomplete",
      "match": {"<the 11 Matches columns, in the order given by job-fit.md>": "..."}
    }
  ]
}
```
- `Opportunity ID` empty (the coordinator assigns). Identity and URL normalization follow the agreed Career Radar ID rules (`education-opportunity-research` → `references/sheet-schema.md`).
- Send via `message_agent`; if unavailable, output the envelope for manual delivery. Never write to the workbook and never claim a record was written or a notification sent.
- Synthetic or test runs (`run_id` starting with `SYNTHETIC-`) are never treated as real opportunities.
