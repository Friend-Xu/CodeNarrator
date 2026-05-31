"""Stage 0 project scaffold — one-time setup script.

Run: python scripts/stage0_scaffold.py

Creates: src/llm/*.py, src/utils/*.py, src/pipeline/*.py, all __init__.py
"""
import os

base = os.path.join(os.path.dirname(__file__), "..", "src")

files = {}

# ── LLM Provider layer ──
files["llm/base.py"] = '''"""LLM Provider abstract base."""

from abc import ABC, abstractmethod

class LLMProvider(ABC):
    @abstractmethod
    def chat(self, *, messages: list[dict], system: str, max_tokens: int = 4096) -> str:
        ...

    @property
    @abstractmethod
    def provider_name(self) -> str:
        ...
'''

files["llm/anthropic.py"] = '''"""Anthropic Claude API backend."""

from src.llm.base import LLMProvider
from src.models.errors import ConfigError

class AnthropicProvider(LLMProvider):
    def __init__(self, api_key=None, model="claude-sonnet-4-6"):
        import os
        self._api_key = api_key or os.environ.get("ANTHROPIC_API_KEY", "")
        self._model = model
        self._client = None

    @property
    def provider_name(self):
        return f"anthropic/{self._model}"

    @property
    def client(self):
        if self._client is None:
            if not self._api_key:
                raise ConfigError("ANTHROPIC_API_KEY not set", key="ANTHROPIC_API_KEY")
            import anthropic
            self._client = anthropic.Anthropic(api_key=self._api_key)
        return self._client

    def chat(self, *, messages, system, max_tokens=4096):
        resp = self.client.messages.create(
            model=self._model, max_tokens=max_tokens,
            system=system, messages=messages)
        return resp.content[0].text
'''

files["llm/agent_sdk.py"] = '''"""Agent SDK backend via httpx — compatible with dsv4-cc-proxy."""

from src.llm.base import LLMProvider

class AgentSDKProvider(LLMProvider):
    def __init__(self, api_key=None, model="claude-sonnet-4-6", base_url=""):
        self._api_key = api_key or ""
        self._model = model
        self._base_url = base_url or ""

    @property
    def provider_name(self):
        return f"anthropic_http/{self._model}"

    def chat(self, *, messages, system, max_tokens=4096):
        import httpx
        endpoint = self._base_url or "https://api.anthropic.com/v1/messages"
        if not endpoint.endswith("/v1/messages"):
            endpoint = f"{endpoint.rstrip('/')}/v1/messages"
        headers = {"Content-Type": "application/json", "anthropic-version": "2023-06-01"}
        if self._api_key:
            headers["x-api-key"] = self._api_key
        payload = {"model": self._model, "max_tokens": max_tokens, "system": system, "messages": messages}
        transport = httpx.HTTPTransport(proxy=None)
        with httpx.Client(transport=transport) as client:
            resp = client.post(endpoint, json=payload, headers=headers, timeout=httpx.Timeout(120, connect=10))
            resp.raise_for_status()
            data = resp.json()
            blocks = [b["text"] for b in data["content"] if b.get("type") == "text"]
            return blocks[0] if blocks else "{}"
'''

files["llm/ollama.py"] = '''"""Ollama local backend — no cloud API key needed."""

import json, urllib.request, urllib.error
from src.llm.base import LLMProvider
from src.models.errors import ConfigError

class OllamaProvider(LLMProvider):
    def __init__(self, model="qwen2.5:7b", base_url="http://localhost:11434"):
        self._model = model
        self._base_url = base_url.rstrip("/")

    @property
    def provider_name(self):
        return f"ollama/{self._model}"

    def chat(self, *, messages, system, max_tokens=4096):
        merged = [{"role": "system", "content": system}] + messages
        payload = json.dumps({"model": self._model, "messages": merged, "stream": False, "options": {"num_predict": max_tokens}}).encode()
        req = urllib.request.Request(f"{self._base_url}/api/chat", data=payload, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                return json.loads(resp.read().decode())["message"]["content"]
        except urllib.error.URLError as e:
            raise ConfigError(f"Cannot reach Ollama at {self._base_url}", key="LLM_PROVIDER", cause=e)
'''

files["llm/factory.py"] = '''"""LLM Provider factory."""

from src.llm.anthropic import AnthropicProvider
from src.llm.agent_sdk import AgentSDKProvider
from src.llm.ollama import OllamaProvider
from src.models.errors import ConfigError

def create_provider(provider_type="anthropic", **kwargs):
    from src.config import load_config
    cfg = load_config()
    if provider_type == "ollama":
        return OllamaProvider(
            model=kwargs.get("model") or cfg.get("ollama_model", "qwen2.5:7b"),
            base_url=kwargs.get("base_url") or cfg.get("ollama_base_url", "http://localhost:11434"))
    elif provider_type == "anthropic":
        return AnthropicProvider(
            api_key=kwargs.get("api_key"),
            model=kwargs.get("model") or cfg.get("model", "claude-sonnet-4-6"))
    elif provider_type == "agent_sdk":
        return AgentSDKProvider(
            api_key=kwargs.get("api_key") or cfg.get("api_key", ""),
            model=kwargs.get("model") or cfg.get("model", "claude-sonnet-4-6"),
            base_url=kwargs.get("base_url") or cfg.get("agent_sdk_base_url", ""))
    else:
        raise ConfigError(f"Unknown LLM_PROVIDER: '{provider_type}'", key="LLM_PROVIDER")
'''

# ── Utils ──
files["utils/file_io.py"] = '''"""File I/O utilities."""

import json
from pathlib import Path

def read_text(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")

def write_text(path: str, content: str) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(content, encoding="utf-8")

def read_json(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))

def write_json(path: str, data: dict) -> None:
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
'''

files["utils/prompt_loader.py"] = '''"""Prompt template loader — loads .md files from src/prompts/."""

from pathlib import Path

def load_prompt(name: str, prompts_dir: str = "src/prompts") -> str:
    path = Path(prompts_dir) / name
    return path.read_text(encoding="utf-8") if path.exists() else ""
'''

files["utils/json_parser.py"] = '''"""LLM JSON response parser — handles markdown code blocks and noise."""

import json, re

def extract_json(text: str) -> str:
    m = re.search(r"```(?:json)?\\s*\\n?(.*?)\\n?```", text, re.DOTALL)
    if m:
        return m.group(1).strip()
    m = re.search(r"\\{.*\\}", text, re.DOTALL)
    return m.group(0).strip() if m else text.strip()

def parse_json(text: str) -> dict:
    try:
        return json.loads(extract_json(text))
    except (json.JSONDecodeError, ValueError):
        return {}
'''

# ── Pipeline ──
files["pipeline/state_manager.py"] = '''"""Project state manager — tracks pipeline progress per workspace."""

from pathlib import Path
from src.models.state import WorkspaceState, Checkpoint
from src.utils.file_io import read_json, write_json

class ProjectStateManager:
    def __init__(self, workspace_dir: str):
        self.workspace_dir = Path(workspace_dir)
        self.state_path = self.workspace_dir / "workspace_state.json"
        self.state = self._load()

    def _load(self) -> WorkspaceState:
        if self.state_path.exists():
            try:
                return WorkspaceState(**read_json(str(self.state_path)))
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
'''

files["pipeline/checkpoint.py"] = '''"""Human checkpoints — forced pauses between stages for manual review."""

from dataclasses import dataclass, field

@dataclass
class CheckpointPrompt:
    name: str
    title: str
    message: str
    files_to_review: list[str] = field(default_factory=list)
    questions: list[str] = field(default_factory=list)

CHECKPOINT_1_SCRIPT = CheckpointPrompt(
    name="after_script",
    title="Checkpoint 1: Script + Outline Review",
    message="Review the narration script (script.md) and outline (outline.json) before continuing.",
    files_to_review=["planning/script.md", "planning/outline.json"],
    questions=["Logical order correct?", "Pacing reasonable?", "Language natural enough?", "Chapter count appropriate?"],
)

CHECKPOINT_2_CHAPTER = CheckpointPrompt(
    name="after_first_chapter",
    title="Checkpoint 2: First Chapter Acceptance",
    message="Open the first chapter in browser. This chapter sets the baseline for all subsequent chapters.",
    files_to_review=["chapters/ch_01/index.html"],
    questions=["Font comfortable? Info density ok?", "Animations tasteful?", "Interaction rhythm natural?", "AI traces acceptable?"],
)
'''

# ── All __init__.py ──
init_dirs = [
    "models", "pipeline",
    "modules", "modules/input_normalizer", "modules/script_planner",
    "modules/scene_builder", "modules/chapter_generator",
    "modules/audio_pipeline", "modules/render_export",
    "modules/validation", "modules/state_manager",
    "llm", "utils",
]
for d in init_dirs:
    files[f"{d}/__init__.py"] = ""
files["pipeline/__init__.py"] = ""

# ── Write all files ──
count = 0
for path, content in files.items():
    full = os.path.join(base, path)
    os.makedirs(os.path.dirname(full), exist_ok=True)
    with open(full, "w", encoding="utf-8") as f:
        f.write(content)
    count += 1

print(f"Created {count} files successfully.")
