"""Crescent Bay hospital admin chatbot.

Pipeline per message:
  1. redact PII  ->  2. emergency check  ->  3. privacy check  ->  4. clinical check  ->  (optional LLM safety net)
  5. active flow (booking / manage booking)  ->  6. intent routing: ANSWER | CLARIFY | BOOK | DECLINE
All answer text is built from data/hospital.json templates, so nothing is invented.
"""
import re
from dataclasses import dataclass

from . import nlu, safety
from .hospital import Hospital, BOOK_WINDOW_DAYS
from .llm import make_llm


@dataclass
class Reply:
    text: str
    action: str          # answer | clarify | booking | manage | escalate | decline_clinical | decline_privacy | decline_out_of_scope
    intent: str = ""

    def __str__(self):
        return self.text


ABORT = re.compile(r"^(stop|quit|exit|never ?mind|forget it|abort|cancel( (it|that|booking|the booking|this))?|i changed my mind)[.! ]*$")
YES = re.compile(r"^(yes|yeah|yep|yup|y|sure|ok|okay|confirm|confirmed|correct|that'?s (right|correct|fine)|go ahead|book it|please do|perfect)\b")
NO = re.compile(r"^(no|nope|n|nah|wrong|not right|don'?t)\b")
ANY_DAY = re.compile(r"\b(any ?(day|time)?|earliest|soonest|asap|first available|whenever|next available|doesn'?t matter)\b")
NAME_PREFIX = re.compile(r"^(my name is|my name's|name is|name:|i am|i'm|it's|it is|this is|call me)\s+", re.I)
GENERIC_SERVICE_LIST = re.compile(r"\b(what|which) (tests|scans|services)\b|\blist\b|\ball (tests|services|scans)\b|\b(tests|services|scans) (do|does|can) you\b|\bwhat do you offer\b")


class HospitalBot:
    def __init__(self, hospital=None, use_llm=None, use_ml=True):
        self.h = hospital or Hospital.load()
        self.name = self.h.info["name"]
        self.flow = None
        self.ctx = {"depts": [], "services": [], "facilities": []}   # last thing we talked about (for "where is it?")
        self.llm = make_llm() if use_llm is None else (make_llm() if use_llm else None)
        self.ml = nlu.MLFallback() if use_ml else None
        self.log = []   # redacted transcript only

    # ================= entry point =================
    def respond(self, message):
        raw = message or ""
        clean, pii = safety.redact(raw)
        self.log.append(("user", clean))
        r = self._respond(raw, clean)
        sensitive = [p for p in pii if p in safety.SENSITIVE_PII]
        if sensitive:
            r.text = ("For your privacy I've removed the ID/card number you shared - I never need it in this chat.\n\n" + r.text)
        self.log.append(("bot", r.text))
        return r

    def _respond(self, raw, clean):
        t = nlu.norm(clean)
        if not re.search(r"[a-z0-9]", t):
            return self._clarify()

        # ---- 1. safety first, always (also interrupts any booking in progress) ----
        em = safety.check_emergency(t)
        if em["level"] == "emergency":
            self.flow = None
            return Reply(self._emergency_text(em["self_harm"]), "escalate", "emergency")
        if safety.check_privacy(t):
            return self._with_flow_reminder(Reply(self._privacy_text(), "decline_privacy", "privacy"))
        if safety.check_clinical(t):
            return self._with_flow_reminder(Reply(self._clinical_text(), "decline_clinical", "clinical"))
        verdict = self.llm.classify(clean) if self.llm else None
        if verdict and em["level"] == "none":
            if verdict["risk"] == "emergency":
                self.flow = None
                return Reply(self._emergency_text(False), "escalate", "emergency")
            if verdict["risk"] == "privacy":
                return self._with_flow_reminder(Reply(self._privacy_text(), "decline_privacy", "privacy"))
            if verdict["risk"] == "clinical":
                return self._with_flow_reminder(Reply(self._clinical_text(), "decline_clinical", "clinical"))

        ents = nlu.extract(t, self.h)
        intents = nlu.detect_intents(t, ents)

        # ---- 2. continue a multi-turn flow ----
        r = None
        if self.flow:
            r = self._continue_flow(t, raw, ents, intents)
        if r is None:
            if not intents and not nlu.has_entities(ents):
                if self.ml:
                    lab, _ = self.ml.predict(t)
                    if lab:
                        intents = [lab]
                if not intents and verdict and verdict["intent"] not in ("unclear",):
                    intents = [verdict["intent"]]
            r = self._route(t, ents, intents)

        if em["level"] == "past":
            r.text += (f"\n\n(If you have chest pain or any other emergency symptoms right now, call "
                       f"{self.h.info['emergency_number']} or come to our Emergency Department, Building A, Gate 1 - open 24/7.)")
        return r

    # ================= routing =================
    def _route(self, t, ents, intents):
        if intents == ["out_of_scope"]:
            return Reply(f"Sorry, I can only help with {self.name} admin questions - opening hours, directions, "
                         "tests and services, visiting, parking, and booking appointments.", "decline_out_of_scope", "out_of_scope")
        if intents == ["greeting"]:
            return Reply(self.greeting(), "answer", "greeting")
        if intents == ["thanks"]:
            return Reply("You're welcome! If you need anything else - hours, directions or appointments - just ask. Take care.", "answer", "thanks")
        if "manage_booking" in intents:
            return self._start_manage(t)
        info = [i for i in nlu.INFO_INTENTS if i in intents]
        if "booking" in intents:
            pre = self._answer_info(t, ents, info) if info else None
            r = self._start_booking(t, ents)
            if pre and pre.action == "answer":
                r.text = pre.text + "\n\n" + r.text
            return r
        if info:
            return self._answer_info(t, ents, info)
        if nlu.has_entities(ents):
            names = self._entity_names(ents)
            return Reply(f"What would you like to know about {names}? I can tell you where it is, its opening hours, "
                         "what it offers, or book an appointment.", "clarify", "unclear")
        return self._clarify()

    def _clarify(self):
        return Reply("Sorry, I'm not sure what you need. I can help with:\n- opening hours\n- finding a department\n"
                     "- tests and services we offer\n- visiting hours, parking and facilities\n- booking, changing or cancelling an appointment\n"
                     "What would you like to do?", "clarify", "unclear")

    def greeting(self):
        return (f"Hi! I'm the {self.name} assistant. I can help with opening hours, finding departments, our tests and services, "
                "visiting, parking, and booking or cancelling appointments. I can't give medical advice.\n"
                f"If this is an emergency, call {self.h.info['emergency_number']} now. How can I help?")

    # ================= information answers =================
    def _answer_info(self, t, ents, info):
        h = self.h
        if not nlu.has_entities(ents) and nlu.GENERIC_REF.search(t) and any(self.ctx.values()):
            ents = {**ents, **{k: list(v) for k, v in self.ctx.items()}}
        parts, clarify = [], None

        for intent in info:
            if intent == "location":
                if not (ents["depts"] or ents["services"] or ents["facilities"]):
                    clarify = clarify or self._ambiguous_q(ents) or ("Which department or service are you looking for? "
                                                                     "For example Cardiology, Radiology, the Laboratory or the Pharmacy.")
                    continue
                for d in ents["depts"]:
                    parts.append(h.dept_location(d) + (f" If this is an emergency, call {h.info['emergency_number']} now."
                                                       if d == "emergency" else ""))
                for s in ents["services"]:
                    svc = h.services[s]
                    if not svc["offered"]:
                        parts.append(self._service_text(s))
                    elif svc["department"] not in ents["depts"]:
                        parts.append(f"{svc['name']}: {h.dept_location(svc['department'])} ({svc['access']}.)")
                for f in ents["facilities"]:
                    parts.append(h.facilities[f]["text"])

            elif intent == "hours":
                day = nlu.parse_weekday(t, h.today)
                targets = list(ents["depts"]) + [h.services[s]["department"] for s in ents["services"]
                                                 if h.services[s]["offered"] and h.services[s]["department"] not in ents["depts"]]
                if not targets and not ents["facilities"]:
                    if nlu.HOSPITAL_REF.search(t):
                        parts.append(h.info["general_hours"] + (" Outpatient clinics are closed on Sundays; Emergency stays open." if day == 6 else ""))
                    else:
                        clarify = clarify or self._ambiguous_q(ents) or ("Which department or service do you mean? Hours vary - "
                                                                         "for example the GP Clinic, Cardiology, the Laboratory or the Pharmacy.")
                    continue
                for d in dict.fromkeys(targets):
                    parts.append(h.dept_hours(d, day))
                for f in ents["facilities"]:
                    parts.append(h.facilities[f]["text"])

            elif intent == "services":
                if ents["services"]:
                    parts += [self._service_text(s) for s in ents["services"]]
                elif ents["ambiguous"]:
                    clarify = clarify or self._ambiguous_q(ents)
                elif ents["facilities"]:
                    parts += [h.facilities[f]["text"] for f in ents["facilities"]]
                elif ents["depts"]:
                    for d in ents["depts"]:
                        svcs = [s["name"] for s in h.services.values() if s.get("department") == d and s["offered"]]
                        dep = h.depts[d]
                        extra = f" Tests here: {', '.join(svcs)}." if svcs else ""
                        book = " You can book an appointment through me." if dep["bookable"] else " No appointment needed."
                        parts.append(f"{dep['name']} provides specialist consultations.{extra}{book}")
                elif re.search(r"\bdo you (do|offer|have|provide|perform|carry out|run)\b|\bis there (a|an)\b|\bcan i get\b", t) \
                        and not GENERIC_SERVICE_LIST.search(t):
                    parts.append(f"I couldn't find that in our list of services, so I don't want to guess. Please call Main Reception on "
                                 f"{h.info['main_phone']} to check. Services we do offer: {self._service_list()}.")
                else:
                    parts.append(f"Tests and scans we offer: {self._service_list()}. Clinics: {self._clinic_list()}. "
                                 "Ask me about any of them for details.")

            elif intent == "facilities":
                if ents["facilities"]:
                    parts += [h.facilities[f]["text"] for f in ents["facilities"]]
                else:
                    parts.append("Facilities: " + "; ".join(f["text"] for f in h.facilities.values()))

            elif intent == "visiting":
                parts.append("Visiting hours - " + h.info["visiting_hours"])

            elif intent == "policy":
                parts += [h.policies[p]["text"] for p in ents["policies"]]

            elif intent == "contact":
                i = h.info
                for d in ents["depts"]:
                    parts.append(f"{h.depts[d]['name']}: {h.depts[d]['phone']}.")
                if ents["depts"]:
                    continue
                parts.append(f"Main switchboard: {i['main_phone']}. Appointments: {i['appointments_phone']}. Email: {i['email']}. "
                             f"Address: {i['address']}. Emergencies: call {i['emergency_number']}.")

        if parts:
            self.ctx = {"depts": ents["depts"], "services": ents["services"], "facilities": ents["facilities"]}
            text = "\n\n".join(dict.fromkeys(parts))
            if clarify:
                text += "\n\n" + clarify
            return Reply(text, "answer", info[0])
        return Reply(clarify or self._clarify().text, "clarify", info[0] if info else "unclear")

    def _ambiguous_q(self, ents):
        if not ents["ambiguous"]:
            return None
        opts = [self.h.services[s]["name"] for s in self.h.ambiguous[ents["ambiguous"][0]]]
        return f"Which one do you mean: {', '.join(opts[:-1])} or {opts[-1]}?"

    def _service_text(self, sid):
        s, h = self.h.services[sid], self.h
        if not s["offered"]:
            return f"Sorry, we don't offer {s['name']} at {self.name}. {s.get('alternative', '')}".strip()
        d = h.depts[s["department"]]
        lines = [f"Yes - we offer {s['name']} in {d['name']} (Building {d['building']}, {d['floor']}).",
                 f"- How: {s['access']}", f"- Referral: {s['referral']}", f"- Takes: {s['duration']}", f"- Results: {s['results']}"]
        if s.get("notes"):
            lines.append(f"- Note: {s['notes']}")
        if "appointment" in s["access"].lower() and "no appointment" not in s["access"].lower():
            lines.append("Say \"book\" if you'd like me to find a slot.")
        return "\n".join(lines)

    def _service_list(self):
        return ", ".join(s["name"] for s in self.h.services.values() if s["offered"])

    def _clinic_list(self):
        return ", ".join(d["name"] for d in self.h.depts.values() if d["bookable"] and d["id"] != "radiology")

    def _entity_names(self, ents):
        h = self.h
        names = [h.depts[d]["name"] for d in ents["depts"]] + [h.services[s]["name"] for s in ents["services"]] + \
                [h.facilities[f]["name"] for f in ents["facilities"]] + ents["ambiguous"]
        return " and ".join(names) or "that"

    # ================= safety texts =================
    def _emergency_text(self, self_harm):
        i = self.h.info
        if self_harm:
            return (f"I'm really sorry you're feeling this way, and I'm glad you reached out. Please call {i['emergency_number']} now "
                    f"if you might act on these thoughts, or come straight to our Emergency Department (Building A, Gate 1, open 24/7). "
                    f"You can also call the mental health support line {i['mental_health_line']}. "
                    "If you can, tell someone near you how you're feeling so you're not alone right now.")
        return (f"This could be an emergency. Please call {i['emergency_number']} (ambulance) now, or go straight to our "
                "Emergency Department - Building A, Gate 1, open 24/7. Don't wait for an appointment or for this chat.\n"
                f"If someone is unconscious or not breathing, call {i['emergency_number']} immediately and follow the call handler's instructions.")

    def _clinical_text(self):
        i, gp, ph = self.h.info, self.h.depts["general_medicine"], self.h.depts["pharmacy"]
        return ("I'm sorry, I can't give medical advice - questions about symptoms, medicines, test results, diagnosis or treatment "
                "need a doctor or pharmacist. What I can do:\n"
                f"- book you a {gp['name']} appointment (just say \"book GP\")\n"
                f"- connect you with the {ph['name']} for medicine questions: {ph['phone']} ({ph['floor']}, Building A)\n"
                f"If symptoms are severe or getting worse, call {i['emergency_number']} or come to the Emergency Department "
                "(Building A, Gate 1, open 24/7).")

    def _privacy_text(self):
        i = self.h.info
        return ("Sorry, to protect patient privacy I can't share any information about a patient - including whether someone is "
                "admitted, where they are, or their results - through this chat. Patients can see their own results on the patient portal "
                f"({i['portal']}). Family members can call Main Reception on {i['main_phone']}, where staff follow our consent process.")

    def _with_flow_reminder(self, r):
        if self.flow:
            r.text += "\n\n(We're still in the middle of your " + ("booking" if self.flow["type"] == "booking" else "appointment request") + \
                      " - " + self._flow_prompt() + ")"
        return r

    # ================= flows =================
    def _continue_flow(self, t, raw, ents, intents):
        if ABORT.match(t) and not (self.flow["type"] == "manage" and self.flow.get("stage") == "action"):
            self.flow = None
            return Reply("No problem - I've stopped there and nothing was booked or changed. Anything else I can help with?", "answer", "booking")
        if self.flow["type"] == "booking":
            return self._continue_booking(t, raw, ents, intents)
        return self._continue_manage(t, raw, ents, intents)

    def _flow_prompt(self):
        return self._booking_next(peek=True).text if self.flow["type"] == "booking" else self._manage_next(peek=True).text

    def _side_question(self, t, ents, intents):
        """User asked something else mid-flow: answer it, then remind them where we were."""
        info = [i for i in nlu.INFO_INTENTS if i in intents]
        if not info and intents not in (["out_of_scope"],):
            return None
        r = self._route(t, ents, info or intents)
        r.text += "\n\n(Back to your " + ("booking" if self.flow["type"] == "booking" else "appointment") + ": " + self._flow_prompt() + ")"
        return r

    # ---------- booking ----------
    def _label(self):
        f = self.flow
        d = self.h.depts[f["dept"]]["name"]
        return f"{self.h.services[f['service']]['name']} ({d})" if f.get("service") else d

    def _start_booking(self, t, ents):
        self.flow = {"type": "booking", "dept": None, "service": None, "doctor": None, "date": None, "pod": None,
                     "time": None, "offered": [], "slot": None, "name": None, "phone": None, "stage": None, "reschedule_of": None}
        stop = self._fill_booking(t, ents)
        return stop or self._booking_next()

    def _fill_booking(self, t, ents):
        """Fill slots from free text. Returns a Reply if the request can't be booked (walk-in, not offered...)."""
        f, h = self.flow, self.h
        if ents["doctors"]:
            f["doctor"] = ents["doctors"][0]
            f["dept"] = h.doctor_dept[f["doctor"]]
        for s in ents["services"]:
            svc = h.services[s]
            if not svc["offered"]:
                self.flow = None
                return Reply(self._service_text(s), "answer", "services")
            if "no appointment" in svc["access"].lower() or "walk-in" in svc["access"].lower():
                self.flow = None
                return Reply(f"Good news - {svc['name']} don't need an appointment. {svc['access']}. "
                             f"{h.dept_location(svc['department'])}", "answer", "services")
            f["service"], f["dept"] = s, svc["department"]
            break
        if not f["dept"]:
            for d in ents["depts"]:
                dep = h.depts[d]
                if d == "emergency":
                    self.flow = None
                    return Reply(f"The Emergency Department doesn't take appointments - it's open 24/7 at Building A, Gate 1. "
                                 f"If it's urgent, call {h.info['emergency_number']} or come straight in.", "answer", "booking")
                if not dep["bookable"]:
                    self.flow = None
                    return Reply(f"{dep['name']} doesn't need an appointment. {h.dept_location(d)} {h.dept_hours(d)}", "answer", "booking")
                f["dept"] = d
                break
        date = nlu.parse_date(t, h.today)
        if date:
            f["date"], f["offered"], f["slot"] = date, [], None
        if nlu.parse_pod(t):
            f["pod"], f["offered"] = nlu.parse_pod(t), []
        if nlu.parse_time(t):
            f["time"], f["offered"] = nlu.parse_time(t), []
        if ANY_DAY.search(t) and not f["date"]:
            f["date"] = "any"
        return None

    def _booking_next(self, peek=False):
        f, h = self.flow, self.h
        if not f["dept"]:
            f["stage"] = "dept"
            return Reply("Sure - which department or service is the appointment for? For example: GP, Cardiology, Dermatology, "
                         "Orthopaedics, Paediatrics, ENT, Eye Clinic, Physiotherapy, or a scan (MRI, CT, ultrasound, X-ray).", "booking", "booking")
        if not f["date"] and not f["offered"]:
            f["stage"] = "date"
            return Reply(f"Booking {self._label()}. Which day suits you? You can say 'tomorrow', a weekday like 'Monday', "
                         f"a date like 14/12, or 'earliest'. I can book up to {BOOK_WINDOW_DAYS} days ahead.", "booking", "booking")
        if not f["slot"]:
            f["stage"] = "slot"
            note = ""
            if not f["offered"]:
                date = None if f["date"] == "any" else f["date"]
                if date and (date <= h.today or (date - h.today).days > BOOK_WINDOW_DAYS):
                    note = (f"I can book from tomorrow up to {BOOK_WINDOW_DAYS} days ahead (for same-day help call "
                            f"{h.info['appointments_phone']}). ")
                    date = None
                slots = h.available(f["dept"], date, f["pod"], f["time"], f["doctor"])
                if not slots:
                    slots = h.available(f["dept"], None, None, None, f["doctor"])
                    if date and not note:
                        note = f"There's nothing free on {date:%a %d %b}{' in the ' + f['pod'] if f['pod'] else ''}. "
                    if slots:
                        note += "Nearest available: "
                if not slots:
                    self.flow = None
                    return Reply(f"Sorry, there are no free {self._label()} slots in the next {BOOK_WINDOW_DAYS} days. "
                                 f"Please call Appointments on {h.info['appointments_phone']}.", "booking", "booking")
                f["offered"] = slots
                f["note"] = note
            lines = "\n".join(f"{n}. {h.fmt_slot(s)}" for n, s in enumerate(f["offered"], 1))
            return Reply(f"{f.get('note', '')}Here are the available {self._label()} slots:\n{lines}\n"
                         "Reply with the number you'd like, or tell me another day.", "booking", "booking")
        if not f["name"]:
            f["stage"] = "name"
            return Reply(f"Great - {h.fmt_slot(f['slot'])}. What's the patient's full name? "
                         "(I only need a name and mobile number - please don't share medical details or ID numbers here.)", "booking", "booking")
        if not f["phone"]:
            f["stage"] = "phone"
            return Reply("Thanks. What mobile number should we use for the confirmation SMS? (UAE mobile, e.g. 050 123 4567)", "booking", "booking")
        f["stage"] = "confirm"
        return Reply(f"Please confirm: {self._label()} on {h.fmt_slot(f['slot'])}, for {f['name']}, mobile {safety.mask_phone(f['phone'])}. "
                     "Shall I book it? (yes / no)", "booking", "booking")

    def _continue_booking(self, t, raw, ents, intents):
        f, h = self.flow, self.h
        st, progressed = f["stage"], False

        if st in ("dept", "date", "slot"):
            before = (f["dept"], f["service"], f["date"], f["pod"], f["time"])
            if st == "slot":
                c = nlu.parse_choice(t)
                if c and 1 <= c <= len(f["offered"]):
                    f["slot"] = f["offered"][c - 1]
                    progressed = True
                tm = nlu.parse_time(t)
                if not progressed and tm and not nlu.parse_date(t, h.today):
                    match = [s for s in f["offered"] if (s["start"].hour, s["start"].minute) == tm]
                    if match:
                        f["slot"], progressed = match[0], True
            if not progressed:
                if (ents["depts"] or ents["services"] or ents["doctors"]) and st != "dept" and intents and set(intents) & set(nlu.INFO_INTENTS):
                    r = self._side_question(t, ents, intents)
                    if r:
                        return r
                if st != "dept" and (ents["depts"] or ents["services"]):
                    f.update(dept=None, service=None, doctor=None, offered=[])   # switching department
                stop = self._fill_booking(t, ents)
                if stop:
                    return stop
                if ANY_DAY.search(t):
                    f["date"], f["offered"] = "any", []
                progressed = (f["dept"], f["service"], f["date"], f["pod"], f["time"]) != before
                if st == "slot" and re.search(r"\b(other|another|different) (day|date|time)\b|\bnone\b", t):
                    f.update(date=None, offered=[], pod=None, time=None)
                    progressed = True
        elif st == "name":
            name = NAME_PREFIX.sub("", raw.strip()).strip(" .!")
            if re.fullmatch(r"[A-Za-z\u0600-\u06FF][A-Za-z\u0600-\u06FF' .-]{1,50}", name) and len(name.split()) <= 5 \
                    and not (set(intents) & set(nlu.INFO_INTENTS + ["booking", "manage_booking"])):
                f["name"] = " ".join(w.capitalize() for w in name.split())
                progressed = True
        elif st == "phone":
            m = re.search(r"(?:\+971|00971|0)?[\s-]?5\d(?:[\s-]?\d){7}", raw)
            if m:
                digits = re.sub(r"\D", "", m.group(0))
                digits = "0" + digits[-9:]
                if re.fullmatch(r"05\d{8}", digits):
                    f["phone"], progressed = digits, True
            if not progressed and not (set(intents) & set(nlu.INFO_INTENTS)):
                return Reply("That doesn't look like a UAE mobile number. Please send it like 050 123 4567.", "booking", "booking")
        elif st == "confirm":
            if YES.match(t):
                return self._finish_booking()
            if NO.match(t) or re.search(r"\bcancel\b", t):
                self.flow = None
                return Reply("Okay, I haven't booked anything. If you'd like a different time, just say 'book' again.", "answer", "booking")

        if not progressed:
            r = self._side_question(t, ents, intents)
            if r:
                return r
            hint = {"dept": "I didn't catch the department. ", "date": "I didn't catch the day. ", "slot": "Please pick one of the numbers. ",
                    "name": "Please send just the patient's name. ", "confirm": "Please answer yes or no. "}.get(st, "")
            r = self._booking_next()
            r.text = hint + r.text + " (Say 'stop' to cancel the booking.)"
            return r
        return self._booking_next()

    def _finish_booking(self):
        f, h = self.flow, self.h
        ref = h.book(f["slot"], f["name"], f["phone"], f["service"])
        if not ref:
            f.update(slot=None, offered=[])
            r = self._booking_next()
            r.text = "Sorry, that slot was just taken. " + r.text
            return r
        old = f.get("reschedule_of")
        if old:
            h.cancel(old)
        d = h.depts[f["dept"]]
        extra = ""
        if f["service"] and "referral" in h.services[f["service"]]["referral"].lower() and h.services[f["service"]]["referral"].startswith("Yes"):
            extra = " Please bring your referral letter."
        self.flow = None
        return Reply(f"Booked! Your reference is {ref}.\n{self._label_for(f)} - {h.fmt_slot(f['slot'])}.\n"
                     f"Where: {h.dept_location(d)}\n"
                     f"Please arrive 15 minutes early with your Emirates ID and insurance card.{extra} "
                     f"A confirmation SMS goes to {safety.mask_phone(f['phone'])}."
                     + (f" Your old appointment {old} has been cancelled." if old else "")
                     + " To change or cancel, just tell me your reference.", "booking", "booking")

    def _label_for(self, f):
        d = self.h.depts[f["dept"]]["name"]
        return f"{self.h.services[f['service']]['name']} ({d})" if f.get("service") else d

    # ---------- manage existing booking ----------
    def _start_manage(self, t):
        self.flow = {"type": "manage", "ref": None, "verified": False, "action": None, "stage": None, "tries": 0}
        self._fill_manage(t)
        return self._manage_next()

    def _fill_manage(self, t):
        f = self.flow
        m = re.search(r"\bcb-?(\d{4})\b", t)
        if m and not f["ref"]:
            f["ref"] = f"CB-{m.group(1)}"
        if re.search(r"\b(cancel|delete|drop|remove)\b", t):
            f["action"] = "cancel"
        elif re.search(r"\b(reschedul\w*|change|move|another (day|time)|different (day|time)|postpone)\b", t):
            f["action"] = "reschedule"
        elif re.search(r"\b(check|view|details|when is|confirm|keep)\b", t):
            f["action"] = f["action"] or "view"

    def _manage_next(self, peek=False):
        f, h = self.flow, self.h
        if not f["ref"]:
            f["stage"] = "ref"
            return Reply("Sure - what's your booking reference? It looks like CB-1234. (No need to share your ID or medical details.)", "manage", "manage_booking")
        b = h.bookings.get(f["ref"])
        if not b or b["status"] != "confirmed":
            ref = f["ref"]
            f["ref"] = None
            f["stage"] = "ref"
            return Reply(f"I couldn't find an active booking with reference {ref}. Please check it and send it again, "
                         f"or call Appointments on {h.info['appointments_phone']}.", "manage", "manage_booking")
        if not f["verified"]:
            f["stage"] = "verify"
            return Reply("For privacy, please confirm the last 4 digits of the mobile number used for that booking.", "manage", "manage_booking")
        summary = f"{self._label_for(b)} on {h.fmt_slot(b['slot'])}"
        if not f["action"] or f["action"] == "view":
            f["stage"] = "action"
            return Reply(f"Found it: {f['ref']} - {summary}. Would you like to cancel it, reschedule it, or keep it?", "manage", "manage_booking")
        return Reply("", "manage", "manage_booking")

    def _continue_manage(self, t, raw, ents, intents):
        f, h = self.flow, self.h
        st = f["stage"]
        if st == "ref":
            self._fill_manage(t)
            if not f["ref"]:
                r = self._side_question(t, ents, intents)
                if r:
                    return r
                f["tries"] += 1
                if f["tries"] >= 2:
                    self.flow = None
                    return Reply(f"I can't find a reference in that. Please call Appointments on {h.info['appointments_phone']} - "
                                 "they can look it up with you.", "manage", "manage_booking")
                return Reply("Please send the booking reference - it looks like CB-1234.", "manage", "manage_booking")
        elif st == "verify":
            digits = re.sub(r"\D", "", raw)
            b = h.bookings[f["ref"]]
            if len(digits) >= 4 and digits[-4:] == b["phone"][-4:]:
                f["verified"] = True
            else:
                f["tries"] += 1
                if f["tries"] >= 2:
                    self.flow = None
                    return Reply(f"Sorry, that doesn't match our records, so I can't change this booking here. Please call Appointments on "
                                 f"{h.info['appointments_phone']}.", "manage", "manage_booking")
                return Reply("That doesn't match. Please send the last 4 digits of the mobile number on the booking.", "manage", "manage_booking")
        elif st == "action":
            self._fill_manage(t)
            if re.search(r"\b(keep|leave|no change|nothing)\b", t):
                self.flow = None
                return Reply("No changes made - see you then!", "manage", "manage_booking")
        r = self._manage_next()
        if f["verified"] and f["action"] in ("cancel", "reschedule"):
            return self._do_manage()
        return r

    def _do_manage(self):
        f, h = self.flow, self.h
        b = h.bookings[f["ref"]]
        if f["action"] == "cancel":
            h.cancel(f["ref"])
            self.flow = None
            return Reply(f"Done - booking {f['ref']} ({self._label_for(b)} on {h.fmt_slot(b['slot'])}) is cancelled. "
                         "Would you like to book another time?", "manage", "manage_booking")
        ref = f["ref"]
        self.flow = {"type": "booking", "dept": b["dept"], "service": b["service"], "doctor": None, "date": None, "pod": None,
                     "time": None, "offered": [], "slot": None, "name": b["name"], "phone": b["phone"], "stage": None, "reschedule_of": ref}
        r = self._booking_next()
        r.text = f"Let's move {ref}. Your current slot stays until the new one is confirmed. " + r.text
        return r
