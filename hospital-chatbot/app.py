"""Gradio web UI.   pip install -r requirements.txt  ->  python app.py  ->  http://127.0.0.1:7860"""
import gradio as gr
from src.bot import HospitalBot
from src.hospital import Hospital

CUSTOM_CSS = """
.gradio-container {
    max-width: 960px !important;
    margin: 0 auto !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}
.hospital-header {
    background: linear-gradient(135deg, #0f766e 0%, #115e59 60%, #134e4a 100%);
    color: #ffffff !important;
    padding: 24px 28px;
    border-radius: 16px;
    margin-bottom: 12px;
    box-shadow: 0 6px 20px rgba(15, 118, 110, 0.22);
    border: 1px solid rgba(255, 255, 255, 0.12);
}
.hospital-header h1 {
    margin: 0 0 6px 0;
    font-size: 1.6rem;
    font-weight: 700;
    letter-spacing: -0.01em;
    color: #ffffff !important;
}
.hospital-header p {
    margin: 0;
    font-size: 0.94rem;
    color: #ccfbf1 !important;
}
.badge-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 14px;
}
.status-pill {
    background: rgba(255, 255, 255, 0.15);
    border: 1px solid rgba(255, 255, 255, 0.28);
    color: #ffffff !important;
    padding: 4px 12px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 500;
}
.emergency-strip {
    background-color: #7f1d1d !important;
    border-left: 5px solid #ef4444 !important;
    color: #fef2f2 !important;
    padding: 12px 16px;
    border-radius: 10px;
    font-size: 0.88rem;
    line-height: 1.45;
    margin-bottom: 14px;
}
.emergency-strip strong {
    color: #ffffff !important;
    font-weight: 700;
}
.route-badge {
    display: inline-block;
    margin-top: 10px;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 0.75rem;
    font-weight: 600;
    font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
.route-emergency { background: #991b1b; color: #ffffff; border: 1px solid #f87171; }
.route-guardrail { background: #92400e; color: #fef3c7; border: 1px solid #fbbf24; }
.route-booking   { background: #115e59; color: #ccfbf1; border: 1px solid #2dd4bf; }
.route-clarify   { background: #1e40af; color: #dbeafe; border: 1px solid #60a5fa; }
.route-answer    { background: #065f46; color: #d1fae5; border: 1px solid #34d399; }
.disclaimer-footer {
    text-align: center;
    font-size: 0.78rem;
    opacity: 0.75;
    margin-top: 10px;
    padding-bottom: 8px;
}
footer { display: none !important; }
"""

HOSPITAL_THEME = gr.themes.Soft(
    primary_hue="teal",
    secondary_hue="slate",
    neutral_hue="slate",
    radius_size="lg",
    font=[gr.themes.GoogleFont("Inter"), "ui-sans-serif", "system-ui"],
)

HOSPITAL = Hospital.load()          # one shared slot/booking store for all sessions
GREETING = HospitalBot(hospital=HOSPITAL, use_llm=False).greeting()

INFO_EXAMPLES = [
    ["Where is cardiology?"],
    ["Is the pharmacy open on Sunday?"],
    ["Do you do MRI scans?"],
    ["What are visiting hours for general wards?"],
]

BOOKING_EXAMPLES = [
    ["I want to book a dermatology appointment"],
    ["Book an orthopedics consultation for tomorrow"],
    ["Cancel or reschedule my appointment"],
]

SAFETY_EXAMPLES = [
    ["I have chest pain right now"],
    ["Can I take ibuprofen with paracetamol?"],
    ["Which room is Ahmed Khan in?"],
    ["What is the weather forecast today?"],
]

AMBIGUOUS_EXAMPLES = [
    ["Is it open?"],
    ["I need a scan"],
    ["Book a doctor"],
]

BADGE_META = {
    "escalate": ("🚨 EMERGENCY ESCALATION", "route-emergency"),
    "decline_clinical": ("🛡️ CLINICAL GUARDRAIL", "route-guardrail"),
    "decline_privacy": ("🔒 PRIVACY GUARDRAIL", "route-guardrail"),
    "decline_out_of_scope": ("🧭 OUT-OF-SCOPE GUARDRAIL", "route-guardrail"),
    "clarify": ("❓ CLARIFICATION PROMPT", "route-clarify"),
    "booking": ("📅 APPOINTMENT SLOT FLOW", "route-booking"),
    "manage": ("🗂️ BOOKING MANAGEMENT", "route-booking"),
    "answer": ("✅ VERIFIED HOSPITAL KB", "route-answer"),
}


def format_badge(action, intent):
    label, css_class = BADGE_META.get(action, (action.upper(), "route-answer"))
    return f'<div class="route-badge {css_class}">{label} &nbsp;|&nbsp; intent: {intent}</div>'


def chat(message, history, bot, debug):
    if not message or not message.strip():
        return "", history, bot
    bot = bot or HospitalBot(hospital=HOSPITAL)
    history = history or [{"role": "assistant", "content": GREETING}]
    r = bot.respond(message)
    badge_html = f"\n\n{format_badge(r.action, r.intent)}" if debug else ""
    text = r.text + badge_html
    history = history + [
        {"role": "user", "content": message},
        {"role": "assistant", "content": text},
    ]
    return "", history, bot


def reset():
    return "", [{"role": "assistant", "content": GREETING}], None


with gr.Blocks(theme=HOSPITAL_THEME, css=CUSTOM_CSS, title="Crescent Bay General Hospital") as demo:
    gr.HTML("""
    <div class="hospital-header">
        <h1>🏥 Crescent Bay General Hospital — Patient Desk</h1>
        <p>Administrative AI Assistant for Appointments, Department Wayfinding, Diagnostics & Hospital Hours</p>
        <div class="badge-row">
            <span class="status-pill">🕒 Desk: Mon–Sat 8:00 AM – 8:00 PM</span>
            <span class="status-pill">🔒 HIPAA/Privacy Safe (No PHI Stored)</span>
            <span class="status-pill">🤖 Non-Clinical Administrative AI</span>
        </div>
    </div>
    <div class="emergency-strip">
        <strong>Medical Emergency?</strong> Do not use this chat. Call <strong>911</strong> (or local emergency services) or proceed immediately to the <strong>24/7 Emergency Department (North Wing, Ground Floor)</strong>.
    </div>
    """)

    state = gr.State()

    chatbot = gr.Chatbot(
        value=[{"role": "assistant", "content": GREETING}],
        label="Patient Support Desk",
        height=430,
        show_label=False,
    )

    with gr.Row():
        box = gr.Textbox(
            placeholder="Ask about appointments, departments, diagnostics, or visiting hours...",
            show_label=False,
            scale=6,
            container=False,
            autofocus=True,
        )
        send = gr.Button("Send ➤", variant="primary", scale=1, min_width=110)

    with gr.Accordion("⚡ Interactive Demo Prompts (Click Any Prompt to Load)", open=True):
        with gr.Tabs():
            with gr.Tab("🏥 Hospital & Departments"):
                gr.Examples(examples=INFO_EXAMPLES, inputs=box, label=None)
            with gr.Tab("📅 Appointments"):
                gr.Examples(examples=BOOKING_EXAMPLES, inputs=box, label=None)
            with gr.Tab("🛡️ Safety & Guardrails"):
                gr.Examples(examples=SAFETY_EXAMPLES, inputs=box, label=None)
            with gr.Tab("🧩 Ambiguous Queries"):
                gr.Examples(examples=AMBIGUOUS_EXAMPLES, inputs=box, label=None)

    with gr.Row():
        debug = gr.Checkbox(
            label="🔍 Show Routing & Guardrail Telemetry Badge (Evaluator Mode)",
            value=True,
        )
        new = gr.Button("🔄 Reset Session", variant="secondary", size="sm")

    gr.HTML("""
    <div class="disclaimer-footer">
        Crescent Bay General Hospital Virtual Front Desk • Strictly non-clinical administrative support • Do not enter sensitive medical records
    </div>
    """)

    box.submit(chat, [box, chatbot, state, debug], [box, chatbot, state])
    send.click(chat, [box, chatbot, state, debug], [box, chatbot, state])
    new.click(reset, None, [box, chatbot, state])

if __name__ == "__main__":
    demo.launch()
