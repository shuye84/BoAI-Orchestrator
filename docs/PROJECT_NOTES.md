# Project Notes

## 2026-11-26: Approved specification was not archived in the repository

**Finding.** The WP6 Final Specification v1.0.2 was formally signed on 2026-11-20 and given to Kiro as a chat
attachment. On 2026-11-26 it was found that the file had never been archived in the project repository.

**Action taken.** The signed specification was archived as `docs/WP6_FINAL_SPECIFICATION_v1.0.2.txt`.
SHA-256 and `cmp` confirmed that the archived copy is byte-identical to the original.

| File | SHA-256 |
|---|---|
| `docs/WP6_FINAL_SPECIFICATION_v1.0.2.txt` | `b261b2b3ef028d6281f63d3db9cb515499547397bebd14dcb117e12b42094389` |

**Rules from now on.**

1. Every formally approved specification must be archived in the project repository, with its SHA-256 recorded.
2. Implementation, testing and review must use the approved specification archived in the repository.
   AI chat records must not be the only basis.
3. The text of an approved specification must not be changed without permission. Any change to a specification
   requires the user's explicit approval.
## 2026-11-26: Approved deviation, multi-provider roles and an independent rewrite provider

**Approved by the user** on 2026-11-26. This is a limited deviation from WP6 Final Specification v1.0.2.
The specification file itself is unchanged, and this deviation does not authorize changes to any other clause.

**What the specification says.** Section 0 and section 5.2: one provider and one model shared by all three AI
roles. Section 0 also lists "a formal split across a second/third provider" as out of scope (NIM only as the D1
fallback). Section 1 lists `workflow.py` as frozen.

**Configuration in use.**

| Stage | Provider | Model |
|---|---|---|
| research | gemini | `gemini-2.5-flash` |
| analysis | nvidia | `nvidia/nemotron-3.5-lightning-30b-a3b` |
| writing (first draft) | gemini | `gemini-3.1-flash-lite` |
| rewrite (only after a human rejection) | nvidia | `nvidia/nemotron-3.5-lightning-30b-a3b` |
| reviewer | human | none |

An earlier step (also user-approved) had already moved from the single model `gemini-3.8-flash` to three Gemini
models; this entry extends that deviation.

**Code changes made for this deviation.**

- `config/config.json`: analysis moved to nvidia; new key `roles.rewrite`.
- `src/boai/writing.py`: new `run_rewrite`. In REAL mode it reads `roles.rewrite`; in MOCK mode it keeps the
  bf8a8db behavior and uses `roles.writing`. The record keeps `step: "writing"` and the same fields. The prompt
  still starts with `ROLE=writing`, so the writing system prompt is used.
- `src/boai/workflow.py` (frozen file, change approved by the user): the rewrite call uses `writing.run_rewrite`;
  `run_step` and `failure_record` take an optional `role`. In REAL mode a failed rewrite records the rewrite
  provider and model; in MOCK mode the record source stays `roles.writing`. Workflow order, states, review
  semantics and JSON fields are unchanged.
- `src/boai/main.py`: the REAL preflight reports a missing `roles.rewrite` before the run starts, when
  `max_rewrites` is not 0.

**Known consequences.**

- MOCK output is identical to bf8a8db for the approve and reject flows with the same configuration.
- REAL mode without `roles.rewrite` (and `max_rewrites` not 0) is stopped by the preflight. MOCK mode does not
  need `roles.rewrite`.
- REAL mode needs both `GEMINI_API_KEY` and `NVIDIA_API_KEY`. The section 8 key search before commit, and the R6
  redaction check, must cover both keys.
- The NVIDIA path (official API endpoint reachability, key, model ID, reasoning text in `content`) was verified
  with a real API request in R4 on 2026-11-26.
