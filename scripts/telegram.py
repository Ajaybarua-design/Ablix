"""Telegram bot: send drafts with Approve/Skip buttons and read the replies.

Secrets: TELEGRAM_BOT_TOKEN (from @BotFather), TELEGRAM_CHAT_ID (your chat id).
No server is needed: button presses are collected by polling getUpdates
from the scheduled workflow (Telegram keeps them for 24 hours).
"""
import os

import requests

API = "https://api.telegram.org/bot{token}/{method}"


def _token() -> str:
    tok = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip().strip('"').strip()
    if tok.lower().startswith("bot") and ":" in tok:
        tok = tok[3:]  # pasted with the 'bot' prefix from the API URL
    return tok


def _chat() -> str:
    return os.environ.get("TELEGRAM_CHAT_ID", "").strip().strip('"').strip()


def configured() -> bool:
    return bool(_token() and _chat())


def check():
    """Raise a clear error if the bot token is wrong."""
    try:
        _call("getMe")
    except RuntimeError as e:
        raise RuntimeError(
            "Telegram bot token galat hai (TELEGRAM_BOT_TOKEN secret dobara check karein: "
            "sirf BotFather wala token, jaise 123456789:AAH..., bina space ke). " + str(e)) from None


def _call(method, **payload):
    r = requests.post(API.format(token=_token(), method=method),
                      json=payload, timeout=40)
    data = r.json()
    if not data.get("ok"):
        raise RuntimeError(f"Telegram {method}: {data}")
    return data["result"]


def send_text(text: str):
    if not configured():
        return
    try:
        _call("sendMessage", chat_id=_chat(), text=text[:4000],
              disable_web_page_preview=True)
    except Exception as e:  # never fail a run because of a notification
        print("Telegram failed:", e)


def send_draft(issue_number: int, image_url: str, header: str, caption: str, edit_url: str):
    """Photo + short header, then the full caption with Approve / Skip buttons."""
    if not configured():
        return False
    chat = _chat()
    buttons = {"inline_keyboard": [
        [{"text": "✅ Approve", "callback_data": f"approve:{issue_number}"},
         {"text": "⏭️ Skip", "callback_data": f"skip:{issue_number}"}],
        [{"text": "✏️ Caption edit करें", "url": edit_url}],
    ]}
    try:
        _call("sendPhoto", chat_id=chat, photo=image_url, caption=header[:1000])
    except Exception as e:
        print("Telegram photo failed (image may still be processing):", e)
        send_text(f"{header}\n🖼️ {image_url}")
    _call("sendMessage", chat_id=chat, text=f"📝 Caption:\n\n{caption}"[:4000],
          reply_markup=buttons, disable_web_page_preview=True)
    return True


def fetch_actions():
    """Return [(action, issue_number_or_None, callback_id)] from the owner's chat.

    Handles button presses and typed replies ('approve' / 'ok' / 'skip').
    Confirms the updates so they are not processed twice.
    """
    if not configured():
        return []
    chat = str(_chat())
    updates = _call("getUpdates", timeout=0, allowed_updates=["message", "callback_query"])
    out = []
    for u in updates:
        if "callback_query" in u:
            cq = u["callback_query"]
            if str(cq["from"]["id"]) != chat:
                continue
            action, _, num = cq.get("data", "").partition(":")
            out.append((action, int(num) if num.isdigit() else None, cq["id"]))
        elif "message" in u:
            m = u["message"]
            if str(m["chat"]["id"]) != chat or not m.get("text"):
                continue
            out.append((m["text"].strip().lower(), None, None))
    if updates:
        _call("getUpdates", offset=updates[-1]["update_id"] + 1, timeout=0)
    return out


def answer(callback_id, text):
    if not callback_id:
        return
    try:
        _call("answerCallbackQuery", callback_query_id=callback_id, text=text[:190])
    except Exception:
        pass  # callback too old; the chat message below still confirms
