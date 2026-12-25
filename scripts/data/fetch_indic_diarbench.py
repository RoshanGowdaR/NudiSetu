#!/usr/bin/env python3
"""Fetch small, recording-diverse Kannada/Kanglish clips from Indic DiarBench.

Uses the public Hugging Face Datasets Server /splits and /rows endpoints, so it
retrieves only selected row audio assets rather than downloading the ~956 MB
Kannada Parquet file. Audio is cropped in memory to one annotated, non-overlapping
speaker segment per source recording. No Hugging Face token is required.

Adapted for NudiSetu Day 7:
- Handles `row["audio"]` returned as either a list of dicts (live Viewer API),
  a dict, or a URL string.
- Preserves raw reference text (`raw_reference_text`) and writes entries compatible
  with `nudisetu.stt.manifest.load_eval_manifest`.
- Records observable dataset revision SHA from Hugging Face Hub metadata.
- Keeps all outputs strictly inside git-ignored `data/eval/`.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import datetime
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import sys
import time
from typing import Any
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import wave

DATASET = "sarvamai/indic-diarbench"
DATASET_URL = "https://huggingface.co/datasets/sarvamai/indic-diarbench"
DATASET_META_URL = f"https://huggingface.co/api/datasets/{DATASET}"
LICENSE = "CC-BY-4.0"
ATTRIBUTION = "Sarvam AI, Indic DiarBench, CC BY 4.0 (arXiv:2607.23808)"
API = "https://datasets-server.huggingface.co"
USER_AGENT = "NudiSetu-Day7-Eval-Acquisition/1.1 (local research evaluation)"

_TAG_RE = re.compile(r"<[^>]*>|\[[^\]]*\]")
_DIARBENCH_PAREN_RE = re.compile(r"([^\s()]+)\(([^()]+)\)")
_PAREN_LATIN_RE = re.compile(r"\([A-Za-z][A-Za-z0-9'\- ]*\)")


def get_json(url: str, retries: int = 3, timeout: int = 30) -> dict[str, Any]:
    """Fetch JSON over HTTPS with simple exponential backoff."""
    last_error: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except Exception as exc:  # network/service errors are reported with context
            last_error = exc
            if attempt + 1 < retries:
                time.sleep(2 ** attempt)
    raise RuntimeError(f"Hugging Face API request failed: {url}\n{last_error}")


def get_api_json(endpoint: str, params: dict[str, Any], retries: int = 3) -> dict[str, Any]:
    url = f"{API}/{endpoint}?{urllib.parse.urlencode(params)}"
    return get_json(url, retries=retries)


def get_dataset_revision() -> str:
    """Return observed Hugging Face Hub dataset commit SHA, or 'unknown' if unreachable."""
    try:
        meta = get_json(DATASET_META_URL, retries=1, timeout=15)
        return str(meta.get("sha") or "unknown")
    except Exception:
        return "unknown"


def get_bytes(url: str, max_bytes: int = 80 * 1024 * 1024) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as response:
        content_length = response.headers.get("Content-Length")
        if content_length and int(content_length) > max_bytes:
            raise ValueError(f"Audio asset is unexpectedly large ({content_length} bytes)")
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"Audio asset exceeded {max_bytes} bytes")
    return data


def script_counts(text: str) -> tuple[int, int, int]:
    text = unicodedata.normalize("NFC", text)
    kannada = sum(1 for c in text if "\u0c80" <= c <= "\u0cff" and c.isalpha())
    latin = sum(1 for c in text if c.isascii() and c.isalpha())
    latin_words = len(re.findall(r"(?<![A-Za-z])[A-Za-z]{2,}(?![A-Za-z])", text))
    return kannada, latin, latin_words


def classify(text: str) -> str | None:
    """Heuristic classifier distinguishing pure Kannada from candidate Kanglish segments.

    Note: English words inside parentheses in Indic DiarBench may represent spoken English
    or editorial glosses; listening review is required before finalizing `kn-en` status.
    """
    cleaned = _TAG_RE.sub(" ", unicodedata.normalize("NFC", text or "")).strip()
    if not cleaned:
        return None
    kn, latin, latin_words = script_counts(cleaned)
    if kn < 4:
        return None
    total = kn + latin
    if total == 0:
        return None
    latin_ratio = latin / total
    if (latin_words >= 1 and latin_ratio >= 0.025) or _PAREN_LATIN_RE.search(cleaned):
        return "kn-en"
    if latin_ratio <= 0.08:
        return "kn"
    return None  # ambiguous script mix: do not force a label


def convert_diarbench_text(raw_text: str, mode: str = "mixed") -> str:
    """Convert inline annotations like 'ಬಟ್(but)' for scoring without altering raw text."""
    cleaned = _TAG_RE.sub(" ", unicodedata.normalize("NFC", raw_text or "")).strip()

    def _replace(match: re.Match[str]) -> str:
        return match.group(1) if mode == "native" else match.group(2).strip()

    return " ".join(_DIARBENCH_PAREN_RE.sub(_replace, cleaned).split())


def choose_segment(segments: list[dict[str, Any]], category: str) -> dict[str, Any] | None:
    valid: list[dict[str, Any]] = []
    for seg in segments:
        text = unicodedata.normalize("NFC", str(seg.get("transcript", "")).strip())
        if not text or _TAG_RE.search(text):
            continue
        try:
            start = float(seg["start_time"])
            end = float(seg["end_time"])
        except (KeyError, TypeError, ValueError):
            continue
        duration = end - start
        if not (2.0 <= duration <= 12.0):
            continue
        if classify(text) != category:
            continue
        speaker = seg.get("speaker_id")
        overlap = False
        for other in segments:
            if other is seg or other.get("speaker_id") == speaker:
                continue
            try:
                o_start = float(other["start_time"])
                o_end = float(other["end_time"])
            except (KeyError, TypeError, ValueError):
                continue
            intersection = max(0.0, min(end, o_end) - max(start, o_start))
            if intersection > 0.15:
                overlap = True
                break
        if not overlap:
            valid.append({**seg, "_duration": duration, "_start": start, "_end": end})
    if not valid:
        return None
    # Prefer clips around 4-9 seconds; longer utterances are more informative.
    return max(valid, key=lambda s: (min(s["_duration"], 9.0), -abs(s["_duration"] - 6.0)))


def crop_wav(audio_bytes: bytes, start_s: float, end_s: float) -> tuple[bytes, int, float]:
    src_io = BytesIO(audio_bytes)
    with wave.open(src_io, "rb") as src:
        channels = src.getnchannels()
        sample_width = src.getsampwidth()
        sample_rate = src.getframerate()
        total_frames = src.getnframes()
        if channels != 1 or sample_width != 2:
            raise ValueError(
                f"Expected mono PCM16 WAV; got channels={channels}, sample_width={sample_width}"
            )
        if sample_rate != 16000:
            raise ValueError(f"Expected 16 kHz audio; got {sample_rate} Hz")
        total_duration = total_frames / sample_rate
        if start_s < 0 or end_s > total_duration + 0.05:
            raise ValueError(
                f"Crop interval [{start_s:.3f}, {end_s:.3f}] outside audio duration {total_duration:.3f}s"
            )
        first = max(0, int(start_s * sample_rate))
        last = min(total_frames, int(end_s * sample_rate))
        if last <= first:
            raise ValueError("Invalid crop interval")
        src.setpos(first)
        frames = src.readframes(last - first)
        out_io = BytesIO()
        with wave.open(out_io, "wb") as dst:
            dst.setnchannels(channels)
            dst.setsampwidth(sample_width)
            dst.setframerate(sample_rate)
            dst.writeframes(frames)
        duration = (last - first) / sample_rate
        return out_io.getvalue(), sample_rate, duration


def get_audio_url(row: dict[str, Any]) -> str:
    """Extract signed audio asset URL from Viewer API row (supports list, dict, or str)."""
    audio = row.get("audio")
    if isinstance(audio, list) and audio:
        first = audio[0]
        if isinstance(first, dict):
            return str(first.get("src") or first.get("url") or "")
        if isinstance(first, str) and first.startswith("https://"):
            return first
    if isinstance(audio, dict):
        return str(audio.get("src") or audio.get("url") or "")
    if isinstance(audio, str) and audio.startswith("https://"):
        return audio
    return ""


def collect_rows(initial_batch_size: int = 10) -> tuple[list[dict[str, Any]], int, int]:
    """Page through Kannada/test rows with adaptive batch sizing for HF 300 MB scan limits."""
    splits = get_api_json("splits", {"dataset": DATASET})
    matches = [
        s for s in splits.get("splits", [])
        if s.get("config") == "Kannada" and s.get("split") == "test"
    ]
    if not matches:
        available = [(s.get("config"), s.get("split")) for s in splits.get("splits", [])]
        raise RuntimeError(f"Could not find Kannada/test split. Available: {available}")
    total_reported = int(matches[0].get("num_examples") or matches[0].get("num_rows") or 100)
    rows: list[dict[str, Any]] = []
    offset = 0
    batch_size = max(1, min(20, initial_batch_size))
    while offset < total_reported:
        length = min(batch_size, total_reported - offset)
        try:
            payload = get_api_json("rows", {
                "dataset": DATASET,
                "config": "Kannada",
                "split": "test",
                "offset": offset,
                "length": length,
            }, retries=2)
        except RuntimeError as exc:
            if "HTTP Error 422" in str(exc) and length > 1:
                batch_size = max(1, length // 2)
                print(f"[warn] HTTP 422 scan limit at offset={offset}, length={length}; retrying with length={batch_size}", file=sys.stderr)
                continue
            raise
        batch = payload.get("rows", [])
        if not batch:
            break
        rows.extend(item.get("row", {}) for item in batch)
        total_reported = int(payload.get("num_rows_total") or total_reported)
        offset += len(batch)
        print(f"  [rows] fetched offset={offset - len(batch)}..{offset - 1} (total={total_reported})", flush=True)
    return rows, len(rows), total_reported


def make_candidates(rows: list[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    by_category: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        segments = row.get("annotated_transcript") or []
        if not isinstance(segments, list):
            continue
        recording_id = str(row.get("recording_id") or "")
        sample_id = str(row.get("sample_id") or "")
        if not recording_id or not sample_id:
            continue
        for category in ("kn", "kn-en"):
            seg = choose_segment(segments, category)
            if seg:
                by_category[category].append({
                    "row": row,
                    "segment": seg,
                    "category": category,
                    "recording_id": recording_id,
                    "sample_id": sample_id,
                })
    # One best candidate per distinct recording_id. Sort for determinism.
    selected: dict[str, dict[str, dict[str, Any]]] = {"kn": {}, "kn-en": {}}
    for category, candidates in by_category.items():
        for candidate in sorted(candidates, key=lambda c: (-c["segment"]["_duration"], c["sample_id"])):
            selected[category].setdefault(candidate["recording_id"], candidate)
    return {category: list(items.values()) for category, items in selected.items()}


def build_manifest_record(
    *,
    sample_id: str,
    category: str,
    audio_path: Path,
    raw_reference_text: str,
    sample_rate: int,
    duration: float,
    speaker_id: str,
    source_sample_id: str,
    recording_id: str,
    dataset_type: str,
    start_time: float,
    end_time: float,
    dataset_revision: str,
    sha256: str = "",
) -> dict[str, Any]:
    """Build a record compatible with both sidecar provenance and `nudisetu.stt.manifest`."""
    return {
        "sample_id": sample_id,
        "language_category": category,
        "ground_truth": convert_diarbench_text(raw_reference_text, mode="mixed"),
        "ground_truth_native": convert_diarbench_text(raw_reference_text, mode="native"),
        "raw_reference_text": raw_reference_text,
        "audio_path": str(audio_path.as_posix()),
        "sample_rate": sample_rate,
        "duration_seconds": round(duration, 3),
        "sha256": sha256,
        "recording_id": recording_id,
        "speaker_id": speaker_id,
        "dataset_type": dataset_type,
        "retrieved_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "speaker_notes": (
            f"condition={dataset_type}; source_sample={source_sample_id}; "
            f"speaker={speaker_id}; start={start_time:.3f}s; end={end_time:.3f}s"
        ),
        "source": f"{DATASET} (Kannada/test)",
        "source_url": DATASET_URL,
        "dataset_revision": dataset_revision,
        "license": LICENSE,
        "attribution": ATTRIBUTION,
        "eval_status": "needs_human_audio_review",
        "human_audio_verified": False,
        "annotation_note": (
            "One annotated speaker segment cropped from the source recording; "
            "listen to verify audio/transcript alignment and confirm audible English before final scoring."
        ),
    }


def write_review_checklist_csv(records: list[dict[str, Any]], csv_path: Path) -> None:
    """Create a human-listening review checklist CSV defaulting all clips to unverified."""
    fields = [
        "sample_id",
        "language_category",
        "audio_path",
        "duration_seconds",
        "recording_id",
        "speaker_id",
        "dataset_type",
        "raw_reference_text",
        "ground_truth",
        "sha256",
        "eval_status",
        "audio_played",
        "transcript_aligned",
        "language_confirmed",
        "audible_English_confirmed",
        "review_notes",
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for r in records:
            writer.writerow({
                "sample_id": r["sample_id"],
                "language_category": r["language_category"],
                "audio_path": r["audio_path"],
                "duration_seconds": r["duration_seconds"],
                "recording_id": r["recording_id"],
                "speaker_id": r.get("speaker_id", ""),
                "dataset_type": r.get("dataset_type", ""),
                "raw_reference_text": r["raw_reference_text"],
                "ground_truth": r["ground_truth"],
                "sha256": r.get("sha256", ""),
                "eval_status": r["eval_status"],
                "audio_played": "false",
                "transcript_aligned": "false",
                "language_confirmed": "false",
                "audible_English_confirmed": "false" if r["language_category"] == "kn-en" else "n/a",
                "review_notes": "",
            })


def write_category(
    candidates: list[dict[str, Any]],
    category: str,
    limit: int,
    out_dir: Path,
    dataset_revision: str,
) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    category_dir = out_dir / category
    category_dir.mkdir(parents=True, exist_ok=True)
    for candidate in candidates[:limit]:
        row = candidate["row"]
        seg = candidate["segment"]
        audio_url = get_audio_url(row)
        if not audio_url:
            print(f"[skip] {candidate['sample_id']}: no audio src in row", file=sys.stderr)
            continue
        try:
            full_audio = get_bytes(audio_url)
            clip, sample_rate, duration = crop_wav(full_audio, seg["_start"], seg["_end"])
        except Exception as exc:
            print(f"[skip] {candidate['sample_id']}: {exc}", file=sys.stderr)
            continue
        sample_index = len(records) + 1
        local_name = f"indic_diarbench_{category}_{sample_index:02d}.wav"
        local_path = category_dir / local_name
        local_path.write_bytes(clip)
        clip_sha256 = hashlib.sha256(clip).hexdigest()
        raw_text = unicodedata.normalize("NFC", str(seg.get("transcript", "")).strip())
        record = build_manifest_record(
            sample_id=f"idb_{category}_{sample_index:02d}",
            category=category,
            audio_path=local_path,
            raw_reference_text=raw_text,
            sample_rate=sample_rate,
            duration=duration,
            speaker_id=str(seg.get("speaker_id") or ""),
            source_sample_id=candidate["sample_id"],
            recording_id=candidate["recording_id"],
            dataset_type=str(row.get("dataset_type") or ""),
            start_time=seg["_start"],
            end_time=seg["_end"],
            dataset_revision=dataset_revision,
            sha256=clip_sha256,
        )
        local_path.with_suffix(".json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        records.append(record)
        print(f"[ok] {category}: {local_name} ({duration:.2f}s) recording={candidate['recording_id']}")
    return records


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=Path("data/eval/day7_public"))
    parser.add_argument("--kn", type=int, default=10, help="Maximum distinct native-Kannada recordings")
    parser.add_argument("--kn-en", type=int, default=10, help="Maximum distinct Kannada-English recordings")
    args = parser.parse_args()
    if args.kn < 0 or args.kn_en < 0:
        parser.error("sample limits must be non-negative")

    dataset_revision = get_dataset_revision()
    print(f"Fetching public rows from {DATASET} (Kannada/test, revision={dataset_revision})...")
    rows, row_count, total_reported = collect_rows()
    print(f"Rows returned: {row_count} (reported total={total_reported})")
    candidates = make_candidates(rows)
    print(f"Eligible distinct recordings: kn={len(candidates['kn'])}, kn-en={len(candidates['kn-en'])}")

    args.out.mkdir(parents=True, exist_ok=True)
    kn_records = write_category(candidates["kn"], "kn", args.kn, args.out, dataset_revision)
    mix_records = write_category(candidates["kn-en"], "kn-en", args.kn_en, args.out, dataset_revision)
    all_records = kn_records + mix_records

    manifest_payload = {
        "manifest_version": "1.0.0",
        "purpose": "Local git-ignored Day 7 public Indic DiarBench evaluation manifest (CC-BY-4.0).",
        "dataset_revision": dataset_revision,
        "target_per_category": max(args.kn, args.kn_en),
        "samples": all_records,
    }
    (args.out / "manifest.json").write_text(
        json.dumps(manifest_payload, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_review_checklist_csv(all_records, args.out / "listening_review_checklist.csv")
    report = {
        "source_dataset": DATASET,
        "dataset_revision": dataset_revision,
        "license": LICENSE,
        "rows_inspected": row_count,
        "rows_reported_total": total_reported,
        "requested": {"kn": args.kn, "kn-en": args.kn_en},
        "downloaded": {"kn": len(kn_records), "kn-en": len(mix_records)},
        "distinct_recordings": {
            "kn": len({r["recording_id"] for r in kn_records}),
            "kn-en": len({r["recording_id"] for r in mix_records}),
        },
        "status": (
            "partial"
            if len(kn_records) < args.kn or len(mix_records) < args.kn_en
            else "downloaded_target_counts"
        ),
        "warning": (
            "Script-based classification is heuristic. Human-review every transcript/audio pair "
            "before promoting eval_status to 'ready'. Group all splits by recording_id."
        ),
    }
    (args.out / "acquisition_report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if all_records else 2


if __name__ == "__main__":
    raise SystemExit(main())
