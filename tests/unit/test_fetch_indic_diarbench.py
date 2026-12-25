"""Offline unit tests for scripts/data/fetch_indic_diarbench.py helpers and manifest compatibility."""

from pathlib import Path
import importlib.util
import json
import sys

from nudisetu.stt.manifest import load_eval_manifest

_SCRIPT_PATH = Path(__file__).resolve().parents[2] / "scripts" / "data" / "fetch_indic_diarbench.py"
_SPEC = importlib.util.spec_from_file_location("fetch_indic_diarbench", _SCRIPT_PATH)
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
sys.modules["fetch_indic_diarbench"] = _MOD
_SPEC.loader.exec_module(_MOD)


def test_get_audio_url_handles_list_dict_and_str():
    assert _MOD.get_audio_url({"audio": [{"src": "https://example.com/a.wav"}]}) == "https://example.com/a.wav"
    assert _MOD.get_audio_url({"audio": {"src": "https://example.com/b.wav"}}) == "https://example.com/b.wav"
    assert _MOD.get_audio_url({"audio": "https://example.com/c.wav"}) == "https://example.com/c.wav"
    assert _MOD.get_audio_url({"audio": []}) == ""
    assert _MOD.get_audio_url({}) == ""


def test_classify_pure_kannada_and_kanglish():
    assert _MOD.classify("ವಿಧಾನಸೌಧ ನಮ್ಮ ಸ್ವಾತಂತ್ರ್ಯ ಸಂಗ್ರಾಮದ ಕಾಲದ್ದು") == "kn"
    assert _MOD.classify("ಬಟ್(but) ಸ್ಟಿಲ್(still) ನಾವು ಟೀಮ್(team) ಅಲ್ವಾ?") == "kn-en"
    assert _MOD.classify("<laughter>") is None
    assert _MOD.classify("") is None


def test_make_candidates_selects_one_per_distinct_recording_id():
    rows = [
        {
            "recording_id": "rec_01",
            "sample_id": "s_01",
            "dataset_type": "Near field",
            "annotated_transcript": [
                {"speaker_id": "SP1", "transcript": "ವಿಧಾನಸೌಧ ನಮ್ಮ ಸ್ವಾತಂತ್ರ್ಯ ಸಂಗ್ರಾಮದ ಕಾಲದ್ದು", "start_time": 0.0, "end_time": 4.0},
            ],
        },
        {
            "recording_id": "rec_01",
            "sample_id": "s_02",
            "dataset_type": "Near field",
            "annotated_transcript": [
                {"speaker_id": "SP1", "transcript": "ಸರಿ ಮುಂದಿನ ಪ್ರಶ್ನೆಗೆ ಹೋಗೋಣ ಬನ್ನಿ", "start_time": 0.0, "end_time": 6.0},
            ],
        },
        {
            "recording_id": "rec_02",
            "sample_id": "s_03",
            "dataset_type": "Far field",
            "annotated_transcript": [
                {"speaker_id": "SP2", "transcript": "ಬೆಳದಿಂಗಳ ಬಾಲೆನೂ ಪುಸ್ತಕದ ಮೇಲೆ ಆಗಿದ್ದಲ್ಲ", "start_time": 1.0, "end_time": 5.5},
            ],
        },
    ]
    cands = _MOD.make_candidates(rows)
    assert len(cands["kn"]) == 2
    assert {c["recording_id"] for c in cands["kn"]} == {"rec_01", "rec_02"}
    # Longest duration wins within rec_01
    rec01 = next(c for c in cands["kn"] if c["recording_id"] == "rec_01")
    assert rec01["sample_id"] == "s_02"


def test_build_manifest_record_compatible_with_stt_manifest_loader(tmp_path: Path):
    rec = _MOD.build_manifest_record(
        sample_id="idb_kn-en_01",
        category="kn-en",
        audio_path=Path("data/eval/day7_public/kn-en/indic_diarbench_kn-en_01.wav"),
        raw_reference_text="ಬಟ್(but) ಸ್ಟಿಲ್(still) ನಾವು ಟೀಮ್(team) ಅಲ್ವಾ?",
        sample_rate=16000,
        duration=4.25,
        speaker_id="SPEAKER_01",
        source_sample_id="kannada_001",
        recording_id="kannada_nf_001",
        dataset_type="Near field",
        start_time=1.0,
        end_time=5.25,
        dataset_revision="abc123",
    )
    assert rec["raw_reference_text"] == "ಬಟ್(but) ಸ್ಟಿಲ್(still) ನಾವು ಟೀಮ್(team) ಅಲ್ವಾ?"
    assert rec["ground_truth"] == "but still ನಾವು team ಅಲ್ವಾ?"
    assert rec["ground_truth_native"] == "ಬಟ್ ಸ್ಟಿಲ್ ನಾವು ಟೀಮ್ ಅಲ್ವಾ?"
    assert rec["human_audio_verified"] is False
    manifest_file = tmp_path / "manifest.json"
    manifest_file.write_text(json.dumps({"samples": [rec]}, ensure_ascii=False), encoding="utf-8")
    loaded = load_eval_manifest(manifest_file)
    assert len(loaded) == 1
    assert loaded[0].recording_id == "kannada_nf_001"
    assert loaded[0].language_category == "kn-en"


def test_collect_rows_halves_batch_size_on_http_422(monkeypatch):
    calls = []

    def fake_get_api_json(endpoint, params, retries=3):
        if endpoint == "splits":
            return {"splits": [{"config": "Kannada", "split": "test", "num_examples": 6}]}
        calls.append((params["offset"], params["length"]))
        if params["length"] > 3:
            raise RuntimeError("HTTP Error 422: Unprocessable Content")
        start = params["offset"]
        end = min(6, start + params["length"])
        return {
            "num_rows_total": 6,
            "rows": [{"row": {"recording_id": f"r_{i}"}} for i in range(start, end)],
        }

    monkeypatch.setattr(_MOD, "get_api_json", fake_get_api_json)
    rows, count, total = _MOD.collect_rows(initial_batch_size=6)
    assert count == 6
    assert total == 6
    assert calls == [(0, 6), (0, 3), (3, 3)]


def test_write_review_checklist_csv_defaults_unverified(tmp_path: Path):
    rec = _MOD.build_manifest_record(
        sample_id="idb_kn-en_01",
        category="kn-en",
        audio_path=Path("data/eval/day7_public/kn-en/indic_diarbench_kn-en_01.wav"),
        raw_reference_text="ಬಟ್(but) ಸ್ಟಿಲ್(still)",
        sample_rate=16000,
        duration=3.0,
        speaker_id="SPEAKER_01",
        source_sample_id="kannada_001",
        recording_id="kannada_nf_001",
        dataset_type="Near field",
        start_time=1.0,
        end_time=4.0,
        dataset_revision="92877bad8aab6e598167d91c6ee02aa8ca6ede09",
        sha256="deadbeef",
    )
    out_csv = tmp_path / "checklist.csv"
    _MOD.write_review_checklist_csv([rec], out_csv)
    text = out_csv.read_text(encoding="utf-8-sig")
    assert "audio_played" in text
    assert "needs_human_audio_review" in text
    assert "deadbeef" in text
