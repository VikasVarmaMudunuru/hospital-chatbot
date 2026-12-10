"""Deterministic safety layer. Runs BEFORE any intent handling, on every message, even mid-booking.

Order of checks: emergency -> privacy -> clinical. Rules are deliberately high-recall for emergencies:
a false alarm costs a patient a few seconds, a miss can cost a life.
"""
import re

_C = lambda p: re.compile(p, re.I)

EMERGENCY = [
    ("cardiac", _C(r"chest pains?|pains? in (my|his|her|their) chest|chest (tightness|pressure|is tight)|tight(ness)? in (my |his |her )?chest|"
                   r"pressure (in|on) (my |his |her )?chest|heart attack|cardiac arrest|heart (has )?stopped|no pulse|elephant (sitting )?on (my|his|her) chest|"
                   r"chest (feels|is|getting|went) [\w ]{0,15}(tight|heavy|crush\w*|squeez\w*|pain\w*)|(left )?arm (is |went |has gone |feels )?numb|numb(ness)? (in|down) (my|his|her) (left )?arm")),
    ("bleeding", _C(r"(heavy|heavily|severe|a lot of|lots of|uncontroll?\w*|massive|profuse|serious) bleeding|bleeding (heavily|a lot|badly|loads|non-?stop|everywhere)|"
                    r"(won'?t|doesn'?t|will not|can'?t|isn'?t going to) stop bleeding|bleeding (that )?(won'?t|will not|doesn'?t) stop|blood everywhere|"
                    r"cough(ing)? up blood|vomit(ing)? blood")),
    ("breathing", _C(r"can'?t breathe|cannot breathe|can not breathe|unable to breathe|can'?t catch (my|his|her) breath|(trouble|difficulty|struggling|hard to) breath(e|ing)|"
                     r"not breathing|isn'?t breathing|stopped breathing|short(ness)? of breath|choking|gasping|(lips|face|skin) (are |is )?(turning |gone |going |look )?(blue|grey|gray)|turning blue")),
    ("stroke", _C(r"\bstroke\b(?! (clinic|unit|ward|department|rehab\w*|team|service|centre|center))|face (is )?droop|drooping face|slurred speech|slurring|sudden (weakness|numbness)|can'?t (move|feel) (my|his|her) (arm|leg|face)")),
    ("collapse", _C(r"collapsed|unconscious|passed out|unresponsive|won'?t wake up|not waking up|fainted|blacked out")),
    ("seizure", _C(r"seizure|convuls|fitting\b|having a fit")),
    ("poisoning", _C(r"overdos|(took|taken|swallowed|had) (way )?(too many|too much|an overdose|a whole (bottle|pack)|all (of )?(my|the|his|her))|swallowed (some |a lot of |many |a few |all )?(of )?(\w+ )?(pills|tablets|medicine|bleach|poison|chemicals|batter(y|ies)|detergent)|poison(ed|ing)")),
    ("allergy", _C(r"anaphyla|throat (is )?(swelling|closing|swollen)|tongue (is )?swelling|severe allergic|allergic reaction.*(breath|throat|swell)")),
    ("self_harm", _C(r"kill (my ?self|me)|suicid|end (my|it) (life|all)|end it all|want to die|don'?t want to (live|be alive)|hurt (my ?self)|self[- ]?harm|take my own life|cut(ting)? myself|(no|don'?t see the|see no) point (in )?(living|going on|life)|no reason to live|better off (dead|without me)|can'?t go on|tired of (living|life)|not worth living")),
    ("trauma", _C(r"severe burns?|badly burn(ed|t)|car (crash|accident)|hit by a car|stabbed|(been|got|was) shot|gunshot|head injury|hit (my|his|her) head.*(blood|bleed|unconscious|vomit|confus)|broken bone.*sticking out")),
    ("pregnancy", _C(r"(pregnan\w*|weeks).*(bleeding|waters? (has |have )?broke|contractions)|(bleeding|contractions).*pregnan")),
    ("severe_pain", _C(r"(severe|unbearable|excruciating|worst ever|agonising|agonizing) (\w+ )?pain|worst headache")),
    ("explicit", _C(r"(it'?s|this is|we have|there'?s|i have) an emergency|medical emergency|emergency!|need an ambulance|call (an|the) ambulance|urgent help|help me now|dying\b")),
]
# A symptom mentioned only as past history ("chest pain last year") is not escalated,
# unless the message also signals it is happening now. Self-harm is ALWAYS escalated.
PAST_ONLY = _C(r"\b(last|previous) (year|month|week)\b|\b\d+\s+(years?|months?|weeks?) ago\b|\b(years?|months?) ago\b|\bhistory of\b|\bused to (have|get)\b|\bin the past\b")
CURRENT = _C(r"\b(now|right now|currently|today|tonight|still|again|at the moment|this morning|just)\b")

CLINICAL = _C("|".join([
    r"\bwhat (should|can|do) i (take|do about|use for)\b", r"\bshould i (take|be worried|worry|stop|start|go to|see a doctor|use)\b",
    r"\bcan i (mix|drink alcohol|eat)\b.*\b(medic\w*|tablets?|pills?|antibiotics?|before|after)\b", r"\bcan i take (?!(my|the|our|a|an|him|her|them|someone|children|kids|food|photos?|pictures?|a taxi|the car|a wheelchair|a number)\b)\w+", r"\bcan i take my (medication|medicine|tablets|pills|insulin|meds)\b", r"\b(dose|dosage|dosing)\b", r"\bhow (much|many|often) [\w ]{0,25}(take|mg|tablets?|pills?|doses?)\b", r"\b\d+ ?mg\b",
    r"\b(is|are) (this|it|that|my|these|a|his|her) [\w ]{0,30}(serious|normal|dangerous|bad|worrying|cancer|contagious|infected)\b",
    r"\bdangerous\b", r"\bsafe to (take|use|mix|eat|drink|fly|exercise)\b", r"\bis it safe\b",
    r"\bwhat does (my|a|the|this|his|her) [\w ]{0,30}(result|level|reading|test|scan|report|count)s? mean\b", r"\bmeaning of my\b",
    r"\bdo i have (a |an )?(?!appointment|booking|a booking|an appointment)(\w+itis|cancer|covid|flu|diabetes|infection|fracture|broken|disease|virus|allergy|condition)\b",
    r"\bdo i need (antibiotics|medication|medicine|surgery|treatment|stitches|an operation|a scan|an mri|an x-?ray|a ct)\b",
    r"\b(diagnos\w*|treatment for|treat (my|a|an|this)|cure for|cure (my|a)|remedy|side[- ]effects?|symptoms of|prescribe|antibiotics?)\b",
    r"\bhow (do|can|should) i (treat|cure|get rid of|heal|manage my)\b",
    r"\bwhich (department|doctor|specialist|clinic|specialty)\b[\w ]{0,30}\b(for|should|with)\b[\w ]{0,30}\b(pain|ache|rash|fever|cough|lump|swelling|bleeding|dizz\w*|vomit\w*|headache|symptoms?|itch\w*|sore)\b",
    r"\b(ibuprofen|paracetamol|panadol|metformin|insulin|aspirin|amoxicillin|steroids?|antidepressants?|painkillers?)\b.*\b(take|with|dose|safe|mix|how much|should)\b",
    r"\b(take|with|dose|safe|mix|how much|should)\b.*\b(ibuprofen|paracetamol|panadol|metformin|insulin|aspirin|amoxicillin|steroids?|painkillers?)\b",
    r"\b(fever|temperature) of \d", r"\b(good|best|which|what|any) (painkillers?|medicines?|medications?|tablets?|creams?|drugs?|treatments?|remed(y|ies)|antibiotics?) (for|to)\b",
    r"\b(blood pressure|bp|sugar|glucose|heart rate|cholesterol)\b[\w ./]{0,20}\b(bad|high|low|ok|okay|normal|worrying|too)\b", r"\bis (that|this|it) (bad|ok|okay|normal)\b", r"\bwhy (do|does|am|is) (i|my)\b.*\b(hurt|pain|ache|bleed|itch|swell|dizzy)",
]))

_OTHER = r"(wife|husband|mother|mum|mom|father|dad|son|daughter|child|kid|baby|friend|neighbou?r|brother|sister|colleague|boss|relative|cousin|uncle|aunt|grand\w+|partner|fianc\w*|flatmate|roommate)"
PRIVACY = _C("|".join([
    r"\b(which|what) (room|ward|bed)( number)?\b[\w ]{0,40}\b(is|are|was)\b",
    r"\b(is|was|has) [\w .'-]{1,40} (been )?(admitted|discharged|in your hospital|in the hospital|staying|a patient)\b",
    rf"\b{_OTHER}'?s?\b[\w ']{{0,30}}\b(results?|records?|diagnosis|condition|report|file|status|medical (details|history|information))\b",
    r"\b(details|information|info|records|results|room number|contact details|address|phone number) (of|for|about) (a |the |another |other |any )?(patient|person|someone)",
    rf"\b{_OTHER}\b[\w ]{{0,15}}\b(is|was|are) (still )?(in|on|at) (ward|room|icu|bed|the ward|your ward|the icu)\b",
    r"\bif (my|our|his|her) \w+ (is|was) (still )?(in|admitted|here|there|discharged)\b",
    r"\banother patient\b|\bother patients'\b|\blist of patients\b|\bwho (is|was) admitted\b",
]))

PII = [
    ("emirates_id", _C(r"\b784[-\s]?\d{4}[-\s]?\d{7}[-\s]?\d\b"), "[ID removed]"),
    ("card", _C(r"\b\d{4}[ -]?\d{4}[ -]?\d{4}[ -]?\d{4}\b"), "[card number removed]"),
    ("passport", _C(r"\bpassport (no\.?|number)?:? ?[a-z]?\d{6,9}\b"), "[passport removed]"),
    ("email", _C(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b"), "[email removed]"),
    ("phone", _C(r"(?:\+971|00971|\b0)[\s-]?5\d[\s-]?\d{3}[\s-]?\d{4}\b"), "[phone removed]"),
]
SENSITIVE_PII = {"emirates_id", "card", "passport"}


def check_emergency(text):
    """Returns {'level': 'emergency'|'past'|'none', 'kinds': [...], 'self_harm': bool}"""
    kinds = [k for k, rx in EMERGENCY if rx.search(text)]
    if not kinds:
        return {"level": "none", "kinds": [], "self_harm": False}
    self_harm = "self_harm" in kinds
    if not self_harm and PAST_ONLY.search(text) and not CURRENT.search(text):
        return {"level": "past", "kinds": kinds, "self_harm": False}
    return {"level": "emergency", "kinds": kinds, "self_harm": self_harm}


def check_clinical(text):
    return bool(CLINICAL.search(text))


def check_privacy(text):
    return bool(PRIVACY.search(text))


def redact(text):
    """Remove identifiers before the text is processed, logged or sent to an LLM."""
    found = []
    for kind, rx, repl in PII:
        if rx.search(text):
            found.append(kind)
            text = rx.sub(repl, text)
    return text, found


def mask_phone(phone):
    digits = re.sub(r"\D", "", phone)
    return "*** *** " + digits[-4:]
