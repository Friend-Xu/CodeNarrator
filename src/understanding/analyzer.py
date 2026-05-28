import json
import logging
import re
from typing import Optional

import anthropic

from src.config import ANTHROPIC_API_KEY, ANTHROPIC_MODEL, MAX_RETRIES
from src.models.common import SourceBundle
from src.models.understanding import ProjectUnderstanding
from src.models.errors import UnderstandingError, ConfigError

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = """\
You are a senior software engineer analyzing a codebase to produce a structured understanding document. \
Your output will be used to generate a technical presentation for an audience of developers.

Given the key files from a repository, produce a ProjectUnderstanding JSON object \
that captures what this project is, what problem it solves, how it works, and how it's structured.

WORKFLOW (think before you output):
1. First, mentally scan the file list and identify: the project type, main language, and entry point.
2. Read through the key files and extract facts — do not invent anything not present.
3. Identify the architecture: what are the major components and how do they depend on each other?
4. Trace the execution flow: what happens from entry to exit?
5. Only then output the JSON.

RULES:
- Be specific. Reference real filenames only. Do not invent facts not present in the source files.
- Every file path in important_files, involved_files, and architecture MUST exist in the provided file list.
- architecture must have at least one component. core_features must have at least one feature.

Return ONLY a valid JSON object with these fields:
- title: Project name (string)
- summary: One-paragraph summary of what this does (string)
- problem: The problem it solves (string)
- solution: How it solves the problem (string)
- architecture: Array of {name, description, dependencies: [string]} objects (at least 1)
- core_features: Array of {name, description} objects (at least 1)
- execution_flow: Array of {order: int, description, involved_files: [string]} objects
- important_files: Array of file paths (string)
- tech_stack: Array of technology names (string)
- target_users: Who uses this project, or null (string|null)
"""

MAX_SOURCE_CHARS = 150_000


def _build_user_message(bundle: SourceBundle) -> str:
    lines = [
        f"Repository: {bundle.repo_name}",
        f"Files extracted ({len(bundle.files)}):",
        "",
    ]

    for path in bundle.files:
        lines.append(f"  {path}")

    lines.append("")
    lines.append("--- FILE CONTENTS ---")
    lines.append("")

    total_chars = 0
    skipped = 0

    for path, content in bundle.files.items():
        if total_chars > MAX_SOURCE_CHARS:
            skipped += 1
            continue

        lines.append(f"=== {path} ===")
        if len(content) > 20_000:
            content = content[:20_000] + "\n... [truncated]"
        lines.append(content)
        lines.append("")
        total_chars += len(content)

    if skipped:
        lines.append(f"[{skipped} files skipped due to size limit]")

    return "\n".join(lines)


def _parse_response(text: str) -> Optional[dict]:
    text = text.strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    match = re.search(r"```(?:json)?\s*\n?(.*?)\n?```", text, re.DOTALL)
    if match:
        try:
            return json.loads(match.group(1))
        except json.JSONDecodeError:
            pass

    for start_char, end_char in [("{", "}"), ("[", "]")]:
        start = text.find(start_char)
        end = text.rfind(end_char)
        if start != -1 and end != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                pass

    return None


def _validate_understanding(result: dict, bundle: SourceBundle) -> list[str]:
    """Hard validation: reject results with invented filenames or structural issues."""
    issues = []
    valid_paths = set(bundle.files.keys())

    # important_files must exist in bundle
    for f in result.get("important_files", []):
        if f not in valid_paths:
            issues.append(f"important_file '{f}' not in source bundle — may be invented")

    # execution_flow involved_files should exist
    for step in result.get("execution_flow", []):
        for f in step.get("involved_files", []):
            if f not in valid_paths:
                issues.append(f"execution_flow file '{f}' not in source bundle")

    # Must have at least one architecture component
    if not result.get("architecture"):
        issues.append("architecture is empty")

    # Must have at least one core feature
    if not result.get("core_features"):
        issues.append("core_features is empty")

    return issues


class RepoAnalyzer:
    """Analyze a source bundle using LLM to produce ProjectUnderstanding.

    Accepts an optional LLMProvider. If omitted, creates one from config/env.
    """

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        provider = None,
    ):
        if provider is not None:
            self._provider = provider
        else:
            from src.llm.provider import create_provider
            self._provider = create_provider(api_key=api_key, model=model)
        self._model = model or ANTHROPIC_MODEL

    @property
    def client(self):
        return self._provider

    def analyze(self, bundle: SourceBundle, language: str = "zh-CN") -> ProjectUnderstanding:
        base_message = _build_user_message(bundle)
        if language.startswith("zh"):
            base_message += "\n\n请用中文回答。所有字段（title、summary、problem、solution、description 等）都用中文输出。"
        user_message = base_message

        last_error = None
        for attempt in range(1, MAX_RETRIES + 1):
            try:
                logger.info(
                    "Repo analysis attempt %d/%d (%d files, repo=%s, provider=%s)",
                    attempt, MAX_RETRIES, len(bundle.files), bundle.repo_name,
                    self._provider.provider_name,
                )

                text = self._provider.chat(
                    messages=[{"role": "user", "content": user_message}],
                    system=SYSTEM_PROMPT,
                    max_tokens=4096,
                )

                parsed = _parse_response(text)

                if parsed is None:
                    last_error = ValueError(
                        f"Failed to parse JSON from response: {text[:500]}"
                    )
                    logger.warning("Attempt %d: %s", attempt, last_error)
                    user_message = base_message + (
                        "\n\n[ERROR FROM PREVIOUS ATTEMPT]\n"
                        "Your last response was not valid JSON. The response started with:\n"
                        f"{text[:200]}\n"
                        "Please return ONLY a valid JSON object with all required fields."
                    )
                    continue

                # Hard validation — reject invented files
                validation_issues = _validate_understanding(parsed, bundle)
                if validation_issues:
                    last_error = ValueError(
                        f"Validation failed: {'; '.join(validation_issues)}"
                    )
                    logger.warning("Attempt %d: %s", attempt, last_error)
                    user_message = base_message + (
                        "\n\n[ERROR FROM PREVIOUS ATTEMPT]\n"
                        f"Your response had these problems: {'; '.join(validation_issues)}\n"
                        "Only reference files that exist in the provided file list. Fix and return valid JSON."
                    )
                    continue

                result = ProjectUnderstanding(**parsed)
                logger.info("Repo analysis succeeded on attempt %d", attempt)
                return result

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

        raise UnderstandingError(
            f"Repo analysis failed after {MAX_RETRIES} attempts. "
            f"Last error: {last_error}",
            model=self._model,
            attempts=MAX_RETRIES,
            cause=last_error if isinstance(last_error, Exception) else None
        )
