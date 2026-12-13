# Upstream notice

This skill is an adaptation of Reactive Resume's agent skill `resume-tailor`.

- Repository: https://github.com/reactive-resume/skills
- Pinned commit: `38f48f0d5b37fa8cf78bf7f042fad9fec4c2470a` (2026-11-27, Amruth Pillai, "feat: add Reactive Resume agent skills and plugin")
- License: MIT, Copyright (c) 2026 Amruth Pillai. Full text: `references/UPSTREAM-LICENSE.md`.
- Imported 2026-12-13 by manual copy (git clone at the pinned commit, read-only). No installer, plugin, `npx skills` CLI, MCP server or auto-update was used.

## Upstream files used (git blob SHA-1)
| Upstream path | Blob |
|---|---|
| `skills/resume-tailor/SKILL.md` | `a2f6686921d9a5320b7dfa0602ce2d8bf813e0d5` |
| `skills/resume-tailor/references/ats-reality.md` | `7b21110422f92ecb259481a4c7577594281bf1eb` |
| `skills/resume-tailor/references/cover-letter.md` | `32d2b98788d9488a7f15cd347b18b189f76e2dfd` |
| `skills/resume-tailor/references/evidence-and-gaps.md` | `0d4b7a9f951dc653f7f17bc9916ca5f330a77060` |
| `skills/resume-tailor/references/jd-analysis.md` | `01744958a127801cc5c47036ca44138ee7261584` |
| `skills/resume-tailor/references/rewrite-playbook.md` | `4f96704b2a3c9e287e9f62448fd8f3902dd6a967` |
| `LICENSE` | `474c93d9dc3f213c2fd6d735162777f6e9022021` |

## Not imported
- `skills/resume-tailor/references/mcp-recipes.md` (Reactive Resume MCP recipes)
- `.mcp.json`, `mcp.json`, `plugin.json`, assistant plugin folders (hosted MCP server and plugin manifests)
- the other 30 skills of the repository

## Modifications (Career Radar)
- New frontmatter (name, short description, version, attribution, pinned upstream metadata).
- Added a "Career Radar adaptation" section that takes precedence over the upstream text.
- Removed every Reactive Resume MCP / hosted AI tool path and the instructions to save or patch data in Reactive Resume.
- Changed the privacy rule from "ask before pasting the resume into a third-party tool" to "never".
- Added Career Radar references (output schema, Turkish postings) and this notice.
- All other upstream text is unchanged.

## Adaptation versions
- 1.0.0 (2026-12-13): initial adaptation.
- 1.1.0 (2026-12-13): Career Radar Job Fit v1.0 contract (agreed with the coordinator) in `career-radar-output.md`; Turkish military-service question wording; ATS language rule; "When to Use" section.
- 1.2.0 (2026-12-13): Job Fit, ATS, gate and status rules removed from this skill; the coordinator's `job-fit.md` is the sole authority (`career-radar-output.md` is now a pointer plus the `cr-job-match-1` handoff).
