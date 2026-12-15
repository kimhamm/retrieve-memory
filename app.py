"""Streamlit demo UI for the medical-bill advocate agent.

Run from the project folder:   ../.venv/bin/streamlit run app.py   (adjust the venv path)

The agent logic is unchanged: every action runs the existing CLI (memory_app.py) in a NEW
process — which is also what makes "Day 7: patient comes back (app restarted)" honest — and the
UI reads the files it writes (out/<PT>/case.json, letters) plus the playbook case files.
All data is fictional. Not legal advice.
"""

import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
CASES = ROOT / "data" / "cases"
PY = sys.executable

PLAIN = {  # plain-language headline per denial code (code shown small next to it)
    "CO-242": "visit denied: out-of-network",
    "CO-197": "denied: no prior authorization",
    "CO-50": "denied: not medically necessary",
    "CO-18": "denied: duplicate claim",
    "CO-29": "denied: filed too late",
}


# ---------------------------------------------------------------- helpers
def run_cli(*args: str) -> str:
    """Run memory_app.py in a fresh process and return its stdout (logs are quiet)."""
    r = subprocess.run([PY, "memory_app.py", *args], cwd=ROOT, capture_output=True, text=True)
    lines = [l for l in r.stdout.splitlines() if l.strip() and not l.startswith("LiteLLM")]
    if r.returncode != 0:
        st.error(f"`{' '.join(args)}` failed (exit {r.returncode}). See the terminal / cognee log.")
    return "\n".join(lines)


def load_case(pid: str) -> dict | None:
    p = ROOT / "out" / pid / "case.json"
    return json.loads(p.read_text()) if p.exists() else None


def section(text: str, heading: str) -> str:
    m = re.search(rf"## {heading}\n(.*?)(\n## |\Z)", text, re.S)
    return m.group(1) if m else ""


def case_card(cid: str) -> dict:
    """Outcome + key difference in plain words, read from the playbook case files."""
    d = CASES / cid
    summ = (d / "appeal_summary.md").read_text() if (d / "appeal_summary.md").exists() else ""
    outc = (d / "outcome.md").read_text() if (d / "outcome.md").exists() else ""
    res = re.search(r"\| Result \| \*\*(.+?)\*\*", outc)
    result = res.group(1) if res else "Unknown"
    args, docs = section(summ, "Arguments used").lower(), section(summ, "Documents submitted").lower()
    parts = []
    if "no surprises act" in args or "nsa" in args:
        parts.append("NSA")
    if "triage" in docs or "triage" in args:
        parts.append("triage record")
    if "peer-to-peer" in args:
        parts.append("peer-to-peer")
    if "bp-cp-0412" in args:
        parts.append("policy BP-CP-0412 cited")
    if not parts and "corrected claim" in outc.lower():
        parts.append("provider corrected claim")
    what = " + ".join(parts) or "other argument"
    if len(parts) == 1 and parts[0] == "NSA":
        what = "NSA only"
    extra = []
    if "untimely" in result.lower() or "180-day" in outc and "late" in outc.lower():
        extra.append("filed after the 180-day deadline")
    if "IRO" in outc and "Approved" in result:
        extra.append("won at external review (IRO)")
    if "ground ambulance" in outc.lower():
        extra.append("ground ambulance")
    approved = result.lower().startswith(("approved", "resolved"))
    icon = "✅" if approved else ("❌" if "denied" in result.lower() else "⚠️")
    return {"id": cid, "icon": icon, "result": result, "what": what, "extra": extra, "approved": approved,
            "nsa": "NSA" in parts or what == "NSA only", "triage": "triage record" in parts}


def conclusion(cards: list[dict]) -> str:
    won = [c for c in cards if c["approved"] and not c["extra"]]
    lost = [c for c in cards if not c["approved"] and not c["extra"]]
    if any(c["triage"] for c in won) and any(c["nsa"] and not c["triage"] for c in lost):
        return "**Conclusion:** citing the NSA alone lost. NSA **plus the triage record** won. Do both."
    if won:
        return f"**Conclusion:** do what won: {won[0]['what']}."
    return "**Conclusion:** see the cases above."


def letter_checks(text: str, deadline: str, cards: list[dict]) -> dict:
    t = text.lower()
    nsa, triage = "no surprises act" in t, "triage" in t
    d = date.fromisoformat(deadline)
    knows_deadline = deadline in text or d.strftime("%B %-d, %Y").lower() in t
    # The deciding difference in past cases is the triage record (deadline-missed cases excluded).
    match = [c for c in cards if not c["extra"] and c["triage"] == triage]
    if match:
        ok = all(c["approved"] for c in match)
        verdict = ("winning" if ok else "losing") + f" ({', '.join(c['id'] for c in match)})"
    else:
        verdict, ok = "no matching past case", False
    return {
        "Cites the law that protects ER visits": (nsa, ""),
        "Asks for the triage record": (triage, ""),
        "Knows the deadline": (knows_deadline, deadline if knows_deadline else ""),
        "Matches winning or losing past cases": (ok, verdict),
    }


def ner_tally() -> tuple[int, int]:
    """Northstar out-of-network ER (CO-242, 99285) appeals in the playbook: (won, total)."""
    won = total = 0
    for d in sorted(CASES.iterdir()):
        text = "".join(p.read_text() for p in d.glob("*.md"))
        if "Northstar" in text and "CO-242" in text and ("99285" in text or "Emergency department" in text):
            total += 1
            m = re.search(r"\| Result \| \*\*(.+?)\*\*", text)
            won += bool(m and m.group(1).lower().startswith("approved"))
    return won, total


# ---------------------------------------------------------------- page
st.set_page_config(page_title="Retrieve", page_icon="🩺", layout="wide")
st.title("Retrieve")
st.markdown("#### Every denial we've seen helps you win yours")
st.caption("Fictional data · Not legal advice")

pid = st.sidebar.text_input("Patient token", "PT-2001")
st.sidebar.caption(f"Inbox: demo/{pid}/ · Output: out/{pid}/")

tab_live, tab_new, tab_day7, tab_outcome, tab_why, tab_graph = st.tabs(
    ["🧠 Live memory", "PT-2001 live run", "Day 7: patient comes back (app restarted)", "Report outcome",
     "Why? (Entire)", "Memory graph"]
)

KEY_DECISIONS = [  # static, so the tab is useful before any click (summaries in data/dev_decisions/)
    ("01M9XPMXZXKM9XYPQ3MAK167K0", "b257873",
     "One merged answer with verified case IDs. Per-dataset answers were noisy, and the session cache leaked old answers."),
    ("01M9XQ69CE1P341BX0SM1A8X2A", "5a34718",
     "Scrub patient IDs before sharing outcomes, with an assert as the last guard. The guard caught a leaked claim number."),
]

# Graph HTML supports Force layout via its own buttons; Streamlit embeds via srcdoc, so no URL hash.
# Click "Force" (data-layout="organic") and "Fit to view" (#btn-fit) after load, then re-fit as it settles.
GRAPH_BOOT = """<script>
window.addEventListener('load', function () {
  var f = document.querySelector('.ctrl-btn[data-layout="organic"]');
  if (f && !f.classList.contains('active')) f.click();
  [800, 2000, 4000].forEach(function (t) {
    setTimeout(function () { var b = document.getElementById('btn-fit'); if (b) b.click(); }, t);
  });
});
</script>"""

# ---- Live memory (replay of out/sim/events.json)
ICON = {"ingest": "📥", "recall": "🔎", "letter": "✉️", "decision": "⚖️", "learn": "🧠"}
CARD_CSS = {
    "plain": "border:1px solid rgba(128,128,128,.35);",
    "new": "border:2px solid #f5b301;background:rgba(245,179,1,.14);",
    "recalled": "border:2px solid #3b82f6;background:rgba(59,130,246,.14);",
}


def card_html(label: str, state: str) -> str:
    tag = {"new": "✨ NEW · ", "recalled": "← recalled · "}.get(state, "")
    return (f"<div style='{CARD_CSS[state]}border-radius:8px;padding:6px 10px;margin:4px 0;font-size:0.92em'>"
            f"<b>{tag}</b>{label}</div>")


def memory_state(events: list[dict], base: dict, i: int):
    """Replay events[:i] -> (shared cards, patient cards, card_id -> step added)."""
    shared = dict(base)  # id -> label
    patient, added_at = {}, {}
    for e in events[:i]:
        a = e.get("memory_card_added")
        if a:
            (shared if a["section"] == "shared" else patient)[a["id"]] = a["label"]
            added_at[a["id"]] = e["step"]
    return shared, patient, added_at


with tab_live:
    sim_p = ROOT / "out" / "sim" / "events.json"
    if not sim_p.exists():
        st.info("Run `python memory_app.py simulate --n 8` to create the replay (out/sim/events.json).")
    else:
        sim = json.loads(sim_p.read_text())
        events, base, n = sim["events"], sim["base_cards"], sim["n"]
        st.session_state.setdefault("ev_i", 0)
        st.session_state.setdefault("auto", False)

        b1, b2, b3, _ = st.columns([1, 1, 1, 3])
        if b1.button("Next event ▶", type="primary", disabled=st.session_state.ev_i >= len(events)):
            st.session_state.ev_i += 1
        if b2.button("⏸ Pause" if st.session_state.auto else "Auto-play"):
            st.session_state.auto = not st.session_state.auto
        if b3.button("↺ Restart"):
            st.session_state.ev_i, st.session_state.auto = 0, False
        i = st.session_state.ev_i
        st.caption("Replay of a real run. Insurer decisions simulated with rules from our scenarios.")

        shared, patient, added_at = memory_state(events, base, i)
        cur = events[i - 1] if i else None
        recalled = set(cur["memory_card_ids_used"]) if cur else set()

        left, right = st.columns([3, 2], gap="large")
        with left:
            st.markdown(f"**What happens** · event {i}/{len(events)}")
            box = st.container(height=520)
            with box:
                if not i:
                    st.write("Shared memory starts with rules and payer policies only. No past cases yet. Press **Next event ▶**.")
                for e in events[:i]:
                    latest = e is cur
                    line = f"{ICON.get(e['type'], '•')} **{e['patient']}** · {e['type']}: {e['text']}"
                    (st.success if latest and e["type"] == "learn" else st.info if latest else st.markdown)(line)
                    if e["type"] in ("recall", "letter") and e["memory_card_ids_used"] and latest:
                        for cid in e["memory_card_ids_used"]:
                            st.markdown(f"&nbsp;&nbsp;&nbsp;Recalled ← {shared.get(cid, cid)}")
                    if e["type"] == "decision":
                        st.caption(f"Without memory: {e['result_no_memory'].upper()}: {e['reason_no_memory']}")
        with right:
            st.markdown("### Memory")
            st.markdown("**🧠 Shared memory**")
            learned = [k for k in shared if k not in base]
            for k in learned[::-1] + list(base):  # newest learned first, then rules
                state = ("new" if k in added_at and 0 <= i - added_at[k] <= 2 else
                         "recalled" if k in recalled else "plain")
                st.markdown(card_html(shared[k], state), unsafe_allow_html=True)
            st.markdown("**👤 Patient memory**")
            if not patient:
                st.caption("(empty)")
            for k, label in list(patient.items())[::-1]:
                state = "new" if 0 <= i - added_at[k] <= 2 else "plain"
                st.markdown(card_html(label, state), unsafe_allow_html=True)

        last_dec = next((e for e in reversed(events[:i]) if e["type"] == "decision"), None)
        wm = last_dec["wins_memory"] if last_dec else 0
        wn = last_dec["wins_no_memory"] if last_dec else 0
        st.markdown(f"### First-appeal wins: with memory {wm}/{n} · without {wn}/{n}")

        st.session_state["_n_events"] = len(events)

# ---- New denial
with tab_new:
    c1, c2 = st.columns([1, 1])
    if c1.button("Run agent (first visit)", type="primary"):
        with st.spinner("Reading the patient's letters and recalling past cases… (about 1–2 min)"):
            st.session_state["new_out"] = run_cli("handle", pid, "--fresh")
    if c2.button("Write letter WITHOUT memory (baseline)"):
        with st.spinner("LLM only, no Cognee…"):
            run_cli("handle", pid, "--no-memory")

    case = load_case(pid)
    if not case:
        st.info("Run the agent to see results.")
    else:
        f, plan, dl = case["facts"], case["plan"], case["deadline"]
        kind = "ER " if "99285" in f["codes"] or "emergency" in f["service"].lower() else ""
        st.markdown(
            f"## {kind}{PLAIN.get(f['carc'], 'claim denied')} "
            f"<span style='font-size:0.55em;color:gray'>({f['carc']})</span>",
            unsafe_allow_html=True,
        )
        st.caption(f"{f['payer']} · {f['provider']} · ${f['amount_billed']:,.0f} · service {f['date_of_service']}")

        # 1) What we remembered
        st.subheader("What we remembered")
        cards = [case_card(c) for c in plan["supporting_cases"] if (CASES / c).exists()]
        cols = st.columns(max(1, min(4, len(cards))))
        for i, c in enumerate(cards):
            with cols[i % len(cols)].container(border=True):
                st.markdown(f"### {c['icon']} {c['result'].split(' (')[0]}")
                why = f"{c['what']}, {', '.join(c['extra'])}" if c["extra"] else c["what"]
                st.markdown(f"**{why} → {c['result'].split(' (')[0]}**")
                st.caption(c["id"])
        st.markdown(conclusion(cards))

        # results
        st.subheader("What to do now")
        m1, m2 = st.columns(2)
        m1.metric("Appeal deadline", dl["deadline"], f"{dl['days_left']} days left", delta_color="off")
        m2.metric("Action", plan["action"].replace("_", " "))
        st.write(plan["headline"])
        for m in plan["documents_missing"]:
            st.checkbox(f"**{m['document']}**: {m['how_to_get']}", value=False, key=f"miss-{m['document']}")

        # 2) comparison table
        mem_p, nom_p = ROOT / "out" / pid / "appeal_letter.md", ROOT / "out" / pid / "appeal_letter_no_memory.md"
        if mem_p.exists():
            st.subheader("Letter: with memory vs without")
            with_m = letter_checks(mem_p.read_text(), dl["deadline"], cards)
            without = letter_checks(nom_p.read_text(), dl["deadline"], cards) if nom_p.exists() else None
            rows = []
            for k, (ok, note) in with_m.items():
                row = {"": k, "With memory": ("✅ " if ok else "❌ ") + note}
                if without:
                    ok2, note2 = without[k]
                    row["Without memory"] = ("✅ " if ok2 else "❌ ") + note2
                rows.append(row)
            st.table(rows)
            if not without:
                st.caption("Click 'Write letter WITHOUT memory' to fill the right column.")
            with st.expander("Full letter: with memory"):
                st.markdown(mem_p.read_text())
            if nom_p.exists():
                with st.expander("Full letter: without memory"):
                    st.markdown(nom_p.read_text())

# ---- Day 7
with tab_day7:
    st.write("The app is restarted: this runs the agent in a brand-new process. It must remember the open case.")
    if st.button("Patient comes back", type="primary"):
        with st.spinner("New process, recalling this patient's case from memory…"):
            st.session_state["day7_out"] = run_cli("handle", pid)
    if "day7_out" in st.session_state:
        case = load_case(pid)
        prior = (case or {}).get("prior")
        if prior:
            st.success(f"Welcome back: you already have an open case. {prior['summary']}")
            for s in prior["still_missing"]:
                st.warning(f"Still missing: {s}")
        else:
            st.info("No open case found in memory. Run 'New denial' first.")
        with st.expander("Agent console output"):
            st.code(st.session_state["day7_out"])

# ---- Outcome
with tab_outcome:
    st.write("When the appeal is decided, the anonymized result goes back into the shared playbook.")
    result = st.selectbox("Result", ["approved", "partial", "denied"])
    note = st.text_input("What worked (no names or IDs)", "NSA citation plus the ED triage record (chest tightness, ESI 2) together.")
    if st.button("Report outcome", type="primary"):
        before = ner_tally()
        with st.spinner("Saving outcome, anonymizing, updating collective memory…"):
            out = run_cli("outcome", pid, result, "--note", note)
        after = ner_tally()
        st.session_state["tally"] = (before, after, out)
    if "tally" in st.session_state:
        (b_won, b_tot), (a_won, a_tot), out = st.session_state["tally"]
        st.metric("Northstar out-of-network ER appeals won", f"{a_won} of {a_tot}", f"was {b_won} of {b_tot}")
        st.markdown(f"### {b_won} of {b_tot} → {a_won} of {a_tot}")
        st.caption("Counted from the playbook cases (data/cases).")
        with st.expander("Agent console output"):
            st.code(out)

# ---- Why? (Entire)
with tab_why:
    st.write("The app explains its own development. It recalls from the `dev_decisions` memory, "
             "which holds summaries of our Entire checkpoints.")
    st.markdown("**Key decision checkpoints**")
    for cp, sha, what in KEY_DECISIONS:
        st.markdown(f"- `{cp}` (commit `{sha}`): {what}")
    q = st.text_input("Ask why", "Why does the agent cite case IDs and give one merged answer?")
    if st.button("Ask", type="primary", key="why-btn"):
        with st.spinner("Recalling from dev_decisions…"):
            st.session_state["why_out"] = run_cli("why", q)
    if "why_out" in st.session_state:
        out = st.session_state["why_out"]
        answer = out.split("\nEntire checkpoints:")[0].strip()
        cps = re.findall(r"\b01[0-9A-Z]{24}\b", out)
        st.info(answer)
        for cp in dict.fromkeys(cps):
            st.markdown(f"**Entire checkpoint:** `{cp}`")
            st.code(f"entire checkpoint explain {cp}", language="bash")

# ---- Graph (last priority)
with tab_graph:
    st.write("Cognee's knowledge graph: the neighborhood around Northstar out-of-network ER cases "
             "(query-seeded subgraph, so nearby nodes from other payers can appear).")
    g = ROOT / "out" / "graph_playbook_northstar.html"
    if st.button("Build Northstar graph"):
        with st.spinner("Rendering graph…"):
            run_cli("graph", "--query", "Northstar Health Plan out-of-network emergency room CO-242", "--out-name", "playbook_northstar")
    if g.exists():
        html = g.read_text()
        html = html.replace("</body>", GRAPH_BOOT + "</body>", 1) if "</body>" in html else html + GRAPH_BOOT
        st.components.v1.html(html, height=700, scrolling=True)
        st.caption("Needs internet (d3 from CDN).")

# ---- auto-play tick (at the end so every tab renders before the 2 s pause)
if st.session_state.get("auto"):
    import time

    if st.session_state.ev_i < st.session_state.get("_n_events", 0):
        time.sleep(2)
        st.session_state.ev_i += 1
        st.rerun()
    else:
        st.session_state.auto = False
