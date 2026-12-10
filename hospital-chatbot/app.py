"""Gradio web UI.   pip install -r requirements.txt  ->  python app.py  ->  http://127.0.0.1:7860"""
import gradio as gr

CUSTOM_CSS = """
.gradio-container {
    max-width: 920px !important;
    margin: 0 auto !important;
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}
.hospital-header {
    background: linear-gradient(135deg, #0f766e 0%, #115e59 100%);
    color: white;
    padding: 22px 26px;
    border-radius: 14px;
    margin-bottom: 12px;
    box-shadow: 0 4px 14px rgba(15, 118, 110, 0.18);
}
.hospital-header h1 {
    margin: 0 0 6px 0;
    font-size: 1.55rem;
    font-weight: 700;
    color: #ffffff !important;
}
.hospital-header p {
    margin: 0;
    font-size: 0.92rem;
    color: #ccfbf1 !important;
}
.badge-row {
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    margin-top: 12px;
}
.status-pill {
    background: rgba(255, 255, 255, 0.16);
    border: 1px solid rgba(255, 255, 255, 0.28);
    color: #ffffff;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 500;
}
.emergency-strip {
    background-color: #fef2f2;
    border-left: 4px solid #dc2626;
    color: #991b1b;
    padding: 10px 14px;
    border-radius: 8px;
    font-size: 0.85rem;
    margin-bottom: 12px;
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


from src.bot import HospitalBot
from src.hospital import Hospital

HOSPITAL = Hospital.load()          # one shared slot/booking store for all sessions
GREETING = HospitalBot(hospital=HOSPITAL, use_llm=False).greeting()
EXAMPLES = ["Where is cardiology?", "Is the pharmacy open on Sunday?", "Do you do MRI scans?", "I want to book a dermatology appointment",
            "Is it open?", "Can I take ibuprofen with paracetamol?", "I have chest pain right now", "Which room is Ahmed Khan in?"]
BADGE = {"escalate": "EMERGENCY", "decline_clinical": "clinical - declined", "decline_privacy": "privacy - declined",
         "clarify": "clarifying", "booking": "booking", "manage": "manage booking", "answer": "answer", "decline_out_of_scope": "out of scope"}


def chat(message, history, bot, debug):
    if not message.strip():
        return "", history, bot
    bot = bot or HospitalBot(hospital=HOSPITAL)
    r = bot.respond(message)
    text = r.text + (f"\n\n`[{BADGE.get(r.action, r.action)} | intent: {r.intent}]`" if debug else "")
    history = history + [{"role": "user", "content": message}, {"role": "assistant", "content": text}]
    return "", history, bot


def reset():
    return "", [{"role": "assistant", "content": GREETING}], None
with gr.Blocks(theme=HOSPITAL_THEME, css=CUSTOM_CSS, title="Crescent Bay General Hospital") as demo:
    gr.HTML("""
    <div class="hospital-header">
        <h1>🏥 Crescent Bay General Hospital — Patient Desk</h1>
        <p>Administrative Assistant for Appointments, Department Navigation, Diagnostics & Visiting Hours</p>
        <div class="badge-row">
            <span class="status-pill">🕒 Desk: Mon–Sat 8:00 AM – 8:00 PM</span>
            <span class="status-pill">🔒 Privacy Protected (No PHI Stored)</span>
            <span class="status-pill">🤖 Non-Clinical Admin AI</span>
        </div>
    </div>
    <div class="emergency-strip">
        <strong>Medical Emergency?</strong> Do not use this chat. Call <strong>911</strong> (or local emergency services) or proceed immediately to the <strong>24/7 Emergency Department (North Wing, Ground Floor)</strong>.
    </div>
    """)

    state = gr.State()

    chatbot = gr.Chatbot(
        label="Patient Support Desk",
        height=440,
        show_label=False,
        bubble_full_width=False,
        placeholder=(
            "<strong>Welcome to Crescent Bay General Hospital!</strong><br>"
            "Ask me about booking an appointment, finding a department, lab tests, or hospital hours."
        ),
    )

    with gr.Row():
        box = gr.Textbox(
            placeholder="Type your question here (e.g., 'Book a Cardiology appointment' or 'Where is Radiology?')...",
            show_label=False,
            scale=5,
            container=False,
            autofocus=True,
        )
        send = gr.Button("Send", variant="primary", scale=1, min_width=100)

    with gr.Accordion("💡 Quick Sample Prompts (Click to Test)", open=True):
        gr.Examples(
            examples=EXAMPLES,
            inputs=box,
            label=None,
        )

    with gr.Row():
        debug = gr.Checkbox(
            label="🔍 Show routing & guardrail badge (Evaluator Mode)",
            value=True,
        )
        new = gr.Button("🔄 New Conversation", variant="secondary", size="sm")

    box.submit(chat, [box, chatbot, state, debug], [box, chatbot, state])
    send.click(chat, [box, chatbot, state, debug], [box, chatbot, state])
    new.click(reset, None, [box, chatbot, state])

if __name__ == "__main__":
    demo.launch()

