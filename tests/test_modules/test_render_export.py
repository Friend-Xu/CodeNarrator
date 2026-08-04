"""render_export rendering_defaults 接口测试（A-010 Phase 2.4）。

只留接口：写 <output>.meta.json 快照，不改变渲染行为（M4 冻结前不侵入）。
"""

import json
from pathlib import Path

from src.modules.render_export.exporter import export_video


def test_rendering_defaults_writes_meta_sidecar(tmp_path):
    out = tmp_path / "final.mp4"
    export_video(str(tmp_path / "no_chapters"), str(out),
                 rendering_defaults={"subtitle_style": "bottom",
                                     "transition_style": "fade",
                                     "bgm_direction": "none"})
    meta = json.loads(Path(str(out) + ".meta.json").read_text(encoding="utf-8"))
    assert meta["rendering_defaults"]["transition_style"] == "fade"


def test_no_defaults_no_meta_sidecar(tmp_path):
    out = tmp_path / "final.mp4"
    export_video(str(tmp_path / "no_chapters"), str(out))
    assert not Path(str(out) + ".meta.json").exists()
