"""Intent + entity understanding. Rules first (precise, explainable), TF-IDF nearest-neighbour fallback for paraphrases."""
import re
import datetime as dt

INFO_INTENTS = ["location", "hours", "services", "facilities", "visiting", "policy", "contact"]

DAY_WORDS = {"monday": 0, "mon": 0, "tuesday": 1, "tue": 1, "tues": 1, "wednesday": 2, "wed": 2, "thursday": 3, "thu": 3,
             "thurs": 3, "friday": 4, "fri": 4, "saturday": 5, "sat": 5, "sunday": 6, "sun": 6}
DAY_RE = re.compile(r"\b(next\s+|this\s+|on\s+)?(" + "|".join(sorted(DAY_WORDS, key=len, reverse=True)) + r")s?\b")
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
MON_RE = "(" + "|".join(MONTHS) + r")[a-z]*"
ORD = {"first": 1, "1st": 1, "second": 2, "2nd": 2, "third": 3, "3rd": 3, "fourth": 4, "4th": 4, "fifth": 5, "5th": 5,
       "one": 1, "two": 2, "three": 3, "four": 4, "five": 5}

R = lambda p: re.compile(p)
RULES = {
    "manage_booking": R(r"\b(cancel|reschedul\w*|re-schedul\w*|change|move|check|confirm|amend|postpone|look up|find|view)\b[^.?!]{0,25}\b(appointment|booking)s?\b"
                        r"|\bwhen is my (appointment|booking)\b|\bcb-?\d{4}\b|\bmy (appointment|booking) (details|time|date)\b|\bcan'?t make (it to )?my appointment\b"),
    "booking": R(r"\bbook(ing)?\b|\b(make|schedule|arrange|get|need|want|like|request|have|set up)\b[^.?!]{0,25}\bappointments?\b"
                 r"|\bappointments? (for|with|on|at|tomorrow|today|next|this)\b|^appointments?\b"
                 r"|\bsee (a|an|the|my)( \w+)? (doctor|dr|specialist|consultant|gp|\w+(ist|ian))\b|\b(get|put|fit|squeeze) me (in|an?|a slot)\b|\bcome in\b|\bsee dr\.?\b|\b(free|available|next|open) (slot|appointment)s?\b|\bslots?\b"),
    "visiting": R(r"\bvisit(ing|ors?|ation)?\b"),
    "hours": R(r"\b(open|opens|opening|close|closes|closing|closed|hours|timings?|what time|until when|till when|working days)\b|\bwhen (does|do|is|are)\b"),
    "location": R(r"\b(where|whereabouts|located|location|find|floor|level|directions?|which building|get to|way to|how do i get|lost)\b"),
    "services": R(r"\bdo you (do|offer|have|provide|perform|carry out|run)\b|\boffer(s|ed)?\b|\bservices?\b|\b(what|which) (tests|scans|services)\b"
                  r"|\bhow long (does|do|will|is)\b|\bwithout (an |a )?appointment\b|\bwalk[- ]?in\b"),
    "contact": R(r"\b(phone|telephone|contact|call you|email|e-mail|address|number to call|reach you|switchboard)\b"),
    "out_of_scope": R(r"\b(weather|poem|joke|song|football|cricket|recipe|stocks?|crypto|bitcoin|movie|homework|essay|capital of|president|news|translate this)\b"),
    "greeting": R(r"^(hi|hello|hey|hiya|salam|salaam|assalamu? ?alaikum|marhaba|good (morning|afternoon|evening))\b"),
    "thanks": R(r"\b(thanks|thank you|thx|bye|goodbye|see you|cheers)\b"),
    "help": R(r"^(can you help( me)?|could you help( me)?|help( me)?|i need help|i have a question|hello\?|anyone there)[?.! ]*$"),
}
WALKIN = R(r"\bwithout (an |a )?appointment\b|\bwalk[- ]?in\b|\b(do|will|would) (i|we|you) need (an |a )?appointment\b|\bis (an |a )?appointment (needed|required|necessary)\b")
GENERIC_REF = R(r"\b(it|its|it's|there|they|them|that (one|place|clinic|department))\b")
HOSPITAL_REF = R(r"\b(you|u|ya|guys|your|ur|hospital|reception|main building)\b")
DATE_CUE = R(r"\b(today|tomorrow|tmrw|next week|this week|morning|afternoon|evening|monday|tuesday|wednesday|thursday|friday|saturday|sunday|mon|tue|tues|wed|thu|thur|thurs|fri|sat|sun)s?\b|\b\d{1,2}[/.-]\d{1,2}\b|\b\d{1,2}(:\d{2})? ?(am|pm)\b")


def norm(text):
    t = (text or "").lower().replace("\u2019", "'").replace("\u2018", "'")
    return re.sub(r"\s+", " ", t).strip()


# ---------------- dates & times ----------------
def parse_date(t, today):
    if re.search(r"\bday after tomorrow\b", t):
        return today + dt.timedelta(2)
    if re.search(r"\b(tomorrow|tmrw|tmr|tomoro)\b", t):
        return today + dt.timedelta(1)
    if re.search(r"\b(today|tonight)\b", t):
        return today
    m = re.search(r"\b(\d{1,2})[/.-](\d{1,2})(?:[/.-](\d{2,4}))?\b", t)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), today.year
        if m.group(3):
            y = int(m.group(3)) + (2000 if len(m.group(3)) == 2 else 0)
        try:
            date = dt.date(y, mo, d)
            if not m.group(3) and date < today:
                date = date.replace(year=y + 1)
            return date
        except ValueError:
            pass
    m = re.search(r"\b(\d{1,2})(?:st|nd|rd|th)?\s+(?:of\s+)?" + MON_RE + r"\b", t)
    m2 = re.search(r"\b" + MON_RE + r"\s+(\d{1,2})(?:st|nd|rd|th)?\b", t)
    if m or m2:
        d, mon = (int(m.group(1)), m.group(2)) if m else (int(m2.group(2)), m2.group(1))
        try:
            date = dt.date(today.year, MONTHS.index(mon[:3]) + 1, d)
            return date if date >= today else date.replace(year=today.year + 1)
        except ValueError:
            pass
    m = DAY_RE.search(t)
    if m:
        wd = DAY_WORDS[m.group(2)]
        ahead = (wd - today.weekday()) % 7
        if ahead == 0 and (m.group(1) or "").strip() in ("next", "on", ""):
            ahead = 7
        return today + dt.timedelta(ahead)
    return None


def parse_weekday(t, today):
    if re.search(r"\b(tomorrow|tmrw)\b", t):
        return (today.weekday() + 1) % 7
    if re.search(r"\b(today|tonight|now)\b", t):
        return today.weekday()
    m = DAY_RE.search(t)
    return DAY_WORDS[m.group(2)] if m else None


def parse_pod(t):
    if re.search(r"\b(morning|early)\b", t):
        return "morning"
    if re.search(r"\b(afternoon|after lunch|midday)\b", t):
        return "afternoon"
    if re.search(r"\b(evening|late|after work)\b", t):
        return "evening"
    return None


def parse_time(t):
    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)\b", t)
    if m:
        h = int(m.group(1)) % 12 + (12 if m.group(3) == "pm" else 0)
        return h, int(m.group(2) or 0)
    m = re.search(r"\b(\d{1,2}):(\d{2})\b", t)
    return (int(m.group(1)), int(m.group(2))) if m else None


def parse_choice(t):
    s = t.strip()
    m = re.fullmatch(r"(?:option|number|no\.?|#|slot)?\s*(\d)\s*[.!)]?(?: please)?", s)
    if m:
        return int(m.group(1))
    if len(s.split()) <= 5:
        m = re.search(r"\b(first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th)\b", s) or \
            re.fullmatch(r"(?:option |number |the )?(one|two|three|four|five)(?: please)?", s)
        if m:
            return ORD[m.group(1)]
    return None


# ---------------- entities ----------------
def extract(t, h):
    ents = {"depts": [], "services": [], "facilities": [], "doctors": [], "policies": [], "ambiguous": []}
    taken = []
    key = {"dept": "depts", "service": "services", "facility": "facilities", "doctor": "doctors"}
    for rx, _alias, kind, _id in h.alias_index:
        for m in rx.finditer(t):
            if any(m.start() < e and s < m.end() for s, e in taken):
                continue
            taken.append((m.start(), m.end()))
            if _id not in ents[key[kind]]:
                ents[key[kind]].append(_id)
    for doc in ents["doctors"]:
        if h.doctor_dept[doc] not in ents["depts"]:
            ents["depts"].append(h.doctor_dept[doc])
    if not ents["services"]:
        for term in h.ambiguous:
            if re.search(r"(?<![a-z])" + re.escape(term) + r"s?(?![a-z])", t):
                ents["ambiguous"].append(term)
                break
    for pid, p in h.policies.items():
        if any(re.search(r"(?<![a-z])" + re.escape(k) + r"(?![a-z])", t) for k in p["keywords"]):
            ents["policies"].append(pid)
    return ents


def has_entities(ents):
    return any(ents[k] for k in ("depts", "services", "facilities", "doctors", "ambiguous"))


# ---------------- intents ----------------
def detect_intents(t, ents):
    found = [name for name, rx in RULES.items() if rx.search(t)]
    if "manage_booking" in found:
        found = [i for i in found if i not in ("booking", "hours", "location")]
    if "booking" in found and WALKIN.search(t):
        found.remove("booking")
        found.append("services")
    if "visiting" in found and "hours" in found:
        found.remove("hours")
    if ents["policies"]:
        found.append("policy")
    # "eye test on 15/12", "physio thursday": a bookable thing + a when, with no question word -> booking
    if (ents["services"] or ents["depts"] or ents["doctors"]) and DATE_CUE.search(t) and \
            not any(i in found for i in INFO_INTENTS + ["booking", "manage_booking"]):
        found.append("booking")
    primary = INFO_INTENTS + ["booking", "manage_booking", "out_of_scope"]
    if (ents["services"] or ents["ambiguous"]) and not any(i in found for i in primary):
        found.append("services")
    if ents["facilities"] and not any(i in found for i in primary):
        found.append("facilities")
    content = [i for i in found if i not in ("greeting", "thanks", "help")]
    if content:
        found = content
    out = []
    for i in found:
        if i not in out:
            out.append(i)
    return out


# ---------------- ML fallback (paraphrases the rules miss) ----------------
SEEDS = {
    "hours": ["what time do you open", "when do you shut", "are you open now", "until what time are you working", "opening times please", "is the clinic working on friday"],
    "location": ["how do i reach the clinic", "i'm lost in the building", "which part of the hospital is it in", "directions to the department please", "how do i navigate to the ward"],
    "booking": ["i want to come in and see someone", "can i get a slot with a specialist", "reserve a consultation", "i'd like a consultation", "put me down for a check up", "i need to see someone about my knee appointment"],
    "manage_booking": ["i can't come to my appointment", "i need to change the date of my visit", "please drop my booking", "move my consultation to another day"],
    "visiting": ["can my family come and see me", "when can relatives come to the ward", "how many people can come see a patient"],
    "services": ["what kind of tests can i get here", "is there a service for", "what treatments and tests are available", "what can you do for patients"],
    "facilities": ["where can i grab something to eat", "is there somewhere to leave my car", "can i get internet here", "where can i pray"],
    "contact": ["how can i reach you by phone", "what's your number", "who do i call"],
}


class MLFallback:
    def __init__(self, threshold=0.5):
        self.ok = False
        self.threshold = threshold
        try:
            from sklearn.feature_extraction.text import TfidfVectorizer
            from sklearn.metrics.pairwise import cosine_similarity
        except ImportError:
            return
        self.labels, docs = [], []
        for lab, ex in SEEDS.items():
            self.labels += [lab] * len(ex)
            docs += ex
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True).fit(docs)
        self.X = self.vec.transform(docs)
        self.sim = cosine_similarity
        self.ok = True

    def predict(self, t):
        if not self.ok or len(t) < 4:
            return None, 0.0
        s = self.sim(self.vec.transform([t]), self.X)[0]
        i = int(s.argmax())
        return (self.labels[i], float(s[i])) if s[i] >= self.threshold else (None, float(s[i]))
