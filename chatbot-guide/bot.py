import os, hmac, hashlib, logging, threading
import requests, anthropic
from flask import Flask, request

app = Flask(__name__)
logging.basicConfig(filename="chats.log", level=logging.INFO, encoding="utf-8",
                    format="%(asctime)s %(message)s")
ai = anthropic.Anthropic()                      # ANTHROPIC_API_KEY
MODEL = os.environ.get("MODEL", "claude-haiku-5-5")
TOKEN = os.environ["WA_TOKEN"]
PHONE_ID = os.environ["WA_PHONE_ID"]
VERIFY = os.environ["WA_VERIFY_TOKEN"]
APP_SECRET = os.environ["WA_APP_SECRET"].encode()
STAFF = os.environ["STAFF_NUMBER"]
GRAPH = f"https://graph.facebook.com/{os.environ['GRAPH_VERSION']}/{PHONE_ID}/messages"

INFO = open("info.txt", encoding="utf-8").read()
SYSTEM = open("instructions.txt", encoding="utf-8").read() + "\n\nالمعلومات المعتمدة:\n" + INFO
HANDOFF_WORDS = ["شكوى", "إنسان", "موظف", "خصم", "فلوس", "استرجاع"]
seen, paused = set(), set()


def send(to, text):
    r = requests.post(GRAPH, headers={"Authorization": f"Bearer {TOKEN}"}, timeout=20,
                      json={"messaging_product": "whatsapp", "to": to,
                            "type": "text", "text": {"body": text}})
    if not r.ok:
        logging.error("send failed %s %s", r.status_code, r.text)


def handoff(user, text):
    paused.add(user)
    send(user, "هحوّلك لزميلي يساعدك.")
    send(STAFF, f"محتاج متابعة من {user}: {text}")


def handle(user, text):
    logging.info("IN %s %s", user, text)
    if user in paused:                          # الموظف ماسك المحادثة
        return
    if any(w in text for w in HANDOFF_WORDS):
        return handoff(user, text)
    try:
        msg = ai.messages.create(model=MODEL, max_tokens=500, system=SYSTEM,
                                 messages=[{"role": "user", "content": text}])
        answer = "".join(b.text for b in msg.content if b.type == "text").strip()
    except Exception:
        logging.exception("model error")
        return handoff(user, text)
    if not answer or "HANDOFF" in answer:
        return handoff(user, text)
    send(user, answer)
    logging.info("OUT %s %s", user, answer)


@app.get("/webhook")
def verify():
    if request.args.get("hub.verify_token") == VERIFY:
        return request.args.get("hub.challenge", "")
    return "no", 403


@app.post("/webhook")
def webhook():
    sig = "sha256=" + hmac.new(APP_SECRET, request.data, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(sig.encode(), request.headers.get("X-Hub-Signature-256", "").encode()):
        return "bad signature", 403
    for entry in request.json.get("entry", []):
        for change in entry.get("changes", []):
            for m in change.get("value", {}).get("messages", []):
                if m.get("type") != "text" or m["id"] in seen:
                    continue
                seen.add(m["id"])
                threading.Thread(target=handle, args=(m["from"], m["text"]["body"])).start()
    return "ok"


if __name__ == "__main__":
    if os.environ.get("BOT_OFF") != "1":        # زرار الإيقاف
        app.run(port=8000)
