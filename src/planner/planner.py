import json
import logging
import re
from typing import Optional

import anthropic

from src.config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL, MAX_RETRIES
from src.models.understanding import ProjectUnderstanding
from src.models.planning import Chapter, Outline
from src.models.errors import PlanningError, ConfigError

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = ("You are a technical educator planning a presentation outline. "
    + "Given a project analysis, create an ordered list of chapters for a presentation." + chr(10) + chr(10)
    + "WORKFLOW (think before you output):" + chr(10)
    + "1. Consider the audience and what they need to understand first." + chr(10)
    + "2. Identify the logical flow: problem → solution → architecture → key details → summary." + chr(10)
    + "3. Assign reasonable durations based on complexity." + chr(10)
    + "4. Then output the JSON array." + chr(10) + chr(10)
    + "Each chapter must have:" + chr(10)
    + "- title: A clear, engaging chapter title" + chr(10)
    + "- goal: What the audience should understand after this chapter" + chr(10)
    + "- estimated_duration: Duration in seconds (30-300, typically 45-120)" + chr(10) + chr(10)
    + "Rules:" + chr(10)
    + "- 3-8 chapters total" + chr(10)
    + "- Order chapters logically (problem, solution, architecture, features, summary)" + chr(10)
    + "- Keep each chapter focused on ONE topic" + chr(10)
    + "- Adapt depth and terminology to the specified audience" + chr(10) + chr(10)
    + "Return ONLY a JSON array of chapter objects.")


AUDIENCE_TEMPLATES = {
    "developer": [
        {
            "title": "What Problem Does This Solve?",
            "goal": "Understand the problem and motivation",
            "estimated_duration": 60
        },
        {
            "title": "Architecture Overview",
            "goal": "Understand the high-level system design",
            "estimated_duration": 90
        },
        {
            "title": "Core Workflow",
            "goal": "Follow the main execution path step by step",
            "estimated_duration": 90
        },
        {
            "title": "Key Implementation Details",
            "goal": "See interesting code patterns and design decisions",
            "estimated_duration": 90
        },
        {
            "title": "Tech Stack & Dependencies",
            "goal": "Know what technologies power this project",
            "estimated_duration": 45
        },
        {
            "title": "How to Get Started",
            "goal": "Know how to install, run, and contribute",
            "estimated_duration": 45
        },
        {
            "title": "Summary & Takeaways",
            "goal": "Recap key points and next steps",
            "estimated_duration": 30
        }
    ],
    "beginner": [
        {
            "title": "Introduction: What Is This?",
            "goal": "Understand what this project is at a high level",
            "estimated_duration": 60
        },
        {
            "title": "Why Was This Built?",
            "goal": "Understand the problem this project solves",
            "estimated_duration": 60
        },
        {
            "title": "How It Works (Simplified)",
            "goal": "Get a simplified mental model",
            "estimated_duration": 90
        },
        {
            "title": "Key Features",
            "goal": "Know what the main features are",
            "estimated_duration": 60
        },
        {
            "title": "Getting Started",
            "goal": "Know how to try it out",
            "estimated_duration": 60
        },
        {
            "title": "Summary",
            "goal": "Recap the main points",
            "estimated_duration": 30
        }
    ],
    "researcher": [
        {
            "title": "Problem Statement",
            "goal": "Understand the research problem",
            "estimated_duration": 60
        },
        {
            "title": "Related Work & Context",
            "goal": "Know what existing approaches exist",
            "estimated_duration": 60
        },
        {
            "title": "Proposed Approach",
            "goal": "Understand the novel solution",
            "estimated_duration": 90
        },
        {
            "title": "Architecture & Design",
            "goal": "See the system design",
            "estimated_duration": 90
        },
        {
            "title": "Key Results",
            "goal": "Understand how well it works",
            "estimated_duration": 60
        },
        {
            "title": "Limitations & Future Work",
            "goal": "Know what could be improved",
            "estimated_duration": 45
        },
        {
            "title": "Conclusion",
            "goal": "Synthesize key takeaways",
            "estimated_duration": 30
        }
    ],
    "investor": [
        {
            "title": "The Problem & Market",
            "goal": "Understand the market gap",
            "estimated_duration": 60
        },
        {
            "title": "The Solution",
            "goal": "Understand what this product does",
            "estimated_duration": 60
        },
        {
            "title": "How It Works",
            "goal": "See the technical approach",
            "estimated_duration": 60
        },
        {
            "title": "Competitive Advantage",
            "goal": "Know why this is different",
            "estimated_duration": 45
        },
        {
            "title": "Traction & Adoption",
            "goal": "See usage metrics and community",
            "estimated_duration": 45
        },
        {
            "title": "Business Model & Future",
            "goal": "Understand the growth plan",
            "estimated_duration": 45
        }
    ],
    "product-demo": [
        {
            "title": "What We Built",
            "goal": "Get excited about the product",
            "estimated_duration": 45
        },
        {
            "title": "Live Demo: Core Features",
            "goal": "See the product in action",
            "estimated_duration": 120
        },
        {
            "title": "Under the Hood",
            "goal": "Quick peek at interesting tech",
            "estimated_duration": 60
        },
        {
            "title": "What is Next",
            "goal": "See the roadmap",
            "estimated_duration": 45
        }
    ]
}


def _build_user_message(understanding, audience):
    parts = [
        f"Project: {understanding.title}",
        f"Audience: {audience}",
        f"Summary: {understanding.summary}",
        f"Problem: {understanding.problem}",
        f"Solution: {understanding.solution}",
    ]
    tech = ", ".join(understanding.tech_stack) if understanding.tech_stack else "none"
    parts.append(f"Tech Stack: {tech}")
    parts.append("")
    parts.append("Core Features:")
    for feat in understanding.core_features:
        parts.append(f"  - {feat.name}: {feat.description}")
    parts.append("")
    parts.append("Architecture:")
    for comp in understanding.architecture:
        deps = " -> ".join(comp.dependencies) if comp.dependencies else "none"
        parts.append(f"  - {comp.name}: {comp.description} (depends on: {deps})")
    return chr(10).join(parts)

def _parse_response(text):
    text = text.strip()
    import re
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


def _template_chapters(audience):
    template = AUDIENCE_TEMPLATES.get(audience)
    if template is None:
        template = AUDIENCE_TEMPLATES["developer"]
    return [Chapter(**c) for c in template]


def _validate_chapters(chapters: list[dict]) -> list[str]:
    """Hard validation: chapter count and duration must be within reasonable bounds."""
    issues = []
    if len(chapters) < 3:
        issues.append(f"Too few chapters ({len(chapters)}), minimum 3 required")
    if len(chapters) > 10:
        issues.append(f"Too many chapters ({len(chapters)}), maximum 10")
    for i, c in enumerate(chapters):
        dur = c.get("estimated_duration", 0)
        if dur < 20:
            issues.append(f"Chapter {i+1} duration too short ({dur}s), minimum 20s")
        if dur > 600:
            issues.append(f"Chapter {i+1} duration too long ({dur}s), maximum 600s")
    return issues


class TopicPlanner:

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

    def plan(self, understanding, audience="developer"):
        if audience not in AUDIENCE_TEMPLATES:
            logger.warning(
                "Unknown audience %s, falling back to developer", audience
            )
            audience = "developer"

        base_message = _build_user_message(understanding, audience)
        user_message = base_message

        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                logger.info(
                    "Topic planning attempt %d/%d (audience=%s, project=%s, provider=%s)",
                    attempt, MAX_RETRIES, audience, understanding.title,
                    self._provider.provider_name,
                )

                text = self._provider.chat(
                    messages=[{"role": "user", "content": user_message}],
                    system=SYSTEM_PROMPT,
                    max_tokens=2048,
                )

                parsed = _parse_response(text)

                if parsed is None or not isinstance(parsed, list):
                    last_error = ValueError(f"Failed to parse chapters from: {text[:300]}")
                    logger.warning("Attempt %d: %s", attempt, last_error)
                    user_message = base_message + (
                        "\n\n[ERROR FROM PREVIOUS ATTEMPT]\n"
                        "Your last response was not a valid JSON array. The response started with:\n"
                        f"{text[:200]}\n"
                        "Please return ONLY a JSON array of chapter objects with fields: title, goal, estimated_duration."
                    )
                    continue

                validation_issues = _validate_chapters(parsed)
                if validation_issues:
                    last_error = ValueError(
                        f"Chapter validation failed: {'; '.join(validation_issues)}"
                    )
                    logger.warning("Attempt %d: %s", attempt, last_error)
                    user_message = base_message + (
                        "\n\n[ERROR FROM PREVIOUS ATTEMPT]\n"
                        f"Your response had these problems: {'; '.join(validation_issues)}\n"
                        "Fix these issues and return a valid JSON array of chapters."
                    )
                    continue

                chapters = [Chapter(**c) for c in parsed]
                total_duration = sum(c.estimated_duration for c in chapters)

                logger.info(
                    "Planning succeeded: %d chapters, %d seconds total",
                    len(chapters), total_duration,
                )
                return Outline(chapters=chapters, target_total_duration=total_duration)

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
            "LLM planning failed after %d attempts, using template. Last error: %s",
            MAX_RETRIES, last_error,
        )
        chapters = _template_chapters(audience)
        total = sum(c.estimated_duration for c in chapters)
        return Outline(chapters=chapters, target_total_duration=total)