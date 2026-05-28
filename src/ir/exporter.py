"""IR Exporter — writes PresentationIR to JSON file."""

import json
import os
from pathlib import Path

from src.models.presentation import PresentationIR
from src.config import OUTPUT_DIR


def export_ir(ir, output_dir=None, filename=None):
    if output_dir is None:
        output_dir = OUTPUT_DIR

    if filename is None:
        safe_title = ir.metadata.title.replace(" ", "_")[:50]
        filename = f"{safe_title}_ir.json"

    out_path = Path(output_dir) / filename
    os.makedirs(Path(output_dir), exist_ok=True)

    json_str = ir.model_dump_json(indent=2, exclude_none=False)

    with open(out_path, "w", encoding="utf-8") as f:
        f.write(json_str)

    return str(out_path)