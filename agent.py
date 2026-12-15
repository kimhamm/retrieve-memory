"""Medical-bill advocate agent loop.

    handle PT-2001              ingest demo/PT-2001/ -> my-case memory, recall my-case + collective,
                                decide action, write out/PT-2001/appeal_letter.md + checklist.md
    handle PT-2001 --no-memory  baseline: LLM only, no Cognee -> appeal_letter_no_memory.md
    outcome PT-2001 approved --note "..."
                                save outcome to my-case memory, add ANONYMIZED case to playbook, improve

Isolation rules (enforced in code):
- Each patient has its own dataset "patient_<token>". A patient's recall only ever names
  that one patient dataset + the collective datasets (datasets_for()).
- Anything written to collective datasets passes assert_anonymous() first.
"""

import json
import os
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from memory_app import (
    ALL_DATASETS,
    CASE_ID,
    DATA,
    PLAYBOOK,
    ROOT,
    SOURCE_FILE,
    DataItem,
    LLMGateway,
    cognee,
    gather_context,
)

TODAY = date.fromisoformat(os.environ.get("ADVOCATE_TODAY", "2026-12-15"))
APPEAL_WINDOW_DAYS = 180
INBOX = Path(os.environ.get("ADVOCATE_INBOX", ROOT / "demo"))
OUT = Path(os.environ.get("ADVOCATE_OUT", ROOT / "out"))
CASES_DIR = Path(os.environ.get("ADVOCATE_CASES", DATA / "cases"))  # where anonymized outcomes are written
PATIENT_ID = re.compile(r"^PT-\d{4}$")
PAYER_ABBR = {"Northstar Health Plan": "NS", "Bluepeak Insurance": "BP"}  # matches data/cases naming
# identifiers that must never reach collective memory
IDENTIFIERS = [re.compile(p) for p in (r"\bPT-\d{4}\b", r"patient_PT", r"\b[A-Z]{3}-\d{5}-\d{2}\b", r"\b[A-Z]{2}-\d{2}-\d{6,7}\b")]


# ---------------------------------------------------------------- isolation
def patient_dataset(pid: str) -> str:
    if not PATIENT_ID.match(pid):
        raise ValueError(f"bad patient token: {pid}")
    return f"patient_{pid}"


def datasets_for(pid: str) -> list[str]:
    """The ONLY datasets a patient's query may touch: their own + collective."""
    ds = [patient_dataset(pid), *ALL_DATASETS]
    assert [d for d in ds if d.startswith("patient_")] == [patient_dataset(pid)]
    return ds


SCRUB = [(IDENTIFIERS[0], "PATIENT"), (IDENTIFIERS[1], "PATIENT"), (IDENTIFIERS[2], "[member ID]"), (IDENTIFIERS[3], "[claim]")]


def scrub(text: str) -> str:
    """Replace identifiers (LLM-written plan text can echo claim numbers)."""
    for pat, repl in SCRUB:
        text = pat.sub(repl, text)
    return text


def assert_anonymous(text: str) -> None:
    for pat in IDENTIFIERS:
        if m := pat.search(text):
            raise ValueError(f"refusing to write identifier {m.group(0)!r} to collective memory")


# ---------------------------------------------------------------- models
class DenialFacts(BaseModel):
    payer: str
    provider: str
    provider_network: str = Field(description="in-network / out-of-network")
    service: str
    codes: list[str] = Field(description="CPT/HCPCS codes")
    carc: str = Field(description="denial reason code, e.g. CO-242")
    claim_number: str
    member_id: str = Field(default="", description="member ID as printed, if any")
    date_of_service: str = Field(description="YYYY-MM-DD")
    denial_notice_date: str = Field(description="YYYY-MM-DD, date printed on the denial notice")
    amount_billed: float
    documents_patient_has: list[str] = Field(description="documents present in the patient's files")
    patient_story: str = Field(description="what the patient says happened, if anything")


class Missing(BaseModel):
    document: str
    how_to_get: str


class Plan(BaseModel):
    action: Literal[
        "internal_appeal",
        "external_review",
        "ask_provider_corrected_claim",
        "appeal_without_nsa",
        "deadline_passed_request_good_cause",
    ]
    headline: str = Field(description="one sentence for the patient")
    arguments: list[str] = Field(description="arguments that won in similar past cases")
    documents_have: list[str]
    documents_missing: list[Missing]
    pitfalls: list[str] = Field(description="what made similar cases lose")
    supporting_cases: list[str]
    sources: list[str]


class PriorStatus(BaseModel):
    summary: str
    still_missing: list[str]


PLAN_PROMPT = """You are a medical-bill advocate deciding the patient's next step for a NEW denial.
You get: the patient's own case file (my-case memory) and the collective memory of past cases,
payer policies and reference summaries (fictional summaries, not legal advice).
Decide using what past case OUTCOMES show:
- choose the action that won in the most similar past cases; if the denial code is a billing
  error (e.g. CO-18) choose ask_provider_corrected_claim; if NSA does not apply (ground
  ambulance) choose appeal_without_nsa; if the deadline has passed choose
  deadline_passed_request_good_cause.
- arguments: the exact package that won (not generic advice).
- documents_missing: every document the winning cases had that this patient's files do NOT
  contain, with how to get it (e.g. request the triage record from the hospital). Do not list
  the appeal letter itself (the agent drafts it).
- pitfalls: what made similar cases lose.
- supporting_cases: past case IDs (CASE-XX-XX-NN) from context backing the decision, including
  the contrasting lost case. sources: <!-- file: ... --> paths you relied on."""

LETTER_PROMPT = """Write a first-level internal appeal letter in Markdown that the patient can edit and send.
Use the facts and the decided plan. Formal, concise, persuasive. Include: header with [Your name],
[Address], member ID and claim number from the facts, date, payer appeals address, RE line,
request, facts of the visit, numbered arguments (exactly the plan's winning arguments),
list of enclosures (mark missing ones as "[to be attached]"), closing and signature placeholders.
Do NOT mention internal case IDs or other patients. Do not invent clinical details: use
[bracketed placeholders] for anything not in the facts. No preamble before the letter."""


# ---------------------------------------------------------------- memory helpers
async def patient_labels(pid: str) -> list[str]:
    for d in await cognee.datasets.list_datasets():
        if d.name == patient_dataset(pid):
            return [x.label or x.name for x in await cognee.datasets.list_data(d.id)]
    return []


def deadline_info(f: DenialFacts) -> dict:
    notice = date.fromisoformat(f.denial_notice_date)
    deadline = notice + timedelta(days=APPEAL_WINDOW_DAYS)
    return {"notice_date": str(notice), "deadline": str(deadline), "days_left": (deadline - TODAY).days, "today": str(TODAY)}


def inbox_text(pid: str) -> dict[str, str]:
    folder = INBOX / pid
    return {p.name: p.read_text() for p in sorted(folder.glob("*.md"))}


async def extract_facts(files: dict[str, str]) -> DenialFacts:
    text = "\n\n".join(f"<!-- file: {n} -->\n{t}" for n, t in files.items())
    return await LLMGateway.acreate_structured_output(
        text_input=text,
        system_prompt="Extract the denial facts from these patient documents. Use only what is written.",
        response_model=DenialFacts,
    )


def guard_citations(plan: Plan, context: str) -> Plan:
    ids, files = set(CASE_ID.findall(context)), set(SOURCE_FILE.findall(context))
    plan.supporting_cases = sorted({c for c in plan.supporting_cases if c in ids})
    plan.sources = sorted({s for s in plan.sources if s in files})
    return plan


# ---------------------------------------------------------------- handle
async def reset_patient(pid: str) -> None:
    for d in await cognee.datasets.list_datasets():
        if d.name == patient_dataset(pid):
            await cognee.datasets.empty_dataset(d.id)
            print(f"Emptied {d.name} (demo reset)")


async def handle(pid: str, fresh: bool = False) -> None:
    pds = patient_dataset(pid)
    if fresh:
        await reset_patient(pid)
    files = inbox_text(pid)
    if not files:
        raise SystemExit(f"No inbox files in {INBOX / pid}/")

    # 1) recognise an existing case (from Cognee, not local files)
    labels = await patient_labels(pid)
    prior = None
    if any(l.startswith("status:") for l in labels):
        pctx = (await gather_context("Current case status, decided action, documents still missing, documents submitted", [pds]))[pds]
        prior = await LLMGateway.acreate_structured_output(
            text_input=pctx,
            system_prompt="Summarize this patient's open case from their case file: latest decided action, "
            "deadline, what was submitted, and documents still missing. Use only the context.",
            response_model=PriorStatus,
        )
        print(f"\n▶ You already have an open case. {prior.summary}")
        if prior.still_missing:
            print(f"  Still missing (from last time): {'; '.join(prior.still_missing)}")

    # 2) ingest new inbox files into my-case memory only
    new = [n for n in files if f"inbox:{n}" not in labels]
    if new:
        print(f"Ingesting {len(new)} new file(s) into {pds}: {', '.join(new)}")
        await cognee.remember(
            [DataItem(data=f"<!-- file: {pid}/{n} -->\n{files[n]}", label=f"inbox:{n}") for n in new],
            dataset_name=pds,
        )
    else:
        print(f"No new files in inbox; {pds} already has them.")

    # 3) facts + deadline (computed, not guessed)
    facts = await extract_facts(files)
    dl = deadline_info(facts)

    # 4) recall: my-case + collective (query carries no patient identifiers)
    query = (
        f"{facts.payer} denied an {facts.provider_network} {facts.service} "
        f"({', '.join(facts.codes)}) at {facts.provider} with {facts.carc}. What wins the first appeal, "
        "which documents are required, and what mistakes lost similar cases?"
    )
    ctx = await gather_context(query, datasets_for(pid))
    body = "\n\n".join(f"=== dataset: {d} ===\n{t}" for d, t in ctx.items() if t)
    plan = await LLMGateway.acreate_structured_output(
        text_input=(
            f"Facts: {facts.model_dump_json()}\nDeadline: {json.dumps(dl)}\n"
            f"Prior status: {prior.model_dump_json() if prior else 'none (new case)'}\n\nContext:\n{body}"
        ),
        system_prompt=PLAN_PROMPT,
        response_model=Plan,
    )
    plan = guard_citations(plan, body)

    # 5) outputs
    out = OUT / pid
    out.mkdir(parents=True, exist_ok=True)
    cases_line = f"Supporting cases: {', '.join(plan.supporting_cases) or 'none'}"
    if plan.action != "ask_provider_corrected_claim":
        letter = await LLMGateway.acreate_structured_output(
            text_input=f"Facts: {facts.model_dump_json()}\nDeadline: {json.dumps(dl)}\nPlan: {plan.model_dump_json()}",
            system_prompt=LETTER_PROMPT,
            response_model=str,
        )
        (out / "appeal_letter.md").write_text(
            f"{letter.strip()}\n\n---\n## Notes for you (remove before sending)\n"
            f"- Draft generated {TODAY}. Fictional demo — not legal advice.\n"
            f"- Appeal deadline: **{dl['deadline']}** ({dl['days_left']} days left).\n"
            f"- {cases_line}\n- Sources: {', '.join(plan.sources) or 'none'}\n"
        )
    (out / "checklist.md").write_text(render_checklist(pid, facts, dl, plan, prior))
    (out / "case.json").write_text(json.dumps({
        "facts": facts.model_dump(), "deadline": dl, "plan": plan.model_dump(),
        "prior": prior.model_dump() if prior else None,  # for the UI's "Day 7" view
    }, indent=2))

    # 6) remember the decision in my-case memory (so a restart recognises the case)
    status = (
        f"# Case status for {pid} — updated {datetime.now().isoformat(timespec='seconds')}\n"
        f"Claim {facts.claim_number}, {facts.payer}, {facts.carc}, {facts.provider}.\n"
        f"Decided action: {plan.action}. Appeal deadline {dl['deadline']} ({dl['days_left']} days left on {TODAY}).\n"
        f"Appeal letter drafted: {'yes, not yet submitted' if plan.action != 'ask_provider_corrected_claim' else 'no'}.\n"
        f"Documents on file: {'; '.join(plan.documents_have)}.\n"
        f"Documents still missing: {'; '.join(m.document for m in plan.documents_missing) or 'none'}.\n"
        f"Submitted to payer so far: nothing.\n"
    )
    await cognee.remember([DataItem(data=status, label=f"status:{datetime.now().isoformat(timespec='seconds')}")], dataset_name=pds)

    # 7) short summary for the patient
    print(f"\n=== {pid}: {plan.headline}")
    print(f"Action: {plan.action} | Deadline {dl['deadline']} ({dl['days_left']} days left)")
    for m in plan.documents_missing:
        print(f"  ☐ Still needed: {m.document} — {m.how_to_get}")
    print(cases_line)
    print(f"Wrote {out}/checklist.md" + ("" if plan.action == "ask_provider_corrected_claim" else f" and {out}/appeal_letter.md"))


def render_checklist(pid, facts, dl, plan, prior) -> str:
    have = "\n".join(f"- [x] {d}" for d in plan.documents_have)
    miss = "\n".join(f"- [ ] **{m.document}** — {m.how_to_get}" for m in plan.documents_missing) or "- (nothing missing)"
    args = "\n".join(f"{i}. {a}" for i, a in enumerate(plan.arguments, 1))
    pits = "\n".join(f"- {p}" for p in plan.pitfalls)
    prior_md = f"\n> Open case found in memory: {prior.summary}\n" if prior else ""
    return f"""# Checklist — {pid} · claim {facts.claim_number}
> Fictional demo — not legal advice.
{prior_md}
**Decision:** {plan.action} — {plan.headline}
**Appeal deadline:** {dl['deadline']} (notice dated {dl['notice_date']} + {APPEAL_WINDOW_DAYS} days) — **{dl['days_left']} days left** as of {dl['today']}

## Still needed before sending
{miss}

## Already have
{have}

## Winning arguments (from past cases)
{args}

## Avoid (why similar cases lost)
{pits}

Supporting cases: {', '.join(plan.supporting_cases) or 'none'}
Sources: {', '.join(plan.sources) or 'none'}
"""


# ---------------------------------------------------------------- baseline
async def handle_no_memory(pid: str) -> None:
    files = inbox_text(pid)
    text = "\n\n".join(files.values())
    letter = await LLMGateway.acreate_structured_output(
        text_input=text,
        system_prompt="Write an appeal letter in Markdown for this insurance denial. No preamble.",
        response_model=str,
    )
    out = OUT / pid
    out.mkdir(parents=True, exist_ok=True)
    (out / "appeal_letter_no_memory.md").write_text(letter.strip() + "\n")
    print(f"Wrote {out}/appeal_letter_no_memory.md (LLM only, no Cognee)")


# ---------------------------------------------------------------- outcome / feedback
async def outcome(pid: str, result: str, note: str) -> None:
    case = json.loads((OUT / pid / "case.json").read_text())
    f, plan = case["facts"], case["plan"]

    # 1) my-case memory: full detail, identifiers allowed (it's the patient's own)
    await cognee.remember(
        [DataItem(data=f"# Outcome for {pid} claim {f['claim_number']} ({TODAY})\nResult: {result}\nWhat worked: {note}\n",
                  label=f"outcome:{TODAY}")],
        dataset_name=patient_dataset(pid),
    )

    # 2) anonymized case -> collective playbook (+ repo copy under data/cases/)
    payer_abbr = PAYER_ABBR.get(f["payer"], "".join(w[0] for w in f["payer"].split()[:2]).upper())
    CASES_DIR.mkdir(parents=True, exist_ok=True)
    n = len(list(CASES_DIR.glob(f"CASE-{payer_abbr}-LIVE-*"))) + 1
    cid = f"CASE-{payer_abbr}-LIVE-{n:02d}"
    month = f["date_of_service"][:7]
    args = "\n".join(f"- {a}" for a in plan["arguments"])
    docs = "\n".join(f"- {d}" for d in plan["documents_have"] + [m["document"] for m in plan["documents_missing"]])
    summary = f"""# Appeal Summary — Case {cid}
> Anonymized from a live user case. FICTIONAL DATA.

| Field | Value |
|---|---|
| Payer | {f['payer']} |
| Provider | {f['provider']} ({f['provider_network']}) |
| Service | {f['service']} ({', '.join(f['codes'])}) |
| Denial code | {f['carc']} |
| Month of service | {month} |
| Appeal level | 1st internal |
| Filed by | PATIENT |

## Arguments used
{args}

## Documents submitted
{docs}
"""
    outcome_md = f"""# Outcome — Case {cid}
> Anonymized from a live user case. FICTIONAL DATA.

| Field | Value |
|---|---|
| Result | **{result.capitalize()}** |
| Decision recorded | {TODAY} |

## Decision reason / what worked
{note}

## Lesson for future cases
Agent-recommended package ({plan['action']}) was followed and the result was {result}. Built from: {', '.join(plan['supporting_cases'])}.
"""
    summary, outcome_md = scrub(summary), scrub(outcome_md)
    for t in (summary, outcome_md):
        assert_anonymous(t)  # last line of defence after scrub()
    d = CASES_DIR / cid
    d.mkdir(parents=True, exist_ok=True)
    (d / "appeal_summary.md").write_text(summary)
    (d / "outcome.md").write_text(outcome_md)
    doc = f"# Past case {cid}\n\n<!-- file: cases/{cid}/appeal_summary.md -->\n{summary}\n<!-- file: cases/{cid}/outcome.md -->\n{outcome_md}"
    assert_anonymous(doc)
    await cognee.remember([DataItem(data=doc, label=cid)], dataset_name=PLAYBOOK)

    # 3) feedback step: refresh the playbook's improve pipeline over the new case
    res = await cognee.improve(PLAYBOOK)
    print(f"Saved outcome to {patient_dataset(pid)}; added anonymized {cid} to {PLAYBOOK}; improve: {type(res).__name__}")
    return cid
