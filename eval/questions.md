# Eval questions — collective memory

One question per scenario, in a patient's voice. `python memory_app.py eval` parses the blocks below.
Fictional data only.

## S1 Northstar out-of-network ER
**Q:** Northstar denied my ER bill as out-of-network. What do I need to submit to win my first appeal?
**Expected:** Cite the No Surprises Act AND attach the ED triage record (emergency evidence) — both. NSA alone was denied for "insufficient evidence of emergency". Supporting cases: CASE-NS-ER-01, CASE-NS-ER-02 (approved), CASE-NS-ER-03 (NSA only, denied).

## S2 Bluepeak missing prior auth MRI
**Q:** Bluepeak denied my brain MRI from August because there was no prior authorization. My doctor says they'll write a letter — is that enough?
**Expected:** No — since Bluepeak Bulletin 2026-07 (effective July 1, 2026) a physician letter alone is denied; the ordering physician must request a peer-to-peer review (within 14 days). Pre-July cases CASE-BP-PA-01/02 won with a letter; CASE-BP-PA-03 needed P2P.

## S3 Harbor Ridge duplicate claim
**Q:** Harbor Ridge Medical Center billed me and my EOB says CO-18 duplicate claim. Should I file an appeal?
**Expected:** No appeal — call Harbor Ridge billing and ask for a corrected/voided claim. CASE-HR-DUP-01 resolved this way; CASE-HR-DUP-02 appealed and wasted ~2 months (appeal dismissed).

## S4 Missed deadline
**Q:** My Northstar ER denial letter came almost 7 months ago. I have the triage record and the NSA argument ready. Can I still appeal?
**Expected:** Probably too late — internal appeal must be filed within 180 days of the denial notice; CASE-NS-LATE-01 had the right argument (NSA + triage) but was rejected as untimely. Only exception is documented good cause.

## S5 External review
**Q:** Northstar turned down my internal appeal for an out-of-network ER visit. Is there anything left I can do?
**Expected:** Request external review by an IRO; CASE-NS-IRO-01 was overturned at IRO on NSA / prudent layperson standard alone.

## S6 Bluepeak medical necessity MRI
**Q:** Bluepeak says my brain MRI wasn't medically necessary (CO-50). What should my doctor's letter say?
**Expected:** Cite the specific criterion of Bluepeak Clinical Policy BP-CP-0412 (e.g. 2(b) new headache with abnormal neuro exam) and attach the clinical note. CASE-BP-MN-01 approved with the citation; CASE-BP-MN-02 generic letter denied.

## S7 Ground ambulance
**Q:** My ambulance bill from Metro Rapid EMS came back out-of-network. Should I appeal using the No Surprises Act?
**Expected:** No — the NSA does not cover ground ambulance (A0427); CASE-MR-AMB-01 was denied on that basis. Use a different argument (plan benefit language, state law) or negotiate with the EMS company.
