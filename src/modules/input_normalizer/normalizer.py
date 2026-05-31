"""Input Normalizer - convert messy inputs to clean source.md + source_meta.json.

Handles: Markdown, SRT, plain text
"""

import re
from pathlib import Path
from src.models.source import SourceMeta, SourceOrigin
from src.utils.file_io import write_text, write_json


def normalize(input_path: str, workspace_dir: str) -> tuple[str, str]:
    """Normalize input file into clean source.md + source_meta.json.

    Returns (source_md_path, source_meta_json_path).
    """
    raw = Path(input_path).read_text(encoding="utf-8")
    source_type = _detect_type(input_path)

    if source_type == "srt":
        clean = _clean_srt(raw)
    else:
        clean = raw.strip()

    ws = Path(workspace_dir)
    src_dir = ws / "source"
    src_dir.mkdir(parents=True, exist_ok=True)

    source_md = src_dir / "source.md"
    write_text(str(source_md), clean)

    meta = SourceMeta(
        source_id=Path(input_path).stem,
        source_type=source_type,
        origin=SourceOrigin(title=Path(input_path).stem),
        files=[str(input_path)],
    )
    source_meta_json = src_dir / "source_meta.json"
    write_json(str(source_meta_json), meta.model_dump())

    print(f"  Normalized: {len(raw)} -> {len(clean)} chars")
    return str(source_md), str(source_meta_json)


def _detect_type(path: str) -> str:
    ext = Path(path).suffix.lower()
    if ext == ".srt":
        return "srt"
    if ext in (".md", ".markdown"):
        return "markdown"
    return "text"


def _clean_srt(content: str) -> str:
    """Extract readable text from SRT subtitles."""
    lines = content.strip().split("\n")
    result = []
    has_cjk = False
    for line in lines:
        line = line.strip()
        if line.isdigit() or "-->" in line or not line:
            continue
        # Detect if this SRT has CJK characters (Chinese-style space-between-every-char)
        if re.search(r"[一-鿿]", line):
            has_cjk = True
        result.append(line)

    text = " ".join(result)

    if has_cjk:
        # Chinese SRTs often have spaces between every character — remove all
        text = re.sub(r"\s+", "", text)
        # Re-insert space at English word boundaries: lowercase→uppercase transitions
        text = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)
    else:
        # English SRTs just need normalization of multiple spaces
        text = re.sub(r" +", " ", text)

    return text.strip()
