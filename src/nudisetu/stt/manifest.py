"""Manifest schema and validation utilities for controlled STT evaluation datasets."""

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any

REQUIRED_MANIFEST_FIELDS = (
    "sample_id",
    "language_category",
    "ground_truth",
    "audio_path",
    "sample_rate",
    "source",
    "license",
    "eval_status",
)

ALLOWED_LANGUAGE_CATEGORIES = ("kn", "en-IN", "kn-en")


@dataclass(frozen=True)
class EvalManifestSample:
    """Single non-sensitive evaluation sample entry."""

    sample_id: str
    language_category: str
    ground_truth: str
    audio_path: str
    sample_rate: int
    source: str
    license: str
    eval_status: str
    speaker_notes: str = ""
    ground_truth_native: str = ""
    duration_seconds: float = 0.0
    recording_id: str = ""


def load_eval_manifest(manifest_path: Path) -> list[EvalManifestSample]:
    """Load and validate an STT evaluation manifest JSON file."""
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict) or "samples" not in raw or not isinstance(raw["samples"], list):
        raise ValueError("Manifest JSON must be an object containing a 'samples' list.")

    samples: list[EvalManifestSample] = []
    seen_ids: set[str] = set()
    for idx, entry in enumerate(raw["samples"]):
        if not isinstance(entry, dict):
            raise ValueError(f"Manifest entry #{idx} must be an object.")
        missing = [field for field in REQUIRED_MANIFEST_FIELDS if field not in entry]
        if missing:
            raise ValueError(f"Manifest entry #{idx} missing required fields: {missing}")

        sample_id = str(entry["sample_id"]).strip()
        if not sample_id:
            raise ValueError(f"Manifest entry #{idx} has empty sample_id.")
        if sample_id in seen_ids:
            raise ValueError(f"Duplicate sample_id '{sample_id}' in manifest.")
        seen_ids.add(sample_id)

        lang_cat = str(entry["language_category"]).strip()
        if lang_cat not in ALLOWED_LANGUAGE_CATEGORIES:
            raise ValueError(
                f"Sample '{sample_id}' has unsupported language_category '{lang_cat}'. "
                f"Expected one of {ALLOWED_LANGUAGE_CATEGORIES}."
            )

        sample_rate = int(entry["sample_rate"])
        if sample_rate <= 0:
            raise ValueError(f"Sample '{sample_id}' has invalid sample_rate: {sample_rate}")

        samples.append(
            EvalManifestSample(
                sample_id=sample_id,
                language_category=lang_cat,
                ground_truth=str(entry["ground_truth"]),
                audio_path=str(entry["audio_path"]),
                sample_rate=sample_rate,
                source=str(entry["source"]),
                license=str(entry["license"]),
                eval_status=str(entry["eval_status"]),
                speaker_notes=str(entry.get("speaker_notes", "")),
                ground_truth_native=str(entry.get("ground_truth_native", "")),
                duration_seconds=float(entry.get("duration_seconds", 0.0)),
                recording_id=str(entry.get("recording_id", "")),
            )
        )
    return samples


def summarize_manifest_coverage(
    samples: list[EvalManifestSample],
    target_per_category: int = 10,
) -> dict[str, dict[str, Any]]:
    """Report ready vs pending counts per language category."""
    coverage: dict[str, dict[str, Any]] = {}
    for cat in ALLOWED_LANGUAGE_CATEGORIES:
        cat_samples = [s for s in samples if s.language_category == cat]
        ready = [s for s in cat_samples if s.eval_status == "ready" and s.ground_truth.strip()]
        coverage[cat] = {
            "total_entries": len(cat_samples),
            "ready_entries": len(ready),
            "target": target_per_category,
            "complete": len(ready) >= target_per_category,
        }
    return coverage
