"""Pass recovery registry — adapted from Looplet RecoveryRegistry pattern."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class FailureScenario(str, Enum):
    JSON_PARSE_ERROR = "json_parse_error"
    VALIDATION_FAILED = "validation_failed"
    LLM_TIMEOUT = "llm_timeout"
    LLM_ERROR = "llm_error"
    EMPTY_RESULT = "empty_result"


@dataclass
class RecoveryAction:
    action_type: str
    message: str = ""
    payload: dict[str, Any] = field(default_factory=dict)

    @staticmethod
    def retry(errors=None):
        return RecoveryAction("retry", payload={"errors": errors or []})

    @staticmethod
    def skip(reason=""):
        return RecoveryAction("skip", message=reason)

    @staticmethod
    def abort(reason=""):
        return RecoveryAction("abort", message=reason)


class RecoveryRegistry:
    """Scenario-based recovery with per-pass attempt tracking (Looplet pattern)."""

    def __init__(self, max_attempts: int = 3):
        self._max_attempts = max_attempts
        self._attempts: dict[str, int] = {}

    def attempt(self, scenario: FailureScenario, pass_name: str, errors=None) -> RecoveryAction:
        key = f"{pass_name}:{scenario.value}"
        count = self._attempts.get(key, 0) + 1
        self._attempts[key] = count

        if count >= self._max_attempts:
            return RecoveryAction.skip(
                f"{pass_name}: max attempts exceeded for {scenario.value}")

        if scenario == FailureScenario.JSON_PARSE_ERROR:
            return RecoveryAction("modify_prompt",
                payload={"instruction": "Output ONLY valid JSON."})
        elif scenario == FailureScenario.VALIDATION_FAILED:
            return RecoveryAction.retry(errors=errors or [])
        elif scenario == FailureScenario.EMPTY_RESULT:
            return RecoveryAction.retry(errors=["LLM returned no content"])
        else:
            return RecoveryAction.retry(errors=[f"{scenario.value}, attempt {count}"])

    def reset(self, pass_name: str = ""):
        if pass_name:
            keys = [k for k in self._attempts if k.startswith(pass_name)]
            for k in keys:
                del self._attempts[k]
        else:
            self._attempts.clear()
