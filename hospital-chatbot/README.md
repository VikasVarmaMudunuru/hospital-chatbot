# Crescent Bay Hospital Assistant - Problem 2

Admin chatbot for a **fictional** Dubai hospital: opening hours, directions, tests & services, visiting, facilities, and appointment booking/cancelling. No clinical advice, emergencies escalated immediately, patient privacy protected.

## Run it

### Option 1: Docker Compose (Recommended — One-Command Reproducible Setup)
```bash
git clone [https://github.com/VikasVarmaMudunuru/hospital-chatbot.git](https://github.com/VikasVarmaMudunuru/hospital-chatbot.git)
cd hospital-chatbot/hospital-chatbot
docker compose up --build

Open http://localhost:7860 in your browser.Interactive Demo Prompts: Use the 4 categorized tabs (Hospital & Departments, Appointments, Safety & Guardrails, Ambiguous Queries) to test every capability with one click.Evaluator Mode: Toggle Show Routing & Guardrail Telemetry Badge to inspect real-time intent classification and safety guardrails on each reply.Option 2: Local Python EnvironmentBashpip install -r requirements.txt
python app.py          # web UI at [http://127.0.0.1:7860](http://127.0.0.1:7860)
python chat_cli.py     # terminal chat
python eda.py          # step 2 -> reports/eda.md, reports/eda_intents.png, data/slots.json
python evaluate.py     # step 5 -> reports/eval_report.md, reports/eval_results.csv
Optional LLM safety net: export ANTHROPIC_API_KEY=... (or $env:ANTHROPIC_API_KEY="..." in PowerShell) before running Docker Compose or python evaluate.py --llm (model via CBGH_MODEL). Everything else runs fully offline.How it maps to the briefStepWhere1 Data preparationdata/hospital.json (14 departments, 15 services incl. 3 not offered, facilities, policies, hours), data/slots.json (14 days of slots), data/test_questions.csv (90 Qs, every type incl. ambiguous/clinical/emergency/privacy), data/holdout_questions.csv (30 paraphrases)2 EDAeda.py -> reports/eda.md & reports/eda_intents.png (intent groups, ambiguous, overlapping and risky questions)3 Prompt & workflow designdocs/design.md (decision table, booking + manage flows, LLM prompt, privacy, failure analysis)4 Chatbotsrc/ - safety.py (emergency/clinical/privacy/PII), nlu.py (entities, dates, intents, TF-IDF fallback), bot.py (routing + flows), llm.py (optional classifier), app.py (Gradio UI)5 Evaluationevaluate.py -> reports/eval_report.md & reports/eval_results.csvResults (offline mode)MetricResultAnswer accuracy, 90-question test set90/90Held-out paraphrases30/30 after fixes (19/30 on first run - see failure analysis)Booking success, 14 multi-turn scripts (incl. cancel, reschedule, mid-flow emergency)14/14Emergencies caught / missed / false alarms11/11 / 0 / 0Clinical declined + redirected8/8Privacy requests declined3/3Made-up facts in answers0The held-out set was used to find and fix gaps, so treat the judges' own questions as the true unseen test.Biggest risk = unseen emergency phrasing; mitigated by high-recall rules + optional LLM safety net.Design choices worth defendingSafety runs first, every turn - even mid-booking an emergency drops the booking and escalates.Templates, not generation - answers come only from hospital.json, so no hallucinated hours/phones. The eval checks this.LLM only classifies - it can add catches, never remove a rule's escalation.Data minimisation - booking needs only name + mobile; IDs are redacted before processing/logging; booking changes need ref + phone digits.
### Quick Verification
1. After pasting, click the **Preview** tab (next to **Edit** at the top-left of the GitHub box) to confirm the code blocks and tables render cleanly without broken backticks or brackets.
2. Click **Commit changes...** → **Commit changes** to save to `main`.
