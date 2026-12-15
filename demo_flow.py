"""Scripted 'Submit claim' demo for the main screen: two Northstar ER requests in a row.

Request 1 (PT-2001) takes 5 steps and learns "Northstar appeals: fax only" from a call.
Request 2 (PT-2002) recalls that, so it skips the call: 3 steps, 0 calls.
Recalled past cases and the PT-2001 letter are real files; calls, patient replies, uploads,
faxes and insurer decisions are SIMULATED (tagged in the UI). All data fictional.
"""

import html
import json
import re
from pathlib import Path

LINE_S, STEP_S, GAP_S = 0.8, 2.4, 2.0  # chat line, end of step, between requests

# ---------------------------------------------------------------- memory cards
BASE_SHARED = [
    ("er_nsa_only", "NS ER: NSA only → ❌ denied (CASE-NS-ER-03)"),
    ("er_nsa_triage", "NS ER: NSA + triage record → ✅ won ×2 (CASE-NS-ER-01, -02)"),
    ("er_late", "NS ER: filed after 180 days → ❌ (CASE-NS-LATE-01)"),
    ("rule_nsa", "Rule: NSA protects ER visits, not ground ambulance"),
]


def S(who, text):
    return ("say", who, text)


def build(root: Path, card_fn) -> list[dict]:
    """Steps: {req, chip, icon, title, simulated, items}. Invisible items: ('mem',..), ('read',..)."""
    letter_p = root / "out" / "PT-2001" / "appeal_letter.md"
    letter = letter_p.read_text() if letter_p.exists() else "(run handle PT-2001 to create the letter)"
    case_p = root / "out" / "PT-2001" / "case.json"
    deadline = json.loads(case_p.read_text())["deadline"]["deadline"] if case_p.exists() else "2027-03-29"
    past = [card_fn(c) for c in ("CASE-NS-ER-01", "CASE-NS-ER-02", "CASE-NS-ER-03", "CASE-NS-LATE-01")]

    fax_body1 = ("Re: First-level internal appeal, claim NS-26-0904415 (ER visit, CPT 99285, $2,340).\n"
                 "Enclosed: appeal letter citing the No Surprises Act emergency protections,\n"
                 "and the Valley Crest ED triage record (ESI level 2, chest pain).")
    fax_body2 = ("Re: First-level internal appeal, ER visit at Harbor Ridge (CPT 99285, $1,870).\n"
                 "Enclosed: appeal letter citing the No Surprises Act emergency protections,\n"
                 "and the Harbor Ridge ED triage record (ESI level 2, severe abdominal pain).")

    def fax_items(body):
        chunks = body.split("\n")
        return [("fax", "Northstar Appeals · Fax 1-800-555-0142", "First-level internal appeal",
                 "\n".join(chunks[: i + 1])) for i in range(len(chunks))]

    r1 = [
        dict(req=1, chip="Recall", icon="🔎", title="Recall: what won before for Northstar ER denials", simulated=False,
             items=[("read", ["er_nsa_only", "er_nsa_triage", "er_late"]), ("recall", past),
                    ("note", "Conclusion: NSA alone lost. NSA + triage record won. File within 180 days."),
                    ("mem", "patient", "p1_case", "PT-2001 · Northstar ER · $2,340 · Valley Crest"),
                    ("mem", "patient", "p1_deadline", f"Appeal deadline {deadline}")]),
        dict(req=1, chip="Ask patient", icon="💬", title="Ask the patient for the triage record", simulated=True,
             items=[S("agent", "Past wins all included the ER triage record. You haven't sent it yet."),
                    S("agent", "May I request it from Valley Crest's records portal for you?"),
                    S("patient", "Yes, please go ahead."),
                    ("upload", "valley_crest_ED_triage_record.pdf", 45),
                    ("upload", "valley_crest_ED_triage_record.pdf", 100),
                    ("mem", "patient", "p1_triage", "Triage record ✓ received")]),
        dict(req=1, chip="Call insurer", icon="📞", title="Call with Northstar", simulated=True,
             items=[S("agent", "Hi, I'm calling about claim NS-26-0904415. How should we file a first-level appeal?"),
                    S("rep", "For out-of-network ER claims, appeals are accepted by fax only."),
                    S("rep", "Fax 1-800-555-0142, with the claim number on every page."),
                    S("agent", "Noted. Thank you."),
                    ("mem", "shared", "ns_fax", "Northstar appeals: fax only (1-800-555-0142)")]),
        dict(req=1, chip="Draft + approve", icon="✍️", title="Draft the appeal letter and get the patient's OK",
             simulated=False,
             items=[("letter", letter), S("agent", "Here's your letter. It cites the NSA and the triage record. OK to send?"),
                    S("patient", "Looks good. Send it."),
                    ("mem", "patient", "p1_ok", "Letter approved by patient")]),
        dict(req=1, chip="Send fax", icon="📠", title="Send the appeal by fax", simulated=True,
             items=[*fax_items(fax_body1), ("sent", "Fax delivered · 4 pages"),
                    ("mem", "patient", "p1_sent", "Appeal faxed")]),
        dict(req=1, chip=None, icon="⚖️", title="Northstar decision", simulated=True,
             items=[("banner", "APPROVED: emergency confirmed by the triage record (NSA applies).", "ok"),
                    ("mem", "patient", "p1_out", "Outcome: approved ✅"),
                    ("mem", "shared", "er_nsa_triage_3", "NS ER: NSA + triage record → ✅ won ×3 (+ anonymized new case)")]),
    ]
    r2 = [
        dict(req=2, chip="Recall", icon="🔎", title="Recall: Northstar ER, including how to file", simulated=False,
             items=[("read", ["er_nsa_triage_3", "er_nsa_only", "ns_fax"]), ("recall", past),
                    ("note", "Also recalled: Northstar appeals are fax only (learned in Request 1), so no call needed."),
                    ("mem", "patient", "p2_case", "PT-2002 · Northstar ER · $1,870 · Harbor Ridge")]),
        dict(req=2, chip="Ask patient", icon="💬", title="Ask the patient for the triage record", simulated=True,
             items=[S("agent", "Winning Northstar ER appeals include the ER triage record. May I request yours?"),
                    S("patient", "Yes."),
                    ("upload", "harbor_ridge_ED_triage_record.pdf", 50),
                    ("upload", "harbor_ridge_ED_triage_record.pdf", 100),
                    ("mem", "patient", "p2_triage", "Triage record ✓ received")]),
        dict(req=2, chip="Draft + approve + fax", icon="📠", title="Draft, approve and fax in one step",
             simulated=True,
             items=[S("agent", "Letter drafted from the winning pattern (NSA + triage). OK to fax it to Northstar?"),
                    S("patient", "Yes, send it."),
                    ("read", ["ns_fax"]), *fax_items(fax_body2), ("sent", "Fax delivered · 3 pages"),
                    ("mem", "patient", "p2_sent", "Appeal faxed")]),
        dict(req=2, chip=None, icon="⚖️", title="Northstar decision", simulated=True,
             items=[("banner", "APPROVED on the first appeal.", "ok"),
                    ("mem", "patient", "p2_out", "Outcome: approved ✅"),
                    ("badge", "5 steps → 3 steps · 0 calls · thanks to memory")]),
    ]
    return r1 + r2


INVISIBLE = {"mem", "read"}


def frames(steps: list[dict]) -> list[tuple[int, int]]:
    """(step, n_items_revealed) at each visible item, so invisible items never cost time."""
    out = []
    for si, s in enumerate(steps):
        for ii, it in enumerate(s["items"]):
            if it[0] not in INVISIBLE:
                out.append((si, ii + 1))
    return out


def revealed(steps, si, n):
    """All items up to (si, n), plus trailing invisible items of the current step."""
    items = s_items = []
    for k in range(si):
        items = items + steps[k]["items"]
    s_items = steps[si]["items"]
    m = n
    while m < len(s_items) and s_items[m][0] in INVISIBLE:
        m += 1
    return items + s_items[:m], s_items[:m]


def delay(steps, fr, f) -> float:
    si, n = fr[f]
    if f + 1 >= len(fr):
        return 0
    nsi = fr[f + 1][0]
    if nsi == si:
        return LINE_S
    return STEP_S + (GAP_S if steps[nsi]["req"] != steps[si]["req"] else 0)


# ---------------------------------------------------------------- rendering (HTML snippets)
CSS = """<style>
div[data-testid="stColumn"]:has(.mem-panel){position:sticky;top:3.2rem;align-self:flex-start}
.chip{display:inline-block;padding:3px 10px;margin:2px 4px 2px 0;border-radius:14px;font-size:.85em;
      border:1px solid rgba(128,128,128,.4)}
.chip.done{background:rgba(34,197,94,.15);border-color:#22c55e}
.chip.cur{background:rgba(59,130,246,.18);border-color:#3b82f6;font-weight:600}
.spin{display:inline-block;width:.7em;height:.7em;border:2px solid #3b82f6;border-top-color:transparent;
      border-radius:50%;animation:sp .8s linear infinite;vertical-align:-1px;margin-right:4px}
@keyframes sp{to{transform:rotate(360deg)}}
.sim{display:inline-block;font-size:.7em;padding:1px 7px;border-radius:8px;background:rgba(128,128,128,.25);
     color:inherit;opacity:.8;margin-left:6px;vertical-align:middle}
.bub{max-width:78%;padding:7px 12px;border-radius:14px;margin:5px 0;font-size:.93em;line-height:1.35}
.bub.agent{background:rgba(59,130,246,.16);margin-right:auto}
.bub.rep,.bub.patient{background:rgba(128,128,128,.16);margin-left:auto}
.who{font-size:.72em;opacity:.65;display:block}
.cardx{border:1px solid rgba(128,128,128,.35);border-radius:10px;padding:10px 12px;margin:6px 0;font-size:.92em}
.bar{height:6px;background:rgba(128,128,128,.25);border-radius:3px;margin-top:6px}
.bar>div{height:6px;background:#3b82f6;border-radius:3px}
.mem{border:1px solid rgba(128,128,128,.35);border-radius:8px;padding:6px 10px;margin:4px 0;font-size:.9em}
.mem.read{border:2px solid #eab308;background:rgba(234,179,8,.18)}
.mem.new{border:2px solid #f59e0b;background:rgba(245,158,11,.12)}
.badge{border-radius:10px;padding:8px 12px;margin-top:8px;background:rgba(34,197,94,.18);border:1px solid #22c55e;
       font-weight:600}
.letter{max-height:230px;overflow:auto;border:1px solid rgba(128,128,128,.35);border-radius:8px;padding:10px;
        font-size:.82em;white-space:pre-wrap}
</style>"""

WHO = {"agent": "Agent", "rep": "Northstar rep", "patient": "Patient"}


def chips_html(steps, si) -> str:
    req = steps[si]["req"]
    mine = [(k, s) for k, s in enumerate(steps) if s["req"] == req and s["chip"]]
    out = []
    for k, s in mine:
        if k < si:
            out.append(f"<span class='chip done'>✓ {s['chip']}</span>")
        elif k == si:
            out.append(f"<span class='chip cur'><span class='spin'></span>{s['chip']}</span>")
        else:
            out.append(f"<span class='chip'>○ {s['chip']}</span>")
    return "".join(out)


def activity_html(step, items) -> str:
    e = html.escape
    sim = "<span class='sim'>simulated</span>" if step["simulated"] else ""
    out = [f"<div style='font-weight:600;margin-bottom:6px'>{step['icon']} {e(step['title'])}{sim}</div>"]
    uploads, fax = {}, None
    for it in items:
        if it[0] in ("upload",):
            uploads[it[1]] = it[2]
        elif it[0] == "fax":
            fax = it
    seen_up, seen_fax = set(), False
    for it in items:
        k = it[0]
        if k == "say":
            out.append(f"<div class='bub {it[1]}'><span class='who'>{WHO[it[1]]}</span>{e(it[2])}</div>")
        elif k == "recall":
            rows = "".join(f"<div>{c['icon']} <b>{c['id']}</b>: {e(c['what'])}"
                           f"{' · ' + e(', '.join(c['extra'])) if c['extra'] else ''} → {e(c['result'])}</div>"
                           for c in it[1])
            out.append(f"<div class='cardx'>{rows}</div>")
        elif k == "note":
            out.append(f"<div style='margin:6px 0'><b>{e(it[1])}</b></div>")
        elif k == "upload" and it[1] not in seen_up:
            seen_up.add(it[1])
            pct = uploads[it[1]]
            status = "Uploaded ✓" if pct >= 100 else f"Uploading… {pct}%"
            out.append(f"<div class='cardx'>📄 <b>{e(it[1])}</b> · from provider portal "
                       f"<span class='sim'>simulated</span><br><span style='font-size:.85em'>{status}</span>"
                       f"<div class='bar'><div style='width:{pct}%'></div></div></div>")
        elif k == "fax" and not seen_fax:
            seen_fax = True
            out.append(f"<div class='cardx'><div><b>To:</b> {e(fax[1])}</div><div><b>Subject:</b> {e(fax[2])}</div>"
                       f"<hr style='margin:6px 0'><div style='white-space:pre-wrap'>{e(fax[3])}▍</div></div>")
        elif k == "sent":
            out.append(f"<div style='color:#16a34a;font-weight:600'>✓ {e(it[1])}</div>")
        elif k == "letter":
            out.append(f"<div class='letter'>{e(it[1])}</div>"
                       "<div style='font-size:.75em;opacity:.7'>Real letter written by the agent: out/PT-2001/appeal_letter.md</div>")
        elif k == "banner":
            out.append(f"<div class='badge'>{e(it[1])}<span class='sim'>simulated insurer</span></div>")
        elif k == "badge":
            out.append(f"<div class='badge'>🏅 {e(it[1])}</div>")
    return "".join(out)


def memory_html(steps, si, n) -> str:
    """Shared + patient memory after (si, n). Read = yellow (current step), written in last 2 steps = ✨NEW."""
    e = html.escape
    all_items, cur_items = revealed(steps, si, n)
    shared = dict(BASE_SHARED)
    patient, born = {}, {}
    req = steps[si]["req"]
    k = 0
    for s_idx in range(si + 1):
        lim = len(steps[s_idx]["items"]) if s_idx < si else len(cur_items)
        for it in steps[s_idx]["items"][:lim]:
            if it[0] == "mem":
                if it[1] == "shared":
                    shared[it[2]] = it[3]
                    if it[2] == "er_nsa_triage_3":
                        shared.pop("er_nsa_triage", None)
                    born[it[2]] = s_idx
                elif steps[s_idx]["req"] == req:  # patient memory is per patient: only this request's
                    patient[it[2]] = it[3]
                    born[it[2]] = s_idx
    reads = {i for it in cur_items if it[0] == "read" for i in it[1]}
    badge = next((it[1] for it in all_items if it[0] == "badge"), None)

    def card(key, label):
        cls = "read" if key in reads else ("new" if key in born and si - born[key] <= 1 else "")
        tag = "✨NEW · " if cls == "new" else ("👁 read · " if cls == "read" else "")
        return f"<div class='mem {cls}'><b>{tag}</b>{e(label)}</div>"

    out = ["<div class='mem-panel'><h4 style='margin:0 0 4px'>Memory</h4><b>🧠 Shared memory</b>"]
    new_first = [k for k in shared if k in born][::-1] + [k for k in shared if k not in born]
    out += [card(k, shared[k]) for k in new_first]
    pid = "PT-2001" if req == 1 else "PT-2002"
    out.append(f"<div style='margin-top:10px'><b>👤 Patient memory · {pid}</b></div>")
    if req == 2:
        out.append("<div style='font-size:.78em;opacity:.7'>PT-2001's memory isn't visible here (isolated per patient).</div>")
    out += [card(k, v) for k, v in patient.items()] or ["<div style='opacity:.6'>(empty)</div>"]
    if badge:
        out.append(f"<div class='badge'>🏅 {e(badge)}</div>")
    out.append("</div>")
    return "".join(out)


def wins_line(root: Path) -> str:
    p = root / "out" / "sim" / "events.json"
    if not p.exists():
        return ""
    w = json.loads(p.read_text())["wins"]
    return f"First-appeal wins — with memory {w['memory']}/{w['total']} · without {w['no_memory']}/{w['total']}"


REQ_TITLE = {1: "Request 1 · PT-2001 · Northstar ER · $2,340", 2: "Request 2 · PT-2002 · Northstar ER · $1,870"}


def memory_idle_html() -> str:
    e = html.escape
    cards = "".join(f"<div class='mem'>{e(l)}</div>" for _, l in BASE_SHARED)
    return (f"<div class='mem-panel'><h4 style='margin:0 0 4px'>Memory</h4><b>🧠 Shared memory</b>{cards}"
            "<div style='margin-top:10px'><b>👤 Patient memory</b></div><div style='opacity:.6'>(no request yet)</div></div>")
