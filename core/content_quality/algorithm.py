import math
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)
# Punctuation (and the # of a hashtag) ends a phrase: a bigram never spans it.
PHRASE_BREAK_RE = re.compile(r"[^\w\s]+", re.UNICODE)
# IDF from the user's script library once it holds this many scripts; below it, the
# script/output pair is the only "corpus" (version 1.2 behaviour).
MIN_CORPUS_DOCUMENTS = 5
# Output that reuses this share of the script's word pairs, with at least this many
# pairs, counts as copied from the script.
COPY_OVERLAP = 0.90
COPY_MIN_PAIRS = 8

# Small, explicit stop-word set. It reduces obvious function-word noise while
# keeping the algorithm deterministic and easy to explain in the thesis.
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
    "is", "it", "of", "on", "or", "that", "the", "this", "to", "with",
    "và", "là", "của", "cho", "trong", "với", "một", "các", "những", "được",
    "từ", "trên", "khi", "này", "đó", "về", "có", "không", "để", "theo",
}

ALGORITHM_NAME = "TFIDF_COSINE_CONTENT_RELEVANCE"
ALGORITHM_VERSION = "1.3"
SCORE_BANDS = {"poor_below": 50, "good_from": 75}
DEFAULT_WEIGHTS = {
    "relevance": 0.70,
    "keyword_coverage": 0.20,
    "platform_compliance": 0.10,
}
# Per-field character limits used by the length check. Facebook uses the Reel description
# limit the app publishes with (longer text is cut at 2200). Other keys keep 5000.
INTERNAL_PLATFORM_TEXT_LIMITS = {
    "youtube": {"title": 100, "description": 5000},
    "tiktok": {"description": 2200},
    "facebook": {"description": 2200},
    "instagram": {"description": 2200},
    "x": {"description": 280},
    "threads": {"description": 500},
}
DEFAULT_TEXT_LIMIT = 5000
# Fields a post must fill on each known platform. Other keys (for example the empty
# title that non-YouTube platforms carry in the content model) are not required.
REQUIRED_FIELDS = {"youtube": ("title", "description")}
DEFAULT_REQUIRED_FIELDS = ("description",)


@dataclass(frozen=True)
class QualityComputation:
    relevance_score: float
    keyword_coverage: Optional[float]
    platform_compliance: float
    overall_score: float
    status: str
    details: Dict


def normalize_text(text) -> str:
    """NFC + casefold + single spaces, so composed and decomposed Vietnamese compare equal."""
    return " ".join(unicodedata.normalize("NFC", str(text or "")).casefold().split())


def tokenize(text: str) -> List[str]:
    tokens = TOKEN_RE.findall(normalize_text(text))
    return [token for token in tokens if len(token) > 1 and token not in STOP_WORDS]


def _phrases(text) -> List[List[str]]:
    return [TOKEN_RE.findall(part) for part in PHRASE_BREAK_RE.split(normalize_text(text))]


def terms(text: str) -> List[str]:
    """Features for TF-IDF: single syllables plus adjacent syllable pairs.

    Vietnamese words are often two syllables ("nồi chiên"), so a pair keeps meaning a
    single syllable loses. A pair is kept unless both syllables are stop words.
    """
    result = []
    for tokens in _phrases(text):
        result.extend(token for token in tokens if len(token) > 1 and token not in STOP_WORDS)
        result.extend(f"{left} {right}" for left, right in zip(tokens, tokens[1:])
                      if not (left in STOP_WORDS and right in STOP_WORDS))
    return result


class Corpus:
    """Document frequencies of a script library, built once and reused for every score."""

    def __init__(self, texts: Iterable[str]):
        self.texts = set()
        self.df = Counter()
        for text in texts:
            key = normalize_text(text)
            if key and key not in self.texts:
                self.texts.add(key)
                self.df.update(set(terms(text)))
        self.size = len(self.texts)


def term_frequency(tokens: Sequence[str]) -> Dict[str, float]:
    if not tokens:
        return {}
    counts = Counter(tokens)
    total = float(len(tokens))
    return {term: count / total for term, count in counts.items()}


def inverse_document_frequency(documents: Sequence[Sequence[str]]) -> Dict[str, float]:
    document_count = len(documents)
    if document_count == 0:
        return {}
    vocabulary = set()
    document_sets = []
    for document in documents:
        terms = set(document)
        vocabulary.update(terms)
        document_sets.append(terms)

    return {
        term: math.log((1.0 + document_count) / (1.0 + sum(term in doc for doc in document_sets))) + 1.0
        for term in vocabulary
    }


def tfidf_vector(tokens: Sequence[str], idf: Dict[str, float]) -> Dict[str, float]:
    tf = term_frequency(tokens)
    return {term: value * idf.get(term, 0.0) for term, value in tf.items()}


def cosine_similarity(left: Dict[str, float], right: Dict[str, float]) -> float:
    if not left or not right:
        return 0.0
    common = set(left).intersection(right)
    dot = sum(left[term] * right[term] for term in common)
    left_norm = math.sqrt(sum(value * value for value in left.values()))
    right_norm = math.sqrt(sum(value * value for value in right.values()))
    if left_norm == 0.0 or right_norm == 0.0:
        return 0.0
    return max(0.0, min(1.0, dot / (left_norm * right_norm)))


def corpus_idf(corpus: "Corpus", source_terms: Sequence[str], source_text: str, extra_terms: Iterable[str]) -> Dict[str, float]:
    """Smoothed IDF over the library plus the source script (if it is not stored yet)."""
    source_new = normalize_text(source_text) not in corpus.texts
    documents = corpus.size + (1 if source_new else 0)
    source_set = set(source_terms)
    vocabulary = source_set.union(extra_terms)
    return {
        term: math.log((1.0 + documents) / (1.0 + corpus.df[term] + (1 if source_new and term in source_set else 0))) + 1.0
        for term in vocabulary
    }


def tfidf_cosine_similarity(source_text: str, generated_text: str, corpus: Optional["Corpus"] = None) -> float:
    source_terms = terms(source_text)
    generated_terms = terms(generated_text)
    if corpus is not None and corpus.size + 1 >= MIN_CORPUS_DOCUMENTS:
        idf = corpus_idf(corpus, source_terms, source_text, generated_terms)
    else:
        idf = inverse_document_frequency([source_terms, generated_terms])
    return cosine_similarity(
        tfidf_vector(source_terms, idf),
        tfidf_vector(generated_terms, idf),
    )


def script_overlap(source_text: str, generated_text: str) -> Optional[float]:
    """Share of the output's word pairs (stop words included) that also appear in the script."""
    pairs = lambda text: {f"{a} {b}" for tokens in _phrases(text) for a, b in zip(tokens, tokens[1:])}
    generated = pairs(generated_text)
    if len(generated) < COPY_MIN_PAIRS:
        return None
    return len(generated & pairs(source_text)) / len(generated)


def normalize_keywords(keywords: Optional[Iterable[str]]) -> List[str]:
    normalized = []
    seen = set()
    for keyword in keywords or []:
        value = normalize_text(keyword)
        if value and value not in seen:
            seen.add(value)
            normalized.append(value)
    return normalized


def keyword_coverage_score(text: str, keywords: Optional[Iterable[str]]) -> Optional[float]:
    normalized_keywords = normalize_keywords(keywords)
    if not normalized_keywords:
        return None
    normalized_text = normalize_text(text)
    # Whole words only: the keyword "ai" must not match inside "mai".
    matched = [keyword for keyword in normalized_keywords
               if re.search(r"(?<!\w)" + re.escape(keyword) + r"(?!\w)", normalized_text)]
    return (len(matched) / len(normalized_keywords)) * 100.0


def _collect_text_values(value) -> List[str]:
    if isinstance(value, str):
        stripped = value.strip()
        return [stripped] if stripped else []
    if isinstance(value, dict):
        collected = []
        for child in value.values():
            collected.extend(_collect_text_values(child))
        return collected
    if isinstance(value, (list, tuple, set)):
        collected = []
        for child in value:
            collected.extend(_collect_text_values(child))
        return collected
    return []


def extract_platform_texts(body: Dict) -> Dict[str, str]:
    if not isinstance(body, dict):
        return {"general": ""}
    nested = {
        str(key): " ".join(_collect_text_values(value)).strip()
        for key, value in body.items()
        if isinstance(value, dict)
    }
    nested = {key: value for key, value in nested.items() if value}
    if nested:
        return nested
    return {"general": " ".join(_collect_text_values(body)).strip()}


def platform_compliance_score(body: Dict) -> Tuple[float, Dict]:
    nested_platforms = {
        str(key): value
        for key, value in (body or {}).items()
        if isinstance(value, dict)
    }
    platform_values = nested_platforms or {"general": body or {}}
    results = {}
    scores = []
    for platform, value in platform_values.items():
        text_values = _collect_text_values(value)
        text = " ".join(text_values).strip()
        has_text = bool(text.strip())
        known = platform in INTERNAL_PLATFORM_TEXT_LIMITS
        if known and isinstance(value, dict):
            required = REQUIRED_FIELDS.get(platform, DEFAULT_REQUIRED_FIELDS)
            no_blank_strings = all(str(value.get(field) or "").strip() for field in required)
            limits = INTERNAL_PLATFORM_TEXT_LIMITS[platform]
            lengths = {field: len(unicodedata.normalize("NFC", str(value.get(field) or "")).strip()) for field in limits}
            within_review_limit = has_text and all(lengths[field] <= limit for field, limit in limits.items())
            review_limit = dict(limits)
        else:
            raw_string_values = (
                [child for child in value.values() if isinstance(child, str)]
                if isinstance(value, dict)
                else text_values
            )
            no_blank_strings = bool(raw_string_values) and all(
                child.strip() for child in raw_string_values
            )
            review_limit = DEFAULT_TEXT_LIMIT
            within_review_limit = has_text and len(text) <= review_limit
        score = 0.0
        if has_text:
            score = (
                50.0
                + (25.0 if no_blank_strings else 0.0)
                + (25.0 if within_review_limit else 0.0)
            )
        scores.append(score)
        results[platform] = {
            "score": round(score, 2),
            "text_length": len(text),
            "has_text": has_text,
            "rules": {
                "has_content": {"points": 50, "passed": has_text},
                "non_empty_fields": {"points": 25, "passed": no_blank_strings},
                "within_length_limit": {"points": 25, "passed": within_review_limit},
            },
            "internal_review_limit": review_limit,
            "within_internal_review_limit": within_review_limit,
        }
    if not scores:
        return 0.0, {}
    return sum(scores) / len(scores), results


def weighted_overall(
    relevance_score: float,
    keyword_score: Optional[float],
    platform_score: float,
) -> Tuple[float, Dict[str, float]]:
    raw = {
        "relevance": relevance_score,
        "keyword_coverage": keyword_score,
        "platform_compliance": platform_score,
    }
    active_weights = {
        name: weight
        for name, weight in DEFAULT_WEIGHTS.items()
        if raw[name] is not None
    }
    total_weight = sum(active_weights.values()) or 1.0
    effective_weights = {
        name: weight / total_weight for name, weight in active_weights.items()
    }
    overall = sum(raw[name] * effective_weights[name] for name in effective_weights)
    return overall, effective_weights


def evaluate_quality(
    source_text: str,
    body: Dict,
    keywords: Optional[Iterable[str]] = None,
    pass_threshold: float = 60.0,
    corpus: Optional[Corpus] = None,
) -> QualityComputation:
    if not (source_text or "").strip():
        raise ValueError("Source text is required for relevance evaluation.")

    platform_texts = extract_platform_texts(body)
    relevance_by_platform = {
        platform: tfidf_cosine_similarity(source_text, text, corpus) * 100.0
        for platform, text in platform_texts.items()
        if text
    }
    overlap_by_platform = {platform: script_overlap(source_text, text) for platform, text in platform_texts.items() if text}
    copied_platforms = sorted(platform for platform, value in overlap_by_platform.items()
                              if value is not None and value >= COPY_OVERLAP)
    library_idf = corpus is not None and corpus.size + 1 >= MIN_CORPUS_DOCUMENTS
    relevance_score = (
        sum(relevance_by_platform.values()) / len(relevance_by_platform)
        if relevance_by_platform
        else 0.0
    )

    normalized_keywords = normalize_keywords(keywords)
    keyword_by_platform = {
        platform: keyword_coverage_score(text, normalized_keywords)
        for platform, text in platform_texts.items()
    }
    keyword_score = (
        sum(value for value in keyword_by_platform.values() if value is not None) / len(keyword_by_platform)
        if normalized_keywords and keyword_by_platform else None
    )
    platform_score, platform_details = platform_compliance_score(body)
    overall_score, effective_weights = weighted_overall(
        relevance_score,
        keyword_score,
        platform_score,
    )

    warnings = []
    if relevance_score < 50.0:
        warnings.append("LOW_RELEVANCE")
    if keyword_score is not None and keyword_score < 60.0:
        warnings.append("LOW_KEYWORD_COVERAGE")
    if platform_score < 75.0:
        warnings.append("PLATFORM_REVIEW_NEEDED")
    if copied_platforms:
        warnings.append("COPIED_FROM_SCRIPT")

    return QualityComputation(
        relevance_score=round(relevance_score, 2),
        keyword_coverage=(round(keyword_score, 2) if keyword_score is not None else None),
        platform_compliance=round(platform_score, 2),
        overall_score=round(overall_score, 2),
        status="PASS" if overall_score >= pass_threshold else "NEEDS_REVIEW",
        details={
            "algorithm": ALGORITHM_NAME,
            "algorithm_version": ALGORITHM_VERSION,
            "relevance_by_platform": {
                key: round(value, 2) for key, value in relevance_by_platform.items()
            },
            "platforms": platform_details,
            "copied_platforms": copied_platforms,
            "script_overlap_by_platform": {
                key: (round(value * 100.0, 1) if value is not None else None) for key, value in overlap_by_platform.items()
            },
            "idf_source": {
                "mode": "library" if library_idf else "pair",
                "documents": (corpus.size + (0 if normalize_text(source_text) in corpus.texts else 1)) if library_idf else 2,
            },
            "keywords": normalized_keywords,
            "keyword_coverage_by_platform": {
                key: (round(value, 2) if value is not None else None)
                for key, value in keyword_by_platform.items()
            },
            "effective_weights": {
                key: round(value, 4) for key, value in effective_weights.items()
            },
            "score_bands": SCORE_BANDS,
            "methodology": {
                "relevance": "TF-IDF cosine similarity of source script to each non-empty platform text; features are syllables plus adjacent syllable pairs (NFC, stop words removed); IDF from the user's script library when it has at least 5 scripts, otherwise from the script/output pair; average × 100",
                "copy_check": "Warning COPIED_FROM_SCRIPT when at least 90% of a platform text's word pairs (at least 8) appear in the script; the score is unchanged, approval needs confirmation",
                "keyword_coverage": "Unweighted average over platforms of number of supplied keyword phrases found as whole words (NFC, case-insensitive) / number supplied × 100; null if none supplied",
                "platform_compliance": "Internal checklist per platform: content 50, required fields filled 25 (YouTube title and description, others description), every field within its character limit 25; equal average across platforms",
                "overall": "70% relevance, 20% keyword coverage, 10% platform checklist; renormalize weights if keywords absent",
                "disclaimer": "Heuristic content-review indicators, not a platform SEO ranking or predictive performance score",
            },
            "pass_threshold": pass_threshold,
            "warnings": warnings,
        },
    )
