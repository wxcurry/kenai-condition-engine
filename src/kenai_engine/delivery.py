"""Static app-delivery helpers."""

from __future__ import annotations

import json
from pathlib import Path

from kenai_engine.models import Report
from kenai_engine.reader_report import reader_report
from kenai_engine.run_history import record_run, summarize_run


def prepare_public_report(report: Report, public_dir: Path) -> Path:
    """Write the versioned static JSON consumed by Android/dev clients."""

    output_dir = public_dir / "v1"
    output_dir.mkdir(parents=True, exist_ok=True)
    (public_dir / ".nojekyll").write_text("", encoding="utf-8")
    output_path = output_dir / "latest.json"
    payload = report.model_dump(mode="json")
    record_run(output_dir / "run-history.json", summarize_run(payload, report.generated_at))
    output_path.write_text(
        json.dumps(payload, indent=2) + "\n",
        encoding="utf-8",
    )
    (output_dir / "report.html").write_text(reader_report(report), encoding="utf-8")
    return output_path
