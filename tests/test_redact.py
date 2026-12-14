from scribe.redact import redact
from tests_helpers import load


def test_phone_email_id_name():
    r = redact("Patient: My name is Anita Desai. Call +91 98470 12345 or mail anita.d@example.org. "
               "MRN: AB-77821. Aadhaar 1234 5678 9012.")
    assert "Anita" not in r.text and "Desai" not in r.text
    assert "98470" not in r.text and "example.org" not in r.text and "AB-77821" not in r.text
    assert "9012" not in r.text
    assert {"NAME", "PHONE", "EMAIL", "ID", "AADHAAR"} <= set(r.found)


def test_later_mentions_of_a_name_are_hidden():
    r = redact("Doctor: Good morning Mr. Joseph Thomas.\nDoctor: Joseph, your sugar is fine.")
    assert "Joseph" not in r.text and "Thomas" not in r.text


def test_hinglish_name_cue():
    r = redact("Patient: Mera naam Ramesh Kumar hai.")
    assert "Ramesh" not in r.text


def test_clinical_numbers_are_kept():
    text = "Doctor: BP 152/96, pulse 84, temp 101.2 F, Paracetamol 650 mg 1-0-1, HbA1c 8.2, weight 81 kg."
    r = redact(text)
    assert r.text == text and r.count == 0


def test_extra_names():
    r = redact("Patient: I live in Kottayam near the church.", extra_names=["Kottayam"])
    assert "Kottayam" not in r.text


def test_samples_have_no_identifiers_left():
    for name, leaked in [("fever_hinglish", ["Ramesh", "98470"]),
                         ("hypertension_followup", ["Lakshmi", "Narayanan", "MRN-2024-0457", "2345678"]),
                         ("diabetes_new", ["Carlos", "Mendoza", "@example.com"])]:
        r = redact(load(name))
        for s in leaked:
            assert s not in r.text, (name, s)
        assert "Doctor:" in r.text and "Patient:" in r.text
