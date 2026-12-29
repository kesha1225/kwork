"""Read-only seller feed polling, independent of the WebSocket bot."""

import asyncio
import math
from collections.abc import AsyncIterator
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from kwork.monitor_state import checkpoint

from pydantic import BaseModel, TypeAdapter
from kwork.schema.monitor import _FeedID

from kwork.client import KworkClient
from kwork.schema import Actor, MonitorPage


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


class _Feedback(BaseModel):
    id: _FeedID
    time_added: int | None = None
    text: str | None = None
    auto_mode: str | bool | int | None = None
    good: bool | None = None
    bad: bool | None = None


class _Track(BaseModel):
    id: _FeedID
    from_id: int | None = None
    sent_timestamp: int | None = None
    type: int | str | None = None
    text: str | None = None
    title: str | None = None
    is_unread: bool


async def _feedback_rows(client: KworkClient, actor: Actor, page: MonitorPage) -> _State:
    rows = {
        f"rating:{actor.id}": actor.model_dump(
            include={"rating", "rating_count", "good_reviews", "bad_reviews"}
        )
    }
    response = await client.user_reviews(user_id=actor.id, type="all", page=1)
    for feedback in TypeAdapter(list[_Feedback]).validate_python(response["response"]):
        _put(rows, f"review:{feedback.id}", feedback.model_dump())
    tracks: _State = {}
    for order_id in dict.fromkeys(order.id for order in page.orders if order.unread_tracks):
        result = await client.get_tracks(orderId=order_id, limit=30)
        for track in TypeAdapter(list[_Track]).validate_python(result["response"]["messages"]):
            _put(
                tracks, f"track:{order_id}:{track.id}", track.model_dump() | {"order_id": order_id}
            )
    for key, entry in tracks.items():
        if entry["is_unread"] and entry["from_id"] != actor.id:
            rows[key] = entry
    return rows


def _change(feed: str, subject: int, old: dict[str, Any] | None, new: dict[str, Any]) -> str | None:
    if feed == "track":
        return "order.track" if old is None else "order.track_updated"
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

    def __init__(
        self,
        client: KworkClient,
        *,
        interval: float = 180,
        feedback: bool = False,
        state_path: str | Path | None = None,
    ) -> None:
        if isinstance(interval, bool) or not math.isfinite(interval) or interval <= 0:
            raise ValueError("interval must be positive and finite")
        self._client = client
        self.interval = interval
        self._feedback = feedback
        self._path = Path(state_path).absolute() if state_path is not None else None
        self._lock = asyncio.Lock()
        self._account: int | None = None
        self._state: _State = {}

    @property
    def client(self) -> KworkClient:
        return self._client

    @client.setter
    def client(self, value: KworkClient) -> None:
        if self._lock.locked():
            raise ValueError("account changed during poll: cannot replace client")
        self._client = value

    async def poll(self) -> list[MonitorEvent]:
        """Read changes since the last successful poll without marking messages read."""
        async with self._lock:
            client = self.client
            actor = await client.get_me()
            if not actor.id or self._account not in (None, actor.id):
                raise ValueError("missing or changed account ID")
            page = await client.get_monitor_page()
            rows = _rows(page, actor.id)
            if self._feedback:
                rows.update(await _feedback_rows(client, actor, page))
            if (await client.get_me()).id != actor.id:
                raise ValueError("account changed during poll")
            if self._path is None:
                events = _events(rows, self._state if self._account is not None else None)
                self._state.update(rows)
            else:
                worker = asyncio.get_running_loop().run_in_executor(
                    None, _persist, self._path, actor.id, self._feedback, rows
                )
                # Cancellation cannot stop a running SQLite write. Keep the poll lock
                # until it finishes so a retry cannot commit ahead of this snapshot.
                cancelled: asyncio.CancelledError | None = None
                while not worker.done():
                    try:
                        await asyncio.wait({worker})
                    except asyncio.CancelledError as exc:
                        cancelled = exc
                if cancelled is not None:
                    raise cancelled from worker.exception()
                events = worker.result()
            self._account = actor.id
            return events

    async def __aiter__(self) -> AsyncIterator[MonitorEvent]:
        while True:
            for event in await self.poll():
                yield event
            await asyncio.sleep(self.interval)


def _events(rows: _State, previous: _State | None) -> list[MonitorEvent]:
    if previous is None:
        return []
    events = []
    for key, item in rows.items():
        old = previous.get(key)
        if old == item:
            continue
        feed, raw_id = key.split(":")[:2]
        subject = int(raw_id)
        kind = _change(feed, subject, old, item)
        if kind:
            events.append(MonitorEvent(kind, subject, deepcopy(item)))
    return events


def _persist(path: Path, account: int, feedback: bool, rows: _State) -> list[MonitorEvent]:
    with checkpoint(path, account, feedback, rows) as previous:
        return _events(rows, previous)
