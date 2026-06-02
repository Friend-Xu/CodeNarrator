"""Content Auditor — LLM pre-scan of source text for insights, weak spots, and visual opportunities.

Inspired by video-use's Inventory + Pre-scan steps.
"""

from pydantic import BaseModel, Field

from src.utils.prompt_loader import load_prompt
from src.utils.json_parser import parse_json


class ContentAudit(BaseModel):
    content_type: str = Field(default="general", description="Content archetype")
    target_audience: str = Field(default="", description="Audience and knowledge baseline")
    core_insights: list[str] = Field(default_factory=list, description="Must-preserve key insights")
    weak_sections: list[str] = Field(default_factory=list, description="Sections lacking examples or visuals")
    visual_opportunities: list[str] = Field(default_factory=list, description="Concepts suited for diagrams/animation")
    natural_breaks: list[str] = Field(default_factory=list, description="Topic boundaries for chapter splitting")
    redundancies: list[str] = Field(default_factory=list, description="Duplicate content that can be merged")


def run_audit(source_text: str, llm_provider) -> dict:
    """Run content audit via LLM. Returns dict for PassContext.metadata and IR population."""
    if not source_text.strip():
        return ContentAudit().model_dump()

    prompt = load_prompt("content_audit.md").format(source=source_text)

    try:
        response = llm_provider.chat(
            messages=[{"role": "user", "content": prompt}],
            system="Output ONLY valid JSON, no extra text.",
            max_tokens=4096,
        )
        raw = parse_json(response)
        if raw:
            audit = ContentAudit(**raw)
            return audit.model_dump()
    except Exception:
        pass

    return ContentAudit().model_dump()
