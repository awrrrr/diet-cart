"""Prompts live as files in prompts/ and are loaded at runtime (Unit III: saving/loading prompts)."""
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def load_prompt_text(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")
