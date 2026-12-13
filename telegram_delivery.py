"""Explicit send to the one configured private chat. Never auto-retry a write."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from urllib.request import Request, urlopen


def main():
    if len(sys.argv) != 2 or not re.fullmatch(r"[A-Za-z0-9_-]{8,100}", sys.argv[1]):
        raise ValueError("Invalid delivery key")
    key = sys.argv[1]
    text = sys.stdin.read(3501).strip()
    token = os.environ["CAREER_RADAR_TELEGRAM_BOT_TOKEN"]
    recipient = os.environ["CAREER_RADAR_TELEGRAM_CHAT_ID"]
    username = os.environ["CAREER_RADAR_TELEGRAM_BOT_USERNAME"]
    if not (0 < len(text) <= 3500 and re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token)
            and re.fullmatch(r"[1-9][0-9]*", recipient) and username):
        raise ValueError("Invalid destination or message")
    cid = int(recipient)

    def api(method, body):
        req = Request("https://api.telegram.org/bot" + token + "/" + method,
                      data=json.dumps(body, ensure_ascii=False).encode(),
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=18) as response:
            reply = json.load(response)
        if reply.get("ok") is not True:
            raise RuntimeError("Telegram request not acknowledged")
        return reply["result"]

    bot = api("getMe", {})
    chat = api("getChat", {"chat_id": cid})
    if bot.get("username") != username or (chat["id"], chat["type"]) != (cid, "private"):
        raise ValueError("Destination not verified")
    directory = Path.home() / ".career-radar" / "receipts"
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / (key + ".json")).open("x", encoding="utf-8") as handle:
        def record(value):
            handle.seek(0)
            json.dump(value, handle)
            handle.truncate()
            handle.flush()
            os.fsync(handle.fileno())
        proof = {"key": key, "sha256": hashlib.sha256(text.encode()).hexdigest(),
                 "status": "attempted; reconcile before retry"}
        record(proof)
        msg = api("sendMessage", {"chat_id": cid, "text": text,
                                 "link_preview_options": {"is_disabled": True}})
        if (msg["chat"]["id"], msg["chat"]["type"], msg["from"]["id"], msg["text"]) != (cid, "private", bot["id"], text):
            raise RuntimeError("Telegram readback mismatch")
        proof.update(status="verified", message_id=msg["message_id"])
        record(proof)
        print(json.dumps(proof))


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print("Delivery stopped: " + type(error).__name__, file=sys.stderr)
        sys.exit(1)
