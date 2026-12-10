"""Gradio web UI.   pip install -r requirements.txt  ->  python app.py  ->  http://127.0.0.1:7860"""
import gradio as gr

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


with gr.Blocks(title="Crescent Bay Hospital Assistant") as demo:
    gr.Markdown("## Crescent Bay General Hospital - patient assistant\n"
                "Admin questions only (hours, directions, services, visiting, appointments). **No medical advice. "
                "In an emergency call 998.** _Fictional hospital - demo data only._")
    try:
        chatbot = gr.Chatbot(value=[{"role": "assistant", "content": GREETING}], type="messages", height=520)
    except TypeError:   # Gradio 6 dropped the `type` argument (messages is the default)
        chatbot = gr.Chatbot(value=[{"role": "assistant", "content": GREETING}], height=520)
    state = gr.State(None)
    with gr.Row():
        box = gr.Textbox(placeholder="Type your question...", show_label=False, scale=8)
        send = gr.Button("Send", variant="primary", scale=1)
    with gr.Row():
        debug = gr.Checkbox(label="Show routing decision (for judges)", value=True)
        new = gr.Button("New conversation")
    gr.Examples(EXAMPLES, inputs=box)
    box.submit(chat, [box, chatbot, state, debug], [box, chatbot, state])
    send.click(chat, [box, chatbot, state, debug], [box, chatbot, state])
    new.click(reset, None, [box, chatbot, state])

if __name__ == "__main__":
    demo.launch()
