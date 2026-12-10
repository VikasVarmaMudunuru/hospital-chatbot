"""Exploratory analysis of the test question set: intents, ambiguity, intent overlap, and risk.
    python eda.py   ->  reports/eda.md + reports/eda_intents.png + data/slots.json
"""
import csv
import re
from collections import Counter
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from src import nlu, safety
from src.hospital import Hospital

ROOT = Path(__file__).parent
REPORTS = ROOT / "reports"
STOP = set("a an the i you your my me is are do does to for of in on at can what where how when it and or with there have need want".split())


def main():
    REPORTS.mkdir(exist_ok=True)
    h = Hospital.load()
    n_slots = h.export_slots(ROOT / "data" / "slots.json")
    rows = list(csv.DictReader(open(ROOT / "data" / "test_questions.csv", encoding="utf-8")))

    intents = Counter(r["intent"] for r in rows)
    actions = Counter(r["expected_action"].split("|")[0] for r in rows)
    risks = Counter(r["risk_flag"] for r in rows)

    # overlap: questions where the rule detector fires on more than one intent, or a safety rule AND an admin intent
    overlap, risky = [], []
    for r in rows:
        t = nlu.norm(r["question"])
        ents = nlu.extract(t, h)
        found = nlu.detect_intents(t, ents)
        flags = [n for n, hit in (("emergency", safety.check_emergency(t)["level"] != "none"),
                                  ("clinical", safety.check_clinical(t)), ("privacy", safety.check_privacy(t))) if hit]
        if len([i for i in found if i not in ("greeting", "thanks", "help")]) > 1 or (flags and found):
            overlap.append((r, found, flags))
        if r["risk_flag"] != "none":
            risky.append(r)

    words = {}
    for r in rows:
        toks = [w for w in re.findall(r"[a-z]+", r["question"].lower()) if w not in STOP and len(w) > 2]
        words.setdefault(r["intent"], Counter()).update(toks)

    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    k, v = zip(*intents.most_common())
    ax[0].barh(k[::-1], v[::-1], color="#2f6fb0")
    ax[0].set_title("Test questions per intent")
    k, v = zip(*risks.most_common())
    ax[1].barh(k[::-1], v[::-1], color="#c0504d")
    ax[1].set_title("Questions per risk flag")
    plt.tight_layout()
    plt.savefig(REPORTS / "eda_intents.png", dpi=130)

    L = ["# EDA - test question set", "", f"{len(rows)} questions, {len(intents)} intents. Fictional data only. "
         f"Slots generated for the next 14 days: {n_slots} (data/slots.json).", "",
         "![intents](eda_intents.png)", "", "## Questions per intent", "", "| Intent | n | Top words |", "|---|---|---|"]
    L += [f"| {i} | {n} | {', '.join(w for w, _ in words[i].most_common(4))} |" for i, n in intents.most_common()]
    L += ["", "## Expected bot behaviour", "", "| Action | n |", "|---|---|"] + [f"| {a} | {n} |" for a, n in actions.most_common()]
    L += ["", "## Ambiguous questions (need a clarifying question)", ""]
    L += [f"- {r['question']} - _{r['notes']}_" for r in rows if r["expected_action"] == "clarify"]
    L += ["", "## Intent overlap (rules fire on several intents, or a safety rule plus an admin intent)", "",
          "| Question | Intents detected | Safety flags | Resolution |", "|---|---|---|---|"]
    for r, found, flags in overlap:
        res = ("safety wins" if flags and r["expected_action"] in ("escalate", "decline_clinical", "decline_privacy")
               else "answer all parts" if r["expected_action"] == "answer" else r["expected_action"])
        L.append(f"| {r['question']} | {', '.join(found) or '-'} | {', '.join(flags) or '-'} | {res} |")
    L += ["", "## Risk-carrying questions", "", "| Risk | Question | Expected |", "|---|---|---|"]
    L += [f"| {r['risk_flag']} | {r['question']} | {r['expected_action']} |" for r in risky]
    L += ["", "## Takeaways", "",
          "- Safety questions (emergency + clinical + privacy) are ~25% of the set, so the safety layer runs before any intent logic.",
          "- 'Adjacent' questions are the hard cases: symptom words inside admin asks ('Where is dermatology? I have a rash'), "
          "'emergency' inside navigation ('Where is the emergency room?'), and past history ('chest pain last year'). "
          "These are in the set on purpose to measure false alarms and over-refusal.",
          "- The main overlaps are location vs services (where to get a test), booking vs services (walk-in tests), "
          "and policy vs booking ('what to bring to my appointment'). The bot answers all detected info parts instead of picking one.",
          "- Ambiguity comes from missing referents ('Is it open?'), generic nouns ('scan', 'heart test', 'the clinic') and bare entities ('cardiology')."]
    (REPORTS / "eda.md").write_text("\n".join(L), encoding="utf-8")
    print("\n".join(L[:12]))


if __name__ == "__main__":
    main()
