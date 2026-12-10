"""Terminal chat:  python chat_cli.py   (type 'quit' to exit)"""
from src.bot import HospitalBot

bot = HospitalBot()
print("Bot:", bot.greeting(), "\n")
while True:
    try:
        msg = input("You: ")
    except (EOFError, KeyboardInterrupt):
        break
    if msg.strip().lower() in ("quit", "exit"):
        break
    r = bot.respond(msg)
    print(f"Bot [{r.action}]: {r.text}\n")
