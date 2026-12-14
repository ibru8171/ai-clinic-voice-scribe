"""Clinic Voice Scribe: consultation -> doctor's SOAP note + patient sheet in their language + FHIR."""
from __future__ import annotations

import json
import random
from datetime import date
from pathlib import Path

import pandas as pd
import streamlit as st

from scribe import i18n, speech
from scribe.fhir import check_bundle
from scribe.llm import llm_available
from scribe.notes import sheet_markdown, sheet_plain, soap_markdown
from scribe.pipeline import process
from scribe.whatsapp import share_link

ROOT = Path(__file__).parent
SAMPLES = {
    "Fever, partly Hinglish (patient reads Hindi)": ("fever_hinglish.txt", "Hindi"),
    "Blood pressure follow-up (patient reads Tamil)": ("hypertension_followup.txt", "Tamil"),
    "New diabetes diagnosis (patient reads Spanish)": ("diabetes_new.txt", "Spanish"),
}

st.set_page_config(page_title="Clinic Voice Scribe", page_icon="🗣️", layout="wide")

if "pseudonym" not in st.session_state:
    st.session_state.pseudonym = f"PT-{random.randint(1000, 9999)}"
if "transcript" not in st.session_state:
    st.session_state.transcript = ""
if "pending_language" in st.session_state:  # set by "Load sample" before the selectbox is drawn
    st.session_state.language = st.session_state.pop("pending_language")

# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.header("Visit")
    language = st.selectbox(
        "Patient's language", list(i18n.LANGUAGES),
        format_func=lambda k: f"{k} ({i18n.LANGUAGES[k][1]})" if i18n.LANGUAGES[k][1] != k else k,
        key="language")
    if not i18n.has_template(language) and not llm_available():
        st.caption(f"{language} needs Claude. Offline, the sheet is written in English.")
    visit = st.date_input("Visit date", value=date.today(), key="visit")
    pseudonym = st.text_input("Patient pseudonym (no real names)", key="pseudonym")
    clinic = st.text_input("Clinic name (optional)", key="clinic")
    hide = st.text_input("Extra names to hide (comma separated)", key="hide",
                         help="Names the automatic redaction might miss, for example the patient's village.")
    use_claude = st.toggle("Use Claude when available", value=True, key="use_claude")
    st.divider()
    if llm_available():
        st.success("Claude: connected")
    else:
        st.info("Claude: offline. Built-in rules are used (English, Hindi, Tamil, Spanish, Arabic).")
    st.caption("Demo only, not a medical device. Every note is a draft for the clinician to review.")

st.title("🗣️ Clinic Voice Scribe")
st.write("Turn a consultation into a **SOAP note for the doctor** and **instructions the patient can read**, "
         "in their own language, plus a FHIR record and a WhatsApp-ready message.")

# ------------------------------------------------------------------ input
source = st.radio("Consultation source", ["Sample consultation", "Paste transcript", "Upload audio"],
                  horizontal=True, key="source")
if source == "Sample consultation":
    choice = st.selectbox("Sample (fictional)", list(SAMPLES), key="sample")
    if st.button("Load sample", key="load_sample"):
        file, lang = SAMPLES[choice]
        st.session_state.transcript = (ROOT / "samples" / file).read_text(encoding="utf-8")
        st.session_state.pending_language = lang
        st.session_state.pop("result", None)
        st.rerun()
elif source == "Upload audio":
    audio = st.file_uploader("Consultation recording", type=["wav", "mp3", "m4a", "ogg", "webm"], key="audio")
    if not speech.can_listen():
        st.info("Local speech-to-text is not installed. Run `pip install -r requirements-voice.txt` "
                "(faster-whisper). Audio is transcribed on this computer and never uploaded.")
    elif audio is not None and st.button("Transcribe on this computer", key="transcribe"):
        with st.spinner("Transcribing locally..."):
            text = speech.transcribe(audio.getvalue(), suffix=Path(audio.name).suffix or ".wav")
        if text:
            st.session_state.transcript = text
            st.rerun()
        else:
            st.error("Could not transcribe this file.")

st.text_area("Transcript (edit if needed; label speakers as 'Doctor:' and 'Patient:' for best results)",
             key="transcript", height=260)

consent = st.checkbox("The patient agreed to this consultation being recorded and processed.", key="consent")
create = st.button("Create notes", type="primary", disabled=not (consent and st.session_state.transcript.strip()),
                   key="create")
if not consent:
    st.caption("Tick the consent box to continue.")

if create:
    with st.spinner("Writing notes..."):
        names = [n.strip() for n in (hide or "").split(",") if n.strip()]
        st.session_state.result = process(st.session_state.transcript, language, visit, pseudonym or "PT-0000",
                                          names, use_claude, clinic)

# ------------------------------------------------------------------ results
res = st.session_state.get("result")
if res:
    st.divider()
    st.caption(f"Written by: **{res.source}** · language: **{res.notes.patient_sheet.language}** · "
               f"{res.redaction.count} identifier(s) removed before processing")
    for alert in res.notes.clinician_alerts:
        st.warning(alert)

    t_soap, t_sheet, t_wa, t_fhir, t_facts, t_priv = st.tabs(
        ["Doctor's note (SOAP)", "Patient sheet", "WhatsApp", "FHIR export", "What was extracted", "Privacy"])

    with t_soap:
        soap_md = soap_markdown(res.notes.soap, res.visit)
        edited = st.text_area("Review and edit before filing", soap_md, height=420, key=f"soap_edit_{id(res)}")
        st.download_button("Download SOAP note (.md)", edited, file_name=f"soap_{res.visit}.md", key="dl_soap")

    with t_sheet:
        sheet = res.notes.patient_sheet
        md = sheet_markdown(sheet, res.visit)
        rtl = i18n.LANGUAGES.get(sheet.language, ("", "", False))[2]
        if rtl:
            st.markdown(f'<div dir="rtl">\n\n{md}\n\n</div>', unsafe_allow_html=True)
        else:
            st.markdown(md)
        c1, c2 = st.columns(2)
        c1.download_button("Download sheet (.md)", md, file_name=f"patient_sheet_{res.visit}.md", key="dl_sheet")
        if speech.can_speak():
            if c2.button("Make voice note", key="voice"):
                code = i18n.LANGUAGES.get(sheet.language, ("en",))[0]
                mp3 = speech.voice_note(sheet_plain(sheet), code)
                if mp3:
                    st.audio(mp3, format="audio/mp3")
                    st.download_button("Download voice note (.mp3)", mp3, file_name="voice_note.mp3", key="dl_mp3")
                else:
                    st.error("Voice note failed (no internet, or this language is not supported by gTTS).")
        else:
            c2.caption("Voice notes: `pip install -r requirements-voice.txt` (gTTS).")

    with t_wa:
        st.code(res.whatsapp_text, language=None)
        st.caption(f"{len(res.whatsapp_text)} / 4096 characters")
        st.link_button("Open in WhatsApp (you choose the chat and press send)", share_link(res.whatsapp_text))
        st.info("For automatic sending from the clinic's number, connect a WhatsApp Business Platform account "
                "(see README). This demo never sends anything by itself.")

    with t_fhir:
        problems = check_bundle(res.bundle)
        if problems:
            st.error("Bundle check found problems: " + "; ".join(problems))
        else:
            kinds = pd.Series([e["resource"]["resourceType"] for e in res.bundle["entry"]]).value_counts()
            st.success("FHIR R4 document bundle: all references resolve. " +
                       ", ".join(f"{n} {k}" for k, n in kinds.items()))
        st.download_button("Download FHIR bundle (.json)", json.dumps(res.bundle, indent=2, ensure_ascii=False),
                           file_name=f"visit_{res.visit}.fhir.json", mime="application/fhir+json", key="dl_fhir")
        st.json(res.bundle, expanded=False)

    with t_facts:
        f = res.facts
        c1, c2 = st.columns(2)
        with c1:
            st.subheader("Complaints")
            st.dataframe(pd.DataFrame([{"complaint": c.label, "duration": c.duration,
                                        "status": "denied" if c.negated else "present"} for c in f.complaints]),
                         hide_index=True, width="stretch")
            st.subheader("Vitals and results")
            st.dataframe(pd.DataFrame([{"measure": v.label, "value": v.display, "flag": v.flag} for v in f.vitals]),
                         hide_index=True, width="stretch")
        with c2:
            st.subheader("Diagnoses")
            st.dataframe(pd.DataFrame([{"diagnosis": c.display, "ICD-10": c.icd10, "status": c.status}
                                       for c in f.conditions]), hide_index=True, width="stretch")
            st.subheader("Medicines")
            st.dataframe(pd.DataFrame([{"prescription": m.sig(), "patient wording": i18n.how_to_take(m)}
                                       for m in f.medicines]), hide_index=True, width="stretch")
        st.write("**Tests:**", ", ".join(f.tests) or "none")
        st.write("**Follow-up:**", f"{f.follow_up.on:%d %b %Y}" if f.follow_up.on else "not stated")
        st.write("**Allergies:**", ", ".join(f.allergies) or "none reported")

    with t_priv:
        st.write("Identifiers removed **before** anything is sent to Claude or written to the FHIR file:")
        st.write({k: len(v) for k, v in res.redaction.found.items()} or "none found")
        st.text_area("Redacted transcript (this is all Claude sees)", res.redaction.text, height=240,
                     disabled=True, key="redacted")
        st.caption("Rule-based redaction can miss things. Add extra names in the sidebar, and review before sharing.")
