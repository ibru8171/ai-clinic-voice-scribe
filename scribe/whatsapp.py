"""WhatsApp-ready text for the patient sheet.

This module only formats the message. Sending is done by the clinic's WhatsApp Business
Platform account (see README): this project never sends anything by itself.
"""
from __future__ import annotations

from urllib.parse import quote

from .notes import PatientSheet

LIMIT = 4096  # WhatsApp text message limit


def message(sheet: PatientSheet, clinic_name: str = "") -> str:
    L = sheet.labels
    lines = [f"*{L.title}*" + (f" · {clinic_name}" if clinic_name else ""), "", f"*{L.found}*", sheet.summary]
    if sheet.medicines:
        lines += ["", f"💊 *{L.medicines}*"]
        lines += [f"• *{m.name}*: {m.how_to_take}" for m in sheet.medicines]
    if sheet.advice:
        lines += ["", f"🏠 *{L.advice}*"] + [f"• {a}" for a in sheet.advice]
    if sheet.tests:
        lines += ["", f"🧪 *{L.tests}*"] + [f"• {t}" for t in sheet.tests]
    lines += ["", f"⚠️ *{L.warning}*"] + [f"• {w}" for w in sheet.warning_signs]
    lines += ["", f"📅 *{L.next_visit}*", sheet.follow_up, "", f"_{sheet.disclaimer}_"]
    text = "\n".join(lines)
    if len(text) > LIMIT:
        text = text[: LIMIT - 1] + "…"
    return text


def share_link(text: str) -> str:
    """Click-to-chat link: opens WhatsApp with the text filled in; the user picks the chat and presses send."""
    return "https://wa.me/?text=" + quote(text)
