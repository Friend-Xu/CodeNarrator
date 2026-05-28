"""IR Assembler — combines all intermediate outputs into a PresentationIR."""

import logging
from datetime import datetime

from src.models.common import Metadata
from src.models.understanding import ProjectUnderstanding
from src.models.planning import Outline
from src.models.scenes import Scene
from src.models.presentation import PresentationIR, Style, resolve_style

logger = logging.getLogger(__name__)


class IRAssembler:

    def assemble(
        self,
        source_url,
        understanding,
        outline,
        scenes,
        audience="developer",
        language="zh-CN",
        style=None,
    ):
        if style is None:
            style = resolve_style(preset="dark-tech")

        metadata = Metadata(
            title=understanding.title,
            source_url=source_url,
            audience=audience,
            language=language,
            generated_at=datetime.now(),
        )

        ir = PresentationIR(
            metadata=metadata,
            understanding=understanding,
            outline=outline,
            scenes=scenes,
            style=style,
        )

        warnings = self.validate(ir)
        if warnings:
            for w in warnings:
                logger.warning(w)

        return ir

    def validate(self, ir):
        warnings = []

        if not ir.scenes:
            warnings.append("Presentation has no scenes")

        total_duration = sum(s.estimated_duration for s in ir.scenes)
        if total_duration < 30:
            warnings.append(
                f"Very short presentation: {total_duration}s total"
            )
        if total_duration > 7200:
            warnings.append(
                f"Very long presentation: {total_duration}s total"
            )

        scenes_without_evidence = [
            s.scene_id for s in ir.scenes
            if s.visual_plan.layout == "code-explainer" and not s.evidence_refs
        ]
        if scenes_without_evidence:
            warnings.append(
                f"code-explainer scenes without evidence refs: {scenes_without_evidence}"
            )

        return warnings