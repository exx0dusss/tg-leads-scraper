from __future__ import annotations

from collections.abc import Iterable

from .models import Lead
from .scoring import ScoreConfig, has_contact_signal


def filter_and_dedupe(
    leads: Iterable[Lead],
    *,
    min_participants: int = 0,
    include_restricted: bool = False,
    require_contact_signal: bool = False,
    score_config: ScoreConfig | None = None,
    max_leads: int | None = None,
) -> list[Lead]:
    seen: set[str] = set()
    filtered: list[Lead] = []

    for lead in leads:
        if lead.scam or lead.fake:
            continue
        if lead.restricted and not include_restricted:
            continue
        if lead.participants is not None and lead.participants < min_participants:
            continue
        if require_contact_signal and not has_contact_signal(lead, score_config):
            continue
        if lead.dedupe_key in seen:
            continue

        seen.add(lead.dedupe_key)
        filtered.append(lead)

    sorted_leads = sorted(filtered, key=lambda item: item.score, reverse=True)
    if max_leads is None:
        return sorted_leads
    return sorted_leads[:max_leads]
