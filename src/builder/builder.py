"""Scene Script Builder - converts Outline into Scene[] with evidence binding."""

import json
import logging
import re
from typing import Optional

import anthropic

from src.config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL, MAX_RETRIES
from src.models.common import SourceBundle
from src.models.errors import BuildingError, ConfigError
from src.models.understanding import ProjectUnderstanding
from src.models.planning import Outline, Chapter
from src.models.scenes import Scene, VisualPlan, EvidenceRef

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = ("You are a technical script writer creating presentation scenes. "
    + "Given a project analysis, an outline of chapters, and the available source files, "
    + "create detailed scenes for each chapter." + chr(10) + chr(10)
    + "Each scene must follow the three-line principle:" + chr(10)
    + "  - Content line (内容线): What does this scene explain?" + chr(10)
    + "  - Hook line (钩子线): Why should the audience keep watching?" + chr(10)
    + "  - Shot line (镜头线): How is this scene shown visually?" + chr(10) + chr(10)
    + "WORKFLOW (think before you output):" + chr(10)
    + "1. For each chapter, identify which source files are relevant as evidence." + chr(10)
    + "2. Plan the visual approach: title slide for openings, code-explainer for code, bullet-list for concepts." + chr(10)
    + "3. Draft narration in natural spoken language." + chr(10)
    + "4. Craft a hook that creates curiosity and a payoff that satisfies it." + chr(10)
    + "5. Double-check: every evidence file_path matches a file in the provided list." + chr(10)
    + "6. Then output the JSON array." + chr(10) + chr(10)
    + "Each scene must have:" + chr(10)
    + "- scene_id: unique ID like ch1-s1" + chr(10)
    + "- title: Scene title" + chr(10)
    + "- objective: What this scene explains (内容线)" + chr(10)
    + "- hook: A curiosity-provoking question or statement (钩子线, optional)" + chr(10)
    + "- payoff: The answer or reveal at the end of this scene (optional)" + chr(10)
    + "- narration: Full narration text, 2-5 sentences" + chr(10)
    + "- visual_plan: Object with layout, primary_visual, secondary_visual, animation_hint" + chr(10)
    + "- evidence_refs: List of file_path, description, highlight_lines referencing REAL files" + chr(10)
    + "- estimated_duration: Duration in seconds, 15-120" + chr(10) + chr(10)
    + "CRITICAL RULES:" + chr(10)
    + "- Generate 1-3 scenes per chapter" + chr(10)
    + "- ALL evidence_refs file_path values MUST be real file paths from the file list" + chr(10)
    + "- Do NOT invent filenames. Only reference files from the provided file list." + chr(10)
    + "- narration should be natural spoken language, not markdown" + chr(10)
    + "- visual_plan layout: code-explainer, diagram, title-slide, bullet-list, demo-walkthrough, comparison" + chr(10) + chr(10)
    + "Return ONLY a JSON array of scene objects."
)

# Template scenes used as fallback when LLM fails
FALLBACK_SCENE = {
    "scene_id": "fallback",
    "title": "Overview",
    "objective": "Understand the project at a high level",
    "hook": "What makes this project special?",
    "payoff": "You now understand the project's core value.",
    "narration": "Let us take a look at this project and understand what it does.",
    "visual_plan": {"layout": "bullet-list"},
    "evidence_refs": [],
    "estimated_duration": 30,
}

def _build_user_message(
    bundle, understanding, outline, audience
):
    parts = [
        f"Project: {understanding.title}",
        f"Audience: {audience}",
        f"Summary: {understanding.summary}",
        "",
        "Available source files:",
    ]
    for path in sorted(bundle.files.keys()):
        parts.append(f"  - {path}")
    parts.append("")
    parts.append("Chapters to script:")
    for i, ch in enumerate(outline.chapters, 1):
        parts.append(f"  {i}. {ch.title} ({ch.estimated_duration}s): {ch.goal}")
    parts.append("")
    parts.append("Content of key files for evidence references:")
    for path, content in bundle.files.items():
        truncated = content[:3000] + "..." if len(content) > 3000 else content
        parts.append(f"=== {path} ===")
        parts.append(truncated)
        parts.append("")
        if len(chr(10).join(parts)) > 80000:
            parts.append("[remaining files truncated]")
            break
    return chr(10).join(parts)


def _parse_response(text):
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    m = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    start = text.find("[")
    end = text.rfind("]")
    if start != -1 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    return None


def _validate_evidence_refs(scenes, bundle):
    valid_paths = set(bundle.files.keys())
    issues = []
    for scene in scenes:
        for ref in scene.evidence_refs:
            if ref.file_path not in valid_paths:
                issues.append(
                    f"Scene {scene.scene_id}: evidence ref {ref.file_path} not in source"
                )
    return issues


def _build_fallback_scenes(outline):
    scenes = []
    for i, ch in enumerate(outline.chapters, 1):
        scene = Scene(
            scene_id=f"ch{i}-s1",
            title=ch.title,
            objective=ch.goal,
            narration=f"接下来我们讲解：{ch.title}。",
            visual_plan=VisualPlan(layout="bullet-list"),
            evidence_refs=[],
            estimated_duration=ch.estimated_duration,
        )
        scenes.append(scene)
    return scenes

class SceneBuilder:

    def __init__(self, api_key=None, model=None, provider=None):
        if provider is not None:
            self._provider = provider
        else:
            from src.llm.provider import create_provider
            self._provider = create_provider(api_key=api_key, model=model)
        self._model = model or ANTHROPIC_MODEL

    @property
    def client(self):
        return self._provider

    def build(
        self,
        bundle,
        understanding,
        outline,
        audience="developer",
        language: str = "zh-CN",
    ):
        if not outline.chapters:
            return []

        base_message = _build_user_message(
            bundle, understanding, outline, audience
        )
        if language.startswith("zh"):
            base_message += "\n\n请用中文输出。所有旁白（narration）、标题（title）、钩子（hook）都用中文。"
        user_message = base_message

        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                logger.info(
                    "Scene building attempt %d/%d (%d chapters, provider=%s)",
                    attempt, MAX_RETRIES, len(outline.chapters),
                    self._provider.provider_name,
                )

                text = self._provider.chat(
                    messages=[{"role": "user", "content": user_message}],
                    system=SYSTEM_PROMPT,
                    max_tokens=8192,
                )

                parsed = _parse_response(text)

                if parsed is None or not isinstance(parsed, list):
                    last_error = ValueError(f"Failed to parse scenes from: {text[:300]}")
                    logger.warning("Attempt %d: %s", attempt, last_error)
                    user_message = base_message + (
                        "\n\n[ERROR FROM PREVIOUS ATTEMPT]\n"
                        "Your last response was not a valid JSON array. The response started with:\n"
                        f"{text[:200]}\n"
                        "Return ONLY a JSON array of scene objects with all required fields."
                    )
                    continue

                scenes = []
                for s in parsed:
                    vp_data = s.pop("visual_plan", {})
                    if not isinstance(vp_data, dict):
                        vp_data = {}
                    ev_data = s.pop("evidence_refs", [])
                    if not isinstance(ev_data, list):
                        ev_data = []
                    scene = Scene(
                        **s,
                        visual_plan=VisualPlan(**vp_data),
                        evidence_refs=[EvidenceRef(**e) for e in ev_data],
                    )
                    scenes.append(scene)

                issues = _validate_evidence_refs(scenes, bundle)
                if issues:
                    last_error = ValueError(
                        f"Evidence ref validation failed: {'; '.join(issues[:5])}"
                    )
                    logger.warning("Attempt %d: %s", attempt, last_error)
                    user_message = base_message + (
                        "\n\n[ERROR FROM PREVIOUS ATTEMPT]\n"
                        f"Your response referenced files that don't exist in the source: {'; '.join(issues[:3])}\n"
                        "ALL evidence_refs file_path values MUST be real files from the provided file list. "
                        "Do NOT invent filenames. Only use the exact paths listed above."
                    )
                    continue

                logger.info(
                    "Scene building succeeded: %d scenes", len(scenes)
                )
                return scenes

            except Exception as e:
                last_error = e
                logger.warning("Attempt %d failed: %s", attempt, e)
                user_message = base_message + (
                    "\n\n[ERROR FROM PREVIOUS ATTEMPT]\n"
                    f"Your last response caused this error: {e}\n"
                    "Please fix the issue and return valid JSON."
                )
                if attempt < MAX_RETRIES:
                    continue

        logger.warning(
            "Scene building failed after %d attempts, using fallback. Last error: %s",
            MAX_RETRIES, last_error,
        )
        return _build_fallback_scenes(outline)