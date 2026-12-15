"""Scripted 'Submit claim' demo for the main screen: two Northstar ER requests at the same hospital.

Request 1 (PT-2001) starts with rules only. It is denied twice and asks the patient 4 times,
learning 5 things along the way (form NS-APL-2, NSA needs the triage record, Valley Crest needs a
signed release, include the itemized bill, fax only).
Request 2 (PT-2002) recalls all of it: 1 combined ask, 0 denials, approved first try.
Insurer emails, calls, hospital replies, patient replies, uploads and faxes are SCRIPTED and tagged
"simulated". The final PT-2001 letter preview is the real file the agent wrote. All data fictional.
"""

import html
import json
from pathlib import Path

LINE_S, STEP_S, GAP_S = 0.9, 2.2, 2.5  # chat line, end of step, between requests

BASE_SHARED = [
    ("rule_nsa", "Rule: NSA protects ER visits (not ground ambulance)"),
    ("rule_180", "Rule: appeal within 180 days of the denial notice"),
    ("rule_carc", "Rule: what each denial code means (CO-242 = out-of-network)"),
]
LEARNED = ["ns_form", "nsa_triage", "vc_release", "itemized", "ns_fax"]
INVISIBLE = {"mem", "read"}
REQ_TITLE = {1: "Request 1 · PT-2001 · Northstar ER · Valley Crest · $2,340",
             2: "Request 2 · PT-2002 · Northstar ER · Valley Crest · $1,870"}


def S(who, text):
    return ("say", who, text)


def learn(key, label):
    return [("learned", label), ("mem", "shared", key, label)]


def pmem(key, label):
    return ("mem", "patient", key, label)


def typed(key, header, body):
    """Outgoing email/fax: header first, then the body line by line."""
    lines = body.split("\n")
    return [("doc", key, header, "\n".join(lines[: i + 1]), i + 1 == len(lines)) for i in range(len(lines))]


def step(req, chip, icon, title, items, simulated=True):
    return dict(req=req, chip=chip, icon=icon, title=title, simulated=simulated, items=items)


def build(root: Path, card_fn=None) -> list[dict]:
    letter_p = root / "out" / "PT-2001" / "appeal_letter.md"
    letter = letter_p.read_text() if letter_p.exists() else "(run handle PT-2001 to create the letter)"
    case_p = root / "out" / "PT-2001" / "case.json"
    deadline = json.loads(case_p.read_text())["deadline"]["deadline"] if case_p.exists() else "2027-03-29"
    NS = "Northstar Health Plan · Appeals"

    r1 = [
        step(1, "Recall", "🔎", "Recall: Northstar ER at Valley Crest", simulated=False, items=[
            ("read", ["rule_nsa", "rule_180", "rule_carc"]),
            ("note", "No matching past cases for Northstar or Valley Crest. Only general rules."),
            pmem("p1_case", "PT-2001 · Northstar ER · Valley Crest · $2,340"),
            pmem("p1_deadline", f"Appeal deadline {deadline}")]),
        step(1, "Upload appeal", "⬆️", "Upload an appeal citing the NSA (member portal)", items=[
            ("upload", "appeal_NSA_PT-2001.pdf", 40), ("upload", "appeal_NSA_PT-2001.pdf", 100)]),
        step(1, "Denial #1", "📧", "Email from Northstar", items=[
            ("deny", NS, "Appeal not accepted: wrong form",
             "Your appeal was not submitted on the required form. Please refile using form NS-APL-2."),
            *learn("ns_form", "Northstar requires appeal form NS-APL-2")]),
        step(1, "Resubmit", "⬆️", "Resubmit on form NS-APL-2", items=[
            ("upload", "NS-APL-2_PT-2001.pdf", 50), ("upload", "NS-APL-2_PT-2001.pdf", 100),
            ("deny", NS, "Appeal denied: insufficient evidence of emergency",
             "The No Surprises Act applies only to emergency services. The records submitted do not show an emergency."),
            *learn("nsa_triage", "NSA alone is not enough: include the ER triage record")]),
        step(1, "Ask #1", "🙋", "Ask the patient: triage record", items=[
            ("ask", "Northstar wants proof it was an emergency. May I get your ER triage record from Valley Crest?"),
            S("patient", "Yes, please.")]),
        step(1, "Email hospital", "📧", "Email Valley Crest medical records", items=[
            *typed("vc1", "To: Valley Crest Hospital · Medical Records",
                   "Please send the ED triage record for the 9/12/2026 visit.\nPatient: PT-2001. Purpose: insurance appeal."),
            ("mail_in", "Valley Crest · Medical Records", "Re: records request",
             "We need a patient-signed release (HIPAA authorization) before we can send records."),
            *learn("vc_release", "Valley Crest needs a patient-signed release (HIPAA authorization)")]),
        step(1, "Ask #2", "🙋", "Ask the patient: sign the release", items=[
            ("ask", "Valley Crest needs your signature on a records release. Can you sign this?"),
            S("patient", "Signed."),
            pmem("p1_release", "Release signed ✓")]),
        step(1, "Ask #3", "🙋", "Ask the patient: itemized bill", items=[
            ("mail_in", "Valley Crest · Medical Records", "Records attached",
             "Attached: ED triage record (ESI level 2). Note: insurer reviews usually also need the itemized bill."),
            ("ask", "Valley Crest says an itemized bill is also needed. May I request it from their billing office?"),
            S("patient", "OK, go ahead."),
            *learn("itemized", "Include the itemized hospital bill"),
            pmem("p1_docs", "Triage record ✓ · Itemized bill ✓")]),
        step(1, "Call Northstar", "📞", "Call with Northstar", items=[
            S("agent", "Hi, I'm calling about a denied ER claim. How do we submit a reconsideration?"),
            S("rep", "Reconsiderations go on form NS-APL-2, by fax only."),
            S("rep", "Fax 1-800-555-0142, with the claim number on every page."),
            S("agent", "Noted, thank you."),
            *learn("ns_fax", "Northstar reconsiderations: fax only (1-800-555-0142)")]),
        step(1, "Ask #4 + fax", "📠", "Ask the patient to approve, then fax", items=[
            ("letter", letter),
            ("ask", "Here's the final appeal: NS-APL-2 + NSA + triage record + itemized bill. OK to fax it?"),
            S("patient", "Yes, send it."),
            *typed("fax1", "Fax to Northstar Appeals · 1-800-555-0142 · Form NS-APL-2",
                   "Encl. 1: appeal letter citing the No Surprises Act\nEncl. 2: Valley Crest ED triage record\n"
                   "Encl. 3: itemized hospital bill"),
            ("sent", "Fax delivered · 7 pages")]),
        step(1, None, "⚖️", "Northstar decision", items=[
            ("approve", "APPROVED: emergency confirmed by the triage record. Claim reprocessed in network."),
            *learn("pattern", "Northstar ER at Valley Crest: NS-APL-2 + NSA + triage + itemized bill, by fax → ✅ won"),
            pmem("p1_out", "Outcome: approved ✅")]),
    ]
    r2 = [
        step(2, "Recall", "🔎", "Recall: Northstar ER at Valley Crest", simulated=False, items=[
            ("read", LEARNED + ["pattern"]),
            ("recall_list", ["Northstar requires form NS-APL-2", "NSA alone is not enough: include the triage record",
                             "Valley Crest needs a patient-signed release", "Include the itemized hospital bill",
                             "Northstar reconsiderations: fax only"]),
            ("note", "Everything Request 1 learned the hard way applies here."),
            pmem("p2_case", "PT-2002 · Northstar ER · Valley Crest · $1,870")]),
        step(2, "One ask", "🙋", "One combined ask to the patient", items=[
            ("ask", "To win on the first try: please sign this records release, and approve me sending "
                    "the appeal (NS-APL-2 + NSA + triage record + itemized bill) by fax."),
            S("patient", "Signed and approved."),
            pmem("p2_ok", "Release signed ✓ · Sending approved ✓")]),
        step(2, "Email hospital", "📧", "Email Valley Crest with the signed release", items=[
            ("read", ["vc_release", "itemized"]),
            *typed("vc2", "To: Valley Crest Hospital · Medical Records",
                   "Signed HIPAA authorization attached for PT-2002.\nPlease send the ED triage record and the itemized bill."),
            ("mail_in", "Valley Crest · Medical Records", "Records attached",
             "Attached: ED triage record (ESI level 2) and itemized bill."),
            pmem("p2_docs", "Triage record ✓ · Itemized bill ✓")]),
        step(2, "Fax NS-APL-2", "📠", "Fax the appeal on form NS-APL-2", items=[
            ("read", ["ns_form", "ns_fax", "nsa_triage"]),
            *typed("fax2", "Fax to Northstar Appeals · 1-800-555-0142 · Form NS-APL-2",
                   "Encl. 1: appeal letter citing the No Surprises Act\nEncl. 2: Valley Crest ED triage record\n"
                   "Encl. 3: itemized hospital bill"),
            ("sent", "Fax delivered · 6 pages")]),
        step(2, None, "⚖️", "Northstar decision", items=[
            ("approve", "APPROVED on the first try."),
            pmem("p2_out", "Outcome: approved ✅"),
            ("badge", "Denials 2 → 0 · Asks to patient 4 → 1 · thanks to memory")]),
    ]
    return r1 + r2


# ---------------------------------------------------------------- timeline
def frames(steps):
    return [(si, ii + 1) for si, s in enumerate(steps) for ii, it in enumerate(s["items"]) if it[0] not in INVISIBLE]


def revealed(steps, si, n):
    """(all revealed items so far, revealed items of the current step) incl. trailing invisible items."""
    cur = steps[si]["items"]
    m = n
    while m < len(cur) and cur[m][0] in INVISIBLE:
        m += 1
    before = [it for k in range(si) for it in steps[k]["items"]]
    return before + cur[:m], cur[:m]


def delay(steps, fr, f):
    if f + 1 >= len(fr):
        return 0
    si, nsi = fr[f][0], fr[f + 1][0]
    if nsi == si:
        return LINE_S
    return STEP_S + (GAP_S if steps[nsi]["req"] != steps[si]["req"] else 0)


def counters(steps, si, n):
    """Denials and asks to patient per request, up to (si, n)."""
    all_items, _ = revealed(steps, si, n)
    owners = [s["req"] for s in steps for _ in s["items"]][: len(all_items)]
    out = {1: [0, 0], 2: [0, 0]}
    for req, it in zip(owners, all_items):
        if it[0] == "deny":
            out[req][0] += 1
        elif it[0] == "ask":
            out[req][1] += 1
    return out


# ---------------------------------------------------------------- rendering
CSS = """<style>
div[data-testid="stColumn"]:has(.mem-panel){position:sticky;top:3.2rem;align-self:flex-start}
.chip{display:inline-block;padding:2px 9px;margin:2px 3px 2px 0;border-radius:14px;font-size:.8em;
      border:1px solid rgba(128,128,128,.4)}
.chip.done{background:rgba(34,197,94,.15);border-color:#22c55e}
.chip.bad{background:rgba(239,68,68,.15);border-color:#ef4444}
.chip.cur{background:rgba(59,130,246,.18);border-color:#3b82f6;font-weight:600}
.spin{display:inline-block;width:.7em;height:.7em;border:2px solid #3b82f6;border-top-color:transparent;
      border-radius:50%;animation:sp .8s linear infinite;vertical-align:-1px;margin-right:4px}
@keyframes sp{to{transform:rotate(360deg)}}
.sim{display:inline-block;font-size:.7em;padding:1px 7px;border-radius:8px;background:rgba(128,128,128,.25);
     opacity:.85;margin-left:6px;vertical-align:middle;font-weight:400}
.bub{max-width:80%;padding:7px 12px;border-radius:14px;margin:5px 0;font-size:.93em;line-height:1.35}
.bub.agent{background:rgba(59,130,246,.16);margin-right:auto}
.bub.rep,.bub.patient{background:rgba(128,128,128,.16);margin-left:auto}
.who{font-size:.72em;opacity:.65;display:block}
.cardx{border:1px solid rgba(128,128,128,.35);border-radius:10px;padding:9px 12px;margin:6px 0;font-size:.9em}
.cardx.deny{border:2px solid #ef4444;background:rgba(239,68,68,.08)}
.cardx.ok{border:2px solid #22c55e;background:rgba(34,197,94,.1);font-weight:600}
.bar{height:6px;background:rgba(128,128,128,.25);border-radius:3px;margin-top:6px}
.bar>div{height:6px;background:#3b82f6;border-radius:3px}
.learn{margin:6px 0;padding:5px 10px;border-left:4px solid #f59e0b;background:rgba(245,158,11,.1);font-size:.9em}
.mem{border:1px solid rgba(128,128,128,.35);border-radius:8px;padding:6px 10px;margin:4px 0;font-size:.88em}
.mem.read{border:2px solid #eab308;background:rgba(234,179,8,.2)}
.mem.new{border:2px solid #f59e0b;background:rgba(245,158,11,.12)}
.badge{border-radius:10px;padding:8px 12px;margin-top:8px;background:rgba(34,197,94,.18);border:1px solid #22c55e;
       font-weight:600}
.letter{max-height:150px;overflow:auto;border:1px solid rgba(128,128,128,.35);border-radius:8px;padding:8px;
        font-size:.78em;white-space:pre-wrap}
.cnt{font-size:.9em;margin-top:4px}
</style>"""
WHO = {"agent": "Agent", "rep": "Northstar rep", "patient": "Patient"}
SIM = "<span class='sim'>simulated</span>"


def chips_html(steps, si):
    req = steps[si]["req"]
    out = []
    for k, s in enumerate(steps):
        if s["req"] != req or not s["chip"]:
            continue
        bad = s["chip"].startswith("Denial") or any(it[0] == "deny" for it in s["items"])
        if k < si:
            out.append(f"<span class='chip {'bad' if bad else 'done'}'>{'✗' if bad else '✓'} {s['chip']}</span>")
        elif k == si:
            out.append(f"<span class='chip cur'><span class='spin'></span>{s['chip']}</span>")
        else:
            out.append(f"<span class='chip'>○ {s['chip']}</span>")
    return "".join(out)


def counters_html(steps, si, n):
    c = counters(steps, si, n)
    req = steps[si]["req"]
    line = f"❌ Denials: <b>{c[req][0]}</b> &nbsp;·&nbsp; 🙋 Asks to patient: <b>{c[req][1]}</b>"
    if req == 2:
        line += f" &nbsp;<span style='opacity:.6'>(Request 1: {c[1][0]} denials · {c[1][1]} asks)</span>"
    return f"<div class='cnt'>{line}</div>"


def activity_html(step, items, ask_base=0):
    e = html.escape
    sim = SIM if step["simulated"] else ""
    out = [f"<div style='font-weight:600;margin-bottom:6px'>{step['icon']} {e(step['title'])}{sim}</div>"]
    latest = {}
    for it in items:
        if it[0] in ("upload", "doc"):
            latest[it[1]] = it
    shown, ask_n = set(), ask_base
    for it in items:
        k = it[0]
        if k == "say":
            out.append(f"<div class='bub {it[1]}'><span class='who'>{WHO[it[1]]}</span>{e(it[2])}</div>")
        elif k == "ask":
            ask_n += 1
            out.append(f"<div class='bub agent'><span class='who'>🙋 Agent → patient · Ask #{ask_n}</span>{e(it[1])}</div>")
        elif k == "note":
            out.append(f"<div style='margin:6px 0'><b>{e(it[1])}</b></div>")
        elif k == "recall_list":
            out.append("<div class='cardx'>" + "".join(f"<div>✅ {e(x)}</div>" for x in it[1]) + "</div>")
        elif k == "learned":
            out.append(f"<div class='learn'>🧠 Learned: <b>{e(it[1])}</b></div>")
        elif k == "upload" and it[1] not in shown:
            shown.add(it[1])
            pct = latest[it[1]][2]
            status = "Uploaded ✓" if pct >= 100 else f"Uploading… {pct}%"
            out.append(f"<div class='cardx'>📄 <b>{e(it[1])}</b> → Northstar member portal{SIM}<br>"
                       f"<span style='font-size:.85em'>{status}</span><div class='bar'><div style='width:{pct}%'></div></div></div>")
        elif k == "doc" and it[1] not in shown:
            shown.add(it[1])
            d = latest[it[1]]
            cursor = "" if d[4] else "▍"
            out.append(f"<div class='cardx'><b>{e(d[2])}</b>{SIM}<hr style='margin:5px 0'>"
                       f"<div style='white-space:pre-wrap'>{e(d[3])}{cursor}</div></div>")
        elif k == "deny":
            out.append(f"<div class='cardx deny'>❌ <b>From:</b> {e(it[1])}{SIM}<br><b>Subject:</b> {e(it[2])}"
                       f"<hr style='margin:5px 0'>{e(it[3])}</div>")
        elif k == "mail_in":
            out.append(f"<div class='cardx'>📨 <b>From:</b> {e(it[1])}{SIM}<br><b>Subject:</b> {e(it[2])}"
                       f"<hr style='margin:5px 0'>{e(it[3])}</div>")
        elif k == "sent":
            out.append(f"<div style='color:#16a34a;font-weight:600'>✓ {e(it[1])}</div>")
        elif k == "letter":
            out.append(f"<div class='letter'>{e(it[1])}</div><div style='font-size:.72em;opacity:.7'>"
                       "Real letter written by the agent: out/PT-2001/appeal_letter.md</div>")
        elif k == "approve":
            out.append(f"<div class='cardx ok'>✅ {e(it[1])}<span class='sim'>simulated insurer</span></div>")
        elif k == "badge":
            out.append(f"<div class='badge'>🏅 {e(it[1])}</div>")
    return "".join(out)


def asks_before(steps, si):
    req = steps[si]["req"]
    return sum(1 for k in range(si) if steps[k]["req"] == req for it in steps[k]["items"] if it[0] == "ask")


def memory_html(steps, si, n):
    """Read (current step) = yellow; written in this or the previous step = NEW. Patient memory per request."""
    e = html.escape
    _, cur = revealed(steps, si, n)
    req = steps[si]["req"]
    shared, patient, born = dict(BASE_SHARED), {}, {}
    for k in range(si + 1):
        for it in (steps[k]["items"] if k < si else cur):
            if it[0] != "mem":
                continue
            if it[1] == "shared":
                shared[it[2]] = it[3]
                born[it[2]] = k
            elif steps[k]["req"] == req:
                patient[it[2]] = it[3]
                born[it[2]] = k
    reads = {i for it in cur if it[0] == "read" for i in it[1]}
    badge = next((it[1] for it in cur if it[0] == "badge"), None)

    def card(key, label):
        cls = "read" if key in reads else ("new" if key in born and si - born[key] <= 1 else "")
        tag = {"new": "✨NEW · ", "read": "👁 used · "}.get(cls, "")
        return f"<div class='mem {cls}'><b>{tag}</b>{e(label)}</div>"

    learned = [k for k in shared if k in born][::-1]
    out = ["<div class='mem-panel'><h4 style='margin:0 0 4px'>Memory</h4>",
           f"<b>🧠 Shared memory</b> <span style='font-size:.78em;opacity:.7'>{len(learned)} learned</span>"]
    out += [card(k, shared[k]) for k in learned + [k for k in shared if k not in born]]
    pid = "PT-2001" if req == 1 else "PT-2002"
    out.append(f"<div style='margin-top:10px'><b>👤 Patient memory · {pid}</b></div>")
    if req == 2:
        out.append("<div style='font-size:.76em;opacity:.7'>PT-2001's memory isn't visible here (isolated per patient).</div>")
    out += [card(k, v) for k, v in patient.items()] or ["<div style='opacity:.6'>(empty)</div>"]
    if badge:
        out.append(f"<div class='badge'>🏅 {e(badge)}</div>")
    out.append("</div>")
    return "".join(out)


def memory_idle_html():
    e = html.escape
    cards = "".join(f"<div class='mem'>{e(l)}</div>" for _, l in BASE_SHARED)
    return (f"<div class='mem-panel'><h4 style='margin:0 0 4px'>Memory</h4><b>🧠 Shared memory</b> "
            f"<span style='font-size:.78em;opacity:.7'>rules only, nothing learned yet</span>{cards}"
            "<div style='margin-top:10px'><b>👤 Patient memory</b></div><div style='opacity:.6'>(no request yet)</div></div>")


def wins_line(root: Path) -> str:
    p = root / "out" / "sim" / "events.json"
    if not p.exists():
        return ""
    w = json.loads(p.read_text())["wins"]
    return f"Simulation of 8 patients: first-appeal wins with memory {w['memory']}/{w['total']} · without {w['no_memory']}/{w['total']}"
