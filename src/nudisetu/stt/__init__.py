"""NudiSetu multilingual speech recognition, evaluation metrics, and provider interfaces."""

from nudisetu.stt.manifest import (
    ALLOWED_LANGUAGE_CATEGORIES,
    REQUIRED_MANIFEST_FIELDS,
    EvalManifestSample,
    load_eval_manifest,
    summarize_manifest_coverage,
)
from nudisetu.stt.metrics import (
    LanguageSummary,
    SampleMetrics,
    aggregate_by_language,
    char_error_rate,
    code_switch_latin_recall,
    real_time_factor,
    score_sample,
    word_error_rate,
)
from nudisetu.stt.normalization import (
    ScriptProfile,
    analyze_script_profile,
    extract_latin_tokens,
    has_script_mismatch,
    normalize_indic_diarbench_text,
    normalize_text,
)
from nudisetu.stt.provider import (
    AsyncSTTRunner,
    DisabledSTTProvider,
    STTError,
    STTInputValidationError,
    STTProvider,
    STTTimeoutError,
    STTUnavailableError,
    TranscriptionResult,
    validate_pcm_input,
)

__all__ = [
    "ALLOWED_LANGUAGE_CATEGORIES",
    "AsyncSTTRunner",
    "DisabledSTTProvider",
    "EvalManifestSample",
    "LanguageSummary",
    "REQUIRED_MANIFEST_FIELDS",
    "STTError",
    "STTInputValidationError",
    "STTProvider",
    "STTTimeoutError",
    "STTUnavailableError",
    "SampleMetrics",
    "ScriptProfile",
    "TranscriptionResult",
    "aggregate_by_language",
    "analyze_script_profile",
    "char_error_rate",
    "code_switch_latin_recall",
    "extract_latin_tokens",
    "has_script_mismatch",
    "load_eval_manifest",
    "normalize_indic_diarbench_text",
    "normalize_text",
    "real_time_factor",
    "score_sample",
    "summarize_manifest_coverage",
    "validate_pcm_input",
    "word_error_rate",
]
