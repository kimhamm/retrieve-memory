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

LINE_S, STEP_S, GAP_S = 0.9, 2.2, 2.8  # chat line, end of step, between requests

BASE_SHARED = [
    ("rule_nsa", "Rule: NSA protects ER visits (not ground ambulance)"),
    ("rule_180", "Rule: appeal within 180 days of the denial notice"),
    ("rule_carc", "Rule: what each denial code means (CO-242 = out-of-network)"),
]
# Only these scripted, non-patient rules can enter shared memory.
RULES = {
    "ns_form": ("Northstar form NS-APL-2", "Northstar 지정 양식 NS-APL-2"),
    "nsa_triage": ("ER triage record with NSA appeal", "NSA 인용 시 중증도 분류 기록 첨부"),
    "vc_release": ("Signed release for Valley Crest", "Valley Crest 정보 제공 동의서 서명"),
    "itemized": ("Itemized hospital bill", "진료비 세부내역서 첨부"),
    "ns_fax": ("Northstar accepts fax only", "Northstar 재심사는 팩스로만 접수"),
    "pattern": ("Approved ER appeal checklist", "응급실 이의신청 승인 요건 정리"),
}
INVISIBLE = {"mem", "read"}
REQ_TITLE = {1: "Request 1 · PT-2001 · Northstar ER · Valley Crest · $2,340",
             2: "Request 2 · PT-2002 · Northstar ER · Valley Crest · $1,870"}


def S(who, text):
    return ("say", who, text)


def observe(key, label):
    return [("learned", label), ("mem", "candidate", key, label)]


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
            *observe("ns_form", "Northstar requires appeal form NS-APL-2")]),
        step(1, "Resubmit", "⬆️", "Resubmit on form NS-APL-2", items=[
            ("upload", "NS-APL-2_PT-2001.pdf", 50), ("upload", "NS-APL-2_PT-2001.pdf", 100),
            ("deny", NS, "Appeal denied: insufficient evidence of emergency",
             "The No Surprises Act applies only to emergency services. The records submitted do not show an emergency."),
            *observe("nsa_triage", "NSA alone is not enough: include the ER triage record")]),
        step(1, "Ask #1", "🙋", "Ask the patient: triage record", items=[
            ("ask", "Northstar wants proof it was an emergency. May I get your ER triage record from Valley Crest?"),
            S("patient", "Yes, please.")]),
        step(1, "Email hospital", "📧", "Email Valley Crest medical records", items=[
            *typed("vc1", "To: Valley Crest Hospital · Medical Records",
                   "Please send the ED triage record for the 9/12/2026 visit.\nPatient: PT-2001. Purpose: insurance appeal."),
            ("mail_in", "Valley Crest · Medical Records", "Re: records request",
             "We need a patient-signed release (HIPAA authorization) before we can send records."),
            *observe("vc_release", "Valley Crest needs a patient-signed release (HIPAA authorization)")]),
        step(1, "Ask #2", "🙋", "Ask the patient: sign the release", items=[
            ("ask", "Valley Crest needs your signature on a records release. Can you sign this?"),
            S("patient", "Signed."),
            pmem("p1_release", "Release signed ✓")]),
        step(1, "Ask #3", "🙋", "Ask the patient: itemized bill", items=[
            ("mail_in", "Valley Crest · Medical Records", "Records attached",
             "Attached: ED triage record (ESI level 2). Note: insurer reviews usually also need the itemized bill."),
            ("ask", "Valley Crest says an itemized bill is also needed. May I request it from their billing office?"),
            S("patient", "OK, go ahead."),
            *observe("itemized", "Include the itemized hospital bill"),
            pmem("p1_docs", "Triage record ✓ · Itemized bill ✓")]),
        step(1, "Call Northstar", "📞", "Call with Northstar", items=[
            S("agent", "Hi, I'm calling about a denied ER claim. How do we submit a reconsideration?"),
            S("rep", "Reconsiderations go on form NS-APL-2, by fax only."),
            S("rep", "Fax 1-800-555-0142, with the claim number on every page."),
            S("agent", "Noted, thank you."),
            *observe("ns_fax", "Northstar reconsiderations: fax only (1-800-555-0142)")]),
        step(1, "Ask #4 + fax", "📠", "Ask the patient to approve, then fax", items=[
            ("letter", letter),
            ("ask", "Here's the final appeal: NS-APL-2 + NSA + triage record + itemized bill. OK to fax it?"),
            S("patient", "Yes, send it."),
            *typed("fax1", "Fax to Northstar Appeals · 1-800-555-0142 · Form NS-APL-2",
                   "Encl. 1: appeal letter citing the No Surprises Act\nEncl. 2: Valley Crest ED triage record\n"
                   "Encl. 3: itemized hospital bill"),
            ("sent", "Fax delivered · 7 pages")]),
        step(1, None, "⚖️", "Northstar decision", items=[
            ("approve", "Approved: emergency confirmed by the triage record. Claim reprocessed in network."),
            ("mem", "candidate", "pattern", "Northstar ER at Valley Crest: NS-APL-2 + NSA + triage + itemized bill, by fax · approved"),
            pmem("p1_out", "Outcome: approved"), ("publish",)]),
    ]
    r2 = [
        step(2, "Recall", "🔎", "Recall: Northstar ER at Valley Crest", simulated=False, items=[
            ("read", list(RULES)),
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
            ("approve", "Approved on the first try."),
            pmem("p2_out", "Outcome: approved"),
            ("badge",)]),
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
        return STEP_S if steps[nsi]["items"][fr[f + 1][1] - 1][0] == "publish" else LINE_S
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
WHO = {"agent": "Agent", "rep": "Northstar rep", "patient": "Patient"}
SIM = "<span class='sim'>simulated</span>"


def queue_html():
    rows = []
    for title in REQ_TITLE.values():
        _, pid, insurer, hospital, amount = title.split(" · ")
        rows.append(f"<tr><td>{pid}</td><td>{insurer}</td><td>{hospital}</td><td>{amount}</td></tr>")
    return ("<div class='queue'><h2>Appeal queue</h2>"
            "<p>Two ER claims were denied. See how the first appeal informs the second.</p>"
            "<table><thead><tr><th>Patient</th><th>Insurer</th><th>Hospital</th><th>Claim</th></tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table></div>")


# Each point starts at the corresponding event in the claim.
MILESTONES = {
    1: [("Recall", "Recall"), ("Upload appeal", "Initial appeal"),
        ("Denial #1", "Denial"), ("Ask #1", "Records"),
        ("Call Northstar", "Call insurer"), ("Ask #4 + fax", "Fax"), (None, "Decision")],
    2: [("Recall", "Recall"), ("One ask", "Consent"), ("Email hospital", "Records"),
        ("Fax NS-APL-2", "Fax"), (None, "Decision")],
}


def milestone_html(req, current):
    phases = MILESTONES[req]
    seen = {s["chip"] for s in current}
    active = max(i for i, (start, _) in enumerate(phases) if start in seen)
    points = []
    for i, (_, name) in enumerate(phases):
        state = 'aria-current="step"' if i == active else ('class="past"' if i < active else "")
        points.append(f"<li {state}><span>{name}</span></li>")
    return "<ol class='claim-path'>" + "".join(points) + "</ol>"


def progress_html(steps, si, n):
    req = steps[si]["req"]
    current = [s for s in steps[:si+1] if s["req"] == req]
    denials, asks = counters(steps, si, n)[req]
    title = REQ_TITLE[req].split(" · ", 1)[1]
    return (f"<div class='track'>Claim {req} of 2</div>"
            f"<div class='case-title'>{title}</div>"
            f"{milestone_html(req, current)}"
            f"<div class='cnt'><span>Denials <b>{denials}</b></span>"
            f"<span>Patient requests <b>{asks}</b></span></div>")


def activity_html(step, items, ask_base=0, counts=None):
    e = html.escape
    sim = SIM if step["simulated"] else ""
    out = [f"<div class='activity'><div class='activity-title'>{e(step['title'])}{sim}</div>"]
    if ("publish",) in items:
        return ("<div class='activity'><div class='activity-title'>Learning from this case</div>"
                "<div class='cardx ok'>Appeal approved. Saving six reusable rules.</div></div>")
    latest = {}
    for it in items:
        if it[0] in ("upload", "doc"):
            latest[it[1]] = it
    conversation = any(it[0] in ("say", "ask", "doc", "mail_in", "deny", "upload") for it in items)
    if conversation:
        out.append("<div class='transcript'><div>")
    last = next(it for it in reversed(items) if it[0] not in INVISIBLE)
    shown, ask_n = set(), ask_base
    for it in items:
        k = it[0]
        def speech(text, event=it):
            return f"<span class='speech'>{e(text)}</span>" if event is last else e(text)

        if k == "say":
            side = "left" if it[1] == "rep" else "right"
            out.append(f"<div class='bub {side}'><span class='who'>{WHO[it[1]]}</span>{speech(it[2])}</div>")
        elif k == "ask":
            ask_n += 1
            out.append(f"<div class='bub left'><span class='who'>Agent → patient · Ask #{ask_n}</span>{speech(it[1])}</div>")
        elif k == "note":
            out.append(f"<div style='margin:6px 0'><b>{e(it[1])}</b></div>")
        elif k == "recall_list":
            out.append("<div class='cardx'>" + "".join(f"<div>– {e(x)}</div>" for x in it[1]) + "</div>")
        elif k == "learned":
            out.append(f"<div class='learn'>Case note · <b>{e(it[1])}</b></div>")
        elif k == "upload" and it[1] not in shown:
            shown.add(it[1])
            pct = latest[it[1]][2]
            status = "Uploaded ✓" if pct >= 100 else f"Uploading… {pct}%"
            out.append(f"<div class='bub right'><span class='who'>Agent</span><b>{e(it[1])}</b> → Northstar member portal<br>"
                       f"<span style='font-size:.85em'>{status}</span><div class='bar'><div style='width:{pct}%'></div></div></div>")
        elif k == "doc" and it[1] not in shown:
            shown.add(it[1])
            d = latest[it[1]]
            lines = d[3].split("\n")
            body = "<br>".join([e(line) for line in lines[:-1]] + [speech(lines[-1], d)])
            out.append(f"<div class='bub right'><span class='who'>Agent</span><b>{e(d[2])}</b><br>{body}</div>")
        elif k in ("deny", "mail_in"):
            state = " deny" if k == "deny" else ""
            out.append(f"<div class='bub left{state}'><span class='who'>{e(it[1])}</span>"
                       f"<b>{e(it[2])}</b><br>{speech(it[3])}</div>")
        elif k == "sent":
            out.append(f"<div style='text-align:right;color:var(--accent);font-weight:600'>✓ {e(it[1])}</div>")
        elif k == "letter":
            out.append(f"<div class='letter'>{e(it[1])}</div><div style='font-size:.72em;opacity:.7'>"
                       "Real letter written by the agent: out/PT-2001/appeal_letter.md</div>")
        elif k == "approve":
            out.append(f"<div class='bub left ok'><span class='who'>Northstar rep</span>{e(it[1])}</div>")
        elif k == "badge" and counts:
            out.append("<div class='results'>")
            for i, label in enumerate(("Denials", "Patient requests")):
                out.append(f"<div class='result'>{label}<strong>{counts[1][i]} → {counts[2][i]}</strong></div>")
            out.append("</div>")
    if conversation:
        out.append("</div></div>")
    return "".join(out) + "</div>"


def asks_before(steps, si):
    req = steps[si]["req"]
    return sum(1 for k in range(si) if steps[k]["req"] == req for it in steps[k]["items"] if it[0] == "ask")


def memory_html(steps, si, n, *, korean=False):
    """Stage case notes privately until approval, then publish the rules together."""
    e = html.escape
    events, cur = revealed(steps, si, n)
    req = steps[si]["req"]
    published = ("publish",) in events
    transfer = ("publish",) in cur
    notes = {it[2]: it[3] for it in events if it[:2] == ("mem", "candidate") and it[2] in RULES}
    patient, born = {}, {}
    for k in range(si + 1):
        if steps[k]["req"] != req:
            continue
        for it in (steps[k]["items"] if k < si else cur):
            if it[:2] == ("mem", "patient"):
                patient[it[2]] = it[3]
                born[it[2]] = k
    reads = {i for it in cur if it[0] == "read" for i in it[1]}
    recall = published and reads.issuperset(notes)

    def card(key, label):
        cls = "read" if key in reads else ("new" if key in born and si - born[key] <= 1 else "")
        tag = {"new": "New · ", "read": "Used · "}.get(cls, "")
        return f"<div class='mem {cls}'><b>{tag}</b>{e(label)}</div>"

    count = len(notes) if published else 0
    status = f"{count} learned"
    if transfer:
        status = f"학습 0 → {count}건" if korean else f"0 → {count} learned"
    elif recall:
        status = f"규칙 {count}개 활용 중" if korean else f"{count} lessons recalled"
    out = ["<div class='mem-panel'><h4 style='margin:0 0 4px'>Memory</h4>",
           f"<b>Shared memory</b> <span class='memory-count'>{status}</span>",
           "<div class='shared-list'>"]
    if transfer or recall:
        state = "rising" if transfer else "recalled"
        out.append(f"<div class='rule-batch {state}'>")
        for key in notes:
            out.append(f"<div>{e(RULES[key][int(korean)])}</div>")
        out.append("</div>")
    elif published:
        out += [card(k, v) for k, v in reversed(notes.items())]
    out += [card(k, v) for k, v in BASE_SHARED]
    out.append("</div>")
    pid = "PT-2001" if req == 1 else "PT-2002"
    if transfer:
        message = "공통 규칙만 공유 · 환자 기록은 비공개" if korean else "Sharing rules only · Patient records stay private"
        out.append(f"<div class='transfer-note'>↑ {message}</div>")
    out.append(f"<div style='margin-top:12px'><b>Patient memory · {pid}</b></div>")
    if not published and notes:
        title = f"이 사례에서 확인한 내용 · {len(notes)}건" if korean else f"Case notes · {len(notes)}"
        out.append(f"<div class='case-notes'><b>{title}</b>")
        for key in reversed(notes):
            out.append(f"<div>{e(RULES[key][int(korean)])}</div>")
        out.append("</div>")
    if req == 2:
        out.append("<div style='font-size:.92em;opacity:.85'>PT-2001’s records are private to that patient.</div>")
    out += [card(k, v) for k, v in patient.items()] or ["<div style='opacity:.6'>(empty)</div>"]
    out.append("</div>")
    return "".join(out)


def memory_idle_html():
    e = html.escape
    cards = "".join(f"<div class='mem'>{e(l)}</div>" for _, l in BASE_SHARED)
    return (f"<div class='mem-panel'><h4 style='margin:0 0 4px'>Memory</h4><b>Shared memory</b> "
            f"<span style='font-size:.88em;opacity:.8'>· General rules</span>{cards}"
            "<div style='margin-top:22px'><b>Patient memory</b></div><div style='opacity:.6'>Waiting for the first claim</div></div>")


def wins_line(root: Path) -> str:
    p = root / "out" / "sim" / "events.json"
    if not p.exists():
        return ""
    w = json.loads(p.read_text())["wins"]
    return f"8 simulated patients · First-appeal wins with memory {w['memory']}/{w['total']} · without {w['no_memory']}/{w['total']}"
