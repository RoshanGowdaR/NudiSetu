"""WER, CER, RTF, script consistency, and code-switch preservation metrics for STT evaluation."""

from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable, Optional, Sequence

from nudisetu.stt.normalization import (
    analyze_script_profile,
    extract_latin_tokens,
    has_script_mismatch,
    normalize_text,
)


def _edit_distance(seq_a: Sequence[str], seq_b: Sequence[str]) -> int:
    """Exact Levenshtein distance over sequences of words or characters."""
    len_a, len_b = len(seq_a), len(seq_b)
    if len_a == 0:
        return len_b
    if len_b == 0:
        return len_a

    prev = list(range(len_b + 1))
    curr = [0] * (len_b + 1)
    for i in range(1, len_a + 1):
        curr[0] = i
        a_item = seq_a[i - 1]
        for j in range(1, len_b + 1):
            cost = 0 if a_item == seq_b[j - 1] else 1
            curr[j] = min(
                prev[j] + 1,        # deletion
                curr[j - 1] + 1,    # insertion
                prev[j - 1] + cost, # substitution
            )
        prev, curr = curr, prev
    return prev[len_b]


def word_error_rate(reference: str, hypothesis: str) -> Optional[float]:
    """Compute normalized Word Error Rate (WER).

    Returns None when normalized reference is empty to avoid silent divide-by-zero distortion.
    """
    ref_tokens = normalize_text(reference).split()
    hyp_tokens = normalize_text(hypothesis).split()
    if not ref_tokens:
        return None
    return _edit_distance(ref_tokens, hyp_tokens) / len(ref_tokens)


def char_error_rate(reference: str, hypothesis: str) -> Optional[float]:
    """Compute normalized Character Error Rate (CER) over Unicode NFC code points.

    Returns None when normalized reference is empty.
    """
    ref_norm = normalize_text(reference)
    hyp_norm = normalize_text(hypothesis)
    if not ref_norm:
        return None
    return _edit_distance(list(ref_norm), list(hyp_norm)) / len(ref_norm)


def real_time_factor(latency_ms: float, audio_duration_ms: float) -> Optional[float]:
    """Compute Real-Time Factor (processing_time / audio_duration; lower is faster)."""
    if audio_duration_ms <= 0:
        return None
    if latency_ms < 0:
        raise ValueError("latency_ms must be non-negative")
    return latency_ms / audio_duration_ms


def code_switch_latin_recall(reference: str, hypothesis: str) -> Optional[float]:
    """Compute multiset recall of reference Latin/English tokens preserved in Latin script.

    Returns None when reference contains no Latin tokens.
    """
    ref_latin = extract_latin_tokens(reference)
    if not ref_latin:
        return None
    hyp_latin = Counter(extract_latin_tokens(hypothesis))
    matched = 0
    for token in ref_latin:
        if hyp_latin[token] > 0:
            matched += 1
            hyp_latin[token] -= 1
    return matched / len(ref_latin)


@dataclass(frozen=True)
class SampleMetrics:
    """Evaluation outcome for a single utterance/candidate pair."""

    sample_id: str
    language_category: str
    audio_duration_ms: float
    latency_ms: float
    ref_word_count: int
    ref_char_count: int
    word_errors: int
    char_errors: int
    wer: Optional[float]
    cer: Optional[float]
    rtf: Optional[float]
    script_mismatch: bool
    ref_kannada_ratio: float
    hyp_kannada_ratio: float
    ref_latin_tokens: int
    hyp_latin_tokens_matched: int
    code_switch_recall: Optional[float]


def score_sample(
    sample_id: str,
    language_category: str,
    reference: str,
    hypothesis: str,
    audio_duration_ms: float,
    latency_ms: float,
) -> SampleMetrics:
    """Compute all Day 7 STT evaluation metrics for a single prediction."""
    ref_norm = normalize_text(reference)
    hyp_norm = normalize_text(hypothesis)
    ref_words = ref_norm.split()
    hyp_words = hyp_norm.split()

    w_err = _edit_distance(ref_words, hyp_words)
    c_err = _edit_distance(list(ref_norm), list(hyp_norm))

    wer = (w_err / len(ref_words)) if ref_words else None
    cer = (c_err / len(ref_norm)) if ref_norm else None
    rtf = real_time_factor(latency_ms, audio_duration_ms)

    ref_script = analyze_script_profile(ref_norm)
    hyp_script = analyze_script_profile(hyp_norm)

    ref_lat = extract_latin_tokens(ref_norm)
    hyp_lat_counter = Counter(extract_latin_tokens(hyp_norm))
    lat_matched = 0
    for tok in ref_lat:
        if hyp_lat_counter[tok] > 0:
            lat_matched += 1
            hyp_lat_counter[tok] -= 1
    cs_recall = (lat_matched / len(ref_lat)) if ref_lat else None

    return SampleMetrics(
        sample_id=sample_id,
        language_category=language_category,
        audio_duration_ms=audio_duration_ms,
        latency_ms=latency_ms,
        ref_word_count=len(ref_words),
        ref_char_count=len(ref_norm),
        word_errors=w_err,
        char_errors=c_err,
        wer=wer,
        cer=cer,
        rtf=rtf,
        script_mismatch=has_script_mismatch(ref_norm, hyp_norm),
        ref_kannada_ratio=ref_script.kannada_ratio,
        hyp_kannada_ratio=hyp_script.kannada_ratio,
        ref_latin_tokens=len(ref_lat),
        hyp_latin_tokens_matched=lat_matched,
        code_switch_recall=cs_recall,
    )


@dataclass(frozen=True)
class LanguageSummary:
    """Corpus-weighted aggregate metrics for one language category."""

    language_category: str
    sample_count: int
    total_audio_duration_ms: float
    total_latency_ms: float
    corpus_wer: Optional[float]
    corpus_cer: Optional[float]
    mean_rtf: Optional[float]
    script_mismatch_count: int
    code_switch_latin_recall: Optional[float]
    status: str = "evaluated"
    notes: str = ""
    sample_ids: tuple[str, ...] = field(default_factory=tuple)


def aggregate_by_language(
    results: Iterable[SampleMetrics],
    required_categories: Sequence[str] = ("kn", "en-IN", "kn-en"),
    target_per_category: int = 10,
) -> dict[str, LanguageSummary]:
    """Aggregate per-sample metrics per language category without hiding missing categories."""
    grouped: dict[str, list[SampleMetrics]] = {cat: [] for cat in required_categories}
    for item in results:
        grouped.setdefault(item.language_category, []).append(item)

    summaries: dict[str, LanguageSummary] = {}
    for cat, items in grouped.items():
        if not items:
            summaries[cat] = LanguageSummary(
                language_category=cat,
                sample_count=0,
                total_audio_duration_ms=0.0,
                total_latency_ms=0.0,
                corpus_wer=None,
                corpus_cer=None,
                mean_rtf=None,
                script_mismatch_count=0,
                code_switch_latin_recall=None,
                status="incomplete",
                notes="Benchmark incomplete — additional human-verified samples required.",
            )
            continue

        total_words = sum(i.ref_word_count for i in items)
        total_chars = sum(i.ref_char_count for i in items)
        total_w_err = sum(i.word_errors for i in items)
        total_c_err = sum(i.char_errors for i in items)
        total_dur = sum(i.audio_duration_ms for i in items)
        total_lat = sum(i.latency_ms for i in items)
        mismatches = sum(1 for i in items if i.script_mismatch)
        total_ref_latin = sum(i.ref_latin_tokens for i in items)
        total_matched_latin = sum(i.hyp_latin_tokens_matched for i in items)

        status = "evaluated" if len(items) >= target_per_category else "partial"
        notes = (
            ""
            if status == "evaluated"
            else f"Benchmark incomplete — {len(items)}/{target_per_category} human-verified samples evaluated."
        )
        summaries[cat] = LanguageSummary(
            language_category=cat,
            sample_count=len(items),
            total_audio_duration_ms=total_dur,
            total_latency_ms=total_lat,
            corpus_wer=(total_w_err / total_words) if total_words > 0 else None,
            corpus_cer=(total_c_err / total_chars) if total_chars > 0 else None,
            mean_rtf=(total_lat / total_dur) if total_dur > 0 else None,
            script_mismatch_count=mismatches,
            code_switch_latin_recall=(
                total_matched_latin / total_ref_latin if total_ref_latin > 0 else None
            ),
            status=status,
            notes=notes,
            sample_ids=tuple(i.sample_id for i in items),
        )
    return summaries
