"""Remove personal identifiers from a transcript before it leaves the clinic computer.

Names, phone numbers, e-mail addresses, national ID numbers (Aadhaar), medical record
numbers and dates of birth are replaced by tags such as ``[NAME]``. Clinical content
(age, symptoms, medicines, numbers like ``650 mg`` or ``152/96``) is kept.

Rule-based redaction is a safety net, not a guarantee: always review the redacted text.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

_NAME = r"[A-Z][a-z]+(?:[ ][A-Z][a-z]+){0,2}"

PATTERNS: list[tuple[str, re.Pattern]] = [
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b")),
    ("ID", re.compile(r"\b(?:MRN|UHID|IP ?No|OP ?No|Reg(?:istration)? ?No|Patient ID|ID)\b\.?\s*[:#]?\s*[A-Z0-9][A-Z0-9/-]{3,}",
                      re.I)),
    ("AADHAAR", re.compile(r"(?<!\d)\d{4}[ -]\d{4}[ -]\d{4}(?!\d)")),
    # +91 98470 12345, 98470-12345, 0484 2345678, (555) 123-4567, +1 555 123 4567
    ("PHONE", re.compile(r"(?<![\w/.])(?:\+\d{1,3}[ -]?)?(?:\(\d{2,5}\)[ -]?|\d{2,5}[ -])?\d{3,5}[ -]?\d{4,5}(?![\w/]|\.\d)")),
    ("DOB", re.compile(r"\b(?:born on|date of birth|dob)\b\s*[:\-]?\s*[\w ,/.-]{4,20}?\d{2,4}\b", re.I)),
]

NAME_CUES = [
    re.compile(r"\b(?:Mr|Mrs|Ms|Miss|Shri|Smt|Sri|Dr)\.?[ ]+(" + _NAME + ")"),
    re.compile(r"\b(?:[Mm]y name is|[Tt]his is|I am|I'm)[ ]+(" + _NAME + ")(?=[ ]*(?:[,.!?]|and\b|$))"),
    re.compile(r"\b(?:[Mm]era|[Mm]eri|[Mm]ere)[ ]+naam[ ]+(" + _NAME + ")"),
]

# Capitalised words that look like names but are not.
NOT_NAMES = {
    "Doctor", "Patient", "Good", "Hello", "Namaste", "Noted", "Tab", "Tablet", "Syrup", "Start", "Continue",
    "Review", "Yes", "No", "Sir", "Madam", "Sahab", "Fine", "Okay",
}


@dataclass
class Redaction:
    text: str
    found: dict[str, list[str]] = field(default_factory=dict)

    @property
    def count(self) -> int:
        return sum(len(v) for v in self.found.values())


def _names(text: str, extra: list[str] | None) -> list[str]:
    names: set[str] = set()
    for cue in NAME_CUES:
        for m in cue.finditer(text):
            words = [w for w in m.group(1).split() if w not in NOT_NAMES]
            if not words:
                continue
            full = " ".join(words)
            names.add(full)
            names.update(w for w in words if len(w) > 2)
    for n in extra or []:
        n = n.strip()
        if len(n) > 1:
            names.add(n)
            names.update(w for w in n.split() if len(w) > 2)
    # longest first, so "Ramesh Kumar" is replaced before "Ramesh"
    return sorted(names, key=len, reverse=True)


def redact(text: str, extra_names: list[str] | None = None) -> Redaction:
    """Return the text with identifiers replaced by tags, plus what was found."""
    found: dict[str, list[str]] = {}

    def _sub(tag: str, pattern: re.Pattern, s: str) -> str:
        def repl(m: re.Match) -> str:
            found.setdefault(tag, []).append(m.group(0).strip())
            return f"[{tag}]"
        return pattern.sub(repl, s)

    out = text
    for tag, pattern in PATTERNS:
        out = _sub(tag, pattern, out)
    for name in _names(out, extra_names):
        out = _sub("NAME", re.compile(r"(?<![\w\[])" + re.escape(name) + r"(?![\w\]])"), out)
    return Redaction(out, found)
