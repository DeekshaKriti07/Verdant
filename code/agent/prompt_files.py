"""Load versioned prompts from the solution directory."""
from pathlib import Path


def prompt_text(name):
    return (Path(__file__).resolve().parents[1] / 'prompts' / name).read_text(encoding='utf-8')
