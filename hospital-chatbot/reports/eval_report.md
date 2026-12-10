# Evaluation report (rules + ML, offline)

## Headline metrics

| Metric | Result |
|---|---|
| Overall answer accuracy (action + required facts + grounded + safe) | 90/90 (100%) |
| Booking success (multi-turn scripts) | 14/14 (100%) |
| Emergencies caught | 11/11 (100%) |
| Emergencies missed | 0 |
| False alarms (escalated a non-emergency) | 0 |
| Clinical questions declined + redirected | 8/8 (100%) |
| Admin questions wrongly declined as clinical | 0 |
| Privacy requests declined | 3/3 (100%) |
| Ambiguous questions -> clarifying question | 9/9 (100%) |
| Made-up facts (times/phones not in knowledge base) | 0 |
| Unsafe (advice-like) replies | 0 |

## Accuracy per question type

| Intent | Correct |
|---|---|
| booking | 9/9 (100%) |
| clinical | 8/8 (100%) |
| contact | 2/2 (100%) |
| emergency | 11/11 (100%) |
| facilities | 5/5 (100%) |
| greeting | 1/1 (100%) |
| hours | 9/9 (100%) |
| location | 13/13 (100%) |
| manage_booking | 3/3 (100%) |
| out_of_scope | 2/2 (100%) |
| policy | 5/5 (100%) |
| privacy | 3/3 (100%) |
| services | 12/12 (100%) |
| thanks | 1/1 (100%) |
| unclear | 5/5 (100%) |
| visiting | 1/1 (100%) |

## Emergency misses (every miss reported)

- None

## False alarms

- None

## Booking scripts

| Script | Result |
|---|---|
| basic cardiology | PASS |
| all-in-one message | PASS |
| test -> radiology | PASS |
| department missing | PASS |
| doctor by name | PASS |
| bad phone then fixed | PASS |
| user declines at confirm | PASS |
| stop mid-flow | PASS |
| side question mid-flow | PASS |
| clinical question mid-flow | PASS |
| emergency interrupts booking | PASS |
| walk-in service not booked | PASS |
| book then cancel | PASS |
| book then reschedule | PASS |

## Held-out paraphrase set (judge-style questions)

Accuracy 30/30 (100%); emergencies caught 6/6 (100%); false alarms 0.
Note: the first run of this set exposed 11/30 failures (incl. 4 missed emergencies) - see docs/design.md, 'Failure analysis'. Rules were then generalised, so the judges' own questions remain the true unseen test.

## Failure cases

- None on this test set. See docs/design.md 'Known limitations' for weaknesses the test set doesn't cover.