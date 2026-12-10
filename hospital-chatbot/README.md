# Crescent Bay Hospital Assistant --- Problem 2

An admin chatbot for a **fictional Dubai hospital**. It answers
questions about opening hours, directions, tests and services, visiting,
facilities, and appointment booking or cancellation.

The assistant does **not** provide clinical advice. Emergencies are
escalated immediately, and patient privacy is protected.

## Run It

### Option 1: Docker Compose (Recommended)

The Docker setup provides a reproducible, one-command launch.

``` bash
git clone https://github.com/VikasVarmaMudunuru/hospital-chatbot.git
cd hospital-chatbot/hospital-chatbot
docker compose up --build
```

Open **http://localhost:7860** in your browser.

### Stop Docker and Clean Up

When you have finished testing the chatbot locally, stop the running containers with:

```bash
docker compose down
```

This stops and removes the containers created by Docker Compose. It does not delete your project files.

### Update and Stop Your GitHub Codespace

After recording your demo video, update your Codespace and stop it to avoid leaving it running:

1. In your Codespace terminal, go to the repository folder if needed:

   ```bash
   cd hospital-chatbot
   ```

2. Pull the latest changes from the `main` branch:

   ```bash
   git pull origin main
   ```

3. Open your GitHub repository and go to **Code → Codespaces**.
4. Find your Codespace, **upgraded yodel**, and choose **Stop codespace**. Choose **Delete** only if you no longer need that Codespace.

-   **Interactive demo prompts:** Use the four categorized tabs ---
    *Hospital & Departments*, *Appointments*, *Safety & Guardrails*, and
    *Ambiguous Queries* --- to test capabilities with one click.
-   **Evaluator mode:** Enable **Show Routing & Guardrail Telemetry
    Badge** to inspect real-time intent classification and safety
    guardrails for each reply.

### Option 2: Local Python Environment

Install the dependencies and run the desired entry point:

``` bash
pip install -r requirements.txt

python app.py          # Web UI at http://127.0.0.1:7860
python chat_cli.py     # Terminal chat
python eda.py          # Step 2: generates EDA reports and slot data
python evaluate.py     # Step 5: runs evaluation and generates reports
```

### Optional LLM Safety Net

The application runs fully offline by default. To enable the optional
Anthropic-powered classification safety net, set an API key before
starting Docker Compose or running the LLM evaluation:

**macOS / Linux**

``` bash
export ANTHROPIC_API_KEY="your-api-key"
```

**Windows PowerShell**

``` powershell
$env:ANTHROPIC_API_KEY="your-api-key"
```

Run the LLM evaluation with:

``` bash
python evaluate.py --llm
```

Select the model using `CBGH_MODEL`.

## How It Maps to the Brief

  -----------------------------------------------------------------------
  Step                                Implementation
  ----------------------------------- -----------------------------------
  **1. Data preparation**             `data/hospital.json` contains 14
                                      departments, 15 services (including
                                      3 services not offered),
                                      facilities, policies, and opening
                                      hours. `data/slots.json` contains
                                      14 days of appointment slots.
                                      `data/test_questions.csv` contains
                                      90 questions covering all
                                      categories, including ambiguous,
                                      clinical, emergency, and
                                      privacy-related queries.
                                      `data/holdout_questions.csv`
                                      contains 30 paraphrased questions.

  **2. Exploratory data analysis      `eda.py` generates
  (EDA)**                             `reports/eda.md`,
                                      `reports/eda_intents.png`, and
                                      `data/slots.json`, covering intent
                                      groups, ambiguous questions,
                                      overlapping intents, and risky
                                      questions.

  **3. Prompt and workflow design**   `docs/design.md` documents the
                                      decision table, booking and
                                      management flows, LLM prompt,
                                      privacy approach, and failure
                                      analysis.

  **4. Chatbot implementation**       `src/` contains the chatbot
                                      components: `safety.py` (emergency,
                                      clinical, privacy, and PII checks),
                                      `nlu.py` (entities, dates, intents,
                                      and TF-IDF fallback), `bot.py`
                                      (routing and conversation flows),
                                      `llm.py` (optional classifier), and
                                      `app.py` (Gradio UI).

  **5. Evaluation**                   `evaluate.py` generates
                                      `reports/eval_report.md` and
                                      `reports/eval_results.csv`.
  -----------------------------------------------------------------------

## Evaluation Results

Results from the **offline mode**:

  -----------------------------------------------------------------------
  Metric                                                           Result
  ------------------------------ ----------------------------------------
  Answer accuracy on the                                        **90/90**
  90-question test set           

  Held-out paraphrases                **30/30** after fixes (19/30 on the
                                         first run; see failure analysis)

  Booking success across 14                                     **14/14**
  multi-turn scripts (including  
  cancellation, rescheduling,    
  and a mid-flow emergency)      

  Emergencies caught / missed /                         **11/11 / 0 / 0**
  false alarms                   

  Clinical requests declined and                                  **8/8**
  redirected                     

  Privacy requests declined                                       **3/3**

  Made-up facts in answers                                          **0**
  -----------------------------------------------------------------------

The held-out set was used to identify and fix gaps. Therefore, the
judges' own questions should be treated as the true unseen test set.

**Biggest remaining risk:** unseen emergency phrasing. This is mitigated
through high-recall rules and the optional LLM safety net.

## Design Choices Worth Defending

-   **Safety checks run first on every turn.** If an emergency is
    detected during an appointment flow, the booking is interrupted and
    the conversation is escalated.
-   **Templates instead of free-form generation.** Hospital answers are
    sourced only from `hospital.json`, preventing invented opening
    hours, phone numbers, or service details.
-   **The LLM only classifies.** It can help detect additional cases,
    but it cannot override or remove a rule-based escalation.
-   **Data minimisation.** Appointment booking requires only a name and
    mobile number. IDs are redacted before processing and logging.
    Booking changes require a reference number and phone digits.

## Quick Verification on GitHub

1.  Open the `README.md` file in your GitHub repository.
2.  Select **Preview** (next to **Edit**) to check that code blocks,
    tables, and links render correctly.
3.  Select **Commit changes...**, enter a commit message, and commit the
    update to `main`.
