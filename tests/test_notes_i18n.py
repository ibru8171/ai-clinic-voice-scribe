from datetime import date

import pytest

from scribe import i18n
from scribe.extract import Frequency, Medicine
from scribe.notes import build_offline, build_with_claude, sheet_markdown, soap_markdown
from scribe.pipeline import process
from tests_helpers import load

VISIT = date(2026, 12, 14)
TEMPLATE_LANGS = ["English", "Hindi", "Tamil", "Spanish", "Arabic"]


def test_all_templates_have_the_same_keys():
    en = i18n.T["English"]
    for lang in TEMPLATE_LANGS:
        t = i18n.T[lang]
        assert set(t) == set(en), lang
        for k, v in en.items():
            if isinstance(v, dict):
                assert set(t[k]) == set(v), (lang, k)


@pytest.mark.parametrize("lang", TEMPLATE_LANGS)
def test_disclaimer_says_it_does_not_replace_advice(lang):
    r = process(load("fever_hinglish"), lang, VISIT)
    assert r.notes.patient_sheet.disclaimer == i18n.T[lang]["disclaimer"]
    assert r.notes.patient_sheet.disclaimer in sheet_markdown(r.notes.patient_sheet, VISIT)
    assert r.notes.patient_sheet.disclaimer in r.whatsapp_text


def test_english_disclaimer_wording():
    assert "does not replace your doctor's advice" in i18n.T["English"]["disclaimer"]


def test_plain_words_no_codes_on_patient_sheet():
    r = process(load("fever_hinglish"), "English", VISIT)
    md = sheet_markdown(r.notes.patient_sheet, VISIT)
    assert "1-1-1" not in md and " TDS" not in md
    assert "1 tablet in the morning, in the afternoon and at night, after food, for 3 days." in md
    assert "Do not take this medicine." in md
    assert "17 Dec 2026" in md


def test_hindi_sheet_wording():
    r = process(load("fever_hinglish"), "Hindi", VISIT)
    md = sheet_markdown(r.notes.patient_sheet, VISIT)
    assert "1 गोली सुबह, दोपहर और रात, खाने के बाद, 3 दिन तक।" in md
    assert "वायरल बुखार" in md and "17/12/2026" in md


def test_unknown_language_falls_back_to_english_offline():
    r = process(load("diabetes_new"), "Swahili", VISIT)
    assert r.notes.patient_sheet.language == "English"
    assert r.source == "offline rules"


@pytest.mark.parametrize("med,expected", [
    (Medicine("X", "bp", "tablet", amount=1, freq=Frequency(code="OD", per_day=1, slots=["morning"]), ongoing=True),
     "1 tablet in the morning, every day, do not stop without asking your doctor."),
    (Medicine("X", None, "tablet", amount=None, freq=Frequency()), "Ask your doctor or pharmacist how to take this."),
    (Medicine("X", None, "tablet", amount=0.5, freq=Frequency(code="HS", per_day=1, slots=["night"])),
     "½ tablet at night."),
    (Medicine("X", None, "tablet", amount=1, freq=Frequency(code="1-0-2", per_day=2, slots=["morning", "night"],
                                                             slot_amounts=[1, 0, 2])),
     "1 tablet in the morning and 2 tablets at night."),
])
def test_how_to_take(med, expected):
    assert i18n.how_to_take(med) == expected


def test_soap_sections():
    r = process(load("hypertension_followup"), "English", VISIT)
    md = soap_markdown(r.notes.soap, VISIT)
    for h in ("S: Subjective", "O: Objective", "A: Assessment", "P: Plan"):
        assert h in md
    assert "Amlodipine 5 mg, OD, long term" in md and "I10" in md and "sulfa" in md


def test_build_with_claude_returns_none_offline():
    from scribe.extract import extract
    facts = extract(load("fever_hinglish"), VISIT)
    assert build_with_claude(load("fever_hinglish"), facts, "Hindi", VISIT) is None


def test_offline_notes_carry_alerts():
    from scribe.extract import extract
    facts = extract("Patient: I am allergic to penicillin.\nDoctor: Take Amoxicillin 500 mg TDS for 5 days.", VISIT)
    notes = build_offline(facts, "English", VISIT)
    assert any("ALLERGY" in a for a in notes.clinician_alerts)
