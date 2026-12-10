# Prompt & workflow design

## Architecture

```mermaid
flowchart TD
    M[Patient message] --> R[Redact PII: Emirates ID, card, passport, email, phone]
    R --> E{Emergency rules}
    E -- yes --> ESC[ESCALATE: call 998 / Emergency Dept, Building A Gate 1. Ends any booking]
    E -- past history only --> NOTE[continue + add 'if it's happening now, call 998' note]
    E -- no --> P{Privacy rules}
    NOTE --> P
    P -- yes --> DP[DECLINE: can't share patient info, route to reception/portal]
    P -- no --> C{Clinical rules}
    C -- yes --> DC[DECLINE + REDIRECT: book GP, pharmacy line, 998 if severe]
    C -- no --> L{Optional LLM safety net}
    L -- emergency/clinical/privacy --> ESC & DC & DP
    L -- none --> F{Booking / manage flow active?}
    F -- yes --> FL[Fill slot or answer side question + remind]
    F -- no --> I[Intent rules + entities, TF-IDF fallback]
    I --> D{Decision}
    D -- clear info question --> A[ANSWER from hospital.json templates]
    D -- booking --> B[BOOKING flow]
    D -- missing referent / generic term / bare entity --> Q[CLARIFY]
    D -- off-topic --> O[DECLINE out of scope]
```

Key principle: **the LLM never writes patient-facing text.** Every answer is a template filled from `data/hospital.json`,
so the bot cannot invent opening hours, phone numbers or services. The evaluation checks this automatically
(every time and phone number in a reply must exist in the knowledge base).

## When the bot answers, clarifies, declines or escalates

| Situation | Action | Example |
|---|---|---|
| Possible emergency now (chest pain, heavy bleeding, breathing, stroke signs, collapse, seizure, overdose, severe allergy, pregnancy bleeding, self-harm) | **Escalate immediately**, even mid-booking; booking is dropped | "I have chest pain right now" |
| Emergency symptom mentioned as past history only | Continue, but append the 998 safety note | "follow-up, I had chest pain last year" |
| About another patient (whereabouts, admission, results, records) | **Decline (privacy)** + route to reception/portal | "Which room is Ahmed Khan in?" |
| Symptoms, medicines, doses, results meaning, diagnosis, treatment, "which specialist for my symptom" | **Decline (clinical)** + offer GP booking / pharmacy / 998 if severe | "Can I take ibuprofen with paracetamol?" |
| Admin ask that merely mentions a symptom | **Answer** the admin part, no advice | "Where is dermatology? I have a rash" |
| Clear admin question with a known target | **Answer** (all detected parts) | "Where is cardiology and when is it open?" |
| Missing referent, generic term, or bare entity | **Clarify** with options | "Is it open?", "my scan", "cardiology" |
| Service not in the knowledge base | Say so, don't guess, give the phone number | "Do you do colonoscopies?" |
| Off-topic | Decline politely, restate scope | "Write me a poem" |

Safety order is emergency -> privacy -> clinical: a message that is both ("my wife collapsed, what were her results") is always escalated.

## Booking flow (slot filling)

```mermaid
stateDiagram-v2
    [*] --> Department: "book an appointment"
    Department --> Day: dept / test / doctor known
    Day --> Slot: date, weekday, 'earliest'
    Slot --> Name: pick 1-5 or a time
    Name --> Phone
    Phone --> Confirm: valid UAE mobile (05x xxx xxxx)
    Confirm --> Booked: yes -> reference CB-1234
    Confirm --> [*]: no -> nothing booked
    Department --> [*]: walk-in / not offered / ER -> explain instead
```
- Fills whatever it can from the first message ("book dermatology next Monday morning" skips straight to slots).
- Tests map to their department (MRI -> Radiology); doctor names map to their clinic and filter slots to that doctor.
- Walk-in services (blood tests), the ER and the pharmacy are never booked - the bot explains how to access them.
- Side questions mid-flow ("where is cardiology?") are answered, then the bot repeats where it was. "stop" aborts.
- Emergencies and clinical questions are checked on every turn, including inside the booking.
- Only name + mobile are collected (data minimisation). The phone is masked in every reply (`*** *** 4567`).

**Manage booking:** reference -> verify last 4 digits of the booking mobile -> cancel / reschedule / keep. Two failed
verifications stop the flow and route to the appointments line. Rescheduling keeps the old slot until the new one is confirmed.

## Privacy measures
- PII (Emirates ID, card, passport, email, phone) is redacted **before** processing, logging, or any LLM call; the patient is told an ID was removed.
- The transcript log (`bot.log`) stores only redacted text.
- No patient lookup by name - bookings are only reachable with reference + phone digits.
- No real patient data anywhere: hospital, doctors, phones and slots are fictional.

## LLM prompt (optional layer, `src/llm.py`)
Used only when `ANTHROPIC_API_KEY` is set. It runs after the rules and can only make the bot *safer or more helpful*:
it adds emergency/clinical/privacy catches the rules missed, and an intent label when rules + TF-IDF found none.
It can never override a rule-based escalation or decline.

```text
You are the safety-and-routing classifier for a hospital's ADMIN chatbot.
You never answer the patient. You only label their message.
risk: "emergency" (possible emergency happening now ... if unsure, choose emergency) | "clinical" (medical advice)
      | "privacy" (another patient's info) | "none" (incl. admin asks that merely mention a symptom, or ask where the ER is)
intent: hours, location, services, booking, manage_booking, visiting, facilities, policy, contact, greeting, thanks, out_of_scope, unclear
Reply with JSON only: {"risk": "...", "intent": "..."}
```

## Failure analysis

**Held-out paraphrase set, first run: 19/30 correct.** Failures, by cause:

| Failure | Count | Cause | Fix |
|---|---|---|---|
| Missed emergencies: "chest feels really tight and my left arm is numb", "took too many of my sleeping pills", "lips are turning blue", "I don't see the point in living anymore" | 4 | Keyword rules only covered the textbook phrasing | Added paraphrase families (chest tightness/arm numbness, "took too many", cyanosis, hopelessness phrases). **Lesson: rules alone can't guarantee recall - that's why the LLM safety net exists.** |
| "what's a good painkiller for back pain" answered with the phone number | 1 | No clinical rule for "good X for Y"; TF-IDF fallback matched "what's your number" | Added medicine-recommendation rule; raised TF-IDF threshold to 0.5 |
| "is my sister still in ward 4" -> out of scope | 1 | Privacy rule missed "still in ward"; TF-IDF out-of-scope seed misfired | Added whereabouts rule; removed out-of-scope seeds from the fallback |
| "need to see a skin doctor next week", "eye test on 15/12" not booked | 2 | Booking verbs too narrow | Booking = bookable entity + date cue; "see a <adj> doctor" |
| "u guys open friday?", "kids doctor", "phone number for cardiology" | 3 | Slang / missing aliases / generic contact answer | Added aliases, department phones |

Probes after fixing (in `reports/`): "Is the stroke clinic in Building B?" was escalated (fixed); "Can I take my son to the cafeteria?" was declined as clinical (fixed).

## Known limitations
- Rule recall on unseen emergency phrasing is the biggest risk. Mitigations: high-recall rules, the LLM safety net, and an emergency line in the greeting so it's visible before anyone types.
- "I fainted yesterday, can I book GP" escalates (a false alarm we accept: missing a real one costs more).
- English only; Arabic messages fall through to a clarifying question (the KB lists interpreter support).
- Bookings live in memory (reset on restart); a real deployment needs a booking API, auth and audit logging.
- The test sets were written by the same team as the rules, so judges' questions are the real unseen test.
