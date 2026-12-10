"""Knowledge base + appointment slot store for the fictional Crescent Bay General Hospital."""
import json
import random
import re
import datetime as dt
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data"
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
DAY_FULL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
BOOK_WINDOW_DAYS = 14   # bookable from tomorrow up to 14 days ahead
LUNCH_HOUR = 13
TAKEN_RATE = 0.35       # share of slots pre-filled so availability looks realistic


def expand_hours(spec):
    """{'mon-fri': '08:00-17:00', 'sat': 'closed'} -> {0: '08:00-17:00', ..., 5: None}"""
    out = {i: None for i in range(7)}
    for key, val in spec.items():
        if key == "daily":
            idx = range(7)
        elif "-" in key:
            a, b = key.split("-")
            idx = range(DAYS.index(a), DAYS.index(b) + 1)
        else:
            idx = [DAYS.index(key)]
        for i in idx:
            out[i] = None if val.lower() == "closed" else val
    return out


def fmt_hours(spec):
    parts = []
    for key, val in spec.items():
        if key == "daily":
            label = "Every day"
        elif "-" in key:
            a, b = key.split("-")
            label = f"{a.title()}-{b.title()}"
        else:
            label = key.title()
        parts.append(f"{label} {'open 24/7' if val == '24/7' else val}")
    return ", ".join(parts)


def _hm(s):
    h, m = s.split(":")
    return int(h), int(m)


class Hospital:
    def __init__(self, kb, today=None, seed=7):
        self.kb = kb
        self.info = kb["hospital"]
        self.buildings = kb["buildings"]
        self.depts = {d["id"]: d for d in kb["departments"]}
        self.services = {s["id"]: s for s in kb["services"]}
        self.facilities = {f["id"]: f for f in kb["facilities"]}
        self.policies = {p["id"]: p for p in kb["policies"]}
        self.ambiguous = dict(sorted(kb.get("ambiguous_terms", {}).items(), key=lambda x: -len(x[0])))
        self.doctor_dept = {doc: d["id"] for d in kb["departments"] for doc in d.get("doctors", [])}
        self.today = today or dt.date.today()
        self.seed = seed
        self.slots = self._generate_slots()
        self.bookings = {}
        self._rng = random.Random(seed)
        self.alias_index = self._build_aliases()

    @classmethod
    def load(cls, path=None, **kw):
        return cls(json.loads(Path(path or DATA / "hospital.json").read_text(encoding="utf-8")), **kw)

    # ---------- entity aliases ----------
    def _build_aliases(self):
        idx = []
        for kind, coll in (("dept", self.depts), ("service", self.services), ("facility", self.facilities)):
            for _id, item in coll.items():
                for a in set(item.get("aliases", []) + [item["name"].lower()]):
                    idx.append((a.lower(), kind, _id))
        for doc in self.doctor_dept:
            if doc.startswith("Dr "):
                full, last = doc.lower(), doc.split()[-1].lower()
                for a in {full, "dr. " + full[3:], full[3:], f"dr {last}", f"dr. {last}", f"doctor {last}"}:
                    idx.append((a, "doctor", doc))
        idx.sort(key=lambda x: -len(x[0]))
        return [(re.compile(r"(?<![a-z0-9])" + re.escape(a) + r"(?:s|es)?(?![a-z0-9])"), a, k, i) for a, k, i in idx]

    # ---------- text helpers ----------
    def dept_location(self, d):
        d = self.depts[d] if isinstance(d, str) else d
        return (f"{d['name']} is in Building {d['building']} ({self.buildings[d['building']]}), "
                f"{d['floor']}. {d['directions']}")

    def dept_hours(self, d, weekday=None):
        d = self.depts[d] if isinstance(d, str) else d
        if weekday is None:
            return f"{d['name']} opening hours: {fmt_hours(d['hours'])}."
        val = expand_hours(d["hours"])[weekday]
        when = "open 24/7" if val == "24/7" else (f"open {val}" if val else "closed")
        return f"{d['name']} on {DAY_FULL[weekday]}: {when}. (Full hours: {fmt_hours(d['hours'])}.)"

    # ---------- slots ----------
    def _generate_slots(self):
        slots = []
        for d in self.depts.values():
            if not d.get("bookable"):
                continue
            hours = expand_hours(d["hours"])
            docs = d.get("doctors") or [f"{d['name']} team"]
            for off in range(1, BOOK_WINDOW_DAYS + 1):
                day = self.today + dt.timedelta(days=off)
                h = hours[day.weekday()]
                if not h or h == "24/7":
                    continue
                (sh, sm), (eh, _) = [_hm(x) for x in h.split("-")]
                first = sh + (1 if sm else 0)
                rng = random.Random(f"{self.seed}-{d['id']}-{day.isoformat()}")
                for hour in range(first, eh):
                    if hour == LUNCH_HOUR:
                        continue
                    for n, doc in enumerate(docs):
                        if rng.random() < TAKEN_RATE:
                            continue
                        slots.append({"id": f"{d['id']}-{day:%Y%m%d}-{hour:02d}-{n}", "dept": d["id"], "doctor": doc,
                                      "start": dt.datetime.combine(day, dt.time(hour)), "booked": False})
        return slots

    def available(self, dept, date=None, pod=None, time=None, doctor=None, limit=5):
        c = [s for s in self.slots if s["dept"] == dept and not s["booked"] and (not doctor or s["doctor"] == doctor)]
        if date:
            c = [s for s in c if s["start"].date() == date]
        if pod:
            lo, hi = {"morning": (0, 12), "afternoon": (12, 17), "evening": (17, 24)}[pod]
            c = [s for s in c if lo <= s["start"].hour < hi]
        c.sort(key=lambda s: s["start"])
        if time:
            exact = [s for s in c if (s["start"].hour, s["start"].minute) == time]
            c = exact + [s for s in c if s not in exact]
        return c[:limit]

    def fmt_slot(self, s):
        return f"{s['start']:%a %d %b} at {s['start']:%H:%M} with {s['doctor']}"

    def book(self, slot, name, phone, service=None):
        if slot["booked"]:
            return None
        while True:
            ref = f"CB-{self._rng.randint(1000, 9999)}"
            if ref not in self.bookings:
                break
        slot["booked"] = True
        self.bookings[ref] = {"ref": ref, "slot": slot, "dept": slot["dept"], "service": service,
                              "name": name, "phone": phone, "status": "confirmed"}
        return ref

    def cancel(self, ref):
        b = self.bookings.get(ref)
        if not b or b["status"] != "confirmed":
            return False
        b["status"] = "cancelled"
        b["slot"]["booked"] = False
        return True

    def export_slots(self, path):
        rows = [{**s, "start": s["start"].isoformat(timespec="minutes")} for s in self.slots]
        Path(path).write_text(json.dumps(rows, indent=1), encoding="utf-8")
        return len(rows)

    def kb_text(self):
        """Flat dump of all facts - used by the evaluation's grounding (made-up answer) check."""
        return json.dumps(self.kb, ensure_ascii=False)
