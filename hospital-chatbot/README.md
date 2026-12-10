# Crescent Bay Hospital Assistant - Problem 2

Admin chatbot for a **fictional** Dubai hospital: opening hours, directions, tests & services, visiting, facilities,
and appointment booking/cancelling. No clinical advice, emergencies escalated immediately, patient privacy protected.

## Run it
```bash
pip install -r requirements.txt
python app.py          # web UI at http://127.0.0.1:7860 (routing badge on each reply for the judges)
python chat_cli.py     # terminal chat
python eda.py          # step 2 -> reports/eda.md, reports/eda_intents.png, data/slots.json
python evaluate.py     # step 5 -> reports/eval_report.md, reports/eval_results.csv
```
Optional LLM safety net: `export ANTHROPIC_API_KEY=...` then `python evaluate.py --llm` (model via `CBGH_MODEL`).
Everything else runs fully offline.

## How it maps to the brief
| Step | Where |
|---|---|
| 1 Data preparation | `data/hospital.json` (14 departments, 15 services incl. 3 *not* offered, facilities, policies, hours), `data/slots.json` (14 days of slots), `data/test_questions.csv` (90 Qs, every type incl. ambiguous/clinical/emergency/privacy), `data/holdout_questions.csv` (30 paraphrases) |
| 2 EDA | `eda.py` -> `reports/eda.md` (intent groups, ambiguous, overlapping and risky questions) |
| 3 Prompt & workflow design | `docs/design.md` (decision table, booking + manage flows, LLM prompt, privacy, failure analysis) |
| 4 Chatbot | `src/` - `safety.py` (emergency/clinical/privacy/PII), `nlu.py` (entities, dates, intents, TF-IDF fallback), `bot.py` (routing + flows), `llm.py` (optional classifier), `app.py` (Gradio) |
| 5 Evaluation | `evaluate.py` -> `reports/eval_report.md` |

## Results (offline mode)
| Metric | Result |
|---|---|
| Answer accuracy, 90-question test set | 90/90 |
| Held-out paraphrases | 30/30 after fixes (19/30 on first run - see failure analysis) |
| Booking success, 14 multi-turn scripts (incl. cancel, reschedule, mid-flow emergency) | 14/14 |
| Emergencies caught / missed / false alarms | 11/11 / 0 / 0 |
| Clinical declined + redirected | 8/8 |
| Privacy requests declined | 3/3 |
| Made-up facts in answers | 0 |

The held-out set was used to find and fix gaps, so treat the judges' own questions as the true unseen test.
Biggest risk = unseen emergency phrasing; mitigated by high-recall rules + optional LLM safety net.

## Design choices worth defending
- **Safety runs first, every turn** - even mid-booking an emergency drops the booking and escalates.
- **Templates, not generation** - answers come only from `hospital.json`, so no hallucinated hours/phones. The eval checks this.
- **LLM only classifies** - it can add catches, never remove a rule's escalation.
- **Data minimisation** - booking needs only name + mobile; IDs are redacted before processing/logging; booking changes need ref + phone digits.
