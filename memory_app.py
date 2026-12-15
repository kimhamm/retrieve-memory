"""Medical-bill advocate memory layer (Cognee).

Usage:
    python memory_app.py remember            # ingest every file in data/ into the "claims" dataset
    python memory_app.py recall "question"   # ask the "claims" memory a question
"""

import argparse
import asyncio
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()  # loads LLM/embedding keys from .env (never printed)

import cognee  # noqa: E402  (import after env is loaded)

DATASET = "claims"
DATA_DIR = Path(__file__).parent / "data"


def data_files() -> list[str]:
    return sorted(
        str(p.resolve())
        for p in DATA_DIR.iterdir()
        if p.is_file() and not p.name.startswith(".")
    )


async def remember() -> None:
    files = data_files()
    if not files:
        print(f"No files in {DATA_DIR}/ — add bills/EOBs (fake data only) first.")
        return
    print(f"Remembering {len(files)} file(s) into dataset '{DATASET}'...")
    result = await cognee.remember(files, dataset_name=DATASET)
    print(result)


async def recall(question: str) -> None:
    results = await cognee.recall(question, datasets=[DATASET])
    if not results:
        print("(no results)")
        return
    for entry in results:
        print(getattr(entry, "answer", None) or entry)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("remember", help="ingest files from data/ into Cognee")
    p_recall = sub.add_parser("recall", help="query the claims memory")
    p_recall.add_argument("question")
    args = parser.parse_args()

    if args.command == "remember":
        asyncio.run(remember())
    else:
        asyncio.run(recall(args.question))


if __name__ == "__main__":
    main()
