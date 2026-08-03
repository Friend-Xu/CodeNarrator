"""Decision Provenance Log（C-035，M3 Phase 3）— session/decision_log.jsonl。

- append-only provenance ledger：解释自动/人工决策，支持用户收回决策权
- 统一写点：ProposalService.transition(accepted)（所有 accept 路径汇聚）
- 条目: {id, proposal, origin, action, ts}——proposal_id 回溯决策记录
  （artifact/version 经 ProposalService.get(target) 解析）
- 定位：不参与恢复状态 / 不作为 Artifact Source / 不产生第二事实源
"""

import json
import time
from pathlib import Path

from src.core.artifacts import ArtifactStore

LOG_FILE = "session/decision_log.jsonl"


def _root(root) -> Path:
    """统一 root：Path 直接用（Path.root 是盘符属性，不可误用）；store 取 .root。"""
    return root.root if isinstance(root, ArtifactStore) else Path(root)


def append(root, *, proposal: str, origin: str, action: str = "accepted") -> dict:
    """追加一条决策记录（append-only，幂等 id = 时间戳毫秒保证唯一）。

    root: workspace 根（Path 或 ArtifactStore）。
    """
    p = _root(root) / LOG_FILE
    p.parent.mkdir(parents=True, exist_ok=True)
    entry = {"id": f"d_{int(time.time() * 1000)}", "proposal": proposal,
             "origin": origin, "action": action, "ts": round(time.time(), 2)}
    with p.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def recent(root, n: int = 20) -> list[dict]:
    """最近 N 条（新在前）——Decision History 投影源。"""
    p = _root(root) / LOG_FILE
    if not p.exists():
        return []
    lines = [l for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
    return [json.loads(l) for l in lines[-n:]][::-1]
