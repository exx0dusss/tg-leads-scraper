from __future__ import annotations

from dataclasses import dataclass
from math import log10
import re

from .models import Lead


DEFAULT_POSITIVE_TERMS = (
    "ad",
    "ads",
    "advertising",
    "promo",
    "promotion",
    "sponsor",
    "sponsored",
    "partnership",
    "collab",
    "business",
    "contact",
    "admin",
    "manager",
    "email",
    "media kit",
    "placement",
    "buy ads",
)

DEFAULT_NEGATIVE_TERMS = (
    "no ads",
    "no advertising",
    "not for sale",
    "scam",
    "fake",
)


@dataclass(frozen=True, slots=True)
class ScoreConfig:
    positive_terms: tuple[str, ...] = DEFAULT_POSITIVE_TERMS
    negative_terms: tuple[str, ...] = DEFAULT_NEGATIVE_TERMS


def has_contact_signal(lead: Lead, config: ScoreConfig | None = None) -> bool:
    config = config or ScoreConfig()
    return bool(matching_terms(_lead_text(lead), config.positive_terms))


def matching_terms(text: str, terms: tuple[str, ...]) -> list[str]:
    lowered = " ".join(text.lower().split())
    matches: list[str] = []
    for term in terms:
        normalized = " ".join(term.lower().split())
        if not normalized:
            continue
        if re.search(rf"(?<!\w){re.escape(normalized)}(?!\w)", lowered):
            matches.append(term)
    return matches


def score_lead(lead: Lead, config: ScoreConfig | None = None) -> Lead:
    config = config or ScoreConfig()
    text = _lead_text(lead, include_query=True)
    entity_text = _lead_text(lead)

    score = 0
    reasons: list[str] = []

    if lead.participants:
        audience_score = min(35, int(log10(max(lead.participants, 1)) * 10))
        score += audience_score
        reasons.append(f"audience:{audience_score}")

    if lead.username:
        score += 15
        reasons.append("public_username:+15")

    query_terms = [term for term in lead.source_query.lower().split() if len(term) > 2]
    if any(term in text for term in query_terms):
        score += 10
        reasons.append("query_match:+10")

    positive_hits = matching_terms(entity_text, config.positive_terms)
    if positive_hits:
        boost = min(25, 5 * len(positive_hits))
        score += boost
        reasons.append(f"ad_contact_terms:+{boost}")

    negative_hits = matching_terms(entity_text, config.negative_terms)
    if negative_hits:
        score -= 30
        reasons.append("negative_terms:-30")

    if lead.verified:
        score += 8
        reasons.append("verified:+8")

    if lead.restricted:
        score -= 25
        reasons.append("restricted:-25")

    if lead.scam or lead.fake:
        score -= 100
        reasons.append("unsafe:-100")

    lead.score = max(0, min(100, score))
    lead.reason = ";".join(reasons)
    return lead


def _lead_text(lead: Lead, *, include_query: bool = False) -> str:
    parts = [lead.title, lead.username or "", lead.description or ""]
    if include_query:
        parts.append(lead.source_query)
    return " ".join(part.lower() for part in parts if part)
