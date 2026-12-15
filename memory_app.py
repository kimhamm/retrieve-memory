"""Medical-bill advocate — collective memory layer (Cognee).

Datasets:
    playbook        data/cases/<case_id>/*.md   (patient tokens PT-#### replaced with PATIENT)
    payer_policies  data/payer_policies/*.md
    reference       data/reference/*.md

Usage:
    python memory_app.py remember [--reset] [--only S1,S2] [--cases-only]
    python memory_app.py recall "question"
    python memory_app.py eval [--out eval/last_run.md]
    python memory_app.py handle PT-2001 [--no-memory]
    python memory_app.py outcome PT-2001 approved --note "..."
"""

import argparse
import asyncio
import os
import re
from pathlib import Path

from dotenv import find_dotenv, load_dotenv
from pydantic import BaseModel, Field

load_dotenv(find_dotenv(usecwd=True))  # LLM/embedding keys from .env (never printed)
# Session memory replays earlier Q&A as "Previous conversation" inside the retrieval
# context, so old answers leak into new ones. Answers must come from the graph only.
os.environ.setdefault("CACHING", "false")
os.environ.setdefault("LOG_LEVEL", "ERROR")  # keep the patient-facing CLI readable (log file still written)

import cognee  # noqa: E402  (import after env is loaded)
from cognee.infrastructure.llm.LLMGateway import LLMGateway  # noqa: E402
from cognee.tasks.ingestion.data_item import DataItem  # noqa: E402

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
QUESTIONS = ROOT / "eval" / "questions.md"

# Keep Cognee's DBs inside the project (gitignored) so memory survives restarts here.
cognee.config.system_root_directory(str(ROOT / ".cognee_system"))
cognee.config.data_root_directory(str(ROOT / ".data_storage"))

PLAYBOOK, POLICIES, REFERENCE = "playbook", "payer_policies", "reference"
ALL_DATASETS = [PLAYBOOK, POLICIES, REFERENCE]
PATIENT_TOKEN = re.compile(r"\bPT-\d{4}\b")


# ---------------------------------------------------------------- loading
def scenario_map() -> dict[str, str]:
    """case_id -> scenario, parsed from the case table in data/SCENARIOS.md."""
    rows = re.findall(r"^\| (CASE-[\w-]+) \| (S\d+) \|", (DATA / "SCENARIOS.md").read_text(), re.M)
    return dict(rows)


def case_documents(only: set[str] | None) -> list[DataItem]:
    """One document per case: all its files concatenated, patient tokens scrubbed."""
    scen = scenario_map()
    docs = []
    for case_dir in sorted((DATA / "cases").iterdir()):
        if not case_dir.is_dir() or (only and scen.get(case_dir.name) not in only):
            continue
        parts = [f"# Past case {case_dir.name}"]
        for f in sorted(case_dir.glob("*.md")):
            parts.append(f"\n<!-- file: cases/{case_dir.name}/{f.name} -->\n{f.read_text()}")
        text = PATIENT_TOKEN.sub("PATIENT", "\n".join(parts))
        docs.append(DataItem(data=text, label=case_dir.name))
    return docs


def folder_documents(folder: str) -> list[DataItem]:
    return [
        DataItem(data=f"<!-- file: {folder}/{f.name} -->\n{f.read_text()}", label=f.stem)
        for f in sorted((DATA / folder).glob("*.md"))
    ]


async def remember(reset: bool, only: set[str] | None, cases_only: bool) -> None:
    if reset:
        print("Resetting Cognee memory...")
        await cognee.prune.prune_data()
        await cognee.prune.prune_system(metadata=True)

    jobs = [(PLAYBOOK, case_documents(only))]
    if not cases_only:
        jobs += [(POLICIES, folder_documents("payer_policies")), (REFERENCE, folder_documents("reference"))]

    for dataset, docs in jobs:
        if not docs:
            print(f"[{dataset}] nothing to load")
            continue
        print(f"[{dataset}] remembering {len(docs)} doc(s): {', '.join(d.label for d in docs)}")
        result = await cognee.remember(docs, dataset_name=dataset)
        print(f"[{dataset}] done: {type(result).__name__}")


# ---------------------------------------------------------------- recall
# Decision: cognee.recall() fans a multi-dataset query out per dataset and returns one
# LLM answer per dataset (ENABLE_BACKEND_ACCESS_CONTROL gives each dataset its own DB).
# That produced 3 answers per question, two of them "context doesn't say" noise, and the
# per-dataset prompt dropped case IDs. So we retrieve CONTEXT ONLY from each dataset and
# make ONE grounded LLM call ourselves, with citations checked against the context.
CASE_ID = re.compile(r"\bCASE-[A-Z]+-[A-Z]+-\d+\b")
SOURCE_FILE = re.compile(r"<!-- file: ([\w./-]+) -->")

SYNTH_PROMPT = """You are a medical-bill advocate. Answer the patient's question in ONE answer
using ONLY the context sections below (collective memory of past cases, payer policies,
reference summaries, and possibly this patient's own case file).
Rules:
- Merge everything into a single, direct answer in plain language (under 180 words).
- If a section is irrelevant, ignore it silently. Never write "the context doesn't say".
- Prefer what past case OUTCOMES show actually won or lost; name the deciding difference.
- supporting_cases: the past case IDs (format CASE-XX-XX-NN) whose outcomes support the answer,
  including a contrasting lost case when it explains what to avoid. Only IDs present in context.
- sources: the file paths shown as <!-- file: ... --> that you relied on.
- Regulation content is a fictional summary, not legal advice."""


class Grounded(BaseModel):
    answer: str
    supporting_cases: list[str] = Field(default_factory=list)
    sources: list[str] = Field(default_factory=list)


async def gather_context(question: str, datasets: list[str]) -> dict[str, str]:
    """Context-only retrieval, one dataset at a time (no per-dataset LLM answer)."""
    out = {}
    for ds in datasets:
        res = await cognee.recall(question, datasets=[ds], only_context=True, auto_route=False)
        text = "\n".join(getattr(r, "text", "") or "" for r in res)
        out[ds] = text.split("Context:", 1)[-1].strip()  # drop cognee's prompt preamble
    return out


async def ask(question: str, datasets: list[str] | None = None, extra: str = "") -> Grounded:
    ctx = await gather_context(question, datasets or ALL_DATASETS)
    body = "\n\n".join(f"=== dataset: {ds} ===\n{text}" for ds, text in ctx.items() if text)
    g = await LLMGateway.acreate_structured_output(
        text_input=f"Question: {question}\n{extra}\n\nContext:\n{body}",
        system_prompt=SYNTH_PROMPT,
        response_model=Grounded,
    )
    # Citation guard: keep only IDs / files that really appear in the retrieved context.
    seen_ids, seen_files = set(CASE_ID.findall(body)), set(SOURCE_FILE.findall(body))
    g.supporting_cases = sorted({c for c in g.supporting_cases if c in seen_ids})
    g.sources = sorted({s for s in g.sources if s in seen_files})
    return g


def render(g: Grounded) -> str:
    return (
        f"{g.answer}\n\nSupporting cases: {', '.join(g.supporting_cases) or 'none'}\n"
        f"Sources: {', '.join(g.sources) or 'none'}"
    )


async def recall(question: str) -> str:
    return render(await ask(question))


def load_questions() -> list[dict]:
    """Parse eval/questions.md blocks: '## S1 ...', '**Q:** ...', '**Expected:** ...'."""
    blocks = re.split(r"^## ", QUESTIONS.read_text(), flags=re.M)[1:]
    out = []
    for b in blocks:
        q = re.search(r"\*\*Q:\*\*\s*(.+)", b)
        e = re.search(r"\*\*Expected:\*\*\s*(.+)", b)
        if q:
            out.append({"id": b.split()[0], "q": q.group(1).strip(), "expected": e.group(1).strip() if e else ""})
    return out


async def run_eval(out: Path | None) -> None:
    lines = ["# Eval run (fresh process)\n"]
    for item in load_questions():
        ans = await recall(item["q"])
        block = (
            f"## {item['id']}\n**Q:** {item['q']}\n\n**Expected:** {item['expected']}\n\n"
            f"**Answer:**\n\n{ans}\n"
        )
        print(block, flush=True)
        lines.append(block)
    if out:
        out.write_text("\n".join(lines))
        print(f"Saved to {out}")


# ---------------------------------------------------------------- CLI
def main() -> None:
    parser = argparse.ArgumentParser(description="Medical-bill advocate collective memory (Cognee)")
    sub = parser.add_subparsers(dest="command", required=True)

    p_rem = sub.add_parser("remember", help="load data/ into playbook / payer_policies / reference")
    p_rem.add_argument("--reset", action="store_true", help="wipe Cognee memory first")
    p_rem.add_argument("--only", help="comma-separated scenarios to load from cases, e.g. S1,S2")
    p_rem.add_argument("--cases-only", action="store_true", help="load only playbook cases")

    p_rec = sub.add_parser("recall", help="ask the collective memory")
    p_rec.add_argument("question")

    p_eval = sub.add_parser("eval", help="run recall for every question in eval/questions.md")
    p_eval.add_argument("--out", type=Path, help="also write results to this markdown file")

    p_handle = sub.add_parser("handle", help="agent: handle a patient's new denial from demo/<PT>/")
    p_handle.add_argument("patient")
    p_handle.add_argument("--no-memory", action="store_true", help="baseline: LLM only, no Cognee")
    p_handle.add_argument("--fresh", action="store_true", help="demo: empty this patient's dataset first")

    p_out = sub.add_parser("outcome", help="record a case outcome and feed it back to collective memory")
    p_out.add_argument("patient")
    p_out.add_argument("result", choices=["approved", "partial", "denied"])
    p_out.add_argument("--note", required=True, help="what worked / why (no patient identifiers)")

    args = parser.parse_args()
    if args.command in ("handle", "outcome"):
        import agent  # local import: agent.py imports this module

        if args.command == "handle":
            asyncio.run(agent.handle_no_memory(args.patient) if args.no_memory else agent.handle(args.patient, args.fresh))
        else:
            asyncio.run(agent.outcome(args.patient, args.result, args.note))
    elif args.command == "remember":
        only = set(args.only.split(",")) if args.only else None
        asyncio.run(remember(args.reset, only, args.cases_only))
    elif args.command == "recall":
        print(asyncio.run(recall(args.question)))
    else:
        asyncio.run(run_eval(args.out))


if __name__ == "__main__":
    main()
