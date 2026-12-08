"""
Normalized transcript + span map from original display tokens →
normalized token index ranges.

Port of packages/viet-normalizer/src/normalize-with-map.ts.
Used so TTS/forced-align speak normalized text while karaoke shows original words.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Callable, List, Optional, TypedDict


NormalizeFn = Callable[[str], str]

GLUED_UNIT = re.compile(
    r'^(?:\d{1,3}(?:[.,]\d{3})+|\d+)(?:[.,]\d+)?'
    r'(?:đ|dong|vnd|usd|\$)?'
    r'(?:\/?(?:m²|m2|m³|m3|km²|km2|cm²|cm2|tháng|thang|năm|nam|ngày|ngay|giờ|gio|h|kg|km|m|cm|mm))?$',
    re.IGNORECASE,
)
BEDROOM_ABBREV = re.compile(r'^\d+\s*p\.?\s*n\.?$', re.IGNORECASE)
DASH = re.compile(r'^[-–—]$')
PN_JOIN = re.compile(r'^p\.?\s*n\.?$', re.IGNORECASE)


@dataclass
class NormalizedSegment:
    """Original display token → inclusive/exclusive span into normalized tokens."""

    original: str
    normalized_start: int
    normalized_end: int


class NormalizeWithMapResult(TypedDict):
    normalized_transcript: str
    original_tokens: List[str]
    normalized_tokens: List[str]
    normalized_segments: List[NormalizedSegment]


class TimedWord(TypedDict):
    word: str
    start_time: float
    end_time: float


def tokenize_original(text: str) -> List[str]:
    """Smart tokenizer for karaoke / span mapping.

    Keeps money/area rates and pn abbrevs as single tokens; splits on whitespace otherwise.
    Joins ``2`` + ``pn`` / ``p.n`` when split by space.
    """
    trimmed = re.sub(r'\s+', ' ', unicodedata.normalize('NFC', text)).strip()
    if not trimmed:
        return []

    rough = [t for t in trimmed.split(' ') if t]
    out: List[str] = []
    i = 0
    while i < len(rough):
        t = rough[i]
        if (
            re.fullmatch(r'\d+', t)
            and i + 1 < len(rough)
            and PN_JOIN.fullmatch(rough[i + 1])
        ):
            out.append(f'{t}{rough[i + 1]}')
            i += 2
            continue
        out.append(t)
        i += 1
    return out


def _split_normalized_words(text: str) -> List[str]:
    return [t for t in re.sub(r'\s+', ' ', text).strip().split(' ') if t]


def _take_normalized_range(
    normalized_tokens: List[str],
    cursor: int,
    expected: List[str],
) -> Optional[tuple]:
    if len(expected) == 0:
        return cursor, cursor, cursor
    if cursor + len(expected) > len(normalized_tokens):
        return None
    for k, exp in enumerate(expected):
        if normalized_tokens[cursor + k] != exp:
            return None
    end = cursor + len(expected)
    return cursor, end, end


def _force_consume_one(normalized_tokens: List[str], cursor: int) -> tuple:
    if cursor >= len(normalized_tokens):
        return cursor, cursor, cursor
    return cursor, cursor + 1, cursor + 1


def normalize_with_map(
    original: str,
    normalize: NormalizeFn,
) -> NormalizeWithMapResult:
    """Build normalized transcript + segments.

    ``normalize`` should use production TTS flags
    (preprocess on, transliteration off, code spelling off).
    """
    original_tokens = tokenize_original(original)
    normalized_transcript = re.sub(r'\s+', ' ', normalize(original)).strip()
    normalized_tokens = _split_normalized_words(normalized_transcript)

    if not original_tokens:
        return {
            'normalized_transcript': normalized_transcript,
            'original_tokens': original_tokens,
            'normalized_tokens': normalized_tokens,
            'normalized_segments': [],
        }

    normalized_segments: List[NormalizedSegment] = []
    cursor = 0
    i = 0

    while i < len(original_tokens):
        a = original_tokens[i]
        b = original_tokens[i + 1] if i + 1 < len(original_tokens) else None
        c = original_tokens[i + 2] if i + 2 < len(original_tokens) else None

        # Number range + unit: 98 - 104m²
        if (
            b
            and c
            and re.fullmatch(r'\d+', a)
            and DASH.fullmatch(b)
            and (GLUED_UNIT.fullmatch(c) or re.match(r'\d', c))
        ):
            chunk = f'{a} {b} {c}'
            expected = _split_normalized_words(normalize(chunk))
            span = _take_normalized_range(normalized_tokens, cursor, expected)
            if span is None:
                left = _split_normalized_words(normalize(a))
                mid = ['đến']
                right = _split_normalized_words(normalize(c))
                left_span = (
                    _take_normalized_range(normalized_tokens, cursor, left)
                    or _force_consume_one(normalized_tokens, cursor)
                )
                normalized_segments.append(
                    NormalizedSegment(a, left_span[0], left_span[1])
                )
                cursor = left_span[2]
                mid_span = (
                    _take_normalized_range(normalized_tokens, cursor, mid)
                    or _force_consume_one(normalized_tokens, cursor)
                )
                normalized_segments.append(
                    NormalizedSegment(b, mid_span[0], mid_span[1])
                )
                cursor = mid_span[2]
                right_span = (
                    _take_normalized_range(normalized_tokens, cursor, right)
                    or _force_consume_one(normalized_tokens, cursor)
                )
                normalized_segments.append(
                    NormalizedSegment(c, right_span[0], right_span[1])
                )
                cursor = right_span[2]
            else:
                start, end, nxt = span
                left = _split_normalized_words(normalize(a))
                mid_idx = expected.index('đến') if 'đến' in expected else -1
                if mid_idx > 0 and len(left) == mid_idx:
                    normalized_segments.append(
                        NormalizedSegment(a, start, start + mid_idx)
                    )
                    normalized_segments.append(
                        NormalizedSegment(b, start + mid_idx, start + mid_idx + 1)
                    )
                    normalized_segments.append(
                        NormalizedSegment(c, start + mid_idx + 1, end)
                    )
                else:
                    n = 3
                    length = end - start
                    for k in range(n):
                        s = start + (k * length) // n
                        e = start + ((k + 1) * length) // n
                        normalized_segments.append(
                            NormalizedSegment(
                                original_tokens[i + k], s, max(s, e)
                            )
                        )
                cursor = nxt
            i += 3
            continue

        # Single token (including glued units / 2pn)
        expected = _split_normalized_words(normalize(a))
        span = _take_normalized_range(normalized_tokens, cursor, expected)
        if span is None:
            span = _take_normalized_range(
                normalized_tokens, cursor, [a.lower()]
            )
        if span is None:
            span = _force_consume_one(normalized_tokens, cursor)
        start, end, nxt = span
        normalized_segments.append(
            NormalizedSegment(a, start, max(start, end))
        )
        cursor = nxt
        i += 1

    if normalized_segments and cursor < len(normalized_tokens):
        last = normalized_segments[-1]
        normalized_segments[-1] = NormalizedSegment(
            last.original, last.normalized_start, len(normalized_tokens)
        )

    return {
        'normalized_transcript': normalized_transcript,
        'original_tokens': original_tokens,
        'normalized_tokens': normalized_tokens,
        'normalized_segments': normalized_segments,
    }


def _segment_span(seg: NormalizedSegment | dict) -> tuple[str, int, int]:
    """Read original + [start, end) from a dataclass or camelCase/snake_case dict."""
    if isinstance(seg, dict):
        original = str(seg.get("original") or "")
        start = seg.get("normalized_start", seg.get("normalizedStart", 0))
        end = seg.get("normalized_end", seg.get("normalizedEnd", start))
    else:
        original = str(getattr(seg, "original", "") or "")
        start = getattr(seg, "normalized_start", getattr(seg, "normalizedStart", 0))
        end = getattr(seg, "normalized_end", getattr(seg, "normalizedEnd", start))
    return original, int(start or 0), int(end if end is not None else start or 0)


def _word_times(word: dict) -> tuple[float, float]:
    start = word.get("start_time", word.get("startTime", 0.0))
    end = word.get("end_time", word.get("endTime", 0.0))
    return float(start or 0.0), float(end or 0.0)


def _timed_word(original: str, start: float, end: float, *, camel: bool) -> dict:
    if camel:
        return {"word": original, "startTime": start, "endTime": end}
    return {"word": original, "start_time": start, "end_time": end}


def map_normalized_captions_to_original(
    normalized_captions: List[TimedWord],
    segments: List[NormalizedSegment],
) -> List[TimedWord]:
    """Map forced-align normalized word timings onto original karaoke words.

    Accepts TimedWord keys as snake_case (start_time/end_time) or camelCase
    (startTime/endTime), and NormalizedSegment as a dataclass or dict with
    either casing. Output key style matches the first input caption.
    """
    if not segments:
        return []

    use_camel = bool(
        normalized_captions
        and isinstance(normalized_captions[0], dict)
        and ("startTime" in normalized_captions[0] or "endTime" in normalized_captions[0])
    )

    if not normalized_captions:
        return [
            _timed_word(original, 0.0, 0.0, camel=use_camel)
            for original, _, _ in (_segment_span(s) for s in segments)
        ]

    out: List[TimedWord] = []
    for seg in segments:
        original, lo, hi = _segment_span(seg)
        hi = max(lo, hi)
        slice_ = normalized_captions[lo:hi]
        if not slice_:
            idx = min(lo, len(normalized_captions) - 1)
            start, end = _word_times(normalized_captions[idx])
        else:
            start, _ = _word_times(slice_[0])
            _, end = _word_times(slice_[-1])
        out.append(_timed_word(original, start, end, camel=use_camel))
    return out


# Alias matching TS export name for drop-in familiarity.
map_tn_captions_to_original = map_normalized_captions_to_original


def is_glued_original_token(token: str) -> bool:
    """True if token looks like a glued RE/unit form."""
    return bool(
        GLUED_UNIT.fullmatch(token)
        or BEDROOM_ABBREV.fullmatch(re.sub(r'\s+', '', token))
    )
