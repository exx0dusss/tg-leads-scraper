from __future__ import annotations

import asyncio
from dataclasses import dataclass
from typing import Any

from .models import Lead


@dataclass(frozen=True, slots=True)
class TelegramSettings:
    api_id: int
    api_hash: str
    phone: str | None = None
    session: str = "tg_leads"
    delay: float = 3.0
    detail_delay: float = 1.0
    fetch_about: bool = True
    max_about_lookups: int = 40


class TelegramLeadScraper:
    def __init__(self, settings: TelegramSettings) -> None:
        self.settings = settings
        self._client: Any | None = None
        self._about_lookups = 0

    async def __aenter__(self) -> "TelegramLeadScraper":
        try:
            from telethon import TelegramClient
        except ImportError as exc:
            raise RuntimeError("Telethon missing. Run: pip install -e .") from exc

        self._client = TelegramClient(
            self.settings.session,
            self.settings.api_id,
            self.settings.api_hash,
            flood_sleep_threshold=60,
            receive_updates=False,
        )
        await self._client.start(phone=self.settings.phone)
        return self

    async def __aexit__(self, *_args: object) -> None:
        if self._client is not None:
            await self._client.disconnect()

    async def discover(self, keywords: list[str], limit_per_keyword: int) -> list[Lead]:
        if self._client is None:
            raise RuntimeError("Scraper not started")

        discovered: list[Lead] = []
        for keyword in keywords:
            discovered.extend(await self._search_keyword(keyword, limit_per_keyword))
            if self.settings.delay:
                await asyncio.sleep(self.settings.delay)
        return discovered

    async def _search_keyword(self, keyword: str, limit: int) -> list[Lead]:
        from telethon import functions

        assert self._client is not None

        result = await self._client(functions.contacts.SearchRequest(q=keyword, limit=limit))
        leads: list[Lead] = []
        for entity in getattr(result, "chats", []):
            lead = await self._lead_from_entity(entity, keyword)
            if lead is not None:
                leads.append(lead)
        return leads

    async def _lead_from_entity(self, entity: Any, source_query: str) -> Lead | None:
        username = getattr(entity, "username", None)
        if not username:
            return None

        kind = _entity_kind(entity)
        if kind not in {"channel", "group", "chat"}:
            return None

        about: str | None = None
        participants = getattr(entity, "participants_count", None)
        if self.settings.fetch_about and self._about_lookups < self.settings.max_about_lookups:
            self._about_lookups += 1
            about, participants = await self._fetch_public_details(entity, participants)

        return Lead(
            source_query=source_query,
            entity_id=int(getattr(entity, "id")),
            title=getattr(entity, "title", "") or "",
            username=username,
            kind=kind,
            url=f"https://t.me/{username}",
            participants=participants,
            verified=bool(getattr(entity, "verified", False)),
            restricted=bool(getattr(entity, "restricted", False)),
            scam=bool(getattr(entity, "scam", False)),
            fake=bool(getattr(entity, "fake", False)),
            description=about,
        )

    async def _fetch_public_details(
        self,
        entity: Any,
        fallback_participants: int | None,
    ) -> tuple[str | None, int | None]:
        from telethon import functions, types
        from telethon.errors import FloodWaitError, RPCError

        assert self._client is not None

        try:
            if self.settings.detail_delay:
                await asyncio.sleep(self.settings.detail_delay)
            if isinstance(entity, types.Channel):
                full = await self._client(functions.channels.GetFullChannelRequest(entity))
            elif isinstance(entity, types.Chat):
                full = await self._client(functions.messages.GetFullChatRequest(entity.id))
            else:
                return None, fallback_participants
        except FloodWaitError as exc:
            await asyncio.sleep(exc.seconds + 1)
            return None, fallback_participants
        except RPCError:
            return None, fallback_participants

        full_chat = getattr(full, "full_chat", None)
        about = getattr(full_chat, "about", None)
        participants = getattr(full_chat, "participants_count", None) or fallback_participants
        return about, participants


def _entity_kind(entity: Any) -> str:
    if bool(getattr(entity, "megagroup", False)):
        return "group"
    if bool(getattr(entity, "broadcast", False)):
        return "channel"
    if entity.__class__.__name__ == "Chat":
        return "chat"
    return "unknown"
