import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from src.models.common import SourceBundle
from src.models.errors import CollectionError

SKIP_DIRS = {
    ".git", "__pycache__", "node_modules", "vendor",
    ".venv", "venv", "env", ".env",
    "dist", "build", ".next", ".nuxt",
    "target",
    ".mypy_cache", ".pytest_cache", ".tox",
    ".github/workflows",
}

PRIORITY_FILES = [
    "README.md", "README", "README.txt",
    "package.json", "pyproject.toml", "setup.py", "setup.cfg",
    "requirements.txt", "Pipfile",
    "Cargo.toml", "go.mod", "Gemfile",
    "CMakeLists.txt", "Makefile",
    "docker-compose.yml", "Dockerfile",
    "app.py", "main.py", "index.py", "server.py",
    "index.ts", "main.ts", "server.ts",
    "App.tsx", "index.jsx", "main.jsx",
    "src/main.py", "src/app.py",
    "src/index.ts", "src/main.ts",
]

INCLUDE_EXTENSIONS = {
    ".py", ".ts", ".tsx", ".js", ".jsx",
    ".rs", ".go", ".java", ".kt",
    ".md", ".rst", ".txt",
    ".json", ".yaml", ".yml", ".toml",
    ".html", ".css", ".scss",
    ".sql",
}

MAX_FILE_SIZE = 100_000
MAX_TOTAL_SIZE = 500_000
MAX_FILES = 80


def _is_skip_dir(parts: tuple) -> bool:
    for part in parts:
        if part in SKIP_DIRS:
            return True
        if part.startswith(".") and part not in {".github"}:
            return True
    return False


def _is_priority(file_path: str) -> bool:
    name = os.path.basename(file_path)
    if name in PRIORITY_FILES:
        return True
    for pf in PRIORITY_FILES:
        if file_path == pf or file_path.endswith("/" + pf):
            return True
    return False


def _should_include(file_path: str) -> bool:
    ext = os.path.splitext(file_path)[1].lower()
    if ext in INCLUDE_EXTENSIONS:
        return True
    if _is_priority(file_path):
        return True
    return False


def clone_and_extract(
    repo_url: str,
    branch: str | None = None,
    workspace_dir: str | None = None,
) -> SourceBundle:
    repo_name = repo_url.rstrip("/").split("/")[-1].replace(".git", "")

    if workspace_dir:
        clone_dir = Path(workspace_dir)
    else:
        clone_dir = Path("workspace") / repo_name

    clone_dir_str = str(clone_dir)

    if clone_dir.exists():
        r = subprocess.run(["git", "-C", clone_dir_str, "pull", "--ff-only"],
                          capture_output=True, text=True)
        if r.returncode != 0:
            shutil.rmtree(clone_dir_str, ignore_errors=True)
        elif branch:
            subprocess.run(["git", "-C", clone_dir_str, "checkout", branch],
                          capture_output=True, text=True)
        else:
            pass  # up-to-date, reuse

    if not clone_dir.exists():
        clone_dir.mkdir(parents=True, exist_ok=True)
        cmd = ["git", "clone", "--depth", "1", "--single-branch"]
        if branch:
            cmd.extend(["--branch", branch])
        cmd.extend([repo_url, clone_dir_str])
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise CollectionError(f"Git clone failed: {result.stderr.strip()}", repo_url=repo_url)

    files: dict[str, str] = {}
    total_size = 0

    priority = []
    rest = []

    for root, dirs, _files in os.walk(clone_dir_str):
        rel_root = os.path.relpath(root, clone_dir_str)
        parts = tuple(rel_root.split(os.sep)) if rel_root != "." else ()

        if _is_skip_dir(parts):
            dirs[:] = []
            continue

        for f in _files:
            file_path = os.path.join(root, f)
            rel_path = os.path.relpath(file_path, clone_dir_str).replace("\\", "/")

            if not _should_include(rel_path):
                continue

            file_size = os.path.getsize(file_path)
            if file_size > MAX_FILE_SIZE:
                continue

            entry = (rel_path, file_path, file_size)
            if _is_priority(rel_path):
                priority.append(entry)
            else:
                rest.append(entry)

    for rel_path, file_path, file_size in priority + rest:
        if len(files) >= MAX_FILES:
            break
        if total_size + file_size > MAX_TOTAL_SIZE:
            break

        try:
            content = Path(file_path).read_text(encoding="utf-8", errors="replace")
            files[rel_path] = content
            total_size += file_size
        except Exception:
            continue

    return SourceBundle(repo_name=repo_name, files=files)
