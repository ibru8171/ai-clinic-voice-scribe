from pathlib import Path

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def load(name: str) -> str:
    return (SAMPLES / f"{name}.txt").read_text(encoding="utf-8")
