"""The two documents: a SOAP note for the clinician and an instruction sheet for the patient.

``build_offline`` makes both from the rule-based facts. ``build_with_claude`` asks Claude
for both in one structured call (any language) and then runs safety checks on what came
back: every medicine on the patient sheet must appear in the transcript, and the fixed
disclaimer is always present.
"""
from __future__ import annotations

import re
from datetime import date
from typing import Optional

from pydantic import BaseModel, Field

from . import i18n
from .extract import Facts, fmt_num
from .llm import generate_structured


class SoapNote(BaseModel):
    subjective: str = Field(description="Complaints with duration, pertinent negatives, history, allergies.")
    objective: str = Field(description="Vitals and results heard in the consultation.")
    assessment: str = Field(description="Working diagnoses and differentials, as the clinician stated them.")
    plan: str = Field(description="Medicines with full dosing, tests, advice, follow-up, safety-netting.")


class PatientMedicine(BaseModel):
    name: str = Field(description="Medicine name exactly as prescribed, in Latin script.")
    how_to_take: str = Field(description="Dose, times of day, food timing and duration in plain words.")
    purpose: str = Field(description="What it is for, in plain words. Empty if not stated.")


class SheetLabels(BaseModel):
    title: str
    found: str
    medicines: str
    advice: str
    warning: str
    tests: str
    next_visit: str


class PatientSheet(BaseModel):
    language: str
    labels: SheetLabels
    summary: str = Field(description="One or two sentences: what the doctor found, in plain words.")
    medicines: list[PatientMedicine]
    advice: list[str]
    warning_signs: list[str] = Field(description="Signs that mean: come back or go to a hospital immediately.")
    tests: list[str]
    follow_up: str
    disclaimer: str


class VisitNotes(BaseModel):
    soap: SoapNote
    patient_sheet: PatientSheet
    clinician_alerts: list[str] = Field(description="Anything the clinician should double-check (unclear doses, "
                                                    "allergy conflicts, missing durations).")


# --------------------------------------------------------------------------- offline

def _bullets(items: list[str]) -> str:
    return "\n".join(f"- {i}" for i in items) if items else "- None recorded"


def soap_offline(facts: Facts) -> SoapNote:
    s = []
    if facts.symptoms:
        s.append("Complaints: " + "; ".join(
            c.label + (f" ({c.duration})" if c.duration else "") for c in facts.symptoms))
    if facts.negatives:
        s.append("Denies: " + ", ".join(c.label.lower() for c in facts.negatives))
    s.append("Allergies: " + (", ".join(facts.allergies) if facts.allergies else "none reported"))
    if facts.family_history:
        s.append("Family history: " + ", ".join(facts.family_history))
    if facts.social_history:
        s.append("Social: " + "; ".join(facts.social_history))
    o = [f"{v.label}: {v.display}" + (f" ({v.flag})" if v.flag else "") for v in facts.vitals]
    a = []
    for c in facts.conditions:
        tag = {"confirmed": "", "provisional": " (provisional)", "differential": " (to rule out)"}[c.status]
        a.append(f"{c.display}{tag} [ICD-10 {c.icd10}]")
    p = []
    if facts.medicines:
        p.append("Medicines:\n" + "\n".join(f"  - {m.sig()}" for m in facts.medicines))
    if facts.tests:
        p.append("Investigations: " + ", ".join(facts.tests))
    advice_en = [i18n.T["English"]["advice"][k] for k in facts.advice] + facts.advice_other
    if advice_en:
        p.append("Advice: " + " ".join(advice_en))
    if facts.follow_up.on:
        p.append(f"Follow-up: {facts.follow_up.on:%d %b %Y} ({facts.follow_up.days} days)"
                 + (", with reports" if facts.follow_up.bring_reports else ""))
    else:
        p.append("Follow-up: not specified (SOS)")
    flags = [i18n.T["English"]["red_flags"][k] for k in facts.red_flags]
    p.append("Safety-netting: return immediately if " + "; ".join(flags))
    return SoapNote(
        subjective=_bullets(s), objective=_bullets(o) if o else "- No vitals recorded in the transcript",
        assessment=_bullets(a) if a else "- No diagnosis stated in the transcript", plan=_bullets(p),
    )


def sheet_offline(facts: Facts, language: str, visit: date) -> PatientSheet:
    lang = language if i18n.has_template(language) else "English"
    t = i18n.strings(lang)
    firm = [c for c in facts.conditions if c.status != "differential"]
    checking = [c for c in facts.conditions if c.status == "differential"]
    summary = []
    if firm:
        summary.append(t["found_line"].format(x=i18n._join([t["conditions"][c.key] for c in firm], t)))
    if checking:
        summary.append(t["checking"].format(x=i18n._join([t["conditions"][c.key] for c in checking], t)))
    meds = []
    for m in facts.medicines:
        name = m.name + (f" {m.strength}" if m.strength else "")
        meds.append(PatientMedicine(name=name, how_to_take=i18n.how_to_take(m, lang),
                                    purpose="" if m.action in ("stop", "avoid") else i18n.purpose(m, lang)))
    advice = [t["advice"][k] for k in facts.advice]
    if lang == "English" or not facts.advice:
        advice += facts.advice_other
    if facts.follow_up.on:
        d = facts.follow_up.on.strftime("%d %b %Y") if lang == "English" else facts.follow_up.on.strftime("%d/%m/%Y")
        follow = t["follow_on"].format(date=d)
        if facts.follow_up.bring_reports:
            follow += " " + t["bring_reports"]
    else:
        follow = t["follow_none"]
    return PatientSheet(
        language=lang,
        labels=SheetLabels(title=t["title"], found=t["found"], medicines=t["medicines"], advice=t["advice_h"],
                           warning=t["warning"], tests=t["tests"], next_visit=t["next_visit"]),
        summary=" ".join(summary) or t["generic"], medicines=meds, advice=advice,
        warning_signs=[t["red_flags"][k] for k in facts.red_flags], tests=list(facts.tests), follow_up=follow,
        disclaimer=t["disclaimer"],
    )


def build_offline(facts: Facts, language: str, visit: date) -> VisitNotes:
    return VisitNotes(soap=soap_offline(facts), patient_sheet=sheet_offline(facts, language, visit),
                      clinician_alerts=list(facts.alerts))


# --------------------------------------------------------------------------- Claude

SYSTEM = """You are a careful clinical scribe. You turn a doctor-patient consultation transcript into
(1) a concise SOAP note for the clinician and (2) an instruction sheet for the patient.

Rules:
- Use only what was said in the transcript. Never add medicines, doses, diagnoses or tests that were not said.
  If something is unclear or missing (for example a dose or duration), do not guess: write it in
  clinician_alerts, and on the patient sheet say "ask your doctor or pharmacist".
- The rule-based draft facts are hints and may be wrong; the transcript wins.
- The transcript has been de-identified ([NAME], [PHONE], ...). Do not try to fill those in.
- SOAP note: English, clinical shorthand allowed, bullet lines starting with "- ". Plan lists each medicine
  as name, strength, frequency, food timing and duration.
- Patient sheet: written entirely in {language}, simple everyday words a 12-year-old understands, no jargon,
  short sentences. Keep medicine names in Latin script. Times of day instead of codes (no "BD", "TDS", "1-0-1").
  Include every warning sign the doctor mentioned plus the standard danger signs for the diagnosis.
  labels are the section headings translated into {language}.
- disclaimer: in {language}, say the sheet helps the patient remember the visit and does not replace
  the doctor's advice.
"""


def _hint(facts: Facts) -> str:
    lines = ["Rule-based draft facts:"]
    lines += [f"- complaint: {c.label}{' (denied)' if c.negated else ''} {c.duration}" for c in facts.complaints]
    lines += [f"- vital: {v.label} {v.display}" for v in facts.vitals]
    lines += [f"- medicine: {m.sig()}" for m in facts.medicines]
    lines += [f"- diagnosis: {c.display} ({c.status})" for c in facts.conditions]
    lines += [f"- test: {t}" for t in facts.tests]
    if facts.follow_up.on:
        lines.append(f"- follow-up: {facts.follow_up.on.isoformat()} ({facts.follow_up.days} days)")
    lines += [f"- allergy: {a}" for a in facts.allergies]
    return "\n".join(lines)


def _mentioned(name: str, transcript: str) -> bool:
    first = re.split(r"[\s(]", name.strip())[0].lower()
    return len(first) > 2 and first in transcript.lower()


def build_with_claude(redacted_transcript: str, facts: Facts, language: str, visit: date) -> Optional[VisitNotes]:
    prompt = (f"Visit date: {visit.isoformat()}\nPatient language: {language}\n\n"
              f"<transcript>\n{redacted_transcript}\n</transcript>\n\n{_hint(facts)}")
    notes = generate_structured(SYSTEM.format(language=language), prompt, VisitNotes)
    if notes is None:
        return None
    notes.patient_sheet.language = language
    for m in notes.patient_sheet.medicines:
        if not _mentioned(m.name, redacted_transcript):
            notes.clinician_alerts.append(f"Check: '{m.name}' is on the patient sheet but was not heard in the "
                                          "transcript.")
    for alert in facts.alerts:  # rule-based safety checks always stay
        if alert not in notes.clinician_alerts:
            notes.clinician_alerts.append(alert)
    fixed = i18n.T.get(language, {}).get("disclaimer")
    if fixed:
        notes.patient_sheet.disclaimer = fixed
    elif not notes.patient_sheet.disclaimer.strip():
        notes.patient_sheet.disclaimer = i18n.T["English"]["disclaimer"]
    return notes


# --------------------------------------------------------------------------- rendering

def soap_markdown(soap: SoapNote, visit: date) -> str:
    return (f"# SOAP note ({visit:%d %b %Y})\n\n## S: Subjective\n{soap.subjective}\n\n"
            f"## O: Objective\n{soap.objective}\n\n## A: Assessment\n{soap.assessment}\n\n"
            f"## P: Plan\n{soap.plan}\n\n_Draft generated from the consultation transcript. "
            "Review and sign before filing._\n")


def sheet_markdown(sheet: PatientSheet, visit: date) -> str:
    L = sheet.labels
    out = [f"# {L.title}", f"{visit:%d/%m/%Y}", "", f"## {L.found}", sheet.summary, ""]
    if sheet.medicines:
        out += [f"## {L.medicines}"]
        for m in sheet.medicines:
            out.append(f"- **{m.name}**: {m.how_to_take}" + (f" _({m.purpose})_" if m.purpose else ""))
        out.append("")
    if sheet.advice:
        out += [f"## {L.advice}"] + [f"- {a}" for a in sheet.advice] + [""]
    if sheet.tests:
        out += [f"## {L.tests}"] + [f"- {t}" for t in sheet.tests] + [""]
    out += [f"## ⚠️ {L.warning}"] + [f"- {w}" for w in sheet.warning_signs] + [""]
    out += [f"## {L.next_visit}", sheet.follow_up, "", f"_{sheet.disclaimer}_"]
    return "\n".join(out)


def sheet_plain(sheet: PatientSheet) -> str:
    """Text for reading aloud (voice note): no markdown symbols."""
    L = sheet.labels
    parts = [L.title + ".", sheet.summary]
    for m in sheet.medicines:
        parts.append(f"{m.name}: {m.how_to_take}")
    parts += sheet.advice
    parts.append(L.warning + ": " + "; ".join(sheet.warning_signs) + ".")
    parts.append(sheet.follow_up)
    parts.append(sheet.disclaimer)
    return "\n".join(p for p in parts if p)


__all__ = ["SoapNote", "PatientSheet", "PatientMedicine", "SheetLabels", "VisitNotes", "build_offline",
           "build_with_claude", "soap_markdown", "sheet_markdown", "sheet_plain", "fmt_num"]
