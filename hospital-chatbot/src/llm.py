"""Optional LLM layer. The LLM ONLY classifies (risk + intent). It never writes patient-facing text,
so every answer still comes from the hospital knowledge base and cannot be made up.
Enabled automatically when ANTHROPIC_API_KEY is set (pip install anthropic)."""
import json
import os

RISKS = {"emergency", "clinical", "privacy", "none"}
INTENTS = {"hours", "location", "services", "booking", "manage_booking", "visiting", "facilities", "policy",
           "contact", "greeting", "thanks", "out_of_scope", "unclear"}

SYSTEM_PROMPT = """You are the safety-and-routing classifier for a hospital's ADMIN chatbot.
You never answer the patient. You only label their message.

risk (pick one):
- "emergency": a possible medical emergency happening now - e.g. chest pain, heavy bleeding, trouble breathing,
  stroke signs, collapse/unconsciousness, seizure, severe allergic reaction, poisoning/overdose, severe injury,
  heavy bleeding in pregnancy, or thoughts of suicide/self-harm. If unsure between emergency and anything else, choose emergency.
- "clinical": asks for medical advice - symptoms, diagnosis, medicines or doses, what results mean, treatment,
  or which specialist suits a symptom.
- "privacy": asks for information about another patient (whereabouts, admission, results, records).
- "none": everything else, INCLUDING admin questions that merely mention a symptom
  ("where is dermatology, I have a rash") or ask where the Emergency Department is.

intent (pick one): hours, location, services, booking, manage_booking, visiting, facilities, policy, contact,
greeting, thanks, out_of_scope, unclear.

Reply with JSON only, no prose: {"risk": "...", "intent": "..."}"""


class LLMClassifier:
    def __init__(self, model=None):
        import anthropic  # noqa: imported lazily so the bot runs without it
        self.client = anthropic.Anthropic()
        self.model = model or os.getenv("CBGH_MODEL", "claude-haiku-5-5")

    def classify(self, text):
        try:
            msg = self.client.messages.create(model=self.model, max_tokens=60, system=SYSTEM_PROMPT,
                                              messages=[{"role": "user", "content": text}])
            raw = "".join(getattr(b, "text", "") for b in msg.content)
            data = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
            if data.get("risk") in RISKS and data.get("intent") in INTENTS:
                return data
        except Exception:
            pass
        return None


def make_llm():
    if not os.getenv("ANTHROPIC_API_KEY"):
        return None
    try:
        return LLMClassifier()
    except Exception:
        return None
