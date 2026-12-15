"""Medical-bill advocate — collective memory layer (Cognee).

Datasets:
    playbook        data/cases/<case_id>/*.md   (patient tokens PT-#### replaced with PATIENT)
    payer_policies  data/payer_policies/*.md
    reference       data/reference/*.md

Usage:
    python memory_app.py remember [--reset] [--only S1,S2] [--cases-only]
    python memory_app.py recall "question"
    python memory_app.py eval [--out eval/last_run.md]
"""

import argparse
import asyncio
import re
from pathlib import Path

from dotenv import find_dotenv, load_dotenv

load_dotenv(find_dotenv(usecwd=True))  # LLM/embedding keys from .env (never printed)

import cognee  # noqa: E402  (import after env is loaded)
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
def answer_text(results) -> str:
    if not results:
        return "(no results)"
    # cognee 1.6 graph_completion entries carry .text + .dataset_name (one answer per dataset)
    return "\n\n".join(
        f"[{getattr(r, 'dataset_name', '?')}] {getattr(r, 'text', None) or getattr(r, 'answer', None) or r}"
        for r in results
    )


async def recall(question: str) -> str:
    return answer_text(await cognee.recall(question, datasets=ALL_DATASETS))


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

    args = parser.parse_args()
    if args.command == "remember":
        only = set(args.only.split(",")) if args.only else None
        asyncio.run(remember(args.reset, only, args.cases_only))
    elif args.command == "recall":
        print(asyncio.run(recall(args.question)))
    else:
        asyncio.run(run_eval(args.out))


if __name__ == "__main__":
    main()
