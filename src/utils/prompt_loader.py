"""Prompt template loader — loads .md files from src/prompts/."""

from pathlib import Path

def load_prompt(name: str, prompts_dir: str = "src/prompts") -> str:
    path = Path(prompts_dir) / name
    return path.read_text(encoding="utf-8") if path.exists() else ""
