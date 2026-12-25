#!/usr/bin/env python3
"""Offline localhost-only Human Audio Review Station for NudiSetu Day 7.

Serves the 20 acquired Indic DiarBench clips (10 Kannada + 10 Kanglish) from
`data/eval/day7_public/` and persists human listening reviews atomically to
`data/eval/day7_public/listening_review_checklist.csv`.

Safety & privacy invariants:
- Strictly binds to loopback (`127.0.0.1` or `localhost`) only.
- Zero external CDNs, APIs, uploads, or network calls.
- Never modifies `manifest.json`, WAV files, SHA-256 checksums, or original ground truth.
- Refuses to approve (`match`) a sample unless `audio_played` is true.
- Stores any corrected transcript in a separate `corrected_transcript` column.
"""
from __future__ import annotations

import argparse
import csv
import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import re
import tempfile
import threading
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse

ALLOWED_LOOPBACK_HOSTS = ("127.0.0.1", "localhost")
VALID_VERDICTS = ("unreviewed", "match", "mismatch", "unclear")
VALID_AUDIBLE_EN = ("true", "false", "unclear", "n/a")

BASE_CSV_COLUMNS = [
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

EXTRA_REVIEW_COLUMNS = [
    "review_verdict",
    "corrected_transcript",
    "reviewed_at_utc",
]

READ_ONLY_COLUMNS = frozenset({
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
})

_VERDICT_TO_STATUS = {
    "unreviewed": "needs_human_audio_review",
    "match": "human_verified_match",
    "mismatch": "human_flagged_mismatch",
    "unclear": "human_unclear",
}

_RANGE_RE = re.compile(r"^bytes=(\d*)-(\d*)$")


def validate_loopback_host(host: str) -> str:
    """Enforce loopback-only binding so review audio is never exposed on LAN/WAN."""
    normalized = (host or "").strip()
    if normalized not in ALLOWED_LOOPBACK_HOSTS:
        raise ValueError(
            f"Refusing non-local host {host!r}; review station must bind strictly to 127.0.0.1 or localhost."
        )
    return normalized


def _infer_verdict(row: dict[str, str]) -> str:
    explicit = (row.get("review_verdict") or "").strip().lower()
    if explicit in VALID_VERDICTS:
        return explicit
    status = (row.get("eval_status") or "").strip()
    for verdict, mapped_status in _VERDICT_TO_STATUS.items():
        if status == mapped_status:
            return verdict
    if (row.get("transcript_aligned") or "").strip().lower() == "true":
        return "match"
    return "unreviewed"


def _is_true(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    return str(value or "").strip().lower() == "true"


def read_checklist_rows(csv_path: Path) -> tuple[list[str], list[dict[str, str]]]:
    """Read checklist CSV preserving column order and existing provenance fields."""
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        existing_cols = list(reader.fieldnames or BASE_CSV_COLUMNS)
        fieldnames = list(existing_cols)
        for col in EXTRA_REVIEW_COLUMNS:
            if col not in fieldnames:
                fieldnames.append(col)
        rows: list[dict[str, str]] = []
        for raw in reader:
            row = {col: (raw.get(col) if raw.get(col) is not None else "") for col in fieldnames}
            row["review_verdict"] = _infer_verdict(row)
            rows.append(row)
    return fieldnames, rows


def write_checklist_atomic(
    csv_path: Path,
    fieldnames: list[str],
    rows: list[dict[str, str]],
) -> None:
    """Atomically replace the CSV file using a temp file + fsync + os.replace."""
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8-sig",
            newline="",
            dir=str(csv_path.parent),
            prefix=f".{csv_path.stem}.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            tmp_path = Path(tmp.name)
            writer = csv.DictWriter(tmp, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for row in rows:
                writer.writerow(row)
            tmp.flush()
            os.fsync(tmp.fileno())
        os.replace(tmp_path, csv_path)
        tmp_path = None
    finally:
        if tmp_path is not None and tmp_path.exists():
            try:
                tmp_path.unlink()
            except OSError:
                pass


def compute_summary(rows: list[dict[str, str]]) -> dict[str, Any]:
    """Compute overall and per-language review progress counts."""
    def _bucket(items: list[dict[str, str]]) -> dict[str, int]:
        counts = {
            "total": len(items),
            "reviewed": 0,
            "approved": 0,
            "incorrect": 0,
            "unclear": 0,
            "unreviewed": 0,
            "audible_english_confirmed": 0,
            "played": 0,
        }
        for r in items:
            if _is_true(r.get("audio_played")):
                counts["played"] += 1
            verdict = _infer_verdict(r)
            if verdict == "match":
                counts["approved"] += 1
                counts["reviewed"] += 1
            elif verdict == "mismatch":
                counts["incorrect"] += 1
                counts["reviewed"] += 1
            elif verdict == "unclear":
                counts["unclear"] += 1
                counts["reviewed"] += 1
            else:
                counts["unreviewed"] += 1
            if (r.get("audible_English_confirmed") or "").strip().lower() == "true":
                counts["audible_english_confirmed"] += 1
        return counts

    kn_rows = [r for r in rows if r.get("language_category") == "kn"]
    knen_rows = [r for r in rows if r.get("language_category") == "kn-en"]
    return {
        "overall": _bucket(rows),
        "by_language": {
            "kn": _bucket(kn_rows),
            "kn-en": _bucket(knen_rows),
        },
    }


def apply_review_update(row: dict[str, str], payload: dict[str, Any]) -> dict[str, str]:
    """Validate and apply a review update while preserving read-only provenance columns."""
    updated = dict(row)

    # Guard: never allow client payloads to mutate provenance, transcripts, or checksums.
    for col in READ_ONLY_COLUMNS:
        updated[col] = row.get(col, "")

    previously_played = _is_true(row.get("audio_played"))
    audio_played = previously_played or _is_true(payload.get("audio_played"))

    verdict = str(payload.get("verdict") if "verdict" in payload else _infer_verdict(row)).strip().lower()
    if verdict not in VALID_VERDICTS:
        raise ValueError(f"Invalid verdict {verdict!r}; expected one of {VALID_VERDICTS}.")

    # Safety rule: cannot approve ('match') until audio has actually been played.
    if verdict == "match" and not audio_played:
        raise ValueError("Cannot approve a sample until its audio has been played.")

    lang_cat = row.get("language_category", "")
    if lang_cat == "kn-en":
        raw_audible = str(
            payload.get("audible_English_confirmed", row.get("audible_English_confirmed", "false"))
        ).strip().lower()
        if raw_audible not in ("true", "false", "unclear"):
            raise ValueError(
                f"Invalid audible_English_confirmed {raw_audible!r}; expected 'true', 'false', or 'unclear'."
            )
        audible_en = raw_audible
    else:
        audible_en = "n/a"

    corrected = str(
        payload.get("corrected_transcript", row.get("corrected_transcript", ""))
    ).strip()
    notes = str(payload.get("review_notes", row.get("review_notes", ""))).strip()

    updated["audio_played"] = "true" if audio_played else "false"
    updated["review_verdict"] = verdict
    updated["eval_status"] = _VERDICT_TO_STATUS[verdict]
    updated["transcript_aligned"] = "true" if verdict == "match" else "false"
    updated["language_confirmed"] = "true" if verdict in ("match", "mismatch") else "false"
    updated["audible_English_confirmed"] = audible_en
    updated["corrected_transcript"] = corrected
    updated["review_notes"] = notes
    if verdict == "unreviewed" and not corrected and not notes and not audio_played:
        updated["reviewed_at_utc"] = ""
    elif verdict != "unreviewed":
        updated["reviewed_at_utc"] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    else:
        updated["reviewed_at_utc"] = row.get("reviewed_at_utc", "")

    return updated


class ReviewStore:
    """Thread-safe local CSV store backed by atomic writes."""

    def __init__(self, repo_root: Path, eval_dir: Path, csv_path: Path) -> None:
        self.repo_root = repo_root.resolve()
        self.eval_dir = eval_dir.resolve()
        self.csv_path = csv_path.resolve()
        self._lock = threading.Lock()
        if not self.csv_path.exists():
            raise FileNotFoundError(f"Checklist CSV not found: {self.csv_path}")

    def list_samples_and_summary(self) -> dict[str, Any]:
        with self._lock:
            _, rows = read_checklist_rows(self.csv_path)
        return {
            "csv_path": str(self.csv_path),
            "samples": rows,
            "summary": compute_summary(rows),
        }

    def update_sample(self, sample_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            fieldnames, rows = read_checklist_rows(self.csv_path)
            target_idx = next(
                (i for i, r in enumerate(rows) if r.get("sample_id") == sample_id),
                None,
            )
            if target_idx is None:
                raise KeyError(f"Unknown sample_id: {sample_id}")
            updated = apply_review_update(rows[target_idx], payload)
            rows[target_idx] = updated
            write_checklist_atomic(self.csv_path, fieldnames, rows)
            return {
                "sample": updated,
                "summary": compute_summary(rows),
            }

    def resolve_audio_file(self, sample_id: str) -> Path:
        with self._lock:
            _, rows = read_checklist_rows(self.csv_path)
        row = next((r for r in rows if r.get("sample_id") == sample_id), None)
        if row is None:
            raise KeyError(f"Unknown sample_id: {sample_id}")
        raw_rel = (row.get("audio_path") or "").strip()
        if not raw_rel:
            raise FileNotFoundError(f"No audio_path recorded for {sample_id}")
        candidate = (self.repo_root / raw_rel).resolve()
        # Reject any path escaping the configured evaluation directory.
        try:
            candidate.relative_to(self.eval_dir)
        except ValueError as exc:
            raise PermissionError(f"Blocked audio path outside eval directory for {sample_id}") from exc
        if candidate.suffix.lower() != ".wav" or not candidate.is_file():
            raise FileNotFoundError(f"WAV file not found for {sample_id}")
        return candidate


def _parse_byte_range(range_header: str, file_size: int) -> tuple[int, int] | None:
    match = _RANGE_RE.match(range_header.strip())
    if not match:
        return None
    start_s, end_s = match.group(1), match.group(2)
    if not start_s and not end_s:
        return None
    if start_s and end_s:
        start, end = int(start_s), int(end_s)
    elif start_s:
        start, end = int(start_s), file_size - 1
    else:
        suffix_len = int(end_s)
        if suffix_len <= 0:
            return None
        start, end = max(0, file_size - suffix_len), file_size - 1
    if start < 0 or start >= file_size or end < start:
        return None
    return start, min(end, file_size - 1)


def _render_html() -> str:
    return """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>NudiSetu Day 7 — Human Audio Review Station</title>
<style>
  :root {
    --bg: #0f172a;
    --panel: #1e293b;
    --panel-alt: #162033;
    --border: #334155;
    --text: #f1f5f9;
    --muted: #94a3b8;
    --accent: #38bdf8;
    --ok: #10b981;
    --warn: #f59e0b;
    --bad: #ef4444;
  }
  * { box-sizing: border-box; }
  body {
    margin: 0;
    font-family: system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
  }
  header {
    padding: 18px 24px;
    border-bottom: 1px solid var(--border);
    background: #0b1220;
    position: sticky;
    top: 0;
    z-index: 10;
  }
  .header-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    flex-wrap: wrap;
    gap: 12px;
  }
  h1 { margin: 0; font-size: 1.25rem; }
  .subtitle { color: var(--muted); font-size: 0.85rem; margin-top: 2px; }
  .pill {
    display: inline-block;
    padding: 3px 10px;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    border: 1px solid var(--border);
    background: var(--panel);
  }
  .pill-local { border-color: #0ea5e9; color: #7dd3fc; }
  .summary-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
    gap: 10px;
    margin-top: 14px;
  }
  .stat {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 8px 12px;
  }
  .stat-label { font-size: 0.72rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; }
  .stat-val { font-size: 1.25rem; font-weight: 700; margin-top: 2px; }
  .stat-ok .stat-val { color: var(--ok); }
  .stat-bad .stat-val { color: var(--bad); }
  .stat-warn .stat-val { color: var(--warn); }
  .breakdown-bar {
    margin-top: 8px;
    display: flex;
    gap: 18px;
    flex-wrap: wrap;
    font-size: 0.82rem;
    color: var(--muted);
  }
  main { max-width: 1120px; margin: 0 auto; padding: 20px 24px 60px; }
  .safety-banner {
    background: #172554;
    border: 1px solid #1d4ed8;
    border-radius: 8px;
    padding: 10px 14px;
    font-size: 0.84rem;
    margin-bottom: 18px;
  }
  .tabs { display: flex; gap: 8px; margin-bottom: 16px; flex-wrap: wrap; }
  .tab {
    background: var(--panel);
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 7px 14px;
    cursor: pointer;
    font-weight: 600;
    font-size: 0.88rem;
  }
  .tab.active { background: #0284c7; border-color: #38bdf8; }
  h2.group-title {
    margin: 24px 0 12px;
    padding-bottom: 6px;
    border-bottom: 1px solid var(--border);
    font-size: 1.05rem;
    display: flex;
    justify-content: space-between;
    align-items: center;
  }
  .card {
    background: var(--panel);
    border: 1px solid var(--border);
    border-radius: 10px;
    padding: 16px;
    margin-bottom: 14px;
  }
  .card.verdict-match { border-left: 4px solid var(--ok); }
  .card.verdict-mismatch { border-left: 4px solid var(--bad); }
  .card.verdict-unclear { border-left: 4px solid var(--warn); }
  .card-head {
    display: flex;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    margin-bottom: 10px;
  }
  .meta { font-size: 0.8rem; color: var(--muted); display: flex; gap: 12px; flex-wrap: wrap; }
  .meta code { color: #cbd5e1; }
  .badge { padding: 2px 8px; border-radius: 6px; font-size: 0.76rem; font-weight: 600; }
  .badge-match { background: #064e3b; color: #6ee7b7; }
  .badge-mismatch { background: #7f1d1d; color: #fca5a5; }
  .badge-unclear { background: #78350f; color: #fcd34d; }
  .badge-unreviewed { background: #334155; color: #cbd5e1; }
  .badge-played { background: #0c4a6e; color: #7dd3fc; }
  .ref-box {
    background: var(--panel-alt);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 10px 12px;
    margin: 10px 0;
  }
  .ref-label { font-size: 0.72rem; color: var(--muted); text-transform: uppercase; letter-spacing: 0.04em; margin-bottom: 3px; }
  .ref-text { font-size: 1rem; word-break: break-word; }
  .ref-sub { font-size: 0.85rem; color: #cbd5e1; margin-top: 6px; }
  audio { width: 100%; height: 38px; margin: 6px 0; }
  .controls { display: grid; gap: 10px; margin-top: 10px; }
  .verdict-row { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
  label.radio-btn {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    background: var(--panel-alt);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 6px 10px;
    cursor: pointer;
    font-size: 0.86rem;
  }
  label.radio-btn.disabled { opacity: 0.45; cursor: not-allowed; }
  .inputs-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
  @media (max-width: 720px) { .inputs-grid { grid-template-columns: 1fr; } }
  textarea, select {
    width: 100%;
    background: #0b1220;
    color: var(--text);
    border: 1px solid var(--border);
    border-radius: 6px;
    padding: 8px;
    font-family: inherit;
    font-size: 0.88rem;
  }
  textarea { min-height: 56px; resize: vertical; }
  .actions { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
  .btn-save {
    background: #0284c7;
    color: #fff;
    border: 0;
    border-radius: 6px;
    padding: 7px 16px;
    font-weight: 600;
    cursor: pointer;
  }
  .btn-save:hover { background: #0369a1; }
  .btn-save:disabled { opacity: 0.5; cursor: not-allowed; }
  .status-msg { font-size: 0.82rem; color: var(--muted); }
  .status-msg.err { color: #fca5a5; }
  .status-msg.ok { color: #6ee7b7; }
  .sha-line { font-size: 0.72rem; color: var(--muted); word-break: break-all; margin-top: 6px; }
  .en-box { background: #1e1b4b; border: 1px solid #4338ca; border-radius: 6px; padding: 8px 10px; font-size: 0.86rem; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
</style>
</head>
<body>
<header>
  <div class="header-top">
    <div>
      <h1>NudiSetu Day 7 — Human Audio Review Station</h1>
      <div class="subtitle">Offline Listening Review · <code>sarvamai/indic-diarbench</code> (CC-BY-4.0) · Saves atomically to <code>listening_review_checklist.csv</code></div>
    </div>
    <span class="pill pill-local">127.0.0.1 Local-Only · Offline</span>
  </div>
  <div id="summary-grid" class="summary-grid"></div>
  <div id="breakdown-bar" class="breakdown-bar"></div>
</header>

<main>
  <div class="safety-banner">
    <strong>Review Safety Rules:</strong> Play each clip before approving it (<strong>Transcript matches audio</strong> is locked until playback starts/finishes). Original ground-truth transcripts and SHA-256 hashes are read-only; any edits go into the separate <strong>Corrected Transcript</strong> field. Zero audio leaves this machine.
  </div>

  <div class="tabs">
    <button class="tab active" data-filter="all" type="button">All Samples (20)</button>
    <button class="tab" data-filter="kn" type="button">Kannada (10)</button>
    <button class="tab" data-filter="kn-en" type="button">Kanglish (10)</button>
    <button class="tab" data-filter="unreviewed" type="button">Unreviewed Only</button>
  </div>

  <div id="samples-root">Loading samples...</div>
</main>

<script>
"use strict";

let state = { samples: [], summary: null, filter: "all" };

function esc(str) {
  return String(str ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderSummary() {
  const o = state.summary.overall;
  const kn = state.summary.by_language.kn;
  const ke = state.summary.by_language["kn-en"];
  document.getElementById("summary-grid").innerHTML = `
    <div class="stat"><div class="stat-label">Total</div><div class="stat-val">${o.total}</div></div>
    <div class="stat"><div class="stat-label">Reviewed</div><div class="stat-val">${o.reviewed}</div></div>
    <div class="stat stat-ok"><div class="stat-label">Approved</div><div class="stat-val">${o.approved}</div></div>
    <div class="stat stat-bad"><div class="stat-label">Incorrect</div><div class="stat-val">${o.incorrect}</div></div>
    <div class="stat stat-warn"><div class="stat-label">Unclear</div><div class="stat-val">${o.unclear}</div></div>
    <div class="stat"><div class="stat-label">Remaining</div><div class="stat-val">${o.unreviewed}</div></div>
  `;
  document.getElementById("breakdown-bar").innerHTML = `
    <span><strong>Kannada (kn):</strong> ${kn.reviewed}/${kn.total} reviewed (${kn.approved} match, ${kn.incorrect} mismatch, ${kn.unclear} unclear)</span>
    <span><strong>Kanglish (kn-en):</strong> ${ke.reviewed}/${ke.total} reviewed (${ke.approved} match, ${ke.incorrect} mismatch, ${ke.unclear} unclear, ${ke.audible_english_confirmed} audible English confirmed)</span>
  `;
}

function verdictBadge(v) {
  const labels = {
    match: "Approved (Match)",
    mismatch: "Incorrect Transcript",
    unclear: "Cannot Determine",
    unreviewed: "Needs Review",
  };
  return `<span class="badge badge-${v}">${labels[v] || labels.unreviewed}</span>`;
}

function buildCard(s) {
  const played = String(s.audio_played).toLowerCase() === "true";
  const v = s.review_verdict || "unreviewed";
  const isKanglish = s.language_category === "kn-en";
  const audEn = (s.audible_English_confirmed || "false").toLowerCase();
  const shaShort = (s.sha256 || "").slice(0, 16);

  return `
    <article class="card verdict-${esc(v)}" data-sample-id="${esc(s.sample_id)}">
      <div class="card-head">
        <div>
          <strong>${esc(s.sample_id)}</strong>
          ${verdictBadge(v)}
          <span class="badge badge-played" data-played-badge>${played ? "Played" : "Not played yet"}</span>
        </div>
        <div class="meta">
          <span>Recording: <code>${esc(s.recording_id)}</code></span>
          <span>Speaker: <code>${esc(s.speaker_id)}</code></span>
          <span>Condition: <strong>${esc(s.dataset_type)}</strong></span>
          <span>Duration: <strong>${esc(s.duration_seconds)}s</strong></span>
        </div>
      </div>

      <audio controls preload="metadata" src="/audio/${encodeURIComponent(s.sample_id)}" data-audio></audio>

      <div class="ref-box">
        <div class="ref-label">Original Raw Reference Transcript (Read-Only)</div>
        <div class="ref-text">${esc(s.raw_reference_text)}</div>
        ${s.ground_truth !== s.raw_reference_text
          ? `<div class="ref-sub"><span class="ref-label">Normalized Mixed Reference:</span> ${esc(s.ground_truth)}</div>`
          : ""}
      </div>

      <div class="controls">
        <div class="verdict-row">
          <label class="radio-btn ${played ? "" : "disabled"}" data-match-label title="${played ? "" : "Play the audio clip first to enable approval"}">
            <input type="radio" name="verdict-${esc(s.sample_id)}" value="match" ${v === "match" ? "checked" : ""} ${played ? "" : "disabled"} />
            Transcript matches audio
          </label>
          <label class="radio-btn">
            <input type="radio" name="verdict-${esc(s.sample_id)}" value="mismatch" ${v === "mismatch" ? "checked" : ""} />
            Transcript does not match audio
          </label>
          <label class="radio-btn">
            <input type="radio" name="verdict-${esc(s.sample_id)}" value="unclear" ${v === "unclear" ? "checked" : ""} />
            Cannot determine
          </label>
          <label class="radio-btn">
            <input type="radio" name="verdict-${esc(s.sample_id)}" value="unreviewed" ${v === "unreviewed" ? "checked" : ""} />
            Unreviewed
          </label>
        </div>

        ${isKanglish ? `
          <div class="en-box">
            <strong>Kanglish Check — Is audible English actually spoken?</strong>
            <select data-audible-en aria-label="Audible English confirmed">
              <option value="false" ${audEn === "false" ? "selected" : ""}>No / Not confirmed yet</option>
              <option value="true" ${audEn === "true" ? "selected" : ""}>Yes — audible English confirmed</option>
              <option value="unclear" ${audEn === "unclear" ? "selected" : ""}>Unclear</option>
            </select>
          </div>
        ` : ""}

        <div class="inputs-grid">
          <div>
            <div class="ref-label">Corrected Transcript (Optional — stored separately)</div>
            <textarea data-corrected placeholder="Leave blank if original is accurate...">${esc(s.corrected_transcript)}</textarea>
          </div>
          <div>
            <div class="ref-label">Reviewer Notes (Optional)</div>
            <textarea data-notes placeholder="Noise, overlap, dialect, gloss mismatch...">${esc(s.review_notes)}</textarea>
          </div>
        </div>

        <div class="actions">
          <button type="button" class="btn-save" data-save>Save Review</button>
          <span class="status-msg" data-status>${s.reviewed_at_utc ? `Last saved: ${esc(s.reviewed_at_utc)}` : "Not saved yet"}</span>
        </div>
        <div class="sha-line">SHA-256: <code>${esc(shaShort)}...</code> · License: CC-BY-4.0 · Source: sarvamai/indic-diarbench</div>
      </div>
    </article>
  `;
}

function renderSamples() {
  const root = document.getElementById("samples-root");
  const filter = state.filter;
  const matchFilter = (s) => {
    if (filter === "kn") return s.language_category === "kn";
    if (filter === "kn-en") return s.language_category === "kn-en";
    if (filter === "unreviewed") return (s.review_verdict || "unreviewed") === "unreviewed";
    return true;
  };

  const kn = state.samples.filter((s) => s.language_category === "kn" && matchFilter(s));
  const ke = state.samples.filter((s) => s.language_category === "kn-en" && matchFilter(s));
  let html = "";
  if (kn.length) {
    html += `<h2 class="group-title"><span>Kannada (<code>kn</code>)</span><span>${kn.length} clip(s)</span></h2>`;
    html += kn.map(buildCard).join("");
  }
  if (ke.length) {
    html += `<h2 class="group-title"><span>Kanglish — Kannada-English Code-Switched (<code>kn-en</code>)</span><span>${ke.length} clip(s)</span></h2>`;
    html += ke.map(buildCard).join("");
  }
  if (!html) {
    html = `<p class="subtitle">No samples match the current filter.</p>`;
  }
  root.innerHTML = html;

  root.querySelectorAll("article.card").forEach((card) => {
    const sampleId = card.dataset.sampleId;
    const sample = state.samples.find((x) => x.sample_id === sampleId);
    const audioEl = card.querySelector("[data-audio]");
    const matchRadio = card.querySelector(`input[value="match"]`);
    const matchLabel = card.querySelector("[data-match-label]");
    const playedBadge = card.querySelector("[data-played-badge]");
    const statusEl = card.querySelector("[data-status]");
    const saveBtn = card.querySelector("[data-save]");

    let playedFlag = String(sample.audio_played).toLowerCase() === "true";

    const unlockMatch = () => {
      if (playedFlag) return;
      playedFlag = true;
      sample.audio_played = "true";
      matchRadio.disabled = false;
      matchLabel.classList.remove("disabled");
      matchLabel.title = "";
      playedBadge.textContent = "Played";
    };

    audioEl.addEventListener("play", unlockMatch);
    audioEl.addEventListener("ended", unlockMatch);

    saveBtn.addEventListener("click", async () => {
      const checked = card.querySelector(`input[name="verdict-${sampleId}"]:checked`);
      const verdict = checked ? checked.value : "unreviewed";
      if (verdict === "match" && !playedFlag) {
        statusEl.textContent = "Play the clip first before approving.";
        statusEl.className = "status-msg err";
        return;
      }
      const audibleSel = card.querySelector("[data-audible-en]");
      const payload = {
        audio_played: playedFlag,
        verdict,
        audible_English_confirmed: audibleSel ? audibleSel.value : "n/a",
        corrected_transcript: card.querySelector("[data-corrected]").value,
        review_notes: card.querySelector("[data-notes]").value,
      };
      saveBtn.disabled = true;
      statusEl.textContent = "Saving...";
      statusEl.className = "status-msg";
      try {
        const res = await fetch(`/api/review/${encodeURIComponent(sampleId)}`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        });
        const data = await res.json();
        if (!res.ok) {
          throw new Error(data.error || `HTTP ${res.status}`);
        }
        const idx = state.samples.findIndex((x) => x.sample_id === sampleId);
        if (idx >= 0) state.samples[idx] = data.sample;
        state.summary = data.summary;
        renderSummary();
        card.className = `card verdict-${data.sample.review_verdict}`;
        const existingBadge = card.querySelector(".card-head .badge:not(.badge-played)");
        if (existingBadge) existingBadge.outerHTML = verdictBadge(data.sample.review_verdict);
        statusEl.textContent = `Saved (${data.sample.eval_status})`;
        statusEl.className = "status-msg ok";
      } catch (err) {
        statusEl.textContent = `Error: ${err.message}`;
        statusEl.className = "status-msg err";
      } finally {
        saveBtn.disabled = false;
      }
    });
  });
}

document.querySelectorAll(".tab").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    state.filter = btn.dataset.filter;
    renderSamples();
  });
});

(async function init() {
  const res = await fetch("/api/samples");
  const data = await res.json();
  state.samples = data.samples;
  state.summary = data.summary;
  renderSummary();
  renderSamples();
})();
</script>
</body>
</html>
"""


def make_handler(store: ReviewStore) -> type[BaseHTTPRequestHandler]:
    html_bytes = _render_html().encode("utf-8")

    class ReviewHandler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            # Privacy invariant: suppress noisy request logging and never log transcripts.
            return

        def _send_security_headers(self) -> None:
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; media-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline';",
            )

        def _send_json(self, status: int, payload: dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self._send_security_headers()
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = unquote(parsed.path)

            if path == "/" or path == "/index.html":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html_bytes)))
                self._send_security_headers()
                self.end_headers()
                self.wfile.write(html_bytes)
                return

            if path == "/api/samples":
                self._send_json(HTTPStatus.OK, store.list_samples_and_summary())
                return

            if path.startswith("/audio/"):
                sample_id = path[len("/audio/"):].strip()
                if not sample_id or "/" in sample_id or "\\" in sample_id or ".." in sample_id:
                    self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid sample_id"})
                    return
                try:
                    wav_path = store.resolve_audio_file(sample_id)
                except KeyError:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Sample not found"})
                    return
                except PermissionError:
                    self._send_json(HTTPStatus.FORBIDDEN, {"error": "Forbidden audio path"})
                    return
                except FileNotFoundError:
                    self._send_json(HTTPStatus.NOT_FOUND, {"error": "Audio file missing"})
                    return

                data = wav_path.read_bytes()
                total = len(data)
                range_hdr = self.headers.get("Range")
                if range_hdr:
                    byte_range = _parse_byte_range(range_hdr, total)
                    if byte_range is None:
                        self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                        self.send_header("Content-Range", f"bytes */{total}")
                        self._send_security_headers()
                        self.end_headers()
                        return
                    start, end = byte_range
                    chunk = data[start : end + 1]
                    self.send_response(HTTPStatus.PARTIAL_CONTENT)
                    self.send_header("Content-Type", "audio/wav")
                    self.send_header("Accept-Ranges", "bytes")
                    self.send_header("Content-Range", f"bytes {start}-{end}/{total}")
                    self.send_header("Content-Length", str(len(chunk)))
                    self._send_security_headers()
                    self.end_headers()
                    self.wfile.write(chunk)
                    return

                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "audio/wav")
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(total))
                self._send_security_headers()
                self.end_headers()
                self.wfile.write(data)
                return

            self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = unquote(parsed.path)
            if not path.startswith("/api/review/"):
                self._send_json(HTTPStatus.NOT_FOUND, {"error": "Not found"})
                return
            sample_id = path[len("/api/review/"):].strip()
            try:
                content_len = int(self.headers.get("Content-Length", "0"))
            except ValueError:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Invalid Content-Length"})
                return
            if content_len <= 0 or content_len > 65536:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": "Request body size out of bounds"})
                return
            try:
                body = self.rfile.read(content_len)
                payload = json.loads(body.decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("JSON body must be an object.")
            except Exception as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": f"Invalid JSON: {exc}"})
                return

            try:
                result = store.update_sample(sample_id, payload)
            except KeyError as exc:
                self._send_json(HTTPStatus.NOT_FOUND, {"error": str(exc)})
                return
            except ValueError as exc:
                self._send_json(HTTPStatus.BAD_REQUEST, {"error": str(exc)})
                return

            self._send_json(HTTPStatus.OK, result)

    return ReviewHandler


def create_server(
    *,
    host: str = "127.0.0.1",
    port: int = 8090,
    repo_root: Path | None = None,
    eval_dir: Path | None = None,
    csv_path: Path | None = None,
) -> ThreadingHTTPServer:
    """Create a loopback-bound ThreadingHTTPServer for local human audio review."""
    safe_host = validate_loopback_host(host)
    root = (repo_root or Path.cwd()).resolve()
    e_dir = (eval_dir or (root / "data" / "eval" / "day7_public")).resolve()
    c_path = (csv_path or (e_dir / "listening_review_checklist.csv")).resolve()
    store = ReviewStore(repo_root=root, eval_dir=e_dir, csv_path=c_path)
    return ThreadingHTTPServer((safe_host, port), make_handler(store))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Must be 127.0.0.1 or localhost")
    parser.add_argument("--port", type=int, default=8090, help="Local port (default: 8090)")
    parser.add_argument(
        "--eval-dir",
        type=Path,
        default=Path("data/eval/day7_public"),
        help="Evaluation dataset directory containing WAVs and checklist CSV",
    )
    parser.add_argument(
        "--csv",
        type=Path,
        default=None,
        help="Override checklist CSV path (default: <eval-dir>/listening_review_checklist.csv)",
    )
    args = parser.parse_args()

    server = create_server(
        host=args.host,
        port=args.port,
        repo_root=Path.cwd(),
        eval_dir=args.eval_dir,
        csv_path=args.csv,
    )
    addr, actual_port = server.server_address[:2]
    print(f"NudiSetu Human Audio Review Station running at http://{addr}:{actual_port}/", flush=True)
    print("Local-only offline server. Press Ctrl+C to stop.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping review station.", flush=True)
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
