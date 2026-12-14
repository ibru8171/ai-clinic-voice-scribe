"""Offline, rule-based extraction of clinical facts from a consultation transcript.

Works on English and romanised Hindi ("Hinglish") dialogue with speaker labels
("Doctor:", "Patient:", "Attendant:"), and on unlabelled speech-to-text output.

What it finds:
    complaints (with duration and pertinent negatives), vitals, medicines (dose,
    frequency incl. 1-0-1 / OD / BD / TDS / HS / SOS, food timing, duration, start / stop /
    continue / avoid), working diagnoses (with ICD-10), tests ordered, advice, follow-up,
    red flags, allergies, family and social history, and safety alerts for the clinician.

Clinician statements drive diagnoses, medicines, tests, advice and follow-up; patient and
companion statements drive complaints and history. This is a drafting aid: the clinician
reviews every output.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

# --------------------------------------------------------------------------- numbers / units

NUM_WORDS = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
    "eight": 8, "nine": 9, "ten": 10, "fourteen": 14, "fifteen": 15, "twenty": 20, "thirty": 30,
    "ek": 1, "do": 2, "teen": 3, "chaar": 4, "char": 4, "paanch": 5, "panch": 5, "saat": 7, "das": 10,
    "half": 0.5, "aadha": 0.5, "aadhi": 0.5, "adhi": 0.5, "½": 0.5, "1/2": 0.5,
}
NUM = r"(\d+(?:\.\d+)?|a|an|one|two|three|four|five|six|seven|eight|nine|ten|fourteen|fifteen|twenty|thirty|" \
      r"ek|do|teen|chaar|char|paanch|panch|saat|das)"
UNIT = r"(days?|weeks?|months?|years?|din|dino|dinon|hafte|hafta|hafton|mahine|mahina|saal)"
UNIT_MAP = {"din": "day", "dino": "day", "dinon": "day", "hafte": "week", "hafta": "week", "hafton": "week",
            "mahine": "month", "mahina": "month", "saal": "year"}
UNIT_DAYS = {"day": 1, "week": 7, "month": 30, "year": 365}
WEEKDAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


def to_num(s: str) -> Optional[float]:
    s = s.strip().lower()
    if s in NUM_WORDS:
        return float(NUM_WORDS[s])
    try:
        return float(s)
    except ValueError:
        return None


def norm_unit(u: str) -> str:
    u = u.lower()
    u = UNIT_MAP.get(u, u)
    return u[:-1] if u.endswith("s") else u


def fmt_num(x: Optional[float]) -> str:
    if x is None:
        return ""
    if x == 0.5:
        return "½"
    return str(int(x)) if float(x).is_integer() else str(x)


# --------------------------------------------------------------------------- turns

ROLE_OF = {
    "doctor": "clinician", "dr": "clinician", "doc": "clinician", "d": "clinician", "nurse": "clinician",
    "clinician": "clinician", "physician": "clinician",
    "patient": "patient", "pt": "patient", "p": "patient",
    "attendant": "companion", "mother": "companion", "father": "companion", "son": "companion",
    "daughter": "companion", "wife": "companion", "husband": "companion", "carer": "companion",
    "caregiver": "companion", "relative": "companion", "companion": "companion",
}
LABEL_RE = re.compile(
    r"^\s*\[?(" + "|".join(sorted(ROLE_OF, key=len, reverse=True)) + r")\.?\]?\s*[:\-–]\s*(.*)$", re.I)


@dataclass
class Turn:
    role: str  # clinician | patient | companion | unknown
    text: str


def parse_turns(transcript: str) -> list[Turn]:
    turns: list[Turn] = []
    for raw in transcript.splitlines():
        line = raw.strip()
        if not line:
            continue
        m = LABEL_RE.match(line)
        if m:
            turns.append(Turn(ROLE_OF[m.group(1).lower()], m.group(2).strip()))
        elif turns:
            turns[-1].text += " " + line
        else:
            turns.append(Turn("unknown", line))
    return turns


def sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?।])\s+", text) if s.strip()]


# --------------------------------------------------------------------------- lexicons

SYMPTOMS: dict[str, tuple[str, list[str]]] = {
    "fever": ("Fever", ["fever", "temperature", "bukhar", "bukhaar", "jwar", "feverish"]),
    "cough": ("Cough", ["cough", "khansi", "khaansi"]),
    "cold": ("Runny nose / cold", ["runny nose", "cold", "sneezing", "zukam", "jukam", "naak beh"]),
    "sore_throat": ("Sore throat", ["sore throat", "throat pain", "gala kharab", "gale mein dard"]),
    "headache": ("Headache", ["headache", "head ache", "sir dard", "sar dard", "sir mein dard", "sar mein dard"]),
    "body_ache": ("Body ache", ["body ache", "body pain", "badan dard", "joint pain", "jodon mein dard"]),
    "chest_pain": ("Chest pain", ["chest pain", "seene mein dard", "chest tightness"]),
    "breathless": ("Breathlessness", ["breathlessness", "shortness of breath", "breathless", "difficulty breathing",
                                      "saans phool", "saans lene mein dikkat", "saans ki takleef"]),
    "vomiting": ("Vomiting", ["vomiting", "vomited", "vomit", "ulti"]),
    "nausea": ("Nausea", ["nausea", "nauseous", "ji machal"]),
    "diarrhoea": ("Loose stools", ["loose motion", "loose motions", "diarrhoea", "diarrhea", "dast"]),
    "abdominal_pain": ("Abdominal pain", ["stomach pain", "abdominal pain", "tummy pain", "pet dard", "pet mein dard"]),
    "dizziness": ("Dizziness", ["dizzy", "dizziness", "giddiness", "giddy", "chakkar"]),
    "fatigue": ("Tiredness", ["tired", "tiredness", "fatigue", "weakness", "kamzori", "thakan"]),
    "dysuria": ("Burning urination", ["burning urine", "burning micturition", "burning while passing urine",
                                      "peshab mein jalan"]),
    "frequency": ("Frequent urination", ["urinating frequently", "frequent urination", "passing urine frequently",
                                         "baar baar peshab"]),
    "thirst": ("Excessive thirst", ["very thirsty", "thirsty", "excessive thirst", "pyaas"]),
    "rash": ("Rash", ["rash", "rashes", "red spots", "daane"]),
    "palpitations": ("Palpitations", ["palpitation", "palpitations", "heart racing", "dhadkan"]),
    "wheeze": ("Wheezing", ["wheeze", "wheezing", "seeti"]),
    "back_pain": ("Back pain", ["back pain", "kamar dard"]),
}
NEG_BEFORE = re.compile(r"\b(no|not|never|denies|without|koi)\b[^.,;]{0,12}$", re.I)
NEG_AFTER = re.compile(r"^[^.,;]{0,10}\b(nahi|nahin|nai|nhi)\b", re.I)

# key: (display, ICD-10 code, synonyms)
CONDITIONS: dict[str, tuple[str, str, list[str]]] = {
    "viral_fever": ("Viral fever", "B34.9", ["viral fever", "viral infection"]),
    "dengue": ("Dengue fever", "A97.9", ["dengue"]),
    "urti": ("Upper respiratory tract infection", "J06.9",
             ["upper respiratory", "urti", "throat infection", "common cold"]),
    "hypertension": ("Essential hypertension", "I10", ["hypertension", "high blood pressure", "high bp"]),
    "t2dm": ("Type 2 diabetes mellitus", "E11.9", ["type 2 diabetes", "diabetes", "diabetic"]),
    "gastroenteritis": ("Acute gastroenteritis", "A09", ["gastroenteritis", "stomach infection", "food poisoning"]),
    "uti": ("Urinary tract infection", "N39.0", ["urinary tract infection", "urine infection", "uti"]),
    "bronchitis": ("Acute bronchitis", "J20.9", ["bronchitis", "chest infection"]),
    "asthma": ("Asthma", "J45.9", ["asthma"]),
    "migraine": ("Migraine", "G43.9", ["migraine"]),
    "acidity": ("Gastritis / acid reflux", "K29.7", ["gastritis", "acidity", "acid reflux", "gerd"]),
    "cholesterol": ("Hyperlipidaemia", "E78.5", ["high cholesterol", "hyperlipidemia", "hyperlipidaemia",
                                                 "dyslipidemia", "dyslipidaemia"]),
    "anaemia": ("Anaemia", "D64.9", ["anaemia", "anemia", "low haemoglobin", "low hemoglobin"]),
    "allergic_rhinitis": ("Allergic rhinitis", "J30.4", ["allergic rhinitis", "nose allergy"]),
}
DIFFERENTIAL = re.compile(r"rule (?:it |this )?out|check for|test for|to exclude|not sure if|could also be", re.I)
PROVISIONAL = re.compile(r"looks like|suspect|possibl|probabl|likely|could be|seems|lagta hai|ho sakta", re.I)
COND_NEG = re.compile(r"\b(no sign of|not|ruled out|no)\b[^.,;]{0,15}$", re.I)

# generic name: (purpose, default form, aliases)
DRUGS: dict[str, tuple[str, str, list[str]]] = {
    "Paracetamol": ("fever_pain", "tablet", ["paracetamol", "acetaminophen", "dolo", "crocin", "calpol"]),
    "Ibuprofen": ("fever_pain", "tablet", ["ibuprofen", "brufen"]),
    "Diclofenac": ("pain", "tablet", ["diclofenac", "voveran"]),
    "Aspirin": ("heart", "tablet", ["aspirin", "ecosprin"]),
    "Amoxicillin": ("infection", "capsule", ["amoxicillin", "amoxycillin"]),
    "Amoxicillin-clavulanate": ("infection", "tablet", ["amoxiclav", "augmentin", "co-amoxiclav"]),
    "Azithromycin": ("infection", "tablet", ["azithromycin", "azithral"]),
    "Cefixime": ("infection", "tablet", ["cefixime"]),
    "Ciprofloxacin": ("infection", "tablet", ["ciprofloxacin", "cipro"]),
    "Nitrofurantoin": ("infection", "capsule", ["nitrofurantoin"]),
    "Doxycycline": ("infection", "capsule", ["doxycycline"]),
    "Cotrimoxazole": ("infection", "tablet", ["cotrimoxazole", "co-trimoxazole", "septran", "bactrim"]),
    "Metformin": ("sugar", "tablet", ["metformin", "glycomet"]),
    "Glimepiride": ("sugar", "tablet", ["glimepiride"]),
    "Insulin": ("sugar", "unit", ["insulin"]),
    "Amlodipine": ("bp", "tablet", ["amlodipine"]),
    "Telmisartan": ("bp", "tablet", ["telmisartan"]),
    "Losartan": ("bp", "tablet", ["losartan"]),
    "Atenolol": ("bp", "tablet", ["atenolol"]),
    "Metoprolol": ("bp", "tablet", ["metoprolol"]),
    "Hydrochlorothiazide": ("bp", "tablet", ["hydrochlorothiazide"]),
    "Atorvastatin": ("cholesterol", "tablet", ["atorvastatin"]),
    "Rosuvastatin": ("cholesterol", "tablet", ["rosuvastatin"]),
    "Pantoprazole": ("acidity", "tablet", ["pantoprazole", "pan 40", "pantop"]),
    "Omeprazole": ("acidity", "capsule", ["omeprazole"]),
    "Famotidine": ("acidity", "tablet", ["famotidine"]),
    "Ondansetron": ("nausea", "tablet", ["ondansetron", "emeset"]),
    "Domperidone": ("nausea", "tablet", ["domperidone"]),
    "Cetirizine": ("allergy", "tablet", ["cetirizine"]),
    "Levocetirizine": ("allergy", "tablet", ["levocetirizine"]),
    "Montelukast": ("breathing", "tablet", ["montelukast"]),
    "Salbutamol": ("breathing", "puff", ["salbutamol", "albuterol", "asthalin"]),
    "Budesonide": ("breathing", "puff", ["budesonide"]),
    "ORS": ("fluids", "sachet", ["ors", "oral rehydration"]),
    "Ambroxol": ("cough", "ml", ["ambroxol"]),
    "Dextromethorphan": ("cough", "ml", ["dextromethorphan"]),
    "Vitamin D3": ("vitamin", "sachet", ["vitamin d3", "vitamin d", "cholecalciferol"]),
    "Ferrous sulphate": ("vitamin", "tablet", ["ferrous sulphate", "ferrous sulfate", "iron tablet"]),
}
_ALIAS = {a: g for g, (_, _, aliases) in DRUGS.items() for a in aliases}
DRUG_RE = re.compile(
    r"(?:\b(tab|tablet|cap|capsule|syp|syrup|inj|injection|inhaler)\.?\s+)?\b("
    + "|".join(re.escape(a) for a in sorted(_ALIAS, key=len, reverse=True)) + r")\b", re.I)
UNKNOWN_DRUG_RE = re.compile(r"\b(tab|tablet|cap|capsule|syp|syrup|inj)\.?\s+([A-Z][a-zA-Z]{3,})")
FORM_OF_PREFIX = {"tab": "tablet", "tablet": "tablet", "cap": "capsule", "capsule": "capsule", "syp": "ml",
                  "syrup": "ml", "inj": "injection", "injection": "injection", "inhaler": "puff"}

ALLERGY_CLASSES = {
    "penicillin": ["Amoxicillin", "Amoxicillin-clavulanate"],
    "sulfa": ["Cotrimoxazole"],
    "sulpha": ["Cotrimoxazole"],
    "nsaid": ["Ibuprofen", "Diclofenac", "Aspirin"],
    "aspirin": ["Aspirin", "Ibuprofen", "Diclofenac"],
}

TESTS: dict[str, tuple[str, list[str]]] = {
    "cbc": ("Complete blood count (CBC)", ["cbc", "complete blood count", "blood count"]),
    "ns1": ("Dengue NS1 antigen", ["ns1", "dengue test"]),
    "hba1c": ("HbA1c", ["hba1c", "a1c"]),
    "fbs": ("Fasting blood sugar", ["fasting blood sugar", "fasting sugar", "fbs"]),
    "lipid": ("Lipid profile", ["lipid profile", "cholesterol test"]),
    "kft": ("Kidney function test", ["kidney function", "renal function", "kft", "rft", "creatinine"]),
    "lft": ("Liver function test", ["liver function", "lft"]),
    "urine": ("Urine routine", ["urine routine", "urine test", "urine examination"]),
    "ecg": ("ECG", ["ecg", "ekg"]),
    "cxr": ("Chest X-ray", ["chest x-ray", "chest xray", "x-ray", "xray"]),
    "tsh": ("Thyroid (TSH)", ["thyroid test", "tsh"]),
    "malaria": ("Malaria test", ["malaria test", "mp test"]),
}

ADVICE: dict[str, list[str]] = {
    "fluids": ["water", "fluids", "liquids", "paani", "pani"],
    "rest": ["rest", "aaram", "aram karo"],
    "low_salt": ["salt", "namak", "pickles"],
    "exercise": ["walk", "walking", "exercise", "vyayam"],
    "sugar_diet": ["sweets", "sugary", "fruit juice", "mithai", "meetha", "cold drinks"],
    "oily": ["oily", "fried", "spicy", "junk food"],
    "sponge": ["sponge", "sponging", "wet cloth", "geela kapda"],
    "home_bp": ["bp at home", "bp machine", "note your bp", "blood pressure at home"],
    "home_sugar": ["sugar at home", "glucometer"],
    "no_smoking": ["smoking", "cigarette", "beedi", "tobacco"],
    "no_alcohol": ["alcohol", "liquor", "daru", "sharab"],
    "light_food": ["light food", "khichdi", "halka khana", "easy to digest"],
    "steam": ["steam", "bhaap"],
}
ADVICE_CUE = re.compile(r"\b(avoid|don'?t|do not|try to|should|please|reduce|drink|eat|walk|check|stop smoking|"
                        r"piyo|karo|khao|mat)\b", re.I)

RED_FLAG_WORDS: dict[str, list[str]] = {
    "breathless": ["breath", "saans"],
    "chest_pain": ["chest pain", "seene mein dard", "chest"],
    "bleeding": ["bleed", "khoon", "red spots", "blood in vomit", "black stool"],
    "severe_abdominal_pain": ["stomach pain", "abdominal pain", "pet mein tez dard", "pet dard", "pet mein dard"],
    "persistent_vomiting": ["vomit", "ulti"],
    "drowsy_confused": ["drowsy", "confus", "faint", "unconscious", "behosh", "very sleepy"],
    "high_fever_persist": ["fever does not", "fever doesn't", "fever more than", "fever above", "fever persists",
                           "bukhar na utre", "bukhar nahi utar"],
    "severe_headache": ["severe headache", "blurred vision", "vision"],
    "stroke_signs": ["one side", "face droop", "slurred", "numbness"],
    "low_sugar": ["shaky", "shaking", "sweaty", "sweating", "low sugar"],
    "dehydration": ["not passing urine", "less urine", "dry mouth", "unable to drink", "peshab kam"],
    "blood_urine_back": ["blood in urine", "back pain"],
    "rash_swelling": ["rash", "swelling", "itching"],
}
RED_FLAG_CUE = re.compile(r"\b(if|agar|in case|immediately|turant|emergency|right away|rush|hospital)\b", re.I)
DEFAULT_RED_FLAGS = {
    "viral_fever": ["bleeding", "severe_abdominal_pain", "persistent_vomiting", "breathless", "drowsy_confused",
                    "high_fever_persist"],
    "dengue": ["bleeding", "severe_abdominal_pain", "persistent_vomiting", "drowsy_confused", "dehydration"],
    "urti": ["breathless", "high_fever_persist", "chest_pain"],
    "bronchitis": ["breathless", "high_fever_persist", "chest_pain"],
    "asthma": ["breathless", "drowsy_confused"],
    "hypertension": ["chest_pain", "severe_headache", "stroke_signs"],
    "t2dm": ["low_sugar", "persistent_vomiting", "drowsy_confused"],
    "gastroenteritis": ["dehydration", "persistent_vomiting", "bleeding", "drowsy_confused"],
    "uti": ["blood_urine_back", "high_fever_persist", "persistent_vomiting"],
    "migraine": ["severe_headache", "stroke_signs"],
}
GENERAL_RED_FLAGS = ["breathless", "chest_pain", "drowsy_confused"]

# --------------------------------------------------------------------------- data classes


@dataclass
class Complaint:
    key: str
    label: str
    duration: str = ""
    negated: bool = False


@dataclass
class Vital:
    key: str
    label: str
    value: float
    unit: str
    loinc: str
    value2: Optional[float] = None  # diastolic for BP
    flag: str = ""                  # "", "high", "low", "very high", ...

    @property
    def display(self) -> str:
        v = fmt_num(self.value) if self.value2 is None else f"{fmt_num(self.value)}/{fmt_num(self.value2)}"
        return f"{v} {self.unit}".strip()


@dataclass
class Frequency:
    code: str = ""
    per_day: Optional[float] = None
    slots: list[str] = field(default_factory=list)  # morning / afternoon / evening / night
    slot_amounts: Optional[list[float]] = None      # 1-0-1 style
    every_hours: Optional[int] = None
    as_needed: bool = False
    through_day: bool = False
    weekly: bool = False

    @property
    def known(self) -> bool:
        return bool(self.per_day or self.slots or self.every_hours or self.as_needed or self.through_day
                    or self.weekly)


@dataclass
class Medicine:
    name: str
    purpose: Optional[str]
    form: str
    strength: str = ""
    amount: Optional[float] = None
    freq: Frequency = field(default_factory=Frequency)
    food: str = ""            # before | after | with | empty
    duration_n: Optional[float] = None
    duration_unit: str = ""   # day | week | month
    ongoing: bool = False
    action: str = "start"     # start | continue | stop | avoid
    source: str = ""

    def sig(self) -> str:
        """Clinician-style one-line prescription."""
        if self.action == "avoid":
            return f"{self.name}: AVOID (advised not to take)"
        if self.action == "stop":
            return f"{self.name}: STOP"
        bits = [self.name + (f" {self.strength}" if self.strength else "")]
        f = self.freq
        if f.slot_amounts:
            bits.append("-".join(fmt_num(a) for a in f.slot_amounts))
        elif f.code:
            bits.append(f.code)
        elif f.slots:
            bits.append(" + ".join(f.slots))
        if f.as_needed and f.code != "SOS":
            bits.append("SOS")
        if self.amount and self.form in ("ml", "unit", "puff", "sachet"):
            bits.append(f"{fmt_num(self.amount)} {self.form}")
        if self.food:
            bits.append({"before": "before food", "after": "after food", "with": "with food",
                         "empty": "empty stomach"}[self.food])
        if self.ongoing:
            bits.append("long term")
        elif self.duration_n:
            bits.append(f"x {fmt_num(self.duration_n)} {self.duration_unit}{'s' if self.duration_n != 1 else ''}")
        prefix = "Continue " if self.action == "continue" else ""
        return prefix + ", ".join(bits)


@dataclass
class Condition:
    key: str
    display: str
    icd10: str
    status: str  # confirmed | provisional | differential


@dataclass
class FollowUp:
    days: Optional[int] = None
    on: Optional[date] = None
    text: str = ""
    bring_reports: bool = False


@dataclass
class Facts:
    turns: list[Turn]
    complaints: list[Complaint] = field(default_factory=list)
    vitals: list[Vital] = field(default_factory=list)
    medicines: list[Medicine] = field(default_factory=list)
    conditions: list[Condition] = field(default_factory=list)
    tests: list[str] = field(default_factory=list)
    advice: list[str] = field(default_factory=list)           # advice ids
    advice_other: list[str] = field(default_factory=list)     # unmatched advice sentences
    follow_up: FollowUp = field(default_factory=FollowUp)
    red_flags: list[str] = field(default_factory=list)        # red-flag ids
    red_flags_said: list[str] = field(default_factory=list)   # sentences where the clinician gave warnings
    allergies: list[str] = field(default_factory=list)
    family_history: list[str] = field(default_factory=list)
    social_history: list[str] = field(default_factory=list)
    alerts: list[str] = field(default_factory=list)
    labelled: bool = True

    @property
    def symptoms(self) -> list[Complaint]:
        return [c for c in self.complaints if not c.negated]

    @property
    def negatives(self) -> list[Complaint]:
        return [c for c in self.complaints if c.negated]


# --------------------------------------------------------------------------- helpers


def _has(text: str, phrase: str) -> Optional[re.Match]:
    return re.search(r"(?<![a-z])" + re.escape(phrase) + r"(?![a-z])", text, re.I)


def _clinician_sentences(turns: list[Turn], labelled: bool) -> list[str]:
    roles = ("clinician",) if labelled else ("clinician", "unknown")
    return [s for t in turns if t.role in roles for s in sentences(t.text)]


def _patient_sentences(turns: list[Turn], labelled: bool) -> list[str]:
    roles = ("patient", "companion") if labelled else ("patient", "companion", "unknown")
    return [s for t in turns if t.role in roles for s in sentences(t.text)]


# --------------------------------------------------------------------------- complaints

DURATION_RES = [
    re.compile(r"(?:since|for)\s+(?:the\s+)?(?:last|past)?\s*" + NUM + r"\s*" + UNIT + r"\b", re.I),
    re.compile(NUM + r"\s*" + UNIT + r"\s+se\b", re.I),
]


def _duration_in(sentence: str) -> str:
    for rx in DURATION_RES:
        m = rx.search(sentence)
        if m:
            n = to_num(m.group(1))
            u = norm_unit(m.group(2))
            if n:
                return f"{fmt_num(n)} {u}{'s' if n != 1 else ''}"
    if re.search(r"since yesterday|kal se", sentence, re.I):
        return "since yesterday"
    if re.search(r"since (?:this )?morning|subah se", sentence, re.I):
        return "since this morning"
    return ""


def extract_complaints(turns: list[Turn], labelled: bool) -> list[Complaint]:
    found: dict[str, Complaint] = {}
    for s in _patient_sentences(turns, labelled):
        dur = _duration_in(s)
        taken: list[tuple[int, int]] = []
        for key, (label, words) in SYMPTOMS.items():
            for w in sorted(words, key=len, reverse=True):
                m = _has(s, w)
                if not m or any(a <= m.start() < b for a, b in taken):
                    continue
                taken.append((m.start(), m.end()))
                negated = bool(NEG_BEFORE.search(s[:m.start()]) or NEG_AFTER.search(s[m.end():]))
                if key not in found:
                    found[key] = Complaint(key, label, "" if negated else dur, negated)
                elif found[key].negated and not negated:
                    found[key] = Complaint(key, label, dur, False)
                break
    return list(found.values())


# --------------------------------------------------------------------------- vitals

def _first_valid(rx: re.Pattern, text: str, lo: float, hi: float):
    for m in rx.finditer(text):
        v = to_num(m.group(1))
        if v is not None and lo <= v <= hi:
            return m, v
    return None, None


VITAL_RES = {
    "bp": re.compile(r"\b(?:bp|blood pressure)\b\D{0,20}?(\d{2,3})\s*(?:/|over)\s*(\d{2,3})", re.I),
    "pulse": re.compile(r"\b(?:pulse(?: rate)?|heart rate|hr)\b\D{0,12}?(\d{2,3})", re.I),
    "temp": re.compile(r"\b(?:temp(?:erature)?|fever)\b\D{0,12}?(\d{2,3}(?:\.\d)?)\s*(?:°\s*)?"
                       r"(f\b|c\b|fahrenheit|celsius|degrees?)?", re.I),
    "spo2": re.compile(r"\b(?:spo2|sp02|oxygen(?: saturation| level)?|saturation|sats)\b\D{0,12}?(\d{2,3})", re.I),
    "weight": re.compile(r"\b(?:weight|wt|weighs)\b\D{0,12}?(\d{1,3}(?:\.\d)?)\s*(kg|kgs|kilos?|kilograms?|lbs?|pounds)?",
                         re.I),
    "rr": re.compile(r"\b(?:respiratory rate|resp(?:\.|iratory)? rate|rr)\b\D{0,12}?(\d{1,2})", re.I),
    "fbs": re.compile(r"\b(?:fasting (?:blood )?sugar|fbs|fasting glucose)\b\D{0,15}?(\d{2,3})", re.I),
    "hba1c": re.compile(r"\b(?:hba1c|a1c)\b\D{0,12}?(\d{1,2}(?:\.\d)?)", re.I),
}


def extract_vitals(turns: list[Turn], labelled: bool) -> list[Vital]:
    text = " ".join(_clinician_sentences(turns, labelled))
    out: list[Vital] = []
    m = None
    for m in VITAL_RES["bp"].finditer(text):
        sys_, dia = float(m.group(1)), float(m.group(2))
        if 60 <= sys_ <= 260 and 30 <= dia <= 160 and sys_ > dia:
            flag = "very high" if sys_ >= 180 or dia >= 120 else "high" if sys_ >= 140 or dia >= 90 else \
                "low" if sys_ < 90 else ""
            out.append(Vital("bp", "Blood pressure", sys_, "mmHg", "85354-9", dia, flag))
            break
    _, v = _first_valid(VITAL_RES["pulse"], text, 30, 220)
    if v:
        out.append(Vital("pulse", "Pulse", v, "/min", "8867-4", flag="high" if v > 100 else "low" if v < 50 else ""))
    m, v = _first_valid(VITAL_RES["temp"], text, 34, 110)
    if v and not (43 < v < 93):
        unit = (m.group(2) or "").lower()
        c = (v - 32) * 5 / 9 if (unit.startswith("f") or v > 45) else v
        shown_unit = "°F" if (unit.startswith("f") or v > 45) else "°C"
        flag = "very high" if c >= 39.5 else "high" if c >= 37.8 else "low" if c < 35.5 else ""
        out.append(Vital("temp", "Temperature", v, shown_unit, "8310-5", flag=flag))
    _, v = _first_valid(VITAL_RES["spo2"], text, 50, 100)
    if v:
        out.append(Vital("spo2", "SpO2", v, "%", "59408-5", flag="very low" if v < 92 else "low" if v < 95 else ""))
    m, v = _first_valid(VITAL_RES["weight"], text, 2, 400)
    if v:
        unit = (m.group(2) or "kg").lower()
        if unit.startswith(("lb", "pound")):
            v = round(v * 0.4536, 1)
        out.append(Vital("weight", "Weight", v, "kg", "29463-7"))
    _, v = _first_valid(VITAL_RES["rr"], text, 6, 60)
    if v:
        out.append(Vital("rr", "Respiratory rate", v, "/min", "9279-1", flag="high" if v > 22 else ""))
    _, v = _first_valid(VITAL_RES["fbs"], text, 30, 600)
    if v:
        out.append(Vital("fbs", "Fasting blood glucose", v, "mg/dL", "1558-6",
                         flag="high" if v >= 126 else "low" if v < 70 else ""))
    _, v = _first_valid(VITAL_RES["hba1c"], text, 3, 20)
    if v:
        out.append(Vital("hba1c", "HbA1c", v, "%", "4548-4", flag="high" if v >= 6.5 else ""))
    return out


# --------------------------------------------------------------------------- medicines

SLOT_WORDS = {
    "morning": r"morning|subah|breakfast",
    "afternoon": r"afternoon|noon|dopahar|lunch",
    "evening": r"evening|shaam|sham",
    "night": r"night|bed ?time|raat|sone se pehle|dinner",
}


def parse_frequency(ctx: str) -> Frequency:
    f = Frequency()
    low = ctx.lower()
    m = re.search(r"(?<![\d/.\-])([0-2]|½|1/2)\s*-\s*([0-2]|½|1/2)\s*-\s*([0-2]|½|1/2)(?![\d/\-])", low)
    if m:
        amts = [to_num(g) or 0.0 for g in m.groups()]
        f.slot_amounts = amts
        f.slots = [s for s, a in zip(("morning", "afternoon", "night"), amts) if a]
        f.per_day = float(len(f.slots))
        f.code = "-".join(fmt_num(a) if a else "0" for a in amts)
        return f
    m = re.search(r"every\s+(\d+)\s*(?:hours|hrs|hr|h)\b|\bq(\d)h\b|har\s+(\d+)\s*ghante", low)
    if m:
        h = int(next(g for g in m.groups() if g))
        f.every_hours, f.per_day, f.code = h, 24 / h, f"q{h}h"
    if re.search(r"once a week|once weekly|weekly|hafte mein ek", low):
        f.weekly, f.code = True, "weekly"
    elif re.search(r"\b(tds|tid|thrice|three times|teen baar|3 times)\b", low):
        f.per_day, f.code = 3, "TDS"
    elif re.search(r"\b(qid|qds|four times|4 times)\b", low):
        f.per_day, f.code = 4, "QID"
    elif re.search(r"\b(bd|bid|twice|two times|2 times|do baar)\b", low):
        f.per_day, f.code = 2, "BD"
    elif re.search(r"\b(od|once(?: a| per)? day|once daily|daily once|ek baar|once)\b", low):
        f.per_day, f.code = 1, "OD"
    if re.search(r"\b(hs|at bed ?time|before sleep|sone se pehle)\b", low) and not f.code:
        f.code = "HS"
    slots = [s for s, rx in SLOT_WORDS.items() if re.search(r"\b(?:" + rx + r")\b", low)]
    if slots:
        f.slots = slots
        if not f.per_day and not f.weekly and not f.every_hours:
            f.per_day = float(len(slots))
    elif f.code == "HS":
        f.slots, f.per_day = ["night"], 1
    elif f.code == "BD":
        f.slots = ["morning", "night"]
    elif f.code == "TDS":
        f.slots = ["morning", "afternoon", "night"]
    if re.search(r"\b(sos|prn|as needed|when needed|if needed|only if|when required|zaroorat|jarurat|"
                 r"if (?:the )?fever|agar bukhar)\b", low):
        f.as_needed = True
        if not f.code:
            f.code = "SOS"
    if re.search(r"through(?:out)? the day|din bhar|\bsip\b|thoda thoda", low):
        f.through_day = True
    return f


def _food(ctx: str) -> str:
    low = ctx.lower()
    if re.search(r"empty stomach|khali pet", low):
        return "empty"
    if re.search(r"before (?:food|meals?|breakfast|lunch|dinner|eating)|khane se pehle|\bac\b", low):
        return "before"
    if re.search(r"after (?:food|meals?|breakfast|lunch|dinner|eating)|khane ke baad|khana khane ke baad|\bpc\b", low):
        return "after"
    if re.search(r"with (?:food|meals?|milk)|middle of the meal|khane ke saath", low):
        return "with"
    return ""


def _duration(ctx: str):
    low = ctx.lower()
    if re.search(r"long[- ]term|lifelong|life long|regularly|do not stop|don'?t stop|hamesha|band mat", low):
        return None, "", True
    for rx in (re.compile(r"(?:for|x|×)\s*(?:the\s+(?:next|first)\s+)?" + NUM + r"\s*" + UNIT + r"\b", re.I),
               re.compile(NUM + r"\s*" + UNIT + r"\s*(?:tak|ke liye)\b", re.I)):
        m = rx.search(ctx)
        if m and to_num(m.group(1)):
            return to_num(m.group(1)), norm_unit(m.group(2)), False
    return None, "", False


AMOUNT_RE = re.compile(
    r"\b(half|½|1/2|aadhi|adhi|one|two|three|ek|do|\d+(?:\.\d+)?)\s*(tablets?|tabs?|capsules?|caps?|puffs?|drops?|"
    r"sachets?|packets?|teaspoons?|tsp|spoons?|ml|units?|goli|goliyan)\b", re.I)
AMOUNT_UNIT = {"tablet": "tablet", "tab": "tablet", "capsule": "capsule", "cap": "capsule", "puff": "puff",
               "drop": "drop", "sachet": "sachet", "packet": "sachet", "teaspoon": "spoon", "tsp": "spoon",
               "spoon": "spoon", "ml": "ml", "unit": "unit", "goli": "tablet", "goliyan": "tablet"}


def _amount(ctx: str):
    m = AMOUNT_RE.search(ctx)
    if not m:
        return None, None
    u = m.group(2).lower()
    u = AMOUNT_UNIT.get(u, AMOUNT_UNIT.get(u.rstrip("s"), u))
    return to_num(m.group(1)), u


def _strength(after_name: str) -> str:
    head = after_name[:30]
    m = re.match(r"\s*(\d+(?:\.\d+)?)\s*(mg|mcg|µg|gm|g|iu)\b", head, re.I)
    if m:
        unit = m.group(2).lower().replace("gm", "g")
        return f"{fmt_num(float(m.group(1)))} {unit}"
    m = re.match(r"\s*(\d{2,4})\b(?!\s*(?:-|/|ml|days?|din|times|units?|tablets?|puffs?))", head, re.I)
    if m and 5 <= int(m.group(1)) <= 2000:
        return f"{m.group(1)} mg"
    return ""


ACTION_BEFORE = [
    ("stop", re.compile(r"\b(stop|discontinue|band kar\w*)\s+(?:the\s+|taking\s+)?(?:tab\.?\s+|tablet\s+)?$", re.I)),
    ("continue", re.compile(r"\b(continue|keep taking|chalu rakh\w*|jaari rakh\w*)\s+(?:the\s+|with\s+|taking\s+)?"
                            r"(?:tab\.?\s+|tablet\s+)?$", re.I)),
    ("avoid", re.compile(r"\b(avoid|don'?t take|do not take|never take|no)\s+(?:any\s+)?$", re.I)),
]
ACTION_AFTER = [
    ("avoid", re.compile(r"^[^.]{0,40}?\b(mat (?:lena|lo|lijiye|khana)|na lein|nahi lena|should be avoided)\b", re.I)),
    ("stop", re.compile(r"^[^.]{0,25}?\b(band kar(?:o|na|dein|de)|stop (?:it|this|taking))\b", re.I)),
]


def _drug_mentions(sentence: str) -> list[tuple[int, int, str, str]]:
    """(start, end, generic name, form prefix) for each medicine named in a sentence."""
    hits = []
    for m in DRUG_RE.finditer(sentence):
        hits.append((m.start(), m.end(), _ALIAS[m.group(2).lower()], (m.group(1) or "").lower()))
    for m in UNKNOWN_DRUG_RE.finditer(sentence):
        word = m.group(2)
        if word.lower() in _ALIAS or any(a <= m.start() < b for a, b, _, _ in hits):
            continue
        hits.append((m.start(), m.end(), word, m.group(1).lower()))
    return sorted(hits)


def extract_medicines(turns: list[Turn], labelled: bool) -> list[Medicine]:
    sents = _clinician_sentences(turns, labelled)
    meds: dict[str, Medicine] = {}
    for i, s in enumerate(sents):
        hits = _drug_mentions(s)
        for j, (start, end, name, prefix) in enumerate(hits):
            stop_at = hits[j + 1][0] if j + 1 < len(hits) else len(s)
            ctx = s[start:stop_at]
            # instructions often continue in the next sentence ("Take it after food for 5 days.")
            if not parse_frequency(ctx).known and j + 1 == len(hits) and i + 1 < len(sents) \
                    and not _drug_mentions(sents[i + 1]):
                ctx = ctx + " " + sents[i + 1]
            action = "start"
            for act, rx in ACTION_BEFORE:
                if rx.search(s[:start]):
                    action = act
                    break
            else:
                for act, rx in ACTION_AFTER:
                    if rx.search(s[end:stop_at]):
                        action = act
                        break
            purpose, default_form, _ = DRUGS.get(name, (None, "tablet", []))
            amount, amount_unit = _amount(ctx)
            form = amount_unit or FORM_OF_PREFIX.get(prefix) or default_form
            if form == "ml" and amount_unit is None:
                amount = None
            n, unit, ongoing = _duration(ctx)
            med = Medicine(
                name=name, purpose=purpose, form=form, strength=_strength(s[end:stop_at]), amount=amount,
                freq=parse_frequency(ctx), food=_food(ctx), duration_n=n, duration_unit=unit, ongoing=ongoing,
                action=action, source=s,
            )
            if med.freq.slot_amounts and not med.amount:
                nonzero = {a for a in med.freq.slot_amounts if a}
                if len(nonzero) == 1:
                    med.amount = nonzero.pop()
            if name not in meds:
                meds[name] = med
            else:  # later mentions only fill gaps
                old = meds[name]
                if action in ("stop", "avoid") and old.action != action:
                    old.action = action
                for attr in ("strength", "amount", "food", "duration_n", "duration_unit"):
                    if not getattr(old, attr) and getattr(med, attr):
                        setattr(old, attr, getattr(med, attr))
                if not old.freq.known and med.freq.known:
                    old.freq = med.freq
                old.ongoing = old.ongoing or med.ongoing
    for med in meds.values():
        if med.action in ("start", "continue") and med.amount is None and med.form in (
                "tablet", "capsule", "sachet", "puff"):
            med.amount = 1.0
    return list(meds.values())


# --------------------------------------------------------------------------- diagnoses, tests, advice

def extract_conditions(turns: list[Turn], labelled: bool) -> list[Condition]:
    found: dict[str, Condition] = {}
    for s in _clinician_sentences(turns, labelled):
        taken: list[tuple[int, int]] = []
        for key, (display, icd, words) in CONDITIONS.items():
            for w in sorted(words, key=len, reverse=True):
                m = _has(s, w)
                if not m or any(a <= m.start() < b for a, b in taken):
                    continue
                if re.match(r"\s*(?:test|ns1|report|readings?|machine)\b", s[m.end():], re.I):
                    continue  # "dengue test", "BP readings" are not diagnoses
                if COND_NEG.search(s[:m.start()]):
                    continue
                taken.append((m.start(), m.end()))
                status = "differential" if DIFFERENTIAL.search(s) else \
                    "provisional" if PROVISIONAL.search(s) else "confirmed"
                if key == "t2dm" and re.search(r"risk of|with diabetes", s, re.I) and key in found:
                    break
                if key not in found:
                    found[key] = Condition(key, display, icd, status)
                break
    # "type 2 diabetes" and "diabetes" are one condition; "dengue" mentioned only to rule out stays differential
    return list(found.values())


def extract_tests(turns: list[Turn], labelled: bool) -> list[str]:
    out: list[str] = []
    for s in _clinician_sentences(turns, labelled):
        for key, (display, words) in TESTS.items():
            for w in sorted(words, key=len, reverse=True):
                m = _has(s, w)
                if not m:
                    continue
                if re.match(r"\W*(?:is|was|of|:|=)?\s*\d", s[m.end():], re.I):
                    break  # a reported result, not an order
                if display not in out:
                    out.append(display)
                break
    return out


def extract_advice(turns: list[Turn], labelled: bool) -> tuple[list[str], list[str]]:
    ids: list[str] = []
    other: list[str] = []
    for s in _clinician_sentences(turns, labelled):
        if RED_FLAG_CUE.search(s) and re.search(r"\b(if|agar)\b", s, re.I):
            continue  # warnings are handled as red flags
        hits = _drug_mentions(s)
        matched = False
        for key, words in ADVICE.items():
            if key == "no_smoking" and not re.search(r"stop|quit|avoid|don'?t|chhod|band", s, re.I):
                continue
            if key in ("fluids",) and hits and not re.search(r"water|paani|pani|fluids", s, re.I):
                continue
            if any(_has(s, w) for w in words):
                matched = True
                if key not in ids:
                    ids.append(key)
        if not matched and not hits and ADVICE_CUE.search(s) and not re.search(
                r"\?|come back|review|follow|dikhana|report|test|profile|\bit\b|this (?:medicine|tablet)", s, re.I):
            other.append(s)
    return ids, other


def extract_follow_up(turns: list[Turn], labelled: bool, visit: date) -> FollowUp:
    fu = FollowUp()
    cue = r"(?:come back|come again|review|follow[- ]?up|see (?:you|me)|revisit|show (?:me|the reports)|visit again|" \
          r"return|check again)"
    rxs = [
        re.compile(cue + r"[^.?!]{0,40}?(?:after|in|within)\s+" + NUM + r"\s*" + UNIT, re.I),
        re.compile(r"(?:after|in)\s+" + NUM + r"\s*" + UNIT + r"[^.?!]{0,30}?" + cue, re.I),
        re.compile(NUM + r"\s*" + UNIT + r"\s*(?:baad|bad)\b", re.I),
    ]
    for s in _clinician_sentences(turns, labelled):
        for rx in rxs:
            m = rx.search(s)
            if m and to_num(m.group(1)):
                n, unit = to_num(m.group(1)), norm_unit(m.group(2))
                fu.days = int(n * UNIT_DAYS[unit])
                fu.on = visit + timedelta(days=fu.days)
                fu.text = s
                fu.bring_reports = bool(re.search(r"report|readings", s, re.I))
                return fu
        m = re.search(cue + r"[^.?!]{0,20}?(?:on|next|coming)\s+(" + "|".join(WEEKDAYS) + r")", s, re.I)
        if m:
            target = WEEKDAYS.index(m.group(1).lower())
            delta = (target - visit.weekday()) % 7 or 7
            fu.days, fu.on, fu.text = delta, visit + timedelta(days=delta), s
            fu.bring_reports = bool(re.search(r"report|readings", s, re.I))
            return fu
    return fu


def extract_red_flags(turns: list[Turn], labelled: bool, conditions: list[Condition]) -> tuple[list[str], list[str]]:
    ids: list[str] = []
    said: list[str] = []
    for s in _clinician_sentences(turns, labelled):
        if not RED_FLAG_CUE.search(s):
            continue
        hits = []
        clean = re.sub(r"blood (?:test|pressure|sugar|count)|bp readings", "", s, flags=re.I)
        for key, words in RED_FLAG_WORDS.items():
            if any(w in clean.lower() for w in words):
                hits.append(key)
        if hits and re.search(r"\b(if|agar|in case)\b", s, re.I):
            said.append(s)
            for k in hits:
                if k not in ids:
                    ids.append(k)
    for c in conditions:
        if c.status == "differential" and c.key != "dengue":
            continue
        for k in DEFAULT_RED_FLAGS.get(c.key, []):
            if k not in ids:
                ids.append(k)
    if not ids:
        ids = list(GENERAL_RED_FLAGS)
    return ids, said


ALLERGY_RE = re.compile(r"allerg(?:ic|y)\s+(?:to\s+)?([a-z][a-z\- ]{2,30}?)(?:\s+(?:drugs?|medicines?|tablets?))?"
                        r"(?=[,.;!?]|\s+and\b|\s+but\b|\s+so\b|$)", re.I)


def extract_history(turns: list[Turn], labelled: bool):
    allergies, family, social = [], [], []
    for t in turns:
        for s in sentences(t.text):
            if re.search(r"no (?:known )?(?:drug )?allerg", s, re.I):
                continue
            for m in ALLERGY_RE.finditer(s):
                a = m.group(1).strip().lower()
                if a not in allergies and a not in ("it", "this", "anything", "any"):
                    allergies.append(a)
    for s in _patient_sentences(turns, labelled):
        if re.search(r"\b(mother|father|brother|sister|parents|family|mummy|papa)\b", s, re.I):
            for key in ("t2dm", "hypertension", "asthma"):
                if any(_has(s, w) for w in CONDITIONS[key][2]):
                    family.append(CONDITIONS[key][0])
            for w, label in (("heart attack", "Heart attack"), ("stroke", "Stroke"), ("cancer", "Cancer")):
                if _has(s, w):
                    family.append(label)
        m = re.search(r"(\d+|one|two|five|ten|twenty)\s+(cigarettes|beedis?)", s, re.I)
        if m:
            social.append(f"Smoker: about {m.group(1)} {m.group(2).lower()} a day")
        elif re.search(r"\bI smoke\b", s, re.I):
            social.append("Smoker")
        if re.search(r"\b(alcohol|drink(?:s|ing)? (?:beer|whisky|alcohol)|daru|sharab)\b", s, re.I) and \
                not re.search(r"\b(no|not|never|don'?t)\b", s, re.I):
            social.append("Alcohol use: " + s)
    return allergies, family, social


# --------------------------------------------------------------------------- alerts

def safety_alerts(facts: Facts) -> list[str]:
    alerts: list[str] = []
    active = [m for m in facts.medicines if m.action in ("start", "continue")]
    for a in facts.allergies:
        for cls, drugs in ALLERGY_CLASSES.items():
            if cls in a:
                for m in active:
                    if m.name in drugs:
                        alerts.append(f"ALLERGY: patient reports '{a}' allergy but {m.name} is prescribed.")
        for m in active:
            if a in m.name.lower():
                alerts.append(f"ALLERGY: patient reports '{a}' allergy but {m.name} is prescribed.")
    for m in active:
        if m.action == "start" and not m.freq.known:
            alerts.append(f"Check dosing: no frequency heard for {m.name}.")
        if m.purpose == "infection" and m.action == "start" and not m.duration_n:
            alerts.append(f"Check duration: antibiotic {m.name} has no course length.")
    names = {m.name for m in active}
    if "Ibuprofen" in names and any(c.key == "dengue" for c in facts.conditions):
        alerts.append("Ibuprofen is prescribed while dengue is being considered (bleeding risk).")
    for v in facts.vitals:
        if v.flag.startswith("very"):
            alerts.append(f"{v.label} {v.display} is {v.flag}: confirm and act today.")
    for c in facts.symptoms:
        if c.key in ("chest_pain", "breathless"):
            alerts.append(f"Patient reported {c.label.lower()}: make sure it was assessed.")
    if not facts.labelled:
        alerts.append("Speakers were not labelled, so who said what was guessed. Review medicines and complaints.")
    return alerts


# --------------------------------------------------------------------------- entry point

def extract(transcript: str, visit: Optional[date] = None) -> Facts:
    visit = visit or date.today()
    turns = parse_turns(transcript)
    labelled = any(t.role != "unknown" for t in turns)
    facts = Facts(turns=turns, labelled=labelled)
    facts.complaints = extract_complaints(turns, labelled)
    facts.vitals = extract_vitals(turns, labelled)
    facts.medicines = extract_medicines(turns, labelled)
    facts.conditions = extract_conditions(turns, labelled)
    facts.tests = extract_tests(turns, labelled)
    facts.advice, facts.advice_other = extract_advice(turns, labelled)
    facts.follow_up = extract_follow_up(turns, labelled, visit)
    facts.red_flags, facts.red_flags_said = extract_red_flags(turns, labelled, facts.conditions)
    facts.allergies, facts.family_history, facts.social_history = extract_history(turns, labelled)
    facts.alerts = safety_alerts(facts)
    return facts
