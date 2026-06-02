"""SRT subtitle generation from script.json narration data."""

from pathlib import Path


def generate_srt(script_json_path: str, output_path: str) -> str:
    """Generate UTF-8 SRT file from script.json.

    Each narration item becomes a subtitle block with timing derived from target_seconds.
    Returns path to generated SRT file.
    """
    import json

    sp = Path(script_json_path)
    if not sp.exists():
        return ""

    data = json.loads(sp.read_text("utf-8"))
    sections = data.get("sections", [])

    blocks = []
    idx = 1
    elapsed = 0.0

    for sec in sections:
        for item in sec.get("narration", []):
            text = item.get("text", "").strip()
            if not text:
                continue
            dur = float(item.get("target_seconds", 8))
            start = elapsed
            end = elapsed + dur

            blocks.append(_srt_block(idx, start, end, text))
            idx += 1
            elapsed = end

    if not blocks:
        return ""

    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(blocks), "utf-8")
    return str(out)


def _srt_block(idx, start_sec, end_sec, text):
    start_ts = _to_timestamp(start_sec)
    end_ts = _to_timestamp(end_sec)
    return f"{idx}\n{start_ts} --> {end_ts}\n{text}\n"


def _to_timestamp(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    ms = int((seconds % 1) * 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
