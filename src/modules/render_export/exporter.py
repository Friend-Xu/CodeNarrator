"""Render & Export - webpage chapters to video via Playwright + FFmpeg.

Recording-based pipeline (v2):
  1. Build per-chapter continuous audio + WebVTT timeline
  2. Inject autoplay into chapter HTML
  3. Playwright recordVideo captures auto-playing page (GSAP animations visible)
  4. Mux webm video with clean chapter audio
  5. Concat all chapters + burn subtitles → final.mp4
"""
import subprocess
import tempfile
from pathlib import Path


def _resolve_ffmpeg() -> str:
    """解析 ffmpeg 路径：FFMPEG_PATH 环境变量 > PATH > 旧硬编码兜底。"""
    import os
    import shutil
    env = os.environ.get("FFMPEG_PATH")
    if env and Path(env).exists():
        return env
    found = shutil.which("ffmpeg")
    if found:
        return found
    return r"F:\Program Files\Ffmpeg\ffmpeg-6.0-essentials_build\bin\ffmpeg.exe"


def resolve_ffprobe(ffmpeg_path: str = "") -> str:
    """从 ffmpeg 同级目录或 PATH 解析 ffprobe。"""
    import shutil
    if ffmpeg_path:
        probe = str(Path(ffmpeg_path).parent / "ffprobe.exe")
        if Path(probe).exists():
            return probe
    return shutil.which("ffprobe") or "ffprobe"


FFMPEG_PATH = _resolve_ffmpeg()

MIN_STEP_MS = 1500
GAP_MS = 200
TITLE_SILENCE_MS = 1000


CHROMIUM_ARGS = ["--autoplay-policy=no-user-gesture-required"]


def _write_render_meta(output_path: str, rendering_defaults: dict) -> None:
    """渲染默认快照（A-010 Phase 2.4：只留接口，不侵入渲染逻辑）。"""
    from src.utils.file_io import write_json
    op = Path(output_path)
    op.parent.mkdir(parents=True, exist_ok=True)
    write_json(str(Path(str(op) + ".meta.json")),
               {"rendering_defaults": rendering_defaults})


def export_video(chapters_dir, output_path, audio_dir=None, mode="playwright",
                 ffmpeg_path=None, duration_per_step=8,
                 rendering_defaults: dict | None = None):
    """导出视频。

    rendering_defaults: 创作方向预设快照的渲染默认（A-010 Phase 2.4，
    C-039 消费映射）——只留接口：写入 <output>.meta.json 快照，
    不改变渲染行为（M4 Render Pipeline 冻结前不侵入 renderer）。
    """
    if rendering_defaults:
        _write_render_meta(output_path, rendering_defaults)
    ffmpeg = ffmpeg_path or FFMPEG_PATH
    cd = Path(chapters_dir)
    ws = cd.parent
    if not cd.is_dir():
        print(f"  Chapters dir not found: {chapters_dir}")
        return output_path

    scene_plan_path = str(ws / "scenes" / "scene_plan.json")
    audio_dir = audio_dir or str(ws / "audio")

    chapter_data = _build_chapter_audio_and_timeline(str(ws), scene_plan_path)
    if not chapter_data:
        print("  No chapter data built, falling back to legacy render")
        return _export_legacy(chapters_dir, output_path, audio_dir, ffmpeg)

    op = Path(output_path)
    op.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp())

    try:
        from playwright.sync_api import sync_playwright

        chapter_mp4s = []
        chapter_dirs = sorted(d for d in cd.iterdir() if d.is_dir())

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=CHROMIUM_ARGS)

            for ch_dir in chapter_dirs:
                ch_id = ch_dir.name
                data = chapter_data.get(ch_id)
                if not data:
                    continue

                html_path = ch_dir / "index.html"
                if not html_path.exists():
                    continue

                _inject_autoplay(str(html_path), data["vtt_path"], data["audio_path"])

                from urllib.parse import quote
                file_url = "file:///" + quote(str(html_path.resolve()).replace("\\", "/"), safe="/:")
                total_ms = data.get("total_ms", 60000)

                video_dir = tmpdir / "videos" / ch_id
                video_dir.mkdir(parents=True, exist_ok=True)

                context = browser.new_context(
                    viewport={"width": 1920, "height": 1080},
                    record_video_dir=str(video_dir),
                    record_video_size={"width": 1920, "height": 1080},
                )
                page = context.new_page()

                page.goto(file_url + "?autoplay=1", wait_until="networkidle", timeout=15000)
                _wait_for_page_ready(page)

                timeout_ms = total_ms + 8000
                try:
                    page.wait_for_function(
                        "() => window._allStepsDone === true",
                        timeout=timeout_ms
                    )
                except Exception:
                    print(f"  {ch_id}: timeout waiting for autoplay")

                page.close()
                context.close()

                webm_files = sorted(video_dir.glob("*.webm"))
                if not webm_files:
                    print(f"  {ch_id}: no webm recorded, skipping")
                    continue

                webm_path = str(webm_files[0])
                chapter_mp4 = str(tmpdir / f"{ch_id}.mp4")
                audio = data["audio_path"]

                if Path(audio).exists():
                    _mux_video_audio(ffmpeg, webm_path, audio, chapter_mp4)
                else:
                    _webm_to_mp4(ffmpeg, webm_path, chapter_mp4)

                chapter_mp4s.append(chapter_mp4)
                print(f"  {ch_id}: recorded + muxed ({total_ms}ms)")

            browser.close()

        if not chapter_mp4s:
            print("  No chapters recorded")
            return output_path

        _concat_and_subtitle(ffmpeg, chapter_mp4s, str(ws), str(output_path), tmpdir)

    except Exception as e:
        print(f"  Render failed: {e}")
        raise
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)

    return output_path


# ── Chapter Audio + WebVTT Builder ──────────────────────────────────────────

def _build_chapter_audio_and_timeline(workspace_dir, scene_plan_path):
    """Build per-chapter continuous audio tracks and WebVTT timeline files.

    For each chapter:
      - Concatenate unique narration audio files with silence gaps
      - Generate WebVTT file mapping step indices to time ranges
      - Return metadata dict for the recording phase

    Returns:
        dict: {chapter_id: {audio_path, vtt_path, total_ms}}
    """
    ws = Path(workspace_dir)
    audio_dir = ws / "audio"
    chapters_dir = ws / "chapters"

    from src.utils.file_io import read_json
    from src.models.scene import ScenePlan

    plan = ScenePlan(**read_json(scene_plan_path))

    timing_data = {}
    timing_path = audio_dir / "narration_timing.json"
    if timing_path.exists():
        timing_data = read_json(str(timing_path))

    # 旁白文本（TTS 失败无 timing 时按字数估算时长）
    nar_map = {}
    script_path = ws / "planning" / "script.json"
    if script_path.exists():
        try:
            script_data = read_json(str(script_path))
            for sec in script_data.get("sections", []):
                for n in sec.get("narration", []):
                    nar_map[n["id"]] = n.get("text", "")
        except Exception:
            pass

    nar_to_audio = _map_narration_to_audio(plan, audio_dir)

    result = {}

    for ch in plan.chapters:
        ch_dir = chapters_dir / ch.chapter_id
        ch_dir.mkdir(parents=True, exist_ok=True)

        ch_audio = str(audio_dir / f"{ch.chapter_id}_full.mp3")
        vtt_path = str(ch_dir / "timeline.vtt")

        groups = _group_steps_by_narration(ch.steps)
        audio_files, timeline, total_ms = _build_timeline(
            groups, timing_data, nar_to_audio, nar_map
        )

        _concat_audio_files(ffmpeg_path=FFMPEG_PATH, audio_files=audio_files,
                            output_path=ch_audio, tmp_dir=str(audio_dir))

        _write_vtt(vtt_path, timeline, total_ms)

        result[ch.chapter_id] = {
            "audio_path": ch_audio,
            "vtt_path": vtt_path,
            "total_ms": total_ms,
        }

        print(f"  {ch.chapter_id}: {len(audio_files)} audio segments, "
              f"{len(timeline)} steps, {total_ms}ms")

    return result


def _map_narration_to_audio(plan, audio_dir):
    """Map each narration_ref to its audio file path."""
    nar_to_audio = {}
    for ch in plan.chapters:
        for step in ch.steps:
            nr = step.narration_ref
            if nr and nr not in nar_to_audio:
                candidate = audio_dir / f"{step.step_id}.mp3"
                if candidate.exists() and candidate.stat().st_size > 0:
                    nar_to_audio[nr] = str(candidate)
    return nar_to_audio


def _group_steps_by_narration(steps):
    """Group consecutive steps that share the same narration_ref.

    Returns:
        list of (narration_ref, [0-based step indices in chapter])
    """
    groups = []
    for i, step in enumerate(steps):
        nr = step.narration_ref or ""
        if groups and groups[-1][0] == nr:
            groups[-1][1].append(i)
        else:
            groups.append((nr, [i]))
    return groups


def _build_timeline(groups, timing_data, nar_to_audio, nar_map=None):
    """Build audio file list and step timeline from narration groups.

    Returns:
        (audio_files, timeline, total_ms)
        audio_files: list of str (FFmpeg concat inputs)
        timeline: [(step_index, start_ms)]  — step_index 0 = title card
        total_ms: total chapter audio duration
    """
    nar_map = nar_map or {}
    audio_files = []
    timeline = []

    current_ms = 0
    timeline.append((0, 0))

    step_idx = 0

    for nar_ref, step_indices in groups:
        group_size = len(step_indices)

        if nar_ref and nar_ref in timing_data:
            total_dur_ms = timing_data[nar_ref].get("duration_ms", 8000)
        elif nar_ref:
            # 无 TTS 时长时按旁白字数估算：中文口播约 4.5 字/秒
            text_len = len(nar_map.get(nar_ref, "") or "")
            total_dur_ms = max(int(text_len / 4.5 * 1000), MIN_STEP_MS)
        else:
            total_dur_ms = MIN_STEP_MS * group_size

        per_step_ms = max(int(total_dur_ms / group_size), MIN_STEP_MS)
        effective_dur_ms = per_step_ms * group_size

        if nar_ref and nar_ref in nar_to_audio and Path(nar_to_audio[nar_ref]).exists():
            if audio_files:
                current_ms += GAP_MS
            audio_files.append(nar_to_audio[nar_ref])

        for j, si in enumerate(step_indices):
            timeline.append((step_idx + 1 + j, current_ms + j * per_step_ms))

        current_ms += effective_dur_ms
        step_idx += group_size

    total_ms = current_ms + 500

    return audio_files, timeline, total_ms


def _concat_audio_files(ffmpeg_path, audio_files, output_path, tmp_dir):
    """Concatenate audio files with silence gaps using ffmpeg concat demuxer."""
    # Skip missing/empty audio files (TTS may have failed)
    audio_files = [af for af in audio_files if Path(af).exists() and Path(af).stat().st_size > 0]
    if not audio_files:
        return

    if len(audio_files) == 1:
        import shutil
        shutil.copy(audio_files[0], output_path)
        return

    tmp = Path(tmp_dir)
    concat_list = tmp / "_concat_list.txt"
    silence_file = tmp / "_silence.mp3"
    title_silence_file = tmp / "_title_silence.mp3"

    # Prepend title-card silence so VTT timeline syncs with audio
    subprocess.run([
        ffmpeg_path, "-y", "-f", "lavfi",
        "-i", f"anullsrc=r=24000:cl=mono",
        "-t", str(TITLE_SILENCE_MS / 1000),
        str(title_silence_file),
    ], capture_output=True)

    subprocess.run([
        ffmpeg_path, "-y", "-f", "lavfi",
        "-i", f"anullsrc=r=24000:cl=mono",
        "-t", str(GAP_MS / 1000),
        str(silence_file),
    ], capture_output=True)

    with open(concat_list, "w") as f:
        f.write(f"file '{Path(title_silence_file).resolve().as_posix()}'\n")
        for i, af in enumerate(audio_files):
            f.write(f"file '{Path(silence_file).resolve().as_posix()}'\n")
            f.write(f"file '{Path(af).resolve().as_posix()}'\n")

    subprocess.run([
        ffmpeg_path, "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_list), "-c", "copy", str(output_path),
    ], capture_output=True, check=True)


def _write_vtt(vtt_path, timeline, total_ms):
    """Write WebVTT file for audio-driven step transitions.

    Each cue uses the step index as its identifier (read by JS cuechange handler).
    """
    lines = ["WEBVTT", ""]

    for i, (step_index, start_ms) in enumerate(timeline):
        end_ms = timeline[i + 1][1] if i + 1 < len(timeline) else total_ms

        lines.append(str(step_index))
        lines.append(f"{_ms_to_vtt(start_ms)} --> {_ms_to_vtt(end_ms)}")
        lines.append("")

    Path(vtt_path).write_text("\n".join(lines), encoding="utf-8")


def _ms_to_vtt(ms):
    total_sec = ms / 1000.0
    h = int(total_sec // 3600)
    m = int((total_sec % 3600) // 60)
    s = total_sec % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}"


# ── HTML Autoplay Injection ─────────────────────────────────────────────────

def _inject_autoplay(html_path, vtt_path, audio_path):
    """Inject WebVTT-based autoplay script into chapter HTML.

    Only injects if the original setInterval-based autoplay is present.
    Safe to call multiple times (skips if already injected).
    """
    html = Path(html_path).read_text("utf-8")

    old_code = (
        "var _ap=window.location.search.indexOf(\"autoplay=1\")>=0;"
        "if(_ap){var _s=0;setInterval(function(){_s++;"
        "if(_s>=steps.length)_s=0;renderStep(_s);},1e4);}"
    )

    if old_code not in html:
        return

    import os
    ch_dir = Path(html_path).parent
    rel_audio = os.path.relpath(audio_path, str(ch_dir)).replace("\\", "/")

    # Embed VTT as blob URL to avoid file:// security restrictions in Chromium
    vtt_text = Path(vtt_path).read_text("utf-8")
    vtt_escaped = vtt_text.replace("\\", "\\\\").replace("`", "\\`").replace("$", "\\$")

    new_code = (
        'var _ap=window.location.search.indexOf("autoplay=1")>=0;'
        'if(_ap){'
        'var _audio=document.createElement("audio");'
        f'_audio.src="{rel_audio}";'
        '_audio.muted=true;'
        '_audio.preload="auto";'
        'var _vttBlob=new Blob([`' + vtt_escaped + '`],{type:"text/vtt"});'
        'var _track=document.createElement("track");'
        '_track.kind="chapters";'
        '_track.src=URL.createObjectURL(_vttBlob);'
        '_track.default=true;'
        '_audio.appendChild(_track);'
        'document.body.appendChild(_audio);'
        '_audio.addEventListener("loadedmetadata",function(){'
        'var _cs=-1;'
        'var _t0=_audio.textTracks[0];'
        '_t0.mode="hidden";'
        '_t0.addEventListener("cuechange",function(){'
        'var cue=_t0.activeCues[0];'
        'if(cue){'
        'var target=parseInt(cue.id);'
        'if(target!==_cs&&target>=0&&target<steps.length){'
        '_cs=target;renderStep(target);'
        'if(target===steps.length-1)window._allStepsDone=true;'
        '}'
        '}'
        '});'
        '_audio.play().catch(function(e){console.log("autoplay blocked:",e);});'
        '});'
        '_audio.addEventListener("ended",function(){window._allStepsDone=true;});'
        '_audio.addEventListener("timeupdate",function(){'
        'if(_audio.currentTime>=_audio.duration-0.05)window._allStepsDone=true;'
        '});'
        'window._allStepsDone=false;'
        '}'
    )

    html = html.replace(old_code, new_code)
    Path(html_path).write_text(html, encoding="utf-8")
    print(f"  Injected autoplay: {Path(html_path).name}")


# ── Playwright Helpers ──────────────────────────────────────────────────────

def _wait_for_page_ready(page):
    """Wait for CDN resources (GSAP, highlight.js) to load before recording."""
    page.wait_for_timeout(800)
    try:
        page.wait_for_function(
            "() => typeof gsap !== 'undefined'",
            timeout=5000
        )
    except Exception:
        pass


# ── FFmpeg Helpers ──────────────────────────────────────────────────────────

def _mux_video_audio(ffmpeg, webm_path, audio_path, output_path):
    """Mux webm video track with clean chapter audio track → mp4."""
    ffprobe = resolve_ffprobe(ffmpeg)
    probe = subprocess.run([
        ffprobe, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "csv=p=0",
        audio_path,
    ], capture_output=True, text=True)
    audio_duration = probe.stdout.strip()
    if not audio_duration:
        # Fallback: use -shortest if duration probe fails
        subprocess.run([
            ffmpeg, "-y",
            "-i", webm_path,
            "-i", audio_path,
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "128k",
            "-map", "0:v:0", "-map", "1:a:0",
            "-shortest",
            output_path,
        ], capture_output=True, check=True)
        return
    subprocess.run([
        ffmpeg, "-y",
        "-i", webm_path,
        "-i", audio_path,
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "128k",
        "-map", "0:v:0", "-map", "1:a:0",
        "-t", audio_duration,
        output_path,
    ], capture_output=True, check=True)


def _webm_to_mp4(ffmpeg, webm_path, output_path):
    """Convert webm to mp4 with silent audio track."""
    ffprobe = resolve_ffprobe(ffmpeg)
    probe = subprocess.run([
        ffprobe, "-v", "error",
        "-show_entries", "format=duration",
        "-of", "csv=p=0",
        webm_path,
    ], capture_output=True, text=True)
    webm_duration = probe.stdout.strip()
    if not webm_duration:
        subprocess.run([
            ffmpeg, "-y",
            "-i", webm_path,
            "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
            "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "128k",
            "-map", "0:v:0", "-map", "1:a:0",
            "-shortest",
            output_path,
        ], capture_output=True, check=True)
        return
    subprocess.run([
        ffmpeg, "-y",
        "-i", webm_path,
        "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "128k",
        "-map", "0:v:0", "-map", "1:a:0",
        "-t", webm_duration,
        output_path,
    ], capture_output=True, check=True)


def _concat_and_subtitle(ffmpeg, chapter_mp4s, workspace_dir, output_path, tmpdir):
    """Concatenate chapter mp4s and burn SRT subtitles onto final video."""
    concat_file = tmpdir / "concat.txt"
    with open(concat_file, "w") as f:
        for mp4 in chapter_mp4s:
            f.write(f"file '{Path(mp4).as_posix()}'\n")

    concat_mp4 = tmpdir / "concat_tmp.mp4"
    subprocess.run([
        ffmpeg, "-y", "-f", "concat", "-safe", "0",
        "-i", str(concat_file), "-c", "copy", str(concat_mp4),
    ], capture_output=True, check=True)

    from src.modules.render_export.subtitles import generate_srt
    script_json = str(Path(workspace_dir) / "planning" / "script.json")
    srt_path = generate_srt(script_json, str(tmpdir / "master.srt"))

    subtitle_ok = False
    if srt_path:
        subtitle_filter = (
            f"subtitles={srt_path.replace(chr(92), '/')}"
            ":force_style='FontSize=24,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,Outline=2'"
        )
        try:
            subprocess.run([
                ffmpeg, "-y",
                "-i", str(concat_mp4),
                "-vf", subtitle_filter,
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "copy",
                output_path,
            ], capture_output=True, check=True)
            subtitle_ok = True
        except subprocess.CalledProcessError:
            print("  Subtitle burn failed, rendering without subtitles")

    if not subtitle_ok:
        import shutil
        shutil.copy(str(concat_mp4), output_path)

    print(f"  Video: {output_path} ({len(chapter_mp4s)} chapters)")


def _get_audio_duration(audio_path):
    try:
        ffprobe = resolve_ffprobe(FFMPEG_PATH)
        r = subprocess.run([
            ffprobe, "-v", "quiet", "-show_entries",
            "format=duration", "-of", "csv=p=0", audio_path,
        ], capture_output=True, text=True, timeout=10)
        return float(r.stdout.strip()) if r.stdout.strip() else 0
    except Exception:
        return 0


# ── Legacy fallback (screenshot-based, kept for reference) ──────────────────

def _export_legacy(chapters_dir, output_path, audio_dir, ffmpeg):
    """Original screenshot-based export. Used as fallback when no chapter data."""
    print("  Using legacy screenshot-based rendering")
    from src.utils.file_io import read_json
    from src.models.scene import ScenePlan
    from src.models.audio import AudioIndex

    cd = Path(chapters_dir)
    ws = cd.parent

    scene_plan_path = str(ws / "scenes" / "scene_plan.json")
    plan = ScenePlan(**read_json(scene_plan_path))

    step_durations = []
    for ch in plan.chapters:
        for step in ch.steps:
            step_durations.append(getattr(step, "duration_sec", 10))

    audio_index_path = str(ws / "audio" / "audio_index.json")
    audio_map = {}
    if Path(audio_index_path).exists():
        idx = AudioIndex(**read_json(audio_index_path))
        audio_map = {item.step_id: item.file for item in idx.items}

    chapter_dirs = sorted(d for d in cd.iterdir() if d.is_dir())

    op = Path(output_path)
    op.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp())

    try:
        from playwright.sync_api import sync_playwright

        segments = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True, args=CHROMIUM_ARGS)
            context = browser.new_context(viewport={"width": 1920, "height": 1080})
            page = context.new_page()

            for ch_dir in chapter_dirs:
                html_path = ch_dir / "index.html"
                if not html_path.exists():
                    continue

                from urllib.parse import quote
                file_url = "file:///" + quote(str(html_path.resolve()).replace("\\", "/"), safe="/:")
                page.goto(file_url, wait_until="networkidle", timeout=15000)

                page.wait_for_timeout(500)
                try:
                    page.wait_for_function(
                        "() => typeof gsap !== 'undefined'",
                        timeout=5000
                    )
                except Exception:
                    pass

                step_count = page.evaluate("() => window.steps ? window.steps.length : 0")
                for s in range(step_count):
                    sid = page.evaluate(
                        f"() => window.steps[{s}] ? window.steps[{s}].step_id || 'step_{len(segments):04d}' : 'step_{len(segments):04d}'"
                    )
                    page.evaluate(f"() => {{ if(window.renderStep) renderStep({s}) }}")

                    try:
                        page.wait_for_function(
                            "() => window._gsapDone !== false",
                            timeout=4000
                        )
                    except Exception:
                        pass
                    page.wait_for_timeout(100)

                    fname = tmpdir / f"step_{len(segments):04d}.png"
                    page.screenshot(path=str(fname))
                    segments.append((str(fname), sid))

            browser.close()

        if not segments:
            print("  No screenshots captured")
            return output_path

        clip_files = []
        for idx, (sf, sid) in enumerate(segments):
            dur = step_durations[idx] if idx < len(step_durations) else 8
            audio_file = audio_map.get(sid, "")
            clip_path = tmpdir / f"clip_{idx:04d}.mp4"
            clip_files.append(str(clip_path))

            if audio_file and Path(audio_file).exists():
                cmd = [
                    ffmpeg, "-y",
                    "-loop", "1", "-i", sf,
                    "-i", audio_file,
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "128k",
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,"
                           "pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0xFAF8F5",
                    "-af", "afade=t=in:st=0:d=0.05,afade=t=out:st=0.05:d=0.05",
                    "-shortest",
                    str(clip_path),
                ]
            else:
                cmd = [
                    ffmpeg, "-y",
                    "-loop", "1", "-i", sf,
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k",
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,"
                           "pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0xFAF8F5",
                    "-t", str(dur),
                    str(clip_path),
                ]
            subprocess.run(cmd, capture_output=True, check=True)

        _concat_and_subtitle(ffmpeg, clip_files, str(ws), str(output_path), tmpdir)

    except Exception as e:
        print(f"  Legacy render failed: {e}")
        raise
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)

    return output_path
