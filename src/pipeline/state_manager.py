"""Project state manager — tracks pipeline progress per workspace."""

from pathlib import Path
from src.models.state import WorkspaceState, Checkpoint
from src.utils.file_io import read_json, write_json

class ProjectStateManager:
    # Old → new stage name mapping for backward compat
    _NAME_MAP = {"plan_script": "plan_axes", "build_scene": "compile_storyboard"}

    def __init__(self, workspace_dir: str):
        self.workspace_dir = Path(workspace_dir)
        self.state_path = self.workspace_dir / "workspace_state.json"
        self.state = self._load()

    def _load(self) -> WorkspaceState:
        if self.state_path.exists():
            try:
                raw = read_json(str(self.state_path))
                mapped = []
                seen = set()
                for s in raw.get("completed_stages", []):
                    name = self._NAME_MAP.get(s, s)
                    if name not in seen:
                        mapped.append(name)
                        seen.add(name)
                raw["completed_stages"] = mapped
                return WorkspaceState(**raw)
            except Exception:
                return WorkspaceState()
        return WorkspaceState()

    def save(self):
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        write_json(str(self.state_path), self.state.model_dump())

    def set_stage(self, stage: str):
        self.state.stage = stage
        self.save()

    def complete_stage(self, stage: str):
        if stage not in self.state.completed_stages:
            self.state.completed_stages.append(stage)
        self.save()

    def add_checkpoint(self, name: str):
        cp_path = str(self.workspace_dir / "checkpoints" / name)
        self.state.checkpoints.append(Checkpoint(name=name, path=cp_path))
        self.save()

    def add_error(self, error: str):
        self.state.errors.append(error)
        self.save()

    def is_stage_completed(self, stage: str) -> bool:
        return stage in self.state.completed_stages
