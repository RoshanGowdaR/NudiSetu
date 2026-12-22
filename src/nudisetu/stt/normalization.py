"""Unicode-aware text normalization and script analysis for Kannada, English, and Kanglish STT evaluation."""

import re
import unicodedata
from dataclasses import dataclass

# Kannada Unicode block (U+0C80..U+0CFF)
_KANNADA_CHAR_RE = re.compile(r"[\u0C80-\u0CFF]")
_LATIN_CHAR_RE = re.compile(r"[A-Za-z]")
_DIGIT_CHAR_RE = re.compile(r"[0-9\u0CE6-\u0CEF]")
_TAG_RE = re.compile(r"<[^>]*>|\[[^\]]*\]")
# Indic DiarBench parenthetical English glosses: e.g. "ಚಾಕ್ಲೇಟ್ಸ್(chocolates)" or "8(eight)"
_DIARBENCH_PAREN_RE = re.compile(r"([^\s()]+)\(([^()]+)\)")

_JOINERS = {"\u200C", "\u200D"}


def normalize_text(text: str) -> str:
    """Normalize reference or hypothesis text for fair multilingual WER/CER scoring.

    Rules:
    - Unicode NFC normalization.
    - Strip bracketed/angle tags (e.g. <laughter>, [noise]).
    - Convert punctuation/symbols to spaces (preserving internal apostrophes in words).
    - Lowercase Latin/English characters only; preserve Kannada script untouched.
    - Never transliterate Kannada into English.
    - Collapse whitespace.
    """
    normalized = unicodedata.normalize("NFC", text or "")
    normalized = _TAG_RE.sub(" ", normalized)

    out: list[str] = []
    length = len(normalized)
    for i, ch in enumerate(normalized):
        if ch in _JOINERS:
            out.append(ch)
            continue
        category = unicodedata.category(ch)
        major = category[0]
        if ch in ("'", "\u2019") and 0 < i < length - 1:
            prev_ch = normalized[i - 1]
            next_ch = normalized[i + 1]
            if prev_ch.isalpha() and next_ch.isalpha():
                out.append("'")
                continue
        if major in ("L", "M", "N"):
            out.append(ch)
        else:
            out.append(" ")

    # Lowercase only affects cased scripts (Latin); Kannada has no case.
    collapsed = "".join(out).lower()
    return " ".join(collapsed.split())


def normalize_indic_diarbench_text(raw_text: str, mode: str = "mixed") -> str:
    """Convert Indic DiarBench inline annotations like 'ಬಟ್(but)' into clean ground truth.

    Args:
        raw_text: Raw segment transcript from sarvamai/indic-diarbench.
        mode:
            - "mixed": replace 'native(english)' with 'english' (keeps English in Latin script).
            - "native": replace 'native(english)' with 'native' (all text in Kannada script).
    """
    if mode not in ("mixed", "native"):
        raise ValueError(f"Unsupported mode {mode!r}; expected 'mixed' or 'native'.")

    cleaned = _TAG_RE.sub(" ", raw_text or "")

    def _replace(match: re.Match[str]) -> str:
        native_part = match.group(1)
        paren_part = match.group(2).strip()
        if mode == "native":
            return native_part
        # In DiarBench Kannada, parentheticals contain Romanized English or ASCII digits
        return paren_part

    converted = _DIARBENCH_PAREN_RE.sub(_replace, cleaned)
    return normalize_text(converted)


@dataclass(frozen=True)
class ScriptProfile:
    """Token-level script distribution for separating script mismatches from word errors."""

    total_tokens: int
    kannada_tokens: int
    latin_tokens: int
    digit_tokens: int
    mixed_tokens: int
    kannada_ratio: float
    latin_ratio: float


def _classify_token(token: str) -> str:
    has_kn = bool(_KANNADA_CHAR_RE.search(token))
    has_lat = bool(_LATIN_CHAR_RE.search(token))
    has_dig = bool(_DIGIT_CHAR_RE.search(token))
    if has_kn and has_lat:
        return "mixed"
    if has_kn:
        return "kannada"
    if has_lat:
        return "latin"
    if has_dig:
        return "digit"
    return "other"


def analyze_script_profile(text: str) -> ScriptProfile:
    """Compute script composition across normalized whitespace tokens."""
    norm = normalize_text(text)
    tokens = norm.split() if norm else []
    total = len(tokens)
    if total == 0:
        return ScriptProfile(
            total_tokens=0,
            kannada_tokens=0,
            latin_tokens=0,
            digit_tokens=0,
            mixed_tokens=0,
            kannada_ratio=0.0,
            latin_ratio=0.0,
        )

    kn = lat = dig = mixed = 0
    for tok in tokens:
        kind = _classify_token(tok)
        if kind == "kannada":
            kn += 1
        elif kind == "latin":
            lat += 1
        elif kind == "digit":
            dig += 1
        elif kind == "mixed":
            mixed += 1

    return ScriptProfile(
        total_tokens=total,
        kannada_tokens=kn,
        latin_tokens=lat,
        digit_tokens=dig,
        mixed_tokens=mixed,
        kannada_ratio=(kn + mixed) / total,
        latin_ratio=(lat + mixed) / total,
    )


def extract_latin_tokens(text: str) -> list[str]:
    """Return normalized ASCII/Latin words present in text (for code-switch preservation)."""
    norm = normalize_text(text)
    if not norm:
        return []
    return [tok for tok in norm.split() if _LATIN_CHAR_RE.search(tok)]


def has_script_mismatch(reference: str, hypothesis: str) -> bool:
    """Flag when hypothesis omits a major script present in reference or introduces an unexpected one."""
    ref_p = analyze_script_profile(reference)
    hyp_p = analyze_script_profile(hypothesis)
    if ref_p.total_tokens == 0:
        return hyp_p.total_tokens > 0
    if hyp_p.total_tokens == 0:
        return True
    # Reference contains Kannada but hypothesis contains zero Kannada (e.g. transliterated to Latin)
    if (ref_p.kannada_tokens + ref_p.mixed_tokens) > 0 and (hyp_p.kannada_tokens + hyp_p.mixed_tokens) == 0:
        return True
    # Reference is pure Latin/English but hypothesis contains Kannada characters
    if (ref_p.kannada_tokens + ref_p.mixed_tokens) == 0 and (hyp_p.kannada_tokens + hyp_p.mixed_tokens) > 0:
        return True
    return False
