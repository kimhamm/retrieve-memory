# Retrieve | Track 7 · Healthcare admin

## Short pitch

Retrieve helps patients appeal denied medical bills. It remembers which forms, records and submission channels worked for a specific insurer and hospital. The next patient can handle consent and approval in one conversation.

## What to watch

Run the two-claim walkthrough in English or Korean. The first appeal takes two denials and four patient interactions. After approval, six reusable rules move into shared memory. The second patient approves the work in one interaction and the first appeal succeeds. The patient experience curve illustrates those interruptions. It is not a survey.

Open **Graph DB** to explore a saved Cognee graph of Northstar cases. The demo pauses while the graph is open.

## Evidence and scope

The walkthrough is scripted. In a separate eight-patient simulation, first appeals succeeded in 8 of 8 cases with memory and 1 of 8 without it. These are fictional scenarios with simulated insurer decisions. See [event log](out/sim/events.json), [evaluation](eval/last_run.md) and [setup](README.md).

The live agent uses Cognee for patient-specific retrieval and a shared playbook. It checks cited case IDs against retrieved context and drafts an appeal for human review. The supplied [letter](out/PT-2001/appeal_letter.md) and [baseline](out/PT-2001/appeal_letter_no_memory.md) show the difference.
