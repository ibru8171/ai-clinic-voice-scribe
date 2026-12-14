"""One call from transcript to all outputs."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Optional

from . import fhir, whatsapp
from .extract import Facts, extract
from .llm import llm_available
from .notes import VisitNotes, build_offline, build_with_claude
from .redact import Redaction, redact


@dataclass
class Result:
    redaction: Redaction
    facts: Facts
    notes: VisitNotes
    bundle: dict
    whatsapp_text: str
    source: str  # "Claude" or "offline rules"
    language: str
    visit: date


def process(transcript: str, language: str = "English", visit: Optional[date] = None,
            patient_pseudonym: str = "PT-0001", extra_names: Optional[list[str]] = None,
            use_claude: bool = True, clinic_name: str = "") -> Result:
    visit = visit or date.today()
    red = redact(transcript, extra_names)
    facts = extract(red.text, visit)
    notes = None
    if use_claude and llm_available():
        notes = build_with_claude(red.text, facts, language, visit)
    source = "Claude" if notes is not None else "offline rules"
    if notes is None:
        notes = build_offline(facts, language, visit)
    bundle = fhir.build_bundle(facts, notes, patient_pseudonym, visit)
    return Result(red, facts, notes, bundle, whatsapp.message(notes.patient_sheet, clinic_name), source,
                  language, visit)
