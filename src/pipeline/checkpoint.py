"""Human checkpoints — forced pauses between stages for manual review."""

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
