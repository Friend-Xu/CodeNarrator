"""RendererProvider 抽象（M4-05，A-017/C-045）— renderer 可替换。

接口：render(job, workspace_dir, chapter_id, timeline, output_path) →
{"artifact", "duration"}。provider 只改变 render artifact——不触碰
script/scene/audio/timeline（验收 2：Renderer Swap）。

v0.1 provider 集:
  mock   — MVP，确定性：消费 timeline audio 项时长 → 假媒体字节
           （单测/模板模式，同 MockProvider 语义）
  ffmpeg — 真实：ffmpeg 6.0（环境已确认）color 底 + 章节音频 → mp4；
           经 shutil.which 探测，缺失时明确报错

HtmlRenderer provider 化随 M4-06（M4-01 HTML chapter renderer 保持
preview 路径，不重复 provider 化——C-045 范围注记）。
"""

from __future__ import annotations

from pathlib import Path

FORMAT_BY_PROVIDER = {"mock": "mock", "ffmpeg": "mp4"}
EXT_BY_PROVIDER = {"mock": ".mock", "ffmpeg": ".mp4"}


class RendererProvider:
    """renderer 基类（接口契约）。"""

    def render(self, job, workspace_dir: str, chapter_id: str,
               timeline: dict, output_path: str) -> dict:
        """渲染单章 → output_path。

        job: RenderJob（执行请求）；timeline: TimelineIR model_dump
        （时间事实层——唯一硬输入，C-045 ⑤）。
        返回 {"artifact": 相对 workspace 路径, "duration": 秒}。
        """
        raise NotImplementedError


class MockRenderer(RendererProvider):
    """确定性 renderer：消费 timeline audio 项时长 → 假媒体字节。"""

    def render(self, job, workspace_dir: str, chapter_id: str,
               timeline: dict, output_path: str) -> dict:
        audio_item = _audio_item_for(chapter_id, timeline)
        duration = round(audio_item["end"] - audio_item["start"], 3)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(
            f"mock-render:{chapter_id}:{duration}:{job.renderer.provider}"
            .encode("utf-8"))
        return {"artifact": str(Path(output_path).relative_to(workspace_dir)),
                "duration": duration}


class FFmpegRenderer(RendererProvider):
    """真实 renderer：color 底 + 章节音频 → mp4（ffmpeg 6.0 环境已确认）。

    v0.1 最小形态（视频质量/合成随 M4-06）——消费 timeline 时长 + audio
    产物引用；仅改变 render artifact（验收 2）。
    """

    def __init__(self, ffmpeg: str | None = None):
        self._ffmpeg = ffmpeg

    def _bin(self) -> str:
        if self._ffmpeg:
            return self._ffmpeg
        import shutil
        found = shutil.which("ffmpeg")
        if not found:
            raise RuntimeError(
                "ffmpeg 未找到（PATH 或 FFMPEG_BIN）——FFmpegRenderer 需要 ffmpeg")
        return found

    def render(self, job, workspace_dir: str, chapter_id: str,
               timeline: dict, output_path: str) -> dict:
        import subprocess
        audio_item = _audio_item_for(chapter_id, timeline)
        duration = round(audio_item["end"] - audio_item["start"], 3)
        audio_path = Path(workspace_dir) / audio_item["ref"]
        if not audio_path.exists():
            raise RuntimeError(f"audio 产物缺失: {audio_path}")
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        cmd = [self._bin(), "-y",
               "-f", "lavfi", "-i",
               f"color=c=0x111111:s={job.output.resolution}:r=25:d={duration}",
               "-i", str(audio_path),
               "-c:v", "libx264", "-preset", "ultrafast",
               "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "128k",
               "-shortest", "-movflags", "+faststart",
               str(out)]
        proc = subprocess.run(cmd, capture_output=True, text=True,
                              encoding="utf-8", errors="replace")
        if proc.returncode != 0 or not out.exists():
            raise RuntimeError(f"ffmpeg 渲染失败（{chapter_id}）: "
                               f"{proc.stderr[-500:]}")
        return {"artifact": str(out.relative_to(workspace_dir)),
                "duration": duration}


def create_renderer(provider_id: str) -> RendererProvider:
    """provider registry：id → 实例（未知 provider → 明确报错，不降级）。"""
    if provider_id == "mock":
        return MockRenderer()
    if provider_id == "ffmpeg":
        return FFmpegRenderer()
    raise ValueError(f"未知 renderer provider: {provider_id}（mock | ffmpeg）")


def _audio_item_for(chapter_id: str, timeline: dict) -> dict:
    """timeline audio track → 章节 audio 项（ref 含 chapter_<id> 命名约定）。"""
    for track in timeline.get("tracks", []):
        if track.get("type") != "audio":
            continue
        for item in track.get("items", []):
            if f"chapter_{chapter_id}" in item.get("ref", ""):
                return item
    raise KeyError(f"timeline audio track 无章节项: {chapter_id}")
