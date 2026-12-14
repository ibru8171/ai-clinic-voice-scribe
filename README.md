# 🗣️ Clinic Voice Scribe

> One consultation in, three documents out: a SOAP note for the doctor, instructions the patient can read in their own language, and a FHIR R4 record. Names are removed before any AI sees the text.

[![tests](https://github.com/ibru8171/ai-clinic-voice-scribe/actions/workflows/tests.yml/badge.svg)](https://github.com/ibru8171/ai-clinic-voice-scribe/actions/workflows/tests.yml) ![Python](https://img.shields.io/badge/python-3.10%2B-blue) ![Streamlit](https://img.shields.io/badge/UI-Streamlit-red) ![Claude](https://img.shields.io/badge/LLM-Claude-orange) ![License: MIT](https://img.shields.io/badge/license-MIT-green)

![🗣️ Clinic Voice Scribe screenshot](docs/screenshot.png)

## The problem it solves

In a busy outpatient clinic a doctor may see 60 or more patients a day, with three or four minutes
each. The note in the record is often a few words, and the patient leaves with a prescription they
cannot read: "1-0-1", "BD", "x 5/7". Many do not know which tablet is for what, when to take it,
or which symptoms mean "come back now". This gets worse when the doctor and patient do not share a
first language.

This tool listens to (or reads) the consultation and drafts two things at once. The doctor gets a
structured SOAP note to review and sign. The patient gets a plain-language sheet in their own
language (Hindi, Tamil, Spanish, Arabic and, with Claude, many more) with every medicine, when to
take it, the warning signs, and the follow-up date. It can be printed, sent as WhatsApp text, or
played as a voice note for patients who cannot read. A FHIR R4 bundle lets the same visit go into
any modern health record.

## Features

- **Three ways in**: upload a recording (speech-to-text runs **on this computer** with faster-whisper,
  so the audio never leaves the clinic), paste a transcript, or try one of three fictional consultations
  (one in mixed Hindi and English).
- **Consent gate**: nothing is processed until you tick that the patient agreed.
- **Privacy first**: names, phone numbers, e-mails, Aadhaar and record numbers are replaced with tags
  (`[NAME]`, `[PHONE]`, ...) **before** anything is sent to Claude or written to the FHIR file. The
  Privacy tab shows exactly what Claude sees.
- **Doctor's SOAP note**: complaints with duration and denied symptoms, vitals with high/low flags,
  diagnoses with ICD-10 codes (confirmed, provisional or "to rule out"), full prescriptions, tests,
  advice, follow-up date and safety-netting. Editable before download.
- **Patient sheet in their language**:
  - every medicine in plain words ("1 tablet in the morning and at night, after food, for 3 months"),
    never codes like 1-0-1 or BD;
  - medicines to stop or **not** take (for example "no ibuprofen" when dengue is possible);
  - warning signs that mean "come back now", from what the doctor said plus standard danger signs
    for the diagnosis;
  - the follow-up date, and a note that the sheet supports the doctor's advice and does not replace it;
  - Arabic and Urdu shown right-to-left.
- **Safety checks for the clinician**: allergy conflicts (penicillin allergy + amoxicillin), a medicine
  with no frequency, an antibiotic with no course length, very abnormal vitals, unlabelled speakers.
- **FHIR R4 document bundle**: Composition, a pseudonymous Patient, Observation (LOINC-coded vitals),
  Condition (ICD-10), MedicationRequest (new) and MedicationStatement (continue / stop / avoid). The
  app checks that every reference resolves.
- **WhatsApp-ready**: formatted text under the 4096-character limit, a click-to-chat link, and an
  optional MP3 voice note (gTTS).

## How it works

```
 audio ──(faster-whisper, local)──┐
 pasted / sample transcript ──────┴─► transcript ("Doctor:", "Patient:" labels)
        │
        ▼  consent ✔
 redact: names, phones, e-mail, IDs → [NAME] [PHONE] ...        (nothing identifying goes further)
        │
        ▼
 rule-based extraction (English + Hinglish)
   vitals: BP / pulse / temp / SpO2 / weight / sugar / HbA1c
   medicines: dose, 1-0-1 · OD · BD · TDS · HS · SOS, before/after food, duration, start/continue/stop/avoid
   complaints (+ denied), diagnoses → ICD-10, tests, advice, follow-up, red flags, allergies → safety alerts
        │
        ├─ Claude on:  one structured call → SOAP note + patient sheet in any language
        │              (medicines not heard in the transcript are flagged; the rule-based alerts are kept)
        └─ Claude off: SOAP template + patient-sheet templates (English, Hindi, Tamil, Spanish, Arabic)
        ▼
 SOAP note (.md) · patient sheet (.md / voice note) · WhatsApp text · FHIR R4 Bundle (.json)
```

### Sending through WhatsApp for real

The app never sends anything by itself. It gives you the message text and a `wa.me` click-to-chat
link, so a person picks the chat and presses send. For automatic sending from the clinic's own number:

1. Create a WhatsApp Business Platform (Cloud API) account in Meta Business Manager and register the
   clinic's phone number.
2. Have an **approved message template** for the first message (WhatsApp requires one outside the
   24-hour customer-service window), and record the patient's opt-in to receive messages.
3. POST the text (and, if you like, the MP3 uploaded as media) to the Cloud API `/messages` endpoint
   from your own backend, using a token kept on the server, never in this app.
4. Keep the delivery log in the patient record, and follow your local health-data rules (for example
   DPDP in India, HIPAA in the US, GDPR in the EU) before sending health details over a chat app.

### Optional voice features

```bash
pip install -r requirements-voice.txt   # faster-whisper (local speech-to-text) + gTTS (voice notes)
```

The first transcription downloads a Whisper model (`small` by default; set `WHISPER_MODEL=base` for
slower computers or `medium` for better Hindi and Tamil). Audio is transcribed on the CPU and never
uploaded.

## Quick start

```bash
git clone https://github.com/ibru8171/ai-clinic-voice-scribe.git
cd ai-clinic-voice-scribe
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501. **It works without any API key**: the machine-learning
and rule-based parts run fully offline.

### Turn on the Claude features (optional)

With Claude enabled, the SOAP note and the patient sheet are written in one structured call, in any language (Malayalam, Bengali, Urdu, Swahili, French, and so on), in words a 12-year-old understands. Claude only sees the redacted transcript. Any medicine on the sheet that was not heard in the transcript is flagged for the doctor. Without Claude, built-in rules and templates are used (English, Hindi, Tamil, Spanish, Arabic).

Sign in once with the Anthropic CLI (`ant auth login`), **or** set an API key from
https://console.anthropic.com:

```bash
# macOS/Linux
export ANTHROPIC_API_KEY=sk-ant-...
# Windows PowerShell
$env:ANTHROPIC_API_KEY = "sk-ant-..."
```

| Variable | Default | Purpose |
|---|---|---|
| `CLAUDE_MODEL` | `claude-opus-5-5` | Claude model to use |
| `CLAUDE_EFFORT` | `medium` | Reasoning effort: `low`, `medium`, `high`, `xhigh`, `max` |
| `AI_OFFLINE` | unset | Set to `1` to force offline mode |

If Claude declines a request, the API retries it automatically on a fallback model (server-side
fallback). If Claude is unreachable, the app falls back to its built-in logic, so it never breaks.

## Run the tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Project structure

```
scribe/
  redact.py     remove names, phones, e-mails, IDs before anything leaves the computer
  extract.py    rule-based facts: vitals, medicines and dosing codes, complaints, diagnoses, red flags
  i18n.py       patient-sheet wording in English, Hindi, Tamil, Spanish, Arabic
  notes.py      SOAP note + patient sheet (Claude structured output, or offline templates)
  fhir.py       FHIR R4 document bundle + reference check
  whatsapp.py   WhatsApp-ready text and click-to-chat link (no sending)
  speech.py     optional local speech-to-text (faster-whisper) and voice notes (gTTS)
  pipeline.py   transcript → all outputs
  llm.py        Claude helper with offline fallback
samples/        three fictional consultations
app.py          Streamlit app
```

## Limitations

- This is a demo and a drafting aid, **not a medical device** and not medical advice. Every note must
  be reviewed and signed by the treating clinician, and the patient sheet supports, never replaces,
  what the doctor says.
- The offline rules know a fixed list of common medicines, diagnoses and phrases (English and
  romanised Hindi). Anything outside it is missed or flagged; Claude handles much more but can still
  be wrong.
- Speech-to-text does not separate speakers. Transcripts from audio are unlabelled, so the app warns
  that it had to guess who said what. Add "Doctor:" and "Patient:" labels for best results.
- Redaction is rule-based and can miss unusual names or addresses. Use "Extra names to hide" and check
  the Privacy tab before anything is shared.
- The Hindi, Tamil, Spanish and Arabic templates were written for this demo. Have a native-speaking
  clinician review them before use with patients.
- The FHIR bundle passes a structural check (resource types, required fields, references) but has not
  been run through a full FHIR validator or a national profile (such as ABDM in India).
- Voice notes via gTTS send the sheet text (already without names) to Google's speech service.
- All sample patients and conversations are fictional.

## License

MIT. See [LICENSE](LICENSE).
