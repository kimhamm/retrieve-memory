# Scenario map
> FICTIONAL DATA — all payers, providers and patients are fictional. Not a real record.

## Scenarios
| ID | Scenario |
|---|---|
| S1 | Northstar out-of-network ER (CO-242): NSA + triage record → approved; NSA only → denied |
| S2 | Bluepeak missing prior auth (CO-197) MRI: letter worked pre-July 2026; after Bulletin 2026-07 peer-to-peer required |
| S3 | Harbor Ridge duplicate claim (CO-18): fix with provider corrected claim, not appeal |
| S4 | Northstar: right argument, missed 180-day appeal deadline |
| S5 | Northstar OON ER: internal denied → external review (IRO) approved with NSA alone |
| S6 | Bluepeak medical necessity (CO-50) MRI: cite BP-CP-0412 criteria |
| S7 | Metro Rapid EMS ground ambulance (A0427) OON: NSA does not apply |

## Case → scenario
| Case ID | Scenario | Payer | Provider | CARC | Result |
|---|---|---|---|---|---|
| CASE-NS-ER-01 | S1 | Northstar Health Plan | Valley Crest Hospital | CO-242 | Approved |
| CASE-NS-ER-02 | S1 | Northstar Health Plan | Harbor Ridge Medical Center | CO-242 | Approved |
| CASE-NS-ER-03 | S1 | Northstar Health Plan | Valley Crest Hospital | CO-242 | Denied |
| CASE-BP-PA-01 | S2 | Bluepeak Insurance | Harbor Ridge Medical Center | CO-197 | Approved |
| CASE-BP-PA-02 | S2 | Bluepeak Insurance | Valley Crest Hospital | CO-197 | Approved |
| CASE-BP-PA-03 | S2 | Bluepeak Insurance | Harbor Ridge Medical Center | CO-197 | Approved |
| CASE-HR-DUP-01 | S3 | Northstar Health Plan | Harbor Ridge Medical Center | CO-18 | Resolved (no appeal needed) |
| CASE-HR-DUP-02 | S3 | Bluepeak Insurance | Harbor Ridge Medical Center | CO-18 | Appeal dismissed; resolved later by provider corrected claim |
| CASE-NS-LATE-01 | S4 | Northstar Health Plan | Harbor Ridge Medical Center | CO-242 | Denied (untimely) |
| CASE-NS-IRO-01 | S5 | Northstar Health Plan | Valley Crest Hospital | CO-242 | Approved |
| CASE-BP-MN-01 | S6 | Bluepeak Insurance | Valley Crest Hospital | CO-50 | Approved |
| CASE-BP-MN-02 | S6 | Bluepeak Insurance | Harbor Ridge Medical Center | CO-50 | Denied |
| CASE-MR-AMB-01 | S7 | Northstar Health Plan | Metro Rapid EMS | CO-242 | Denied |
| CASE-NS-LIVE-01 | LIVE | Northstar Health Plan | Valley Crest Hospital | CO-242 | Approved (anonymized from live user via `outcome`) |
