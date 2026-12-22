"""Unit tests for STT Unicode normalization, script analysis, WER/CER/RTF, and manifest validation."""

import json
from pathlib import Path
import pytest

from nudisetu.stt.manifest import load_eval_manifest, summarize_manifest_coverage
from nudisetu.stt.metrics import (
    aggregate_by_language,
    char_error_rate,
    code_switch_latin_recall,
    real_time_factor,
    score_sample,
    word_error_rate,
)
from nudisetu.stt.normalization import (
    analyze_script_profile,
    extract_latin_tokens,
    has_script_mismatch,
    normalize_indic_diarbench_text,
    normalize_text,
)


class TestTextNormalizationAndScript:
    def test_unicode_nfc_and_kannada_preserved(self):
        kn_text = "ನಮಸ್ಕಾರ, ನನಗೆ ಲೋನ್ ಬೇಕು!"
        assert normalize_text(kn_text) == "ನಮಸ್ಕಾರ ನನಗೆ ಲೋನ್ ಬೇಕು"

    def test_english_case_and_punctuation_normalization(self):
        assert normalize_text("Hello, Good Morning! I'm calling.") == "hello good morning i'm calling"

    def test_tags_removed_and_whitespace_collapsed(self):
        assert normalize_text("  <laughter> ಹೌದು [noise]  okay!!  ") == "ಹೌದು okay"

    def test_kanglish_code_switch_preserves_both_scripts(self):
        text = "ನನಗೆ Personal Loan ಬೇಕು, monthly EMI ಎಷ್ಟು?"
        norm = normalize_text(text)
        assert norm == "ನನಗೆ personal loan ಬೇಕು monthly emi ಎಷ್ಟು"
        profile = analyze_script_profile(norm)
        assert profile.kannada_tokens == 3
        assert profile.latin_tokens == 4
        assert extract_latin_tokens(norm) == ["personal", "loan", "monthly", "emi"]

    def test_indic_diarbench_parenthetical_modes(self):
        raw = "ಬಟ್(but) ಸ್ಟಿಲ್(still) ನಾವು ಟೀಮ್(team) ಅಲ್ವಾ?"
        assert normalize_indic_diarbench_text(raw, mode="mixed") == "but still ನಾವು team ಅಲ್ವಾ"
        assert normalize_indic_diarbench_text(raw, mode="native") == "ಬಟ್ ಸ್ಟಿಲ್ ನಾವು ಟೀಮ್ ಅಲ್ವಾ"

    def test_indic_diarbench_invalid_mode_rejected(self):
        with pytest.raises(ValueError, match="Unsupported mode"):
            normalize_indic_diarbench_text("test", mode="roman")

    def test_script_mismatch_detection(self):
        # Pure transliteration from Kannada into Latin flagged as mismatch
        assert has_script_mismatch("ನಮಸ್ಕಾರ ಹೇಗಿದ್ದೀರಾ", "namaskara hegiddira") is True
        # Matching scripts not flagged
        assert has_script_mismatch("ನಮಸ್ಕಾರ ಹೇಗಿದ್ದೀರಾ", "ನಮಸ್ಕಾರ ಹೇಗಿದ್ದೀರ") is False
        # Pure English reference producing Kannada script flagged
        assert has_script_mismatch("hello morning", "ಹಲೋ ಮಾರ್ನಿಂಗ್") is True
        # Empty reference vs non-empty hypothesis flagged
        assert has_script_mismatch("", "hello") is True


class TestErrorMetricsAndAggregation:
    def test_wer_exact_and_edits(self):
        assert word_error_rate("hello world", "Hello, world!") == 0.0
        assert word_error_rate("ನನಗೆ ಲೋನ್ ಬೇಕು", "ನನಗೆ ಬೇಕು") == pytest.approx(1 / 3)
        assert word_error_rate("one two three", "one four three five") == pytest.approx(2 / 3)

    def test_cer_exact_and_kannada(self):
        assert char_error_rate("ನಮಸ್ಕಾರ", "ನಮಸ್ಕಾರ") == 0.0
        cer_val = char_error_rate("hello world", "hello word")
        assert cer_val == pytest.approx(1 / 11)

    def test_empty_reference_and_empty_hypothesis(self):
        assert word_error_rate("", "hello") is None
        assert word_error_rate("   ", "") is None
        assert char_error_rate("", "abc") is None
        assert word_error_rate("hello world", "") == 1.0
        assert char_error_rate("hello", "") == 1.0

    def test_rtf_calculation_and_validation(self):
        assert real_time_factor(250.0, 1000.0) == pytest.approx(0.25)
        assert real_time_factor(100.0, 0.0) is None
        with pytest.raises(ValueError, match="non-negative"):
            real_time_factor(-1.0, 1000.0)

    def test_code_switch_latin_recall(self):
        assert code_switch_latin_recall("ನಾನು team ಗೆ message ಮಾಡಿದೆ", "ನಾನು team ಗೆ ಮೆಸೇಜ್ ಮಾಡಿದೆ") == pytest.approx(0.5)
        assert code_switch_latin_recall("ನಮಸ್ಕಾರ", "ನಮಸ್ಕಾರ") is None

    def test_aggregate_marks_missing_category_incomplete(self):
        sample = score_sample(
            sample_id="kn_001",
            language_category="kn",
            reference="ನಮಸ್ಕಾರ ಹೇಗಿದ್ದೀರಾ",
            hypothesis="ನಮಸ್ಕಾರ ಹೇಗಿದ್ದೀರಾ",
            audio_duration_ms=2000.0,
            latency_ms=400.0,
        )
        summaries = aggregate_by_language([sample], target_per_category=10)
        assert summaries["kn"].status == "partial"
        assert summaries["kn"].corpus_wer == 0.0
        assert summaries["en-IN"].status == "incomplete"
        assert summaries["en-IN"].corpus_wer is None
        assert "Benchmark incomplete" in summaries["en-IN"].notes
        assert summaries["kn-en"].status == "incomplete"


class TestManifestValidation:
    def test_load_template_manifest_and_coverage(self):
        template_path = Path(__file__).resolve().parents[2] / "configs" / "stt_eval_manifest.template.json"
        samples = load_eval_manifest(template_path)
        assert len(samples) == 3
        cov = summarize_manifest_coverage(samples, target_per_category=10)
        assert cov["kn"]["ready_entries"] == 0
        assert cov["en-IN"]["ready_entries"] == 0
        assert cov["kn-en"]["ready_entries"] == 0

    def test_manifest_rejects_missing_fields_and_duplicates(self, tmp_path: Path):
        bad = tmp_path / "bad.json"
        bad.write_text(json.dumps({"samples": [{"sample_id": "x"}]}), encoding="utf-8")
        with pytest.raises(ValueError, match="missing required fields"):
            load_eval_manifest(bad)

        dup_entry = {
            "sample_id": "kn_001",
            "language_category": "kn",
            "ground_truth": "ನಮಸ್ಕಾರ",
            "audio_path": "a.wav",
            "sample_rate": 16000,
            "source": "test",
            "license": "CC-BY-4.0",
            "eval_status": "ready",
        }
        dup = tmp_path / "dup.json"
        dup.write_text(json.dumps({"samples": [dup_entry, dup_entry]}), encoding="utf-8")
        with pytest.raises(ValueError, match="Duplicate sample_id"):
            load_eval_manifest(dup)
