"""Tests for vendor resource localization."""

from src.utils.vendor import (
    VENDOR_FILES, REL_PREFIX, vendor_dir, resolve_sources,
)


def _prepare_local_vendor(tmp_path):
    vd = vendor_dir(str(tmp_path))
    vd.mkdir(parents=True, exist_ok=True)
    for name in VENDOR_FILES:
        (vd / name).write_bytes(b"x" * 2000)  # > 1000 bytes → 视为就绪
    return vd


class TestResolveSources:
    def test_local_vendor_used_when_present(self, tmp_path):
        _prepare_local_vendor(tmp_path)
        srcs = resolve_sources(str(tmp_path))
        for name in VENDOR_FILES:
            assert srcs[name] == REL_PREFIX + name, name

    def test_relative_prefix_points_to_workspace_assets(self):
        # chapters/ch_XX/index.html → workspace/assets/vendor/
        assert REL_PREFIX == "../../assets/vendor/"

    def test_partial_vendor_falls_back_to_cdn(self, tmp_path, monkeypatch):
        """缺失文件下载失败时回退 CDN，且不阻塞。"""
        def _blocked(*args, **kwargs):
            raise OSError("network blocked in test")
        monkeypatch.setattr("src.utils.vendor.urllib.request.urlopen", _blocked)

        vd = vendor_dir(str(tmp_path))
        vd.mkdir(parents=True, exist_ok=True)
        (vd / "gsap.min.js").write_bytes(b"x" * 2000)
        srcs = resolve_sources(str(tmp_path))
        # 已有本地文件用相对路径，缺失的回退 CDN
        assert srcs["gsap.min.js"] == REL_PREFIX + "gsap.min.js"
        assert srcs["echarts.min.js"].startswith("http")
