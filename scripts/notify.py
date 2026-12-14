"""Notifications: Telegram (main) and optional email (SMTP).

Telegram: secrets TELEGRAM_BOT_TOKEN + TELEGRAM_CHAT_ID
Email:    secrets SMTP_USER + SMTP_PASSWORD (Gmail app password) + NOTIFY_EMAIL
Anything not configured is silently skipped.
"""
import os
import smtplib
from email.message import EmailMessage

import telegram


def email(subject: str, body: str):
    user, pwd, to = (os.environ.get(k) for k in ("SMTP_USER", "SMTP_PASSWORD", "NOTIFY_EMAIL"))
    if not (user and pwd and to):
        return
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, user, to
    msg.set_content(body)
    try:
        with smtplib.SMTP_SSL(os.environ.get("SMTP_HOST", "smtp.gmail.com"), 465, timeout=30) as s:
            s.login(user, pwd)
            s.send_message(msg)
        print("Email sent")
    except Exception as e:
        print("Email failed:", e)


def send(subject: str, body: str):
    telegram.send_text(f"{subject}\n\n{body}")
    email(subject, body)
