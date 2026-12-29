import asyncio
import inspect
from unittest.mock import AsyncMock

import pytest
from pydantic import ValidationError

from kwork.api import KworkAPI
from kwork.client import KworkClient
from kwork.schema import DialogMessage, InboxMessage


def test_client_mro_uses_real_request_implementation() -> None:
    # Regression guard for the MRO comment in kwork/client.py.
    assert KworkClient.request is KworkAPI.request
    assert KworkClient.request_with_body is KworkAPI.request_with_body
    assert KworkClient.request_multipart is KworkAPI.request_multipart

    # Also ensure the resolved implementation isn't a "..."-style stub.
    src = inspect.getsource(KworkClient.request)
    assert "return await self._request_json" in src


def test_get_all_dialogs_paginates_until_empty() -> None:
    client = KworkClient(login="x", password="y")
    client.get_dialogs_page = AsyncMock(  # type: ignore[method-assign]
        side_effect=[
            [DialogMessage(user_id=1), DialogMessage(user_id=2)],
            [DialogMessage(user_id=3)],
            [],
        ]
    )

    out = asyncio.run(client.get_all_dialogs())
    assert [d.user_id for d in out] == [1, 2, 3]


def test_get_dialog_with_user_paginates_until_pages_exhausted() -> None:
    client = KworkClient(login="x", password="y")
    client.get_dialog_with_user_page = AsyncMock(  # type: ignore[method-assign]
        side_effect=[
            ([InboxMessage(message_id=1)], {"pages": 2}),
            ([InboxMessage(message_id=2)], {"pages": 2}),
        ]
    )

    out = asyncio.run(client.get_dialog_with_user("u"))
    assert [m.message_id for m in out] == [1, 2]
    assert client.get_dialog_with_user_page.await_count == 2  # type: ignore[union-attr]


def test_monitor_page_reads_only_seller_feeds() -> None:
    client = KworkClient(login="x", password="y")
    request = AsyncMock(
        side_effect=[
            {"response": [{"id": "10"}], "connects": {"active_connects": "2"}},
            {"response": [{"user_id": 4, "lastMessage": {"fromUserId": 4, "message": "hello"}}]},
            {"response": {"orders": [{"id": 11, "status": "4", "deadline": 123}]}},
            {"response": [{"id": 12, "want_id": 10, "is_read": True}]},
        ]
    )
    client.request = request  # type: ignore[method-assign]
    page = asyncio.run(client.get_monitor_page(2))
    assert page.projects[0].id == 10 and page.connects.active_connects == 2
    assert page.dialogs[0].last_message_obj.from_user_id == 4
    assert page.orders[0].status == 4 and page.offers[0].is_read
    assert [c.args[1] for c in request.await_args_list] == [
        "projects",
        "dialogs",
        "workerOrders",
        "offers",
    ]
    assert all(c.kwargs["page"] == 2 and c.kwargs["use_token"] for c in request.await_args_list)


@pytest.mark.parametrize("page", [0, -1, True, 1.5])
def test_monitor_page_rejects_invalid_page_before_request(page) -> None:
    client = KworkClient(login="x", password="y")
    with pytest.raises(ValueError, match="positive"):
        asyncio.run(client.get_monitor_page(page))


@pytest.mark.parametrize("order", [{}, {"id": True, "status": 1}, {"id": 1, "status": False}])
def test_monitor_page_rejects_incomplete_orders(order) -> None:
    from kwork.schema import MonitorPage

    with pytest.raises(ValidationError):
        MonitorPage.model_validate(
            dict(projects=[], dialogs=[], connects={}, offers=[], orders=[order])
        )


@pytest.mark.parametrize("field", ["price", "deadline", "unread_tracks"])
def test_monitor_optional_numbers(field):
    from kwork.schema import WorkerOrder

    for bad in [True, -1]:
        with pytest.raises(ValidationError):
            WorkerOrder.model_validate({"id": 42, "status": 1, field: bad})
    WorkerOrder.model_validate({"id": 42, "status": 1, field: None})
