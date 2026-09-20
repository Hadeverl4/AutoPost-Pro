import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Dict, Iterable, List, Optional, Sequence, Tuple


TOKEN_RE = re.compile(r"[^\W_]+", re.UNICODE)

# Small, explicit stop-word set. It reduces obvious function-word noise while
# keeping the algorithm deterministic and easy to explain in the thesis.
STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in",
    "is", "it", "of", "on", "or", "that", "the", "this", "to", "with",
    "và", "là", "của", "cho", "trong", "với", "một", "các", "những", "được",
    "từ", "trên", "khi", "này", "đó", "về", "có", "không", "để", "theo",
}

ALGORITHM_NAME = "TFIDF_COSINE_CONTENT_RELEVANCE"
ALGORITHM_VERSION = "1.0"
DEFAULT_WEIGHTS = {
    "relevance": 0.70,
    "keyword_coverage": 0.20,
    "platform_compliance": 0.10,
}
INTERNAL_PLATFORM_TEXT_LIMITS = {
    "x": 280,
}


@dataclass(frozen=True)
class QualityComputation:
    relevance_score: float
    keyword_coverage: Optional[float]
    platform_compliance: float
    overall_score: float
    status: str
    details: Dict


def tokenize(text: str) -> List[str]:
    tokens = [token.casefold() for token in TOKEN_RE.findall(text or "")]
    return [token for token in tokens if len(token) > 1 and token not in STOP_WORDS]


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


def tfidf_cosine_similarity(source_text: str, generated_text: str) -> float:
    source_tokens = tokenize(source_text)
    generated_tokens = tokenize(generated_text)
    idf = inverse_document_frequency([source_tokens, generated_tokens])
    return cosine_similarity(
        tfidf_vector(source_tokens, idf),
        tfidf_vector(generated_tokens, idf),
    )


def normalize_keywords(keywords: Optional[Iterable[str]]) -> List[str]:
    normalized = []
    seen = set()
    for keyword in keywords or []:
        value = " ".join(str(keyword).casefold().split()).strip()
        if value and value not in seen:
            seen.add(value)
            normalized.append(value)
    return normalized


def keyword_coverage_score(text: str, keywords: Optional[Iterable[str]]) -> Optional[float]:
    normalized_keywords = normalize_keywords(keywords)
    if not normalized_keywords:
        return None
    normalized_text = " ".join((text or "").casefold().split())
    matched = [keyword for keyword in normalized_keywords if keyword in normalized_text]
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
        raw_string_values = (
            [child for child in value.values() if isinstance(child, str)]
            if isinstance(value, dict)
            else text_values
        )
        no_blank_strings = bool(raw_string_values) and all(
            child.strip() for child in raw_string_values
        )
        review_limit = INTERNAL_PLATFORM_TEXT_LIMITS.get(platform, 5000)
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
) -> QualityComputation:
    if not (source_text or "").strip():
        raise ValueError("Source text is required for relevance evaluation.")

    platform_texts = extract_platform_texts(body)
    relevance_by_platform = {
        platform: tfidf_cosine_similarity(source_text, text) * 100.0
        for platform, text in platform_texts.items()
        if text
    }
    relevance_score = (
        sum(relevance_by_platform.values()) / len(relevance_by_platform)
        if relevance_by_platform
        else 0.0
    )

    combined_generated_text = " ".join(platform_texts.values())
    normalized_keywords = normalize_keywords(keywords)
    keyword_score = keyword_coverage_score(combined_generated_text, normalized_keywords)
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
            "keywords": normalized_keywords,
            "effective_weights": {
                key: round(value, 4) for key, value in effective_weights.items()
            },
            "pass_threshold": pass_threshold,
            "warnings": warnings,
        },
    )
