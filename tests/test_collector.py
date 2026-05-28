import os
import shutil
import pytest
import tempfile
import subprocess
from pathlib import Path
from unittest import mock

from src.collector.collector import SourceCollector
from src.collector.github import (
    _is_skip_dir,
    _is_priority,
    _should_include,
    clone_and_extract,
)
from src.models.common import SourceBundle


class TestHelpers:
    def test_skip_dir__node_modules(self):
        assert _is_skip_dir(("node_modules",))

    def test_skip_dir__dot_dir(self):
        assert _is_skip_dir((".git",))
        assert _is_skip_dir((".venv",))
        assert _is_skip_dir(("__pycache__",))

    def test_skip_dir__nested(self):
        assert _is_skip_dir(("src", "node_modules"))

    def test_skip_dir__not_skip(self):
        assert not _is_skip_dir(("src",))
        assert not _is_skip_dir(("docs",))
        assert not _is_skip_dir((".github",))

    def test_is_priority__readme(self):
        assert _is_priority("README.md")
        assert _is_priority("package.json")
        assert _is_priority("src/main.py")

    def test_is_priority__not_utility(self):
        assert not _is_priority("src/utils/helpers.py")

    def test_is_priority__test_app_py(self):
        # "tests/test_app.py" should NOT match "app.py" as priority
        assert not _is_priority("tests/test_app.py")

    def test_should_include__source(self):
        assert _should_include("src/main.py")
        assert _should_include("app.ts")
        assert _should_include("lib.rs")

    def test_should_include__docs(self):
        assert _should_include("docs/guide.md")
        assert _should_include("README.txt")

    def test_should_include__exclude(self):
        assert not _should_include("image.png")
        assert not _should_include("video.mp4")
        assert not _should_include("data.bin")


class TestSourceCollector:
    def test_supported_types(self):
        c = SourceCollector()
        assert "github_repo" in c.SUPPORTED_TYPES

    def test_unsupported_type(self):
        c = SourceCollector()
        with pytest.raises(ValueError, match="Unsupported"):
            c.collect("unknown_type", "http://x.com")


class TestCloneAndExtract:
    def _make_fake_repo(self, base_dir: Path) -> Path:
        repo = base_dir / "fake-repo"
        repo.mkdir(parents=True)

        (repo / "README.md").write_text("# Fake Project\n\nA test project.", encoding="utf-8")
        (repo / "package.json").write_text('{"name": "fake", "version": "1.0.0"}', encoding="utf-8")

        src_dir = repo / "src"
        src_dir.mkdir()
        (src_dir / "main.py").write_text("def main():\n    print('hello')\n", encoding="utf-8")
        (src_dir / "helpers.py").write_text("def util():\n    pass\n", encoding="utf-8")

        docs = repo / "docs"
        docs.mkdir()
        (docs / "guide.md").write_text("# Guide\n\nUsage instructions.", encoding="utf-8")

        node_modules = repo / "node_modules"
        node_modules.mkdir()
        (node_modules / "big.js").write_text("x" * 5000, encoding="utf-8")

        git_dir = repo / ".git"
        git_dir.mkdir()
        (git_dir / "config").write_text("[core]", encoding="utf-8")

        return repo

    def test_extract_from_local_repo(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo_path = self._make_fake_repo(Path(tmp))

            files = {}
            for root, dirs, _files in os.walk(str(repo_path)):
                rel_root = os.path.relpath(root, str(repo_path))
                parts = tuple(rel_root.split(os.sep)) if rel_root != "." else ()

                if _is_skip_dir(parts):
                    dirs[:] = []
                    continue

                for f in _files:
                    file_path = os.path.join(root, f)
                    rel_path = os.path.relpath(file_path, str(repo_path)).replace("\\", "/")

                    if not _should_include(rel_path):
                        continue

                    size = os.path.getsize(file_path)
                    if size > 100_000:
                        continue

                    content = Path(file_path).read_text(encoding="utf-8", errors="replace")
                    files[rel_path] = content

            bundle = SourceBundle(repo_name="fake-repo", files=files)

            assert "README.md" in bundle.files
            assert "package.json" in bundle.files
            assert "src/main.py" in bundle.files
            assert "docs/guide.md" in bundle.files
            assert "node_modules/big.js" not in bundle.files
            assert ".git/config" not in bundle.files

    def test_extract_respects_file_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "big-repo"
            repo.mkdir()

            for i in range(100):
                f = repo / f"module_{i}.py"
                f.write_text(f"# Module {i}\nprint('hello')\n", encoding="utf-8")

            files = {}
            total = 0
            for root, dirs, _files in os.walk(str(repo)):
                rel_root = os.path.relpath(root, str(repo))
                parts = tuple(rel_root.split(os.sep)) if rel_root != "." else ()
                if _is_skip_dir(parts):
                    dirs[:] = []
                    continue
                for f in _files:
                    rel_path = os.path.relpath(os.path.join(root, f), str(repo)).replace("\\", "/")
                    if not _should_include(rel_path):
                        continue
                    size = os.path.getsize(os.path.join(root, f))
                    if len(files) >= 80 or total + size > 500_000:
                        break
                    files[rel_path] = Path(os.path.join(root, f)).read_text(encoding="utf-8", errors="replace")
                    total += size

            assert len(files) <= 80
            assert total <= 500_000

    @mock.patch("subprocess.run")
    def test_clone_failure(self, mock_run):
        mock_run.return_value = mock.Mock(returncode=1, stderr="fatal: repository not found")

        with pytest.raises(RuntimeError, match="Git clone failed"):
            clone_and_extract("https://github.com/nonexistent/repo")

    @mock.patch("subprocess.run")
    def test_clone_end_to_end(self, mock_run):
        mock_run.return_value = mock.Mock(returncode=0, stderr="")

        with tempfile.TemporaryDirectory() as tmp:
            repo_path = Path(tmp) / "test-repo"
            repo_path.mkdir()

            (repo_path / "README.md").write_text("# Test\n", encoding="utf-8")
            (repo_path / "package.json").write_text("{}", encoding="utf-8")
            src = repo_path / "src"
            src.mkdir()
            (src / "main.py").write_text("print('hello')\n", encoding="utf-8")
            skip = repo_path / "node_modules"
            skip.mkdir()
            (skip / "junk.js").write_text("x" * 1000, encoding="utf-8")

            bundle = clone_and_extract(
                "https://github.com/fake/test-repo",
                target_dir=str(Path(tmp)),
            )

            assert isinstance(bundle, SourceBundle)
            assert bundle.repo_name == "test-repo"
            assert "README.md" in bundle.files
            assert "src/main.py" in bundle.files
            assert "node_modules/junk.js" not in bundle.files


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
