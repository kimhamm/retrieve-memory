# Dev decision: one merged answer with verified case citations
<!-- Source: Entire checkpoint 01M9XPMXZXKM9XYPQ3MAK167K0, commit b257873. Summary only (no transcript). -->

| Field | Value |
|---|---|
| Entire checkpoint | 01M9XPMXZXKM9XYPQ3MAK167K0 |
| Commit | b257873 "Merge recall into one grounded answer with verified case citations" |
| Date | 2026-12-15 |
| Files changed | memory_app.py, eval/last_run.md |

## What we tried
The first version called `cognee.recall(question, datasets=[playbook, payer_policies, reference])`
and printed whatever came back. We ran 7 patient-voice eval questions (one per scenario).

## What went wrong
1. **One answer per dataset.** Cognee's recall fans a multi-dataset query out to each dataset
   separately (with backend access control on, each dataset has its own database) and returns one
   LLM answer per dataset. Every question produced 3 answers.
2. **"Context doesn't say" noise.** Datasets that had nothing relevant (e.g. payer_policies for a
   Northstar question) still answered, saying the context did not cover it.
3. **No case IDs.** The per-dataset answer prompt summarized briefly and dropped the past case IDs,
   so patients could not see which past cases supported the advice.
4. **Session-cache contamination.** With session memory (CACHING) on, earlier eval Q&A was replayed
   as "Previous conversation" inside the retrieval context, so old answers leaked into new ones.
   Eval results were partly measuring the cache, not the knowledge graph.

## What we changed
- Disabled session caching (CACHING=false) so answers come from the graph only.
- Retrieve **context only** (`only_context=True`) from each dataset, then make **one** LLM call
  (structured output) that returns: answer, supporting_cases, sources.
- The prompt forbids "the context doesn't say" and asks for the past outcomes that decided the case,
  including a contrasting lost case.
- **Citation guard:** keep only case IDs and source file paths that literally appear in the retrieved
  context, so the model cannot invent a supporting case.

## Alternatives considered
- `include_references=True`: gives evidence chunks with case IDs, but answers are still per dataset.
- A custom `system_prompt` alone: would add citations but still not merge the datasets.

## Why
A patient needs one clear instruction plus proof ("these past cases won this way"), not three partial
answers. Grounded citations make the advice checkable and make the collective memory visibly load-bearing.

## Result
Eval: 7/7 scenarios answered with one merged answer, each with supporting case IDs and sources.
