from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone


def utc_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


@dataclass(slots=True)
class Lead:
    source_query: str
    entity_id: int
    title: str
    username: str | None
    kind: str
    url: str | None
    participants: int | None = None
    verified: bool = False
    restricted: bool = False
    scam: bool = False
    fake: bool = False
    description: str | None = None
    score: int = 0
    reason: str = ""
    scraped_at: str = field(default_factory=utc_iso)

    @property
    def dedupe_key(self) -> str:
        if self.username:
            return f"username:{self.username.lower()}"
        return f"id:{self.entity_id}"

    def to_dict(self) -> dict[str, object]:
        return asdict(self)
