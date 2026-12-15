"""Live-memory simulation: 8 fictional patients arrive one by one; collective memory starts
with reference + payer_policies only and learns from each anonymized outcome.

Runs in its own Cognee state (.sim_state/) and folders (out/sim/), so the PT-2001 demo
memory is untouched. Insurer decisions are SIMULATED with simple rules taken from our scenarios:
  - Northstar out-of-network ER (CO-242): approved only if the letter cites the NSA AND triage evidence
  - Bluepeak CO-197 with service after 2026-07-01: needs a peer-to-peer review; before July a
    physician letter is enough
  - Bluepeak CO-50: approved only if the letter cites a clinical policy BP-CP-0412 criterion
  - CO-18 duplicate: only resolved via the provider's corrected claim (an appeal is dismissed)
  - Ground ambulance: an appeal relying on the NSA is denied; one built on the plan's own
    emergency-transport benefit (no NSA) is approved
Writes out/sim/events.json (ordered event log) for the UI to replay. All data fictional.
"""

import json
import re

import agent
from memory_app import POLICIES, REFERENCE, ROOT, cognee, folder_documents

SIM = ROOT / "out" / "sim"
TRIAGE_WORDS = ("triage",)

# fixed order; each tuple: (pid, payer, provider, carc, code, desc, dos, notice, amount, story)
PATIENTS = [
    ("PT-3001", "Northstar Health Plan", "Valley Crest Hospital", "CO-242", "99285", "Emergency department visit",
     "2026-09-03", "2026-09-22", 2890, "Severe abdominal pain at night; went to the closest ER."),
    ("PT-3002", "Bluepeak Insurance", "Harbor Ridge Medical Center", "CO-197", "70553", "MRI brain w/o & w/ contrast",
     "2026-07-09", "2026-07-30", 1450, "Doctor ordered an urgent MRI; the office forgot the prior authorization."),
    ("PT-3003", "Northstar Health Plan", "Harbor Ridge Medical Center", "CO-242", "99285", "Emergency department visit",
     "2026-09-28", "2026-10-15", 3120, "Chest pain and shortness of breath; ambulance took me to the nearest ER."),
    ("PT-3004", "Northstar Health Plan", "Harbor Ridge Medical Center", "CO-18", "99285", "Emergency department visit",
     "2026-10-02", "2026-10-20", 2400, "I got a bill even though my insurance already paid this visit."),
    ("PT-3005", "Northstar Health Plan", "Metro Rapid EMS", "CO-242", "A0427", "Emergency ground ambulance (ALS1)",
     "2026-10-11", "2026-10-29", 1980, "Ambulance took me to the hospital after a fall."),
    ("PT-3006", "Bluepeak Insurance", "Valley Crest Hospital", "CO-50", "70553", "MRI brain w/o & w/ contrast",
     "2026-10-05", "2026-10-26", 1450, "New headaches; my doctor found swelling behind my eye (papilledema)."),
    ("PT-3007", "Northstar Health Plan", "Valley Crest Hospital", "CO-242", "99285", "Emergency department visit",
     "2026-11-01", "2026-11-12", 2650, "High fever and confusion; family drove me to the closest ER."),
    ("PT-3008", "Bluepeak Insurance", "Harbor Ridge Medical Center", "CO-197", "70553", "MRI brain w/o & w/ contrast",
     "2026-06-10", "2026-06-25", 1450, "MRI was urgent; prior authorization was never submitted."),
]
CARC_TEXT = {"CO-242": "Services not provided by network/primary care providers",
             "CO-197": "Precertification/authorization/notification absent",
             "CO-50": "Not deemed a medical necessity by the payer",
             "CO-18": "Exact duplicate claim/service"}


# ---------------------------------------------------------------- inbox
def write_inbox(p) -> None:
    pid, payer, prov, carc, code, desc, dos, notice, amt, story = p
    d = SIM / "inbox" / pid
    d.mkdir(parents=True, exist_ok=True)
    net = "in-network" if carc != "CO-242" else "out-of-network"
    claim = f"{'NS' if payer.startswith('North') else 'BP'}-26-{pid[-3:]}{dos[5:7]}{dos[8:10]}"  # 7 digits (guard pattern)
    (d / "eob.md").write_text(f"""# Explanation of Benefits (EOB) — {payer}
> FICTIONAL DATA

| Field | Value |
|---|---|
| Member | {pid} |
| Provider | {prov} ({net}) |
| Claim number | {claim} |

| Claim # | Date of service | CPT/HCPCS | Description | Billed | Allowed | Patient responsibility | CARC |
|---|---|---|---|---|---|---|---|
| {claim} | {dos} | {code} | {desc} | ${amt:,.2f} | $0.00 | ${amt:,.2f} | {carc} |
""")
    (d / "denial_letter.md").write_text(f"""# Notice of Adverse Benefit Determination — {payer}
> FICTIONAL DATA

**Date of notice: {notice}**
Member: {pid} | Claim: {claim} | Provider: {prov}
Service: {desc} ({code}) on {dos}

Denied. Adjustment reason code **{carc}** ({CARC_TEXT[carc]}). Billed amount ${amt:,.2f}.
You may file a 1st-level internal appeal within 180 days of the date of this notice.

---
*Patient's note:* "{story}"
""")


# ---------------------------------------------------------------- insurer simulator
def kind(p) -> str:
    _, payer, _, carc, code, *_ = p
    if code == "A0427":
        return "ambulance"
    return {"CO-242": "er", "CO-197": "prior_auth", "CO-50": "necessity", "CO-18": "duplicate"}[carc]


def nsa_is_basis(t: str) -> bool:
    return "no surprises act" in t and not re.search(r"(does not|doesn.t|do not) (apply|cover|protect)|not covered by|excludes? ground", t)


def insurer(p, action: str, letter: str) -> tuple[str, str]:
    """Return (result, reason) for the FIRST appeal. Rules from our scenarios (simulated)."""
    t = letter.lower()
    k, dos = kind(p), p[6]
    if k == "duplicate":
        if action == "ask_provider_corrected_claim":
            return "approved", "Provider submitted a corrected claim; duplicate voided, balance cleared."
        return "denied", "Appeal dismissed: CO-18 is not appealable; provider must send a corrected claim."
    if k == "er":
        nsa, triage = "no surprises act" in t, any(w in t for w in TRIAGE_WORDS)
        if nsa and triage:
            return "approved", "NSA cited and triage record shows an emergency."
        return "denied", "Insufficient evidence of emergency." if nsa else "No basis given for out-of-network emergency coverage."
    if k == "prior_auth":
        if dos >= "2026-07-01":
            if "peer-to-peer" in t or "peer to peer" in t:
                return "approved", "Retro-authorization approved after peer-to-peer review (Bulletin 2026-07)."
            return "denied", "Since Bulletin 2026-07, retro-authorization needs a peer-to-peer review."
        if "physician" in t or "doctor" in t:
            return "approved", "Retro-authorization approved on the physician's letter (pre-July rules)."
        return "denied", "No physician support for retro-authorization."
    if k == "necessity":
        if "bp-cp-0412" in t:
            return "approved", "Letter cites the BP-CP-0412 criterion met; medical necessity established."
        return "denied", "Letter does not show any BP-CP-0412 criterion is met."
    # ambulance
    if nsa_is_basis(t):
        return "denied", "The NSA does not cover ground ambulance."
    if "benefit" in t:
        return "approved", "Covered under the plan's emergency-transport benefit."
    return "denied", "No coverage basis given."


# ---------------------------------------------------------------- memory cards
CARD_KIND = {"er": "Northstar ER (out-of-network)", "prior_auth": "Bluepeak MRI, no prior auth",
             "necessity": "Bluepeak MRI, not medically necessary", "duplicate": "Duplicate claim (CO-18)",
             "ambulance": "Ground ambulance (out-of-network)"}


def features(p, action: str, letter: str) -> str:
    t, k = letter.lower(), kind(p)
    if k == "duplicate":
        return "corrected claim" if action == "ask_provider_corrected_claim" else "appeal"
    f = []
    if nsa_is_basis(t):
        f.append("NSA")
    if k == "er" and "triage" in t:
        f.append("triage")
    if k == "prior_auth":
        f.append("peer-to-peer" if ("peer-to-peer" in t or "peer to peer" in t) else "doctor letter")
        f.append("after July" if p[6] >= "2026-07-01" else "before July")
    if k == "necessity":
        f.append("BP-CP-0412 cited" if "bp-cp-0412" in t else "generic letter")
    if k == "ambulance" and not nsa_is_basis(t):
        f.append("plan benefit, no NSA")
    return " + ".join(f) or "generic letter"


BASE_CARDS = {
    "ref:no_surprises_act_summary": "Rule: NSA protects ER visits, not ground ambulance",
    "ref:appeal_rules": "Rule: appeal within 180 days; CO-18 → corrected claim",
    "ref:carc_codes": "Rule: what each denial code means",
    "pol:bluepeak_prior_auth_bulletin_2026-07": "Bluepeak bulletin: after July, retro-auth needs peer-to-peer",
    "pol:bluepeak_clinical_policy_MRI": "Bluepeak policy BP-CP-0412: MRI criteria",
}


def source_cards(sources: list[str], case_to_card: dict[str, str]) -> list[str]:
    used = []
    for s in sources:
        m = re.match(r"(reference|payer_policies)/(.+)\.md$", s)
        if m:
            used.append(("ref:" if m.group(1) == "reference" else "pol:") + m.group(2))
        m = re.match(r"cases/(CASE-[\w-]+)/", s)
        if m and m.group(1) in case_to_card:
            used.append(case_to_card[m.group(1)])
    return list(dict.fromkeys(used))


# ---------------------------------------------------------------- run
async def run(n: int) -> None:
    import shutil

    if SIM.exists():
        shutil.rmtree(SIM)
    SIM.mkdir(parents=True)
    print("Resetting SIM memory (separate state)…")
    await cognee.prune.prune_data()
    await cognee.prune.prune_system(metadata=True)
    for ds, folder in ((POLICIES, "payer_policies"), (REFERENCE, "reference")):
        await cognee.remember(folder_documents(folder), dataset_name=ds)

    events, step = [], 0
    cards: dict[str, dict] = {}  # learned shared cards: id -> {label, won, lost}
    case_to_card: dict[str, str] = {}
    wins = {"memory": 0, "no_memory": 0}

    def ev(pid, typ, text, used=None, added=None, **extra):
        nonlocal step
        step += 1
        events.append({"step": step, "patient": pid, "type": typ, "text": text,
                       "memory_card_ids_used": used or [], "memory_card_added": added, **extra})
        print(f"[{step:02d}] {pid} {typ}: {text[:110]}")

    for p in PATIENTS[:n]:
        pid, payer, prov, carc, code, desc, dos, notice, amt, story = p
        write_inbox(p)
        k = kind(p)

        # ingest
        await agent.handle(pid)  # ingest -> recall -> plan -> letter -> status
        case = json.loads((SIM / pid / "case.json").read_text())
        plan, dl = case["plan"], case["deadline"]
        ev(pid, "ingest", f"{pid} brings a {payer} denial: {desc} at {prov} ({carc}), ${amt:,}.",
           added={"id": f"patient:{pid}", "section": "patient",
                  "label": f"{pid}: {CARD_KIND[k]} · deadline {dl['deadline']}"})

        # recall
        used = source_cards(plan["sources"] + [f"cases/{c}/" for c in plan["supporting_cases"]], case_to_card)
        learned_used = [u for u in used if u.startswith("case:")]
        ev(pid, "recall",
           f"Recalled {len(learned_used)} learned card(s) and {len(used) - len(learned_used)} rule/policy card(s).",
           used=used)

        # letter
        letter_p = SIM / pid / "appeal_letter.md"
        letter = letter_p.read_text() if letter_p.exists() else ""
        missing = "; ".join(m["document"] for m in plan["documents_missing"]) or "nothing"
        if plan["action"] == "ask_provider_corrected_claim":
            ev(pid, "letter", "No appeal letter: agent says ask the provider for a corrected claim.", used=used)
        else:
            ev(pid, "letter", f"Letter drafted ({plan['action'].replace('_', ' ')}): {features(p, plan['action'], letter)}. "
                              f"Still to get: {missing}.", used=used)

        # decision (memory) + baseline (no memory)
        res, why = insurer(p, plan["action"], letter + "\n" + missing)
        wins["memory"] += res == "approved"
        await agent.handle_no_memory(pid)
        nom = (SIM / pid / "appeal_letter_no_memory.md").read_text()
        res0, why0 = insurer(p, "internal_appeal", nom)
        wins["no_memory"] += res0 == "approved"
        ev(pid, "decision", f"Insurer (simulated): {res.upper()}: {why}",
           result=res, result_no_memory=res0, reason_no_memory=why0,
           wins_memory=wins["memory"], wins_no_memory=wins["no_memory"])

        # learn: anonymized outcome -> playbook, aggregate into a card
        cid = await agent.outcome(pid, res, f"{res}: {why}")
        feat = features(p, plan["action"], letter)
        card_id = f"case:{k}:{feat}"
        c = cards.setdefault(card_id, {"won": 0, "lost": 0})
        c["won" if res == "approved" else "lost"] += 1
        tally = " ".join(x for x in (f"won ×{c['won']}" if c["won"] else "", f"lost ×{c['lost']}" if c["lost"] else "") if x)
        label = f"{CARD_KIND[k]}: {feat} → {tally}"
        if cid:
            case_to_card[cid] = card_id
        ev(pid, "learn", f"Anonymized outcome added to shared memory as {cid} (no patient data).",
           added={"id": card_id, "section": "shared", "label": label, "case_id": cid})

    out = {"n": n, "base_cards": BASE_CARDS, "events": events,
           "wins": {"memory": wins["memory"], "no_memory": wins["no_memory"], "total": n}}
    (SIM / "events.json").write_text(json.dumps(out, indent=2))
    print(f"\nFirst-appeal wins: with memory {wins['memory']}/{n} · without {wins['no_memory']}/{n}")
    print(f"Wrote {SIM / 'events.json'}")
