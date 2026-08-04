"""CompositionProvider 抽象（M4-06A，A-018/C-046）— final composition 可替换。

接口：compose(final_manifest, workspace_dir, output_path) →
{"artifact"}。provider 只改变 final media——不触碰任何上游
（script/scene/audio/timeline/render 产物，验收 4）。

v0.1 provider 集:
  mock          — MVP，确定性：记录章节序 + timeline 版本 → 假媒体字节
  ffmpeg_concat — 真实：concat demuxer + -c copy（章节同参 h264/aac，
                  环境已确认 ffmpeg 6.0；shutil.which 探测）

composition 是执行（C-027 排除项），不进入 Proposal；不拥有内容决策
（C-046 ①：只消费 Timeline + Render Artifact）。
"""

from __future__ import annotations

from pathlib import Path

FORMAT_BY_COMPOSER = {"mock": "mock", "ffmpeg_concat": "mp4"}
EXT_BY_COMPOSER = {"mock": ".mock", "ffmpeg_concat": ".mp4"}


class CompositionProvider:
    """final composition 基类（接口契约）。"""

    def compose(self, final_manifest: dict, workspace_dir: str,
                output_path: str) -> dict:
        """按 manifest 合成 final media → output_path。

        final_manifest: FinalManifest model_dump（章节序 = timeline 语义）。
        返回 {"artifact": 相对 workspace 路径}。
        """
        raise NotImplementedError


class MockCompositionProvider(CompositionProvider):
    """确定性 composer：记录章节序 + timeline 版本（语义可断言）。"""

    def compose(self, final_manifest: dict, workspace_dir: str,
                output_path: str) -> dict:
        ids = ",".join(c["chapter_id"] for c in final_manifest["chapters"])
        tl_version = final_manifest["timeline_ref"]["version"]
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        Path(output_path).write_bytes(
            f"mock-compose:{ids}:timeline_v{tl_version}".encode("utf-8"))
        return {"artifact": str(Path(output_path).relative_to(workspace_dir))}


class FFmpegConcatProvider(CompositionProvider):
    """真实 composer：concat demuxer + -c copy（章节同参 → 流拷贝拼接）。"""

    def __init__(self, ffmpeg: str | None = None):
        self._ffmpeg = ffmpeg

    def _bin(self) -> str:
        if self._ffmpeg:
            return self._ffmpeg
        import shutil
        found = shutil.which("ffmpeg")
        if not found:
            raise RuntimeError(
                "ffmpeg 未找到（PATH 或 FFMPEG_BIN）——FFmpegConcatProvider 需要 ffmpeg")
        return found

    def compose(self, final_manifest: dict, workspace_dir: str,
                output_path: str) -> dict:
        import subprocess
        out = Path(output_path)
        out.parent.mkdir(parents=True, exist_ok=True)
        list_path = out.with_name(out.stem + ".concat.txt")
        lines = []
        for c in final_manifest["chapters"]:
            p = (Path(workspace_dir) / c["render_ref"]).resolve()
            if not p.exists():
                raise RuntimeError(f"章节产物缺失: {c['render_ref']}")
            # concat 列表的路径相对列表文件解析——必须绝对路径
            escaped = p.as_posix().replace("'", "'\\''")
            lines.append(f"file '{escaped}'")
        list_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        try:
            cmd = [self._bin(), "-y", "-f", "concat", "-safe", "0",
                   "-i", str(list_path), "-c", "copy", str(out)]
            proc = subprocess.run(cmd, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace")
            if proc.returncode != 0 or not out.exists():
                raise RuntimeError(f"concat 失败: {proc.stderr[-500:]}")
        finally:
            list_path.unlink(missing_ok=True)
        return {"artifact": str(out.relative_to(workspace_dir))}


def create_composer(provider_id: str) -> CompositionProvider:
    """composer registry：id → 实例（未知 provider → 明确报错，不降级）。"""
    if provider_id == "mock":
        return MockCompositionProvider()
    if provider_id == "ffmpeg_concat":
        return FFmpegConcatProvider()
    raise ValueError(f"未知 composition provider: {provider_id}"
                     f"（mock | ffmpeg_concat）")
