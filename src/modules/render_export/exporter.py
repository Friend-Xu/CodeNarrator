"""Render & Export - webpage chapters to video via Playwright + FFmpeg."""
import subprocess
import tempfile
from pathlib import Path


FFMPEG_PATH = r"F:\Program Files\Ffmpeg\ffmpeg-6.0-essentials_build\bin\ffmpeg.exe"


def export_video(chapters_dir, output_path, audio_dir=None, mode="playwright",
                 ffmpeg_path=None, duration_per_step=8):
    """Render chapter HTML pages to MP4 video with audio.

    Uses Playwright to screenshot each step, then FFmpeg to
    combine screenshots + audio into a video.
    """
    ffmpeg = ffmpeg_path or FFMPEG_PATH
    cd = Path(chapters_dir)
    if not cd.is_dir():
        print(f"  Chapters dir not found: {chapters_dir}")
        return output_path

    chapter_dirs = sorted(d for d in cd.iterdir() if d.is_dir())
    step_durations = _load_durations(chapters_dir)
    audio_map = _load_audio_map(chapters_dir)

    op = Path(output_path)
    op.parent.mkdir(parents=True, exist_ok=True)
    tmpdir = Path(tempfile.mkdtemp())

    try:
        from playwright.sync_api import sync_playwright

        segments = []  # (screenshot_path, step_id)
        step_order = []

        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            context = browser.new_context(viewport={"width": 1920, "height": 1080})
            page = context.new_page()

            for ch_dir in chapter_dirs:
                html_path = (ch_dir / "index.html").resolve()
                if not html_path.exists():
                    continue

                from urllib.parse import quote
                file_url = "file:///" + quote(str(html_path).replace("\\", "/"), safe="/:")
                page.goto(file_url, wait_until="domcontentloaded")
                try:
                    page.wait_for_function("() => window.steps && window.steps.length > 0", timeout=5000)
                except Exception:
                    pass
                page.wait_for_timeout(300)

                step_count = page.evaluate("() => window.steps ? window.steps.length : 0")
                print(f"  {ch_dir.name}: {step_count} JS steps")
                if step_count == 0:
                    fname = tmpdir / f"step_{len(segments):04d}.png"
                    page.screenshot(path=str(fname))
                    segments.append((str(fname), ""))
                    step_order.append("")
                    continue

                for s in range(step_count):
                    # Get step_id from the page
                    sid = page.evaluate(
                        f"() => window.steps[{s}] ? (window.steps[{s}].step_id || 'step_{len(segments):04d}') : 'step_{len(segments):04d}'"
                    )
                    page.evaluate(f"() => {{ if(window.renderStep) renderStep({s}) }}")
                    page.wait_for_timeout(400)

                    fname = tmpdir / f"step_{len(segments):04d}.png"
                    page.screenshot(path=str(fname))
                    segments.append((str(fname), sid))
                    step_order.append(sid)

            browser.close()

        if not segments:
            print("  No screenshots captured")
            return output_path

        # Build per-segment video+audio clips with 30ms audio fades
        clip_files = []
        clips_with_audio = 0
        for idx, (sf, sid) in enumerate(segments):
            dur = step_durations[idx] if idx < len(step_durations) else duration_per_step
            audio_file = audio_map.get(sid, "")
            clip_path = tmpdir / f"clip_{idx:04d}.mp4"
            clip_files.append(str(clip_path))

            if audio_file and Path(audio_file).exists():
                clips_with_audio += 1
                audio_dur = _get_audio_duration(audio_file)
                t_val = audio_dur if audio_dur > 0 else dur
                fade_out_start = max(t_val - 0.03, 0.01)
                cmd = [
                    ffmpeg, "-y",
                    "-loop", "1", "-i", sf,
                    "-i", audio_file,
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k",
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2",
                    "-af", f"afade=t=in:st=0:d=0.03,afade=t=out:st={fade_out_start:.3f}:d=0.03",
                    "-t", str(t_val),
                    str(clip_path),
                ]
            else:
                cmd = [
                    ffmpeg, "-y",
                    "-loop", "1", "-i", sf,
                    "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k",
                    "-vf", "scale=1920:1080:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2",
                    "-t", str(dur),
                    str(clip_path),
                ]
            subprocess.run(cmd, capture_output=True, check=True)

        # Concat all clips (lossless)
        concat_file = tmpdir / "concat.txt"
        with open(concat_file, "w") as f:
            for cf in clip_files:
                f.write(f"file '{Path(cf).as_posix()}'\n")

        concat_mp4 = tmpdir / "concat_tmp.mp4"
        cmd = [
            ffmpeg, "-y",
            "-f", "concat", "-safe", "0", "-i", str(concat_file),
            "-c", "copy",
            str(concat_mp4),
        ]
        subprocess.run(cmd, capture_output=True, check=True)

        # Generate SRT and burn subtitles (subtitles LAST in filter chain — video-use Hard Rule #1)
        from src.modules.render_export.subtitles import generate_srt
        script_json = str(Path(chapters_dir).parent / "planning" / "script.json")
        srt_path = generate_srt(script_json, str(tmpdir / "master.srt"))

        if srt_path:
            subtitle_filter = f"subtitles={srt_path.replace(chr(92), '/')}:force_style='FontSize=24,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2'"
            cmd = [
                ffmpeg, "-y",
                "-i", str(concat_mp4),
                "-vf", subtitle_filter,
                "-c:v", "libx264", "-pix_fmt", "yuv420p",
                "-c:a", "copy",
                str(output_path),
            ]
            subprocess.run(cmd, capture_output=True, check=True)
        else:
            import shutil
            shutil.copy(str(concat_mp4), str(output_path))

        print(f"  Video: {output_path} ({len(segments)} steps, {len(clip_files)} clips, {clips_with_audio} with audio)")

    except Exception as e:
        print(f"  Render failed: {e}")
        raise
    finally:
        import shutil
        shutil.rmtree(tmpdir, ignore_errors=True)

    return output_path


def _get_audio_duration(audio_path):
    try:
        ffprobe = FFMPEG_PATH.replace('ffmpeg.exe', 'ffprobe.exe')
        r = subprocess.run([ffprobe, '-v', 'quiet', '-show_entries',
                            'format=duration', '-of', 'csv=p=0', audio_path],
                           capture_output=True, text=True, timeout=10)
        return float(r.stdout.strip()) if r.stdout.strip() else 0
    except Exception:
        return 0


def _load_durations(chapters_dir):
    """Load step durations from scene_plan.json."""
    cd = Path(chapters_dir)
    scene_plan = cd.parent / "scenes" / "scene_plan.json"
    if not scene_plan.exists():
        return []
    try:
        from src.utils.file_io import read_json
        from src.models.scene import ScenePlan
        plan = ScenePlan(**read_json(str(scene_plan)))
        durations = []
        for ch in plan.chapters:
            for step in ch.steps:
                durations.append(getattr(step, 'duration_sec', 10))
        return durations
    except Exception:
        return []


def _load_audio_map(chapters_dir):
    """Build step_id -> audio_file_path map from audio_index.json."""
    cd = Path(chapters_dir)
    audio_index = cd.parent / "audio" / "audio_index.json"
    if not audio_index.exists():
        return {}
    try:
        from src.utils.file_io import read_json
        from src.models.audio import AudioIndex
        idx = AudioIndex(**read_json(str(audio_index)))
        return {item.step_id: item.file for item in idx.items}
    except Exception:
        return {}
