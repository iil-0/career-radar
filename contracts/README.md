# Data contracts

Use the ordered `OP`, `MATCH` and `LOG` tuples in `radar_data.py` as the existing workbook header contract. See [education envelope](../skills/education-opportunity-research/references/sheet-schema.md) (`cr-edu-1`) and [job match envelope](../skills/career-radar-resume-tailor/references/career-radar-output.md) (`cr-job-match-1`). A match-only envelope is not a stand-alone opportunity import. The planner expects job research JSON using the `job-listing-research` structured fields; do not feed match-only envelopes into that importer.

IDs use canonical URL plus normalized provider, source ID, requisition ID and cohort. Reuse confirmed stored IDs over inferred identities. Eligibility is not a score and partial metrics stay out of numeric ranking cells. Keep `remote_scope`, `work_authorization` and `visa_sponsorship` separate. Verify on the intended workbook before any write. Canonical IDs, input examples and tests here use reserved or hypothetical domains only.
