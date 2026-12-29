"""Read-only seller feed polling, independent of the WebSocket bot."""

import asyncio
import math
from collections.abc import AsyncIterator
from copy import deepcopy
from dataclasses import dataclass
from typing import Any

from kwork.client import KworkClient
from kwork.schema import MonitorPage


@dataclass(frozen=True, slots=True)
class MonitorEvent:
    type: str
    subject_id: int
    data: dict[str, Any]


_State = dict[str, dict[str, Any]]


def _put(rows: _State, key: str, item: dict[str, Any]) -> None:
    if rows.setdefault(key, item) != item:
        raise ValueError(f"conflicting rows for {key}")


def _rows(page: MonitorPage, account: int) -> _State:
    rows: _State = {
        f"connects:{account}": page.connects.model_dump(include={"active_connects", "all_connects"})
    }
    for project in page.projects:
        if not project.id:
            raise ValueError("missing project ID")
        _put(
            rows,
            f"project:{project.id}",
            project.model_dump(
                include={
                    "id",
                    "title",
                    "description",
                    "price",
                    "status",
                    "category_id",
                    "possible_price_limit",
                }
            ),
        )
    for offer in page.offers:
        _put(rows, f"offer:{offer.id}", offer.model_dump())
    for order in page.orders:
        _put(
            rows,
            f"order:{order.id}",
            order.model_dump(exclude={"deadline"} if order.status != 1 else set()),
        )
    for dialog in page.dialogs:
        if not dialog.user_id:
            raise ValueError("missing dialog user ID")
        last = dialog.last_message_obj
        _put(
            rows,
            f"dialog:{dialog.user_id}",
            {
                "text": (last.message if last else None) or dialog.last_message,
                "time": (last.time if last else None) or dialog.time,
                "sender": last.from_user_id if last else None,
                "unread": bool(
                    last.unread
                    if last and last.unread is not None
                    else dialog.unread_count or dialog.unread
                ),
            },
        )
    return rows


def _change(feed: str, subject: int, old: dict[str, Any] | None, new: dict[str, Any]) -> str | None:
    if feed == "dialog":
        if not new["unread"] or new["sender"] not in (None, subject):
            return None
        if (
            old
            and (old["sender"] is None or new["sender"] is None or old["sender"] == new["sender"])
            and (old["time"], old["text"]) == (new["time"], new["text"])
        ):
            return None
        return "message.received"
    return f"{feed}.created" if old is None else f"{feed}.updated"


class KworkMonitor:
    """Poll a seller's first pages. A successful first poll establishes the baseline."""

    def __init__(self, client: KworkClient, *, interval: float = 180) -> None:
        if isinstance(interval, bool) or not math.isfinite(interval) or interval <= 0:
            raise ValueError("interval must be positive and finite")
        self.client = client
        self.interval = interval
        self._lock = asyncio.Lock()
        self._account: int | None = None
        self._state: _State = {}

    async def poll(self) -> list[MonitorEvent]:
        """Read changes since the last successful poll without marking messages read."""
        async with self._lock:
            client = self.client
            actor = await client.get_me()
            if not actor.id or self._account not in (None, actor.id):
                raise ValueError("missing or changed account ID")
            rows = _rows(await client.get_monitor_page(), actor.id)
            if (await client.get_me()).id != actor.id or self.client is not client:
                raise ValueError("account changed during poll")
            events = []
            if self._account is not None:
                for key, item in rows.items():
                    old = self._state.get(key)
                    if old == item:
                        continue
                    feed, raw_id = key.split(":")
                    subject = int(raw_id)
                    kind = _change(feed, subject, old, item)
                    if kind:
                        events.append(MonitorEvent(kind, subject, deepcopy(item)))
            self._state.update(rows)
            self._account = actor.id
            return events

    async def __aiter__(self) -> AsyncIterator[MonitorEvent]:
        while True:
            for event in await self.poll():
                yield event
            await asyncio.sleep(self.interval)
