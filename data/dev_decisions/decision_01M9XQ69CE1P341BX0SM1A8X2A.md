# Dev decision: scrub identifiers before sharing outcomes, keep an assert as last guard
<!-- Source: Entire checkpoint 01M9XQ69CE1P341BX0SM1A8X2A, commit 5a34718. Summary only (no transcript). -->

| Field | Value |
|---|---|
| Entire checkpoint | 01M9XQ69CE1P341BX0SM1A8X2A |
| Commit | 5a34718 "Add outcome feedback loop: anonymized live case -> playbook + improve" |
| Date | 2026-12-15 |
| Files changed | agent.py, data/cases/CASE-NS-LIVE-01/, data/SCENARIOS.md |

## What we tried
`outcome PT-2001 approved` builds an anonymized case from the patient's plan and adds it to the
shared `playbook` dataset, protected only by `assert_anonymous()` (refuses patient tokens,
member IDs, claim numbers).

## What went wrong
The first run was blocked by that assert: the winning-argument text written by the LLM for the
patient's plan echoed the claim number. Relying on the LLM to leave identifiers out is not safe.

## What we changed
- `scrub()` deterministically replaces patient tokens, member IDs and claim numbers
  ("[claim]", "[member ID]", "PATIENT") before anything is written to collective memory.
- `assert_anonymous()` stays as the last line of defence after scrubbing.
- The anonymized case keeps only payer, provider, codes, month of service, arguments, documents, result.

## Alternatives considered
- Cognee's session `add_feedback()` + `improve()` for the feedback loop: needs session caching, which
  we disabled (see decision 01M9XPMXZXKM9XYPQ3MAK167K0) because it contaminated retrieval. Instead,
  the outcome becomes a new anonymized playbook case, then `cognee.improve("playbook")` runs.

## Why
Patients only opt in to sharing outcomes if shared memory never carries their identity. Defence in
depth: deterministic scrub first, hard failure if anything slips through.

## Result
CASE-NS-LIVE-01 was added with the claim number shown as "[claim]"; no patient identifiers in data/.
The next user's ER question already cites CASE-NS-LIVE-01.
