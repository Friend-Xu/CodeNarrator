"""Validation & Review - cross-module quality checks with slideshow risk scoring."""
from pathlib import Path
from src.models.chapter import ChapterManifest
from src.utils.file_io import read_json, read_text


def validate_chapter(chapter_dir: str) -> dict:
    """Check a single chapter's HTML and manifest."""
    cd = Path(chapter_dir)
    issues = []
    hp = cd / "index.html"
    if not hp.exists():
        issues.append("Missing index.html")
    else:
        html = read_text(str(hp))
        if "--bg" not in html:
            issues.append("Missing CSS variables")
        if "renderStep" not in html:
            issues.append("Missing navigation JS")
    mp = cd / "chapter_manifest.json"
    if mp.exists():
        try:
            ChapterManifest(**read_json(str(mp)))
        except Exception:
            issues.append("Invalid manifest")
    return {"passed": len(issues) == 0, "issues": issues}


def validate_scene_plan(workspace_dir: str) -> dict:
    """Slideshow risk scoring + visual diversity checks on scene_plan.json.

    Returns {passed, score, issues, risk_level}.
    """
    ws = Path(workspace_dir)
    sp = ws / "scenes" / "scene_plan.json"
    if not sp.exists():
        return {"passed": True, "score": 0, "issues": [], "risk_level": "unknown"}

    try:
        from src.models.scene import ScenePlan
        plan = ScenePlan(**read_json(str(sp)))
    except Exception:
        return {"passed": False, "score": 100, "issues": ["Cannot parse scene_plan.json"], "risk_level": "critical"}

    issues = []
    score = 0  # 0-100, higher = more slideshow-like

    # Collect all steps
    all_steps = []
    for ch in plan.chapters:
        for step in ch.steps:
            all_steps.append(step)

    if not all_steps:
        return {"passed": True, "score": 0, "issues": [], "risk_level": "none"}

    # 1. Repetition: 3+ consecutive same type
    consecutive = 1
    for i in range(1, len(all_steps)):
        if all_steps[i].type == all_steps[i - 1].type:
            consecutive += 1
        else:
            consecutive = 1
        if consecutive >= 3:
            issues.append(f"3+ consecutive {all_steps[i].type} steps at index {i}")
            score += 15
            break

    # 2. Decorative only: text steps with empty narration_ref
    text_no_ref = sum(1 for s in all_steps if s.type == "text" and not s.narration_ref)
    if text_no_ref > len(all_steps) * 0.3:
        issues.append(f"{text_no_ref}/{len(all_steps)} text steps lack narration_ref (decorative-only risk)")
        score += 20

    # 3. Weak motion: all text, no non-text types
    text_count = sum(1 for s in all_steps if s.type == "text")
    text_ratio = text_count / len(all_steps)
    if text_ratio > 0.7:
        issues.append(f"Text steps: {text_count}/{len(all_steps)} ({text_ratio:.0%}) - weak visual variety")
        score += 25
    if text_ratio == 1.0:
        issues.append("ALL steps are text type - critical slideshow risk")
        score += 30

    # 4. Typography only: no code/diagram/animation/screenshot needed
    rich_types = {"code", "diagram", "animation", "screenshot_needed", "recording_needed", "code_needed"}
    rich_count = sum(1 for s in all_steps if s.type in rich_types)
    if rich_count == 0:
        issues.append("Zero rich visual types (no code/diagram/animation/screenshot)")
        score += 20
    elif rich_count < len(all_steps) * 0.2:
        issues.append(f"Only {rich_count}/{len(all_steps)} rich visual steps (< 20%)")
        score += 10

    # 5. Per-chapter visual demo check
    for ch in plan.chapters:
        ch_rich = sum(1 for s in ch.steps if s.type in rich_types)
        if ch_rich < 2 and len(ch.steps) >= 3:
            issues.append(f"{ch.chapter_id}: only {ch_rich} rich visual steps (min 2 required)")

    # Risk level
    if score >= 60:
        risk = "critical"
    elif score >= 30:
        risk = "high"
    elif score >= 15:
        risk = "medium"
    else:
        risk = "low"

    return {
        "passed": score < 30,
        "score": score,
        "issues": issues,
        "risk_level": risk,
    }


def validate_render(video_path: str, expected_duration: float = 0) -> dict:
    """Post-render self-eval (inspired by video-use). No LLM, no image analysis.

    Checks: duration, audio stream, resolution, frame samples.
    Returns {passed, checks, issues}.
    """
    import subprocess
    import tempfile

    from src.modules.render_export.exporter import FFMPEG_PATH, resolve_ffprobe

    vp = Path(video_path)
    checks = []
    issues = []

    if not vp.exists():
        return {"passed": False, "checks": [], "issues": ["Video file not found"]}

    ffprobe = resolve_ffprobe(FFMPEG_PATH)
    ffmpeg = FFMPEG_PATH
    try:
        # Duration check
        r = subprocess.run(
            [ffprobe, "-v", "quiet", "-show_entries", "format=duration", "-of", "csv=p=0", str(vp)],
            capture_output=True, text=True, timeout=15,
        )
        actual_dur = float(r.stdout.strip()) if r.stdout.strip() else 0
        checks.append(f"duration={actual_dur:.1f}s")

        if expected_duration > 0:
            deviation = abs(actual_dur - expected_duration) / expected_duration
            if deviation > 0.05:
                issues.append(f"Duration mismatch: expected {expected_duration:.1f}s, got {actual_dur:.1f}s ({deviation:.0%})")
            else:
                checks.append("duration_ok")

        # Audio stream check
        r = subprocess.run(
            [ffprobe, "-v", "quiet", "-select_streams", "a", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(vp)],
            capture_output=True, text=True, timeout=15,
        )
        if "audio" in r.stdout:
            checks.append("audio_present")
        else:
            issues.append("No audio stream")

        # Resolution check
        r = subprocess.run(
            [ffprobe, "-v", "quiet", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0", str(vp)],
            capture_output=True, text=True, timeout=15,
        )
        parts = r.stdout.strip().split(",")
        if len(parts) == 2:
            w, h = int(parts[0]), int(parts[1])
            checks.append(f"resolution={w}x{h}")
            if w < 1280 or h < 720:
                issues.append(f"Low resolution: {w}x{h}")
        else:
            issues.append("No video stream")

        # Frame sample check (3 points: 10%, 50%, 90%)
        tmpdir = Path(tempfile.mkdtemp())
        for pct in [0.1, 0.5, 0.9]:
            t = actual_dur * pct if actual_dur > 0 else 5
            sample = tmpdir / f"sample_{int(pct*100)}.png"
            subprocess.run(
                [ffmpeg, "-y", "-ss", str(t), "-i", str(vp), "-vframes", "1", "-q:v", "2", str(sample)],
                capture_output=True, timeout=15,
            )
            if sample.exists() and sample.stat().st_size > 100:
                checks.append(f"frame_sample_{int(pct*100)}_ok")
            else:
                issues.append(f"Frame sample at {int(pct*100)}% failed (empty or black)")

        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)

    except Exception as e:
        issues.append(f"Validation error: {e}")

    return {
        "passed": len(issues) == 0,
        "checks": checks,
        "issues": issues,
    }
