from datetime import date

import pytest

from scribe.extract import extract, parse_frequency, parse_turns
from tests_helpers import load

VISIT = date(2026, 12, 14)


def by_name(facts, name):
    return next(m for m in facts.medicines if m.name == name)


def test_turns_and_labels():
    turns = parse_turns("Doctor: Hello.\nPatient: Fever since 2 days.\ncontinued line\nAttendant: Yes.")
    assert [t.role for t in turns] == ["clinician", "patient", "companion"]
    assert "continued line" in turns[1].text


@pytest.mark.parametrize("text,code,per_day,slots", [
    ("1-0-1", "1-0-1", 2, ["morning", "night"]),
    ("1-1-1 khane ke baad", "1-1-1", 3, ["morning", "afternoon", "night"]),
    ("0-0-1", "0-0-1", 1, ["night"]),
    ("BD", "BD", 2, ["morning", "night"]),
    ("TDS for 5 days", "TDS", 3, ["morning", "afternoon", "night"]),
    ("OD in the morning", "OD", 1, ["morning"]),
    ("HS", "HS", 1, ["night"]),
    ("twice a day", "BD", 2, ["morning", "night"]),
    ("every 6 hours", "q6h", 4, []),
])
def test_frequency_codes(text, code, per_day, slots):
    f = parse_frequency(text)
    assert f.code == code
    assert f.per_day == per_day
    assert f.slots == slots


def test_frequency_sos():
    f = parse_frequency("only if fever is above 100")
    assert f.as_needed and f.code == "SOS"


def test_blood_pressure_ratio_not_frequency():
    assert parse_frequency("BP 120/80").slot_amounts is None


def test_fever_sample():
    f = extract(load("fever_hinglish"), VISIT)
    syms = {c.key: c for c in f.complaints}
    assert syms["fever"].duration == "3 days" and not syms["fever"].negated
    assert syms["cough"].negated
    assert {"headache", "vomiting", "body_ache"} <= set(syms)
    vit = {v.key: v for v in f.vitals}
    assert vit["temp"].value == 101.2 and vit["temp"].unit == "°F" and vit["temp"].flag == "high"
    assert (vit["bp"].value, vit["bp"].value2) == (118, 76)
    assert vit["pulse"].value == 96 and vit["spo2"].value == 98
    para = by_name(f, "Paracetamol")
    assert para.strength == "650 mg" and para.freq.code == "1-1-1" and para.food == "after"
    assert (para.duration_n, para.duration_unit) == (3, "day")
    assert by_name(f, "Ibuprofen").action == "avoid"
    assert by_name(f, "ORS").freq.through_day
    conds = {c.key: c.status for c in f.conditions}
    assert conds == {"viral_fever": "provisional", "dengue": "differential"}
    assert "Dengue NS1 antigen" in f.tests and "Complete blood count (CBC)" in f.tests
    assert f.follow_up.days == 3 and f.follow_up.on == date(2026, 12, 17) and f.follow_up.bring_reports
    assert "bleeding" in f.red_flags and "severe_abdominal_pain" in f.red_flags
    assert f.alerts == []


def test_hypertension_sample():
    f = extract(load("hypertension_followup"), VISIT)
    aml = by_name(f, "Amlodipine")
    assert aml.strength == "5 mg" and aml.freq.per_day == 1 and aml.ongoing and aml.action == "start"
    ator = by_name(f, "Atorvastatin")
    assert ator.action == "continue" and ator.freq.slots == ["night"]
    assert [c.key for c in f.conditions] == ["hypertension"]
    bp = next(v for v in f.vitals if v.key == "bp")
    assert bp.flag == "high"
    assert next(v for v in f.vitals if v.key == "weight").value == 81
    assert f.allergies == ["sulfa"]
    assert {c.key for c in f.negatives} == {"chest_pain", "breathless"}
    assert f.follow_up.days == 14
    assert {"chest_pain", "stroke_signs"} <= set(f.red_flags)
    assert {"low_salt", "exercise", "home_bp"} <= set(f.advice)


def test_diabetes_sample():
    f = extract(load("diabetes_new"), VISIT)
    met = by_name(f, "Metformin")
    assert met.freq.code == "BD" and met.food == "after" and (met.duration_n, met.duration_unit) == (3, "month")
    vit = {v.key: v for v in f.vitals}
    assert vit["hba1c"].value == 8.2 and vit["fbs"].value == 168
    assert "HbA1c" not in f.tests  # a reported result, not an order
    assert f.family_history == ["Type 2 diabetes mellitus"]
    assert f.social_history and "cigarettes" in f.social_history[0]
    assert "no_smoking" in f.advice
    assert f.follow_up.days == 30
    assert "low_sugar" in f.red_flags


def test_allergy_conflict_alert():
    t = ("Patient: I am allergic to penicillin.\n"
         "Doctor: You have a throat infection. Take Amoxicillin 500 mg TDS for 5 days.")
    f = extract(t, VISIT)
    assert any("ALLERGY" in a and "Amoxicillin" in a for a in f.alerts)


def test_missing_frequency_and_antibiotic_duration_alerts():
    f = extract("Doctor: Start Azithromycin 500 mg.", VISIT)
    joined = " ".join(f.alerts)
    assert "no frequency" in joined and "course length" in joined


def test_very_low_spo2_alert():
    f = extract("Doctor: SpO2 is 88 percent, pulse 118.", VISIT)
    assert any("SpO2" in a for a in f.alerts)


def test_unlabelled_transcript_still_works_with_warning():
    f = extract("fever for 2 days. take paracetamol 500 mg 1-0-1 after food for 3 days. come back after 5 days",
                VISIT)
    assert not f.labelled
    assert by_name(f, "Paracetamol").freq.code == "1-0-1"
    assert f.follow_up.days == 5
    assert any("not labelled" in a for a in f.alerts)


def test_stop_and_weekday_follow_up():
    f = extract("Doctor: Stop Diclofenac. Come back on Friday.", date(2026, 12, 14))  # a Monday
    assert by_name(f, "Diclofenac").action == "stop"
    assert f.follow_up.on == date(2026, 12, 18)


def test_patient_statements_do_not_create_medicines():
    f = extract("Patient: I took paracetamol yesterday.\nDoctor: Rest well.", VISIT)
    assert f.medicines == []
