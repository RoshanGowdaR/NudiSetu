"""Automated tests for scripts/data/audio_review_station.py."""

import csv
import importlib.util
import json
from pathlib import Path
import sys
import threading
import urllib.error
import urllib.request
import wave

import pytest

from nudisetu.stt.manifest import load_eval_manifest

_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "data" / "audio_review_station.py"
_SPEC = importlib.util.spec_from_file_location("audio_review_station", _SCRIPT_PATH)
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["audio_review_station"] = _MOD
_SPEC.loader.exec_module(_MOD)


def _write_test_wav(path: Path, frames: int = 1600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x00" * frames)


def _seed_workspace(tmp_path: Path) -> tuple[Path, Path]:
    eval_dir = tmp_path / "data" / "eval" / "day7_public"
    kn_wav = eval_dir / "kn" / "indic_diarbench_kn_01.wav"
    ke_wav = eval_dir / "kn-en" / "indic_diarbench_kn-en_01.wav"
    _write_test_wav(kn_wav)
    _write_test_wav(ke_wav)

    csv_path = eval_dir / "listening_review_checklist.csv"
    rows = [
        {
            "sample_id": "idb_kn_01",
            "language_category": "kn",
            "audio_path": "data/eval/day7_public/kn/indic_diarbench_kn_01.wav",
            "duration_seconds": "0.1",
            "recording_id": "kannada_nf_001",
            "speaker_id": "SPEAKER_01",
            "dataset_type": "Near field",
            "raw_reference_text": "ನಮಸ್ಕಾರ ಹೇಗಿದ್ದೀರಾ",
            "ground_truth": "ನಮಸ್ಕಾರ ಹೇಗಿದ್ದೀರಾ",
            "sha256": "abc123def456",
            "eval_status": "needs_human_audio_review",
            "audio_played": "false",
            "transcript_aligned": "false",
            "language_confirmed": "false",
            "audible_English_confirmed": "n/a",
            "review_notes": "",
        },
        {
            "sample_id": "idb_kn-en_01",
            "language_category": "kn-en",
            "audio_path": "data/eval/day7_public/kn-en/indic_diarbench_kn-en_01.wav",
            "duration_seconds": "0.1",
            "recording_id": "kannada_itw_002",
            "speaker_id": "Speaker B",
            "dataset_type": "In the wild",
            "raw_reference_text": "ಬಟ್(but) ಸ್ಟಿಲ್(still) ಓಕೆ",
            "ground_truth": "but still ಓಕೆ",
            "sha256": "999888777666",
            "eval_status": "needs_human_audio_review",
            "audio_played": "false",
            "transcript_aligned": "false",
            "language_confirmed": "false",
            "audible_English_confirmed": "false",
            "review_notes": "",
        },
    ]
    with csv_path.open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=_MOD.BASE_CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return eval_dir, csv_path


def test_validate_loopback_host_rejects_public_binding():
    assert _MOD.validate_loopback_host("127.0.0.1") == "127.0.0.1"
    assert _MOD.validate_loopback_host("localhost") == "localhost"
    with pytest.raises(ValueError, match="non-local"):
        _MOD.validate_loopback_host("0.0.0.0")


def test_cannot_approve_without_playback(tmp_path: Path):
    eval_dir, csv_path = _seed_workspace(tmp_path)
    store = _MOD.ReviewStore(tmp_path, eval_dir, csv_path)
    with pytest.raises(ValueError, match="played"):
        store.update_sample("idb_kn_01", {"verdict": "match", "audio_played": False})

    # Verify original CSV remains untouched and unreviewed.
    data = store.list_samples_and_summary()
    assert data["summary"]["overall"]["approved"] == 0
    assert data["summary"]["overall"]["unreviewed"] == 2


def test_review_transitions_corrected_transcript_and_provenance_preserved(tmp_path: Path):
    eval_dir, csv_path = _seed_workspace(tmp_path)
    store = _MOD.ReviewStore(tmp_path, eval_dir, csv_path)

    # Attempt to overwrite read-only fields — must be ignored.
    res1 = store.update_sample("idb_kn_01", {
        "verdict": "match",
        "audio_played": True,
        "sha256": "TAMPERED",
        "ground_truth": "TAMPERED",
        "raw_reference_text": "TAMPERED",
        "review_notes": "Clean audio",
    })
    s1 = res1["sample"]
    assert s1["eval_status"] == "human_verified_match"
    assert s1["transcript_aligned"] == "true"
    assert s1["sha256"] == "abc123def456"
    assert s1["ground_truth"] == "ನಮಸ್ಕಾರ ಹೇಗಿದ್ದೀರಾ"
    assert s1["raw_reference_text"] == "ನಮಸ್ಕಾರ ಹೇಗಿದ್ದೀರಾ"
    assert s1["reviewed_at_utc"] != ""

    # Mismatch with separate corrected transcript and Kanglish English check.
    res2 = store.update_sample("idb_kn-en_01", {
        "verdict": "mismatch",
        "audio_played": True,
        "audible_English_confirmed": "true",
        "corrected_transcript": "but still okay ನಮಗೆ",
        "review_notes": "Missing word at end",
    })
    s2 = res2["sample"]
    assert s2["eval_status"] == "human_flagged_mismatch"
    assert s2["corrected_transcript"] == "but still okay ನಮಗೆ"
    assert s2["raw_reference_text"] == "ಬಟ್(but) ಸ್ಟಿಲ್(still) ಓಕೆ"
    assert s2["ground_truth"] == "but still ಓಕೆ"
    assert s2["audible_English_confirmed"] == "true"

    # Re-read from disk to prove atomic UTF-8-SIG persistence.
    summary = res2["summary"]
    assert summary["overall"]["reviewed"] == 2
    assert summary["overall"]["approved"] == 1
    assert summary["overall"]["incorrect"] == 1
    assert summary["overall"]["unreviewed"] == 0
    assert summary["by_language"]["kn-en"]["audible_english_confirmed"] == 1


def test_unclear_and_reset_transition(tmp_path: Path):
    eval_dir, csv_path = _seed_workspace(tmp_path)
    store = _MOD.ReviewStore(tmp_path, eval_dir, csv_path)
    r = store.update_sample("idb_kn_01", {"verdict": "unclear", "audio_played": True, "review_notes": "Noisy"})
    assert r["sample"]["eval_status"] == "human_unclear"
    assert r["summary"]["overall"]["unclear"] == 1
    # Audio played stays sticky once played.
    r2 = store.update_sample("idb_kn_01", {"verdict": "unreviewed", "audio_played": False})
    assert r2["sample"]["audio_played"] == "true"
    assert r2["sample"]["eval_status"] == "needs_human_audio_review"


def test_atomic_write_leaves_no_tmp_files(tmp_path: Path):
    eval_dir, csv_path = _seed_workspace(tmp_path)
    fieldnames, rows = _MOD.read_checklist_rows(csv_path)
    rows[0]["review_notes"] = "ಕನ್ನಡ ಪರೀಕ್ಷೆ"
    _MOD.write_checklist_atomic(csv_path, fieldnames, rows)
    leftovers = list(eval_dir.glob("*.tmp"))
    assert leftovers == []
    _, reloaded = _MOD.read_checklist_rows(csv_path)
    assert reloaded[0]["review_notes"] == "ಕನ್ನಡ ಪರೀಕ್ಷೆ"


def test_path_traversal_rejected(tmp_path: Path):
    eval_dir, csv_path = _seed_workspace(tmp_path)
    fieldnames, rows = _MOD.read_checklist_rows(csv_path)
    rows[0]["audio_path"] = "../../../Windows/win.ini"
    _MOD.write_checklist_atomic(csv_path, fieldnames, rows)
    store = _MOD.ReviewStore(tmp_path, eval_dir, csv_path)
    with pytest.raises(PermissionError):
        store.resolve_audio_file("idb_kn_01")


def test_http_server_playback_range_and_review_api(tmp_path: Path):
    eval_dir, csv_path = _seed_workspace(tmp_path)
    server = _MOD.create_server(host="127.0.0.1", port=0, repo_root=tmp_path, eval_dir=eval_dir, csv_path=csv_path)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        base = f"http://127.0.0.1:{port}"
        with urllib.request.urlopen(f"{base}/") as r:
            assert r.status == 200
            html = r.read().decode("utf-8")
            assert "NudiSetu Day 7 — Human Audio Review Station" in html
            assert "default-src 'self'" in r.headers.get("Content-Security-Policy", "")

        with urllib.request.urlopen(f"{base}/api/samples") as r:
            assert r.status == 200
            payload = json.loads(r.read().decode("utf-8"))
            assert payload["summary"]["overall"]["total"] == 2

        req_range = urllib.request.Request(f"{base}/audio/idb_kn_01", headers={"Range": "bytes=0-43"})
        with urllib.request.urlopen(req_range) as r:
            assert r.status == 206
            assert r.headers.get("Content-Type") == "audio/wav"
            assert r.headers.get("Accept-Ranges") == "bytes"
            assert len(r.read()) == 44

        bad_req = urllib.request.Request(
            f"{base}/api/review/idb_kn_01",
            data=json.dumps({"verdict": "match", "audio_played": False}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with pytest.raises(urllib.error.HTTPError) as exc:
            urllib.request.urlopen(bad_req)
        assert exc.value.code == 400

        ok_req = urllib.request.Request(
            f"{base}/api/review/idb_kn_01",
            data=json.dumps({"verdict": "match", "audio_played": True}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(ok_req) as r:
            assert r.status == 200
            res = json.loads(r.read().decode("utf-8"))
            assert res["summary"]["overall"]["approved"] == 1
    finally:
        server.shutdown()
        server.server_close()


def test_real_day7_public_manifest_remains_compatible():
    manifest_path = Path(__file__).resolve().parents[2] / "data" / "eval" / "day7_public" / "manifest.json"
    if not manifest_path.exists():
        pytest.skip("Local data/eval/day7_public/manifest.json not present")
    samples = load_eval_manifest(manifest_path)
    assert len(samples) == 20
