from __future__ import annotations

import csv
import json
from pathlib import Path

from .models import Lead


CSV_COLUMNS = (
    "source_query",
    "kind",
    "title",
    "username",
    "url",
    "participants",
    "verified",
    "restricted",
    "score",
    "reason",
    "description",
    "scraped_at",
    "entity_id",
)


def write_csv(leads: list[Lead], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for lead in leads:
            row = lead.to_dict()
            writer.writerow({column: row.get(column) for column in CSV_COLUMNS})


def write_json(leads: list[Lead], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump([lead.to_dict() for lead in leads], handle, ensure_ascii=False, indent=2)
