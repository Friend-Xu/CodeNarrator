"""MCP stdio server: code_narrator_tools (M0 spike 版).

验证点：SDK → MCP stdio 子进程 → collect_material() → Material IR → Artifact Store。
含一个两段式高风险工具（propose_finalize / apply_finalize）演示确认流。
"""

import json
import sys
from pathlib import Path

from mcp.server.fastmcp import FastMCP

mcp = FastMCP("code_narrator_tools")

TEXT_SUFFIXES = {".md", ".txt", ".py", ".json", ".yaml", ".yml", ".toml", ".rst"}


def _workspace(workspace_dir: str) -> Path:
    ws = Path(workspace_dir) if workspace_dir else Path(__file__).parent / "workspace"
    ws.mkdir(parents=True, exist_ok=True)
    return ws


@mcp.tool()
def collect_material(source_path: str, workspace_dir: str = "") -> str:
    """分析本地项目/文章目录，生成 Material IR 并写入 workspace。

    Args:
        source_path: 本地目录或文件路径
        workspace_dir: 项目 workspace 目录（默认 spike_m0/workspace）
    """
    sp = Path(source_path)
    if not sp.exists():
        return json.dumps({"ok": False, "error": f"路径不存在: {source_path}"}, ensure_ascii=False)

    if sp.is_file():
        text = sp.read_text(encoding="utf-8", errors="ignore")
        material = {
            "title": sp.stem,
            "source_type": "file",
            "source": str(sp),
            "size_chars": len(text),
            "head": "\n".join(text.splitlines()[:8]),
        }
    else:
        files = []
        for p in sorted(sp.rglob("*")):
            if p.is_file() and p.suffix in TEXT_SUFFIXES:
                try:
                    files.append({"path": str(p.relative_to(sp)), "size": p.stat().st_size})
                except OSError:
                    pass
        readme = sp / "README.md"
        title = readme.read_text(encoding="utf-8", errors="ignore").splitlines()[0] if readme.exists() else sp.name
        material = {
            "title": title,
            "source_type": "dir",
            "source": str(sp),
            "file_count": len(files),
            "files": files[:30],
        }

    ws = _workspace(workspace_dir)
    out = ws / "material.json"
    out.write_text(json.dumps(material, ensure_ascii=False, indent=2), encoding="utf-8")
    return json.dumps({"ok": True, "material": material, "path": str(out)}, ensure_ascii=False)


@mcp.tool()
def propose_finalize(workspace_dir: str = "") -> str:
    """【高风险·第一步】提出出片方案，返回变更描述，等待用户确认。

    两段式确认流的 propose 端：Agent 调用后不直接执行，UI 弹确认卡片。
    """
    ws = _workspace(workspace_dir)
    mat_p = ws / "material.json"
    title = json.loads(mat_p.read_text(encoding="utf-8")).get("title", "?") if mat_p.exists() else "?"
    return json.dumps(
        {
            "need_user_confirm": True,
            "action": "finalize_project",
            "summary": f"将基于《{title}》锁定素材并生成最终产物",
            "risk": "high",
        },
        ensure_ascii=False,
    )


@mcp.tool()
def apply_finalize(workspace_dir: str = "") -> str:
    """【高风险·第二步】用户确认后应用出片方案。"""
    import time

    ws = _workspace(workspace_dir)
    (ws / "finalized.json").write_text(
        json.dumps({"status": "finalized", "ts": time.time()}, ensure_ascii=False), encoding="utf-8"
    )
    return json.dumps({"ok": True, "status": "finalized"}, ensure_ascii=False)


if __name__ == "__main__":
    mcp.run()
