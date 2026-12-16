# retrieve-memory — Medical-Bill Advocate Agent
Agentic AI Hackathon 2.0 (SF, 2026-12-15) · **Track 7: Healthcare admin** · memory: [Cognee](https://docs.cognee.ai/)

> **All payers, providers, patients and cases are fictional. Regulation text is a fictional summary, not legal advice.**

## Run the judge demo

**Run it:** `streamlit run app.py` → press **Run demo**. Restart Streamlit after pulling new code.

From the extracted project directory, use Python 3.14 and a fresh virtual environment. The walkthrough needs only Streamlit and the included fictional files. No model credentials are required.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-demo.txt
.venv/bin/python -m streamlit run app.py --server.address localhost
```

Open [English](http://localhost:8501/) or [한국어](http://localhost:8501/?lang=ko) and select **Run demo**. Allow about 90 seconds. Watch for the six rules that move into shared memory after the first approval. The second appeal needs one patient interaction. [Project overview](SUBMISSION.md)

The two-claim walkthrough uses scripted events and a saved agent letter. The chart illustrates a possible patient reaction. The eight-patient figures come from a separate simulation. **Graph DB** opens the bundled Northstar snapshot in `assets/northstar.html` and needs internet access for D3. If you rebuild the graph in Live controls, the local export takes priority. The live controls below the demo require the separate setup at the end of this file.

## Problem & users
Denied claims (out-of-network ER, missing prior auth, "not medically necessary") are usually appealable, but patients only learn what wins after losing.
The agent combines **collective memory** of past case outcomes with **my-case memory** to write the first appeal so it's built to win, or to tell the patient not to appeal.
**Users:** patients and the family members who handle claims for them. Early users are free. Sharing an anonymized outcome is opt-in, and each shared outcome strengthens the memory for the next user.

## Data sources & Cognee datasets
| Dataset | Source | Contents |
|---|---|---|
| `playbook` | `data/cases/` (13 seeded + live) | EOB, denial letter, appeal summary, outcome, call notes. Patient tokens → `PATIENT` |
| `payer_policies` | `data/payer_policies/` | Bluepeak prior-auth bulletin 2026-07, clinical policy BP-CP-0412 |
| `reference` | `data/reference/` | No Surprises Act summary, appeal rules (180 days → IRO), CARC codes |
| `patient_<id>` | `demo/<id>/` inbox + agent status | That patient's own EOB, letters, decisions, missing docs, outcome |
| `dev_decisions` | `data/dev_decisions/` | Summaries of Entire decision checkpoints (how the app was built). Used only by `why`, never in patient answers |

Real codes, fictional data: CARC CO-242/197/50/18/29, CPT 99285, 70553, HCPCS A0427. Seven scenarios are mapped in `data/SCENARIOS.md`.

## How the agent uses memory at runtime
1. **`handle PT-2001`** ingests the inbox into `patient_PT-2001`. It extracts the facts and computes the deadline in code (notice 2026-09-30 + 180 days = **2027-03-29, 104 days left**).
2. **Recall:** retrieves context from the patient's own dataset and the 3 collective datasets, then makes one grounded LLM call. That call returns the action, winning arguments, missing documents and pitfalls. Cited case IDs are checked against the retrieved context.
3. **Output:** `out/PT-2001/appeal_letter.md` and `checklist.md`, both with `Supporting cases: CASE-NS-ER-01, CASE-NS-ER-02, CASE-NS-ER-03`. The checklist flags **"request the triage record from Valley Crest"** because winning cases had one and the patient doesn't.
4. **Restart:** a 2nd run in a new process prints *"You already have an open case … still missing: Valley Crest ED triage record; itemized bill"*. This comes from Cognee memory, not local files.
5. **`outcome PT-2001 approved`** saves the outcome to the patient's dataset. It also adds an **anonymized** `CASE-NS-LIVE-01` to `playbook` and runs `cognee.improve`. The next user's ER question already cites it (`eval/last_run.md`, S1).

## Live memory (simulation)
`simulate --n 8` starts the shared memory with **rules and payer policies only, no past cases**. Then 8 fictional patients (PT-3001..3008) arrive in a fixed order. For each one: handle → **simulated insurer** → the anonymized outcome is added to `playbook`. The same 8 are also run without memory. It uses its own Cognee state (`.sim_state/`), so the PT-2001 demo memory is untouched. The ordered event log is in `out/sim/events.json`. The UI reads its aggregate win counts. Insurer rules come from our scenarios: Northstar out-of-network ER needs NSA + triage; Bluepeak after July needs peer-to-peer; CO-50 needs BP-CP-0412; CO-18 only via a corrected claim; NSA does not cover ground ambulance.

## Memory is load-bearing
`handle PT-2001 --no-memory` (LLM only) writes a polite, generic letter. It never names the No Surprises Act, lists the ED records only as "if available", and has no deadline. That matches **CASE-NS-ER-03**: NSA alone was denied for *"insufficient evidence of emergency."* The memory version cites the NSA and the prudent-layperson standard, requires the triage record, and states the deadline. Compare `out/PT-2001/appeal_letter.md` with `appeal_letter_no_memory.md`.
Eval: 7/7 scenarios answered correctly, each with cited cases (`eval/questions.md` → `eval/last_run.md`, run in a fresh process).

## How we used Entire
The key **decision checkpoint is `01M9XPMXZXKM9XYPQ3MAK167K0`** (commit `b257873`). The first eval showed that `cognee.recall()` returns **one answer per dataset**: three answers per question, "context doesn't say" noise, and no case IDs. We also found **session-cache contamination**: earlier Q&A was replayed as "Previous conversation" inside the retrieval context. Decision: disable the session cache, retrieve context only, make **one merged LLM answer**, and keep only citations that appear in the retrieved context. Run `entire checkpoint explain 01M9XPMXZXKM9XYPQ3MAK167K0` to see the reasoning.
**Entire → Cognee:** decision summaries (no raw transcript) are loaded into `dev_decisions`, so the app can explain itself. Example: `why "Why does the agent cite case IDs and give one merged answer?"` returns the decision and cites checkpoint `01M9XPMXZXKM9XYPQ3MAK167K0`.

## Bonus criteria implemented
Project notes from 2026-12-15:
- **Persistence across restarts:** eval runs in a fresh process, and the 2nd `handle` recognizes the open case.
- **Feedback loop:** outcome → anonymized case → `playbook` + `cognee.improve` → the next user's answer cites `CASE-NS-LIVE-01`.
- **App explains its own development (Entire → Cognee):** `why` answers from the `dev_decisions` dataset only.
- **Visible memory:** `graph` exports Cognee's interactive graph view of a dataset to HTML.
- **Privacy:** per-patient datasets, plus `scrub()` and `assert_anonymous()` before every collective write. The guard did block a claim number in testing. `.env` is gitignored and never read by us.
- **Grounding and evaluation:** citations checked against retrieved context, a memory vs no-memory baseline, and a 7-scenario eval set.
- **Security scan:** Snyk dependency scan and Snyk Code scan (0 code issues). Results are in the Security section.

## Security
**Scanned (2026-12-15, Snyk CLI 1.1309.1):**
- `snyk test --file=requirements.txt`: 168 dependencies tested, **17 issues**, all transitive via `cognee==1.6.13`. That's 2 critical and 1 high in `orjson 3.13.0`, 3 high in `litellm 1.113.5`, 1 high in `httpx 0.29.0`, plus 9 medium and 1 low.
  - This historical scan covers the full agent dependencies. Review the findings before deploying. Run the walkthrough locally with fictional data only.
- `snyk code test` (static analysis): **0 issues**. It analyzed our 2 Python source files (`memory_app.py`, `agent.py`). `.snyk` excludes `.env`, `.venv/`, `.cognee_system/`, `.data_storage/`, `out/`, `.claude/` and `__pycache__/`, so those are never uploaded.

**Privacy measures in the code:**
- No patient tokens in shared memory. Collective datasets receive only anonymized text: `PT-####` → `PATIENT`, and claim numbers and member IDs are scrubbed.
- `scrub()` runs first, then `assert_anonymous()` refuses any remaining identifier. In testing it blocked a real leak attempt, where LLM output echoed a claim number.
- Each patient has their own `patient_<id>` dataset, and a query only touches its own dataset (`datasets_for()`).
- `.env` (LLM keys) is gitignored and never read or printed by us. Raw graph exports in `out/` are gitignored because they contain local paths. The bundled snapshot uses relative document references.
- Entire checkpoint transcripts were scanned for secrets before pushing: no API keys or `.env` contents found.

## Known limitations
- **Patient isolation is enforced in our code** (`datasets_for()`). All datasets belong to one Cognee user. Next step: one Cognee user per patient with dataset permissions.
- **Feedback goes through new `playbook` cases**, not Cognee's `add_feedback()` session ratings, which need `CACHING=true`. We turned that off because of the contamination above.
- Small synthetic corpus. The LLM drafts letters, and a person must review them.

## Optional live agent setup

Use a separate environment with Cognee-compatible LLM and embedding credentials in a local `.env`. Live commands may incur model charges and update local memory and output files. Use a fresh project copy to preserve the included examples.

```bash
python3 -m venv .venv
PY=.venv/bin/python
$PY -m pip install -r requirements.txt
$PY memory_app.py remember              # load playbook / payer_policies / reference
$PY memory_app.py eval --out eval/last_run.md    # 7 scenario questions
$PY memory_app.py handle PT-2001 --fresh         # 1st visit -> out/PT-2001/
$PY memory_app.py handle PT-2001                 # restart: recognizes open case
$PY memory_app.py handle PT-2001 --no-memory     # baseline
$PY memory_app.py outcome PT-2001 approved --note "NSA + triage record won"
$PY memory_app.py why "Why does the agent cite case IDs and give one merged answer?"
$PY memory_app.py graph && open out/graph_playbook.html   # graph view (needs internet for d3)
$PY memory_app.py simulate --n 8                          # live-memory run: 8 fictional patients, separate Cognee state
$PY -m streamlit run app.py --server.address localhost
```
