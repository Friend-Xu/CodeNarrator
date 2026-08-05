"""SSE 事件总线（事件投影：同一 Runtime 视图 → 同一事件序列，C-017）。

事件词表（C-017 扩展，C-047 ②，C-051，C-054，C-060，P1 #3）：GenerationStarted /
ProposalCreated / MaterialRequested / ValidationCompleted / VersionCreated /
SessionResumed / ErrorOccurred / CompositionStarted / CompositionCompleted /
CorrectionProposed / CorrectionApplied / QualityCollected /
ExecutionApproved / RenderStarted / RenderCompleted /
SceneAccepted / ModificationApplied。
"""

import asyncio

_events: list[dict] = []
_subscribers: list[asyncio.Queue] = []

_EVENT_TYPES = ("GenerationStarted", "ProposalCreated", "MaterialRequested",
                "ValidationCompleted", "VersionCreated", "SessionResumed",
                "ErrorOccurred", "CompositionStarted", "CompositionCompleted",
                "CorrectionProposed", "CorrectionApplied", "QualityCollected",
                "ExecutionApproved", "RenderStarted", "RenderCompleted",
                "SceneAccepted", "ModificationApplied")


def emit(event_type: str, payload: dict) -> None:
    if event_type not in _EVENT_TYPES:
        event_type = "ErrorOccurred" if "error" in payload else "GenerationStarted"
    event = {"type": event_type, "payload": payload}
    _events.append(event)
    for q in list(_subscribers):
        try:
            q.put_nowait(event)
        except asyncio.QueueFull:
            pass
