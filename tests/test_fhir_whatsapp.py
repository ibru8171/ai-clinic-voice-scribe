import json
from datetime import date

import pytest

from scribe.fhir import check_bundle, references
from scribe.pipeline import process
from scribe.whatsapp import LIMIT, share_link
from tests_helpers import load

VISIT = date(2026, 12, 14)


@pytest.mark.parametrize("name", ["fever_hinglish", "hypertension_followup", "diabetes_new"])
def test_bundle_valid(name):
    b = process(load(name), "English", VISIT, patient_pseudonym="PT-1234").bundle
    assert check_bundle(b) == []
    json.dumps(b)  # serialisable
    entries = b["entry"]
    assert entries[0]["resource"]["resourceType"] == "Composition"
    urls = [e["fullUrl"] for e in entries]
    assert len(urls) == len(set(urls)) and all(u.startswith("urn:uuid:") for u in urls)
    assert set(references(b)) <= set(urls)
    types = [e["resource"]["resourceType"] for e in entries]
    assert types.count("Patient") == 1 and "Observation" in types and "Condition" in types


def test_bundle_content_fever():
    b = process(load("fever_hinglish"), "Hindi", VISIT, patient_pseudonym="PT-1234").bundle
    res = [e["resource"] for e in b["entry"]]
    patient = next(r for r in res if r["resourceType"] == "Patient")
    assert "name" not in patient and patient["identifier"][0]["value"] == "PT-1234"
    assert "Ramesh" not in json.dumps(b, ensure_ascii=False)
    bp = next(r for r in res if r["resourceType"] == "Observation" and r["code"]["coding"][0]["code"] == "85354-9")
    assert [c["valueQuantity"]["value"] for c in bp["component"]] == [118, 76]
    req = next(r for r in res if r["resourceType"] == "MedicationRequest")
    assert req["medicationCodeableConcept"]["text"] == "Paracetamol 650 mg"
    rep = req["dosageInstruction"][0]["timing"]["repeat"]
    assert rep["frequency"] == 3 and rep["boundsDuration"]["value"] == 3
    avoid = next(r for r in res if r["resourceType"] == "MedicationStatement")
    assert avoid["status"] == "not-taken"
    conds = {r["code"]["coding"][0]["code"]: r["verificationStatus"]["coding"][0]["code"]
             for r in res if r["resourceType"] == "Condition"}
    assert conds == {"B34.9": "provisional", "A97.9": "differential"}
    comp = res[0]
    assert any("Hindi" in s["title"] for s in comp["section"])


def test_bundle_ids_are_stable():
    a = process(load("diabetes_new"), "English", VISIT, patient_pseudonym="PT-9").bundle
    b = process(load("diabetes_new"), "English", VISIT, patient_pseudonym="PT-9").bundle
    assert [e["fullUrl"] for e in a["entry"]] == [e["fullUrl"] for e in b["entry"]]


def test_check_bundle_catches_broken_reference():
    b = process(load("diabetes_new"), "English", VISIT).bundle
    b["entry"][1]["resource"]["subject"] = {"reference": "urn:uuid:missing"}
    assert any("unresolved" in p for p in check_bundle(b))


def test_whatsapp_text():
    r = process(load("hypertension_followup"), "Tamil", VISIT, clinic_name="Demo Clinic")
    assert len(r.whatsapp_text) <= LIMIT
    assert "Demo Clinic" in r.whatsapp_text and "Amlodipine" in r.whatsapp_text
    assert "Lakshmi" not in r.whatsapp_text
    assert share_link("a b").startswith("https://wa.me/?text=a%20b")
