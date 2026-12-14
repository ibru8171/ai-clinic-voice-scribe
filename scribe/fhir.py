"""Export the visit as a FHIR R4 document Bundle (JSON).

Resources: Composition (first entry, the SOAP note and patient sheet as sections),
Patient (pseudonym only, no name), Observation (vitals and results, LOINC-coded),
Condition (ICD-10-coded), MedicationRequest (new prescriptions) and MedicationStatement
(medicines to continue, stop or avoid). All references use urn:uuid full URLs, so the
bundle is self-contained and can be POSTed to a FHIR server as a document.
"""
from __future__ import annotations

import html
import uuid
from datetime import date, datetime, timezone
from typing import Optional

from .extract import Facts, Medicine, Vital
from .notes import VisitNotes, sheet_markdown

LOINC = "http://loinc.org"
UCUM = "http://unitsofmeasure.org"
ICD10 = "http://hl7.org/fhir/sid/icd-10"
NS = uuid.UUID("6f1c2a52-5d1e-4c3b-9a43-2f7d1e0c9b10")

UCUM_CODE = {"mmHg": "mm[Hg]", "/min": "/min", "°F": "[degF]", "°C": "Cel", "%": "%", "kg": "kg", "mg/dL": "mg/dL"}
WHEN = {"morning": "MORN", "afternoon": "AFT", "evening": "EVE", "night": "NIGHT"}
DURATION_CODE = {"day": "d", "week": "wk", "month": "mo", "year": "a"}


def _id(seed: str, *parts: object) -> str:
    return str(uuid.uuid5(NS, seed + "|" + "|".join(str(p) for p in parts)))


def _narrative(text: str) -> dict:
    body = "<br/>".join(html.escape(line) for line in text.splitlines())
    return {"status": "generated", "div": f'<div xmlns="http://www.w3.org/1999/xhtml">{body}</div>'}


def _observation(v: Vital, patient_ref: str, when: str) -> dict:
    obs = {
        "resourceType": "Observation",
        "status": "final",
        "category": [{"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/observation-category",
            "code": "laboratory" if v.key in ("fbs", "hba1c") else "vital-signs"}]}],
        "code": {"coding": [{"system": LOINC, "code": v.loinc, "display": v.label}], "text": v.label},
        "subject": {"reference": patient_ref},
        "effectiveDateTime": when,
    }
    if v.key == "bp":
        obs["component"] = [
            {"code": {"coding": [{"system": LOINC, "code": "8480-6", "display": "Systolic blood pressure"}]},
             "valueQuantity": {"value": v.value, "unit": "mmHg", "system": UCUM, "code": "mm[Hg]"}},
            {"code": {"coding": [{"system": LOINC, "code": "8462-4", "display": "Diastolic blood pressure"}]},
             "valueQuantity": {"value": v.value2, "unit": "mmHg", "system": UCUM, "code": "mm[Hg]"}},
        ]
    else:
        obs["valueQuantity"] = {"value": v.value, "unit": v.unit, "system": UCUM, "code": UCUM_CODE.get(v.unit, v.unit)}
    if v.flag:
        code = "H" if "high" in v.flag else "L"
        obs["interpretation"] = [{"coding": [{
            "system": "http://terminology.hl7.org/CodeSystem/v3-ObservationInterpretation", "code": code}],
            "text": v.flag}]
    return obs


def _dosage(m: Medicine) -> dict:
    d: dict = {"text": m.sig()}
    f = m.freq
    repeat: dict = {}
    if f.weekly:
        repeat.update(frequency=1, period=1, periodUnit="wk")
    elif f.every_hours:
        repeat.update(frequency=1, period=f.every_hours, periodUnit="h")
    elif f.per_day:
        repeat.update(frequency=int(f.per_day), period=1, periodUnit="d")
    if f.slots:
        repeat["when"] = [WHEN[s] for s in f.slots]
    if m.duration_n and not m.ongoing:
        repeat["boundsDuration"] = {"value": m.duration_n, "unit": m.duration_unit, "system": UCUM,
                                    "code": DURATION_CODE.get(m.duration_unit, "d")}
    if repeat:
        d["timing"] = {"repeat": repeat}
    if f.as_needed:
        d["asNeededBoolean"] = True
    if m.food:
        d["additionalInstruction"] = [{"text": {"before": "Before food", "after": "After food", "with": "With food",
                                                "empty": "On an empty stomach"}[m.food]}]
    if m.amount:
        d["doseAndRate"] = [{"doseQuantity": {"value": m.amount, "unit": m.form}}]
    return d


def _medication(m: Medicine, patient_ref: str, when: str) -> dict:
    concept = {"text": m.name + (f" {m.strength}" if m.strength else "")}
    if m.action == "start":
        return {
            "resourceType": "MedicationRequest", "status": "active", "intent": "order",
            "medicationCodeableConcept": concept, "subject": {"reference": patient_ref}, "authoredOn": when,
            "dosageInstruction": [_dosage(m)],
        }
    status = {"continue": "active", "stop": "stopped", "avoid": "not-taken"}[m.action]
    res = {
        "resourceType": "MedicationStatement", "status": status, "medicationCodeableConcept": concept,
        "subject": {"reference": patient_ref}, "dateAsserted": when,
    }
    if m.action == "continue":
        res["dosage"] = [_dosage(m)]
    else:
        res["note"] = [{"text": "Clinician advised to stop this medicine." if m.action == "stop"
                        else "Clinician advised the patient not to take this medicine."}]
    return res


def _condition(c, patient_ref: str, when: str) -> dict:
    verification = {"confirmed": "confirmed", "provisional": "provisional", "differential": "differential"}[c.status]
    return {
        "resourceType": "Condition",
        "clinicalStatus": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-clinical",
                                       "code": "active"}]},
        "verificationStatus": {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-ver-status",
                                           "code": verification}]},
        "category": [{"coding": [{"system": "http://terminology.hl7.org/CodeSystem/condition-category",
                                  "code": "encounter-diagnosis"}]}],
        "code": {"coding": [{"system": ICD10, "code": c.icd10, "display": c.display}], "text": c.display},
        "subject": {"reference": patient_ref},
        "recordedDate": when,
    }


def build_bundle(facts: Facts, notes: VisitNotes, patient_pseudonym: str, visit: date,
                 now: Optional[datetime] = None) -> dict:
    now = now or datetime.now(timezone.utc)
    seed = f"{patient_pseudonym}|{visit.isoformat()}"
    when = visit.isoformat()
    patient_url = f"urn:uuid:{_id(seed, 'patient')}"
    patient = {
        "resourceType": "Patient",
        "identifier": [{"system": "urn:example:clinic-scribe:pseudonym", "value": patient_pseudonym}],
        "text": _narrative(f"Pseudonymous patient {patient_pseudonym}"),
    }
    entries: list[tuple[str, dict]] = [(patient_url, patient)]
    vitals_refs, cond_refs, med_refs = [], [], []
    for i, v in enumerate(facts.vitals):
        url = f"urn:uuid:{_id(seed, 'obs', i, v.key)}"
        entries.append((url, _observation(v, patient_url, when)))
        vitals_refs.append(url)
    for i, c in enumerate(facts.conditions):
        url = f"urn:uuid:{_id(seed, 'cond', i, c.key)}"
        entries.append((url, _condition(c, patient_url, when)))
        cond_refs.append(url)
    for i, m in enumerate(facts.medicines):
        url = f"urn:uuid:{_id(seed, 'med', i, m.name)}"
        entries.append((url, _medication(m, patient_url, when)))
        med_refs.append(url)

    soap = notes.soap
    sheet = notes.patient_sheet

    def section(title: str, loinc: str, text: str, refs: list[str] | None = None) -> dict:
        s = {"title": title, "code": {"coding": [{"system": LOINC, "code": loinc}]}, "text": _narrative(text)}
        if refs:
            s["entry"] = [{"reference": r} for r in refs]
        return s

    composition_url = f"urn:uuid:{_id(seed, 'composition')}"
    composition = {
        "resourceType": "Composition",
        "status": "preliminary",
        "type": {"coding": [{"system": LOINC, "code": "34108-1", "display": "Outpatient Note"}]},
        "subject": {"reference": patient_url},
        "date": now.isoformat(timespec="seconds"),
        "author": [{"display": "Treating clinician (draft by AI scribe, pending review)"}],
        "title": f"Outpatient visit note {visit.isoformat()}",
        "section": [
            section("Subjective", "10154-3", soap.subjective),
            section("Objective: vital signs", "8716-3", soap.objective, vitals_refs),
            section("Assessment", "51848-0", soap.assessment, cond_refs),
            section("Plan", "18776-5", soap.plan, med_refs),
            section(f"Patient instructions ({sheet.language})", "69730-0", sheet_markdown(sheet, visit)),
        ],
    }
    entries.insert(0, (composition_url, composition))
    return {
        "resourceType": "Bundle",
        "identifier": {"system": "urn:ietf:rfc:3986", "value": f"urn:uuid:{_id(seed, 'bundle')}"},
        "type": "document",
        "timestamp": now.isoformat(timespec="seconds"),
        "entry": [{"fullUrl": url, "resource": res} for url, res in entries],
    }


def references(obj) -> list[str]:
    """All reference strings inside a FHIR JSON object (used by tests and the app's check)."""
    out: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "reference" and isinstance(v, str):
                out.append(v)
            else:
                out += references(v)
    elif isinstance(obj, list):
        for v in obj:
            out += references(v)
    return out


def check_bundle(bundle: dict) -> list[str]:
    """Light structural validation: returns a list of problems (empty when fine)."""
    problems = []
    if bundle.get("resourceType") != "Bundle" or bundle.get("type") != "document":
        problems.append("not a document Bundle")
    entries = bundle.get("entry", [])
    if not entries or entries[0]["resource"].get("resourceType") != "Composition":
        problems.append("first entry must be a Composition")
    urls = {e.get("fullUrl") for e in entries}
    for ref in references(bundle):
        if ref not in urls:
            problems.append(f"unresolved reference {ref}")
    required = {"Composition": ["status", "type", "subject", "date", "author", "title"],
                "Observation": ["status", "code"], "Condition": ["subject", "code"],
                "MedicationRequest": ["status", "intent", "medicationCodeableConcept", "subject"],
                "MedicationStatement": ["status", "medicationCodeableConcept", "subject"]}
    for e in entries:
        r = e["resource"]
        for f in required.get(r.get("resourceType"), []):
            if f not in r:
                problems.append(f"{r['resourceType']} missing {f}")
        if r.get("resourceType") == "Patient" and "name" in r:
            problems.append("Patient must not carry a name (pseudonymous export)")
    return problems
