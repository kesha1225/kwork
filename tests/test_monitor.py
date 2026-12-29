import asyncio
from unittest.mock import AsyncMock

import pytest
from kwork import KworkMonitor, KworkClient
from kwork.schema import Actor, MonitorPage


def client(*pages):
    api = AsyncMock(spec=KworkClient)
    api.get_me.return_value = Actor(id=8)
    api.get_monitor_page.side_effect = pages
    return api


def page(**fields):
    data = dict(projects=[], dialogs=[], orders=[], offers=[], connects={"active_connects": 3})
    return MonitorPage.model_validate(data | fields)


def test_first_page_and_reappearance():
    async def run():
        seen = page(projects=[{"id": 2, "title": "A"}])
        changed = page(projects=[{"id": 2, "title": "B"}, {"id": 3}])
        monitor = KworkMonitor(client(seen, page(), seen, changed, changed))
        for _ in range(3):
            assert await monitor.poll() == []
        events = await monitor.poll()
        assert [e.type for e in events] == ["project.updated", "project.created"]
        events[0].data["title"] = "C"
        assert await monitor.poll() == []

    asyncio.run(run())


def test_failure_and_account_switch_keep_baseline():
    async def run():
        api = client(page(), TimeoutError(), page(offers=[{"id": 2}]))
        monitor = KworkMonitor(api)
        assert await monitor.poll() == []
        with pytest.raises(TimeoutError):
            await monitor.poll()
        api.get_me.return_value = Actor(id=9)
        with pytest.raises(ValueError):
            await monitor.poll()
        api.get_me.return_value = Actor(id=8)
        assert (await anext(aiter(monitor))).type == "offer.created"

    asyncio.run(run())


def test_no_countdown_or_own_message():
    async def run():
        a = page(
            projects=[{"id": 1, "time_left": 100}], orders=[{"id": 4, "status": 4, "deadline": 100}]
        )
        b = page(
            projects=[{"id": 1, "time_left": 50}],
            orders=[
                {"id": 4, "status": 4, "deadline": 101},
                {"id": 4, "status": 4, "deadline": 102},
            ],
            dialogs=[
                {"user_id": 2, "unread": 1, "lastMessage": {"fromUserId": 8}},
                {"user_id": 3, "unread": 1, "lastMessage": {"fromUserId": 3}},
            ],
        )
        m = KworkMonitor(client(a, b, b))
        await m.poll()
        assert [(e.type, e.subject_id) for e in await m.poll()] == [("message.received", 3)]
        assert await m.poll() == []

    asyncio.run(run())


@pytest.mark.parametrize("interval", [0, -1, float("nan"), float("inf"), True])
def test_invalid_interval(interval):
    with pytest.raises(ValueError):
        KworkMonitor(client(), interval=interval)


def test_remarking_read_message_is_not_a_new_message():
    async def run():
        def snapshot(unread):
            return page(
                dialogs=[{"user_id": 2, "unread": unread, "last_message": "hello", "time": 123}]
            )

        m = KworkMonitor(client(page(), snapshot(1), snapshot(0), snapshot(1)))
        await m.poll()
        assert len(await m.poll()) == 1
        assert await m.poll() == []
        assert await m.poll() == []

    asyncio.run(run())


def test_account_changed_during_read():
    async def run():
        api = client(page(), page(offers=[{"id": 2}]), page(offers=[{"id": 2}]))
        api.get_me.side_effect = [Actor(id=i) for i in [8, 8, 8, 9, 8, 8]]
        m = KworkMonitor(api)
        await m.poll()
        with pytest.raises(ValueError, match="account changed"):
            await m.poll()
        assert (await m.poll())[0].type == "offer.created"

    asyncio.run(run())


def test_extra_sender_metadata_is_not_a_message():
    async def run():
        dialog = {"user_id": 2, "unread": 1, "last_message": "hello", "time": 123}
        enriched = dialog | {"lastMessage": {"fromUserId": 2, "message": "hello", "time": 123}}
        m = KworkMonitor(client(page(dialogs=[dialog]), page(dialogs=[enriched])))
        assert await m.poll() == []
        assert await m.poll() == []

    asyncio.run(run())


def test_conflicting_duplicates_leave_snapshot_unchanged():
    async def run():
        a, b = [{"id": 2, "title": t} for t in "AB"]
        m = KworkMonitor(client(page(projects=[a, a]), page(projects=[a, b]), page(projects=[a])))
        assert await m.poll() == []
        with pytest.raises(ValueError, match="conflicting"):
            await m.poll()
        assert await m.poll() == []

    asyncio.run(run())


def test_read_last_message_overrides_unread_count():
    async def run():
        dialog = {
            "user_id": 2,
            "unread_count": 1,
            "lastMessage": {"unread": False, "fromUserId": 2},
        }
        m = KworkMonitor(client(page(), page(dialogs=[dialog])))
        await m.poll()
        assert await m.poll() == []

    asyncio.run(run())


def test_client_replacement_during_poll():
    async def run():
        api = client()
        m = KworkMonitor(api)

        def replace():
            m.client = client()
            return page()

        api.get_monitor_page.side_effect = replace
        with pytest.raises(ValueError, match="account changed"):
            await m.poll()

    asyncio.run(run())


def test_echo_from_buyer_is_a_new_message():
    async def run():
        def echo(uid):
            return page(
                dialogs=[
                    {
                        "user_id": 2,
                        "lastMessage": {
                            "fromUserId": uid,
                            "time": 123,
                            "message": "OK",
                            "unread": True,
                        },
                    }
                ]
            )

        m = KworkMonitor(client(echo(8), echo(2)))
        await m.poll()
        assert (await m.poll())[0].type == "message.received"

    asyncio.run(run())


def test_feedback_and_order_tracks():
    async def run():
        data = page(orders=[dict(id=4, status=1, unread_tracks=2)])
        api = client(data, data, data, data)
        review = {"id": 2, "bad": True, "auto_mode": "time_over"}
        api.user_reviews.side_effect = [
            {"response": rows}
            for rows in [[], [review], [review | {"text": "late"}], [review | {"text": "late"}]]
        ]
        api.get_tracks.return_value = {"response": {"messages": []}}
        m = KworkMonitor(api, feedback=True)
        assert await m.poll() == []
        api.get_me.return_value = Actor(id=8, rating=4.5)
        api.get_tracks.return_value = {
            "response": {
                "messages": [
                    dict(id=i, from_id=u, is_unread=b)
                    for i, u, b in [(5, 8, True), (6, 3, False), (7, 3, True)]
                ]
            }
        }
        events = await m.poll()
        assert [(e.type, e.subject_id) for e in events] == [
            ("rating.updated", 8),
            ("review.created", 2),
            ("order.track", 4),
        ]
        assert events[1].data["auto_mode"] == "time_over"
        assert events[2].data["id"] == 7
        assert [e.type for e in await m.poll()] == ["review.updated"]
        assert await m.poll() == []

    asyncio.run(run())


def test_feedback_error_does_not_consume_changes():
    async def run():
        changed = page(offers=[dict(id=3)])
        api = client(page(), changed, changed)
        api.user_reviews.side_effect = [{"response": []}, TimeoutError(), {"response": []}]
        m = KworkMonitor(api, feedback=True)
        await m.poll()
        with pytest.raises(TimeoutError):
            await m.poll()
        assert (await m.poll())[0].type == "offer.created"
        api.get_tracks.assert_not_called()

    asyncio.run(run())


def test_conflicting_order_tracks_are_not_filtered_away():
    async def run():
        api = client(page(orders=[dict(id=4, status=1, unread_tracks=1)]))
        api.user_reviews.return_value = {"response": []}
        api.get_tracks.return_value = {
            "response": {"messages": [dict(id=5, from_id=2, is_unread=b) for b in [True, False]]}
        }
        with pytest.raises(ValueError, match="conflicting"):
            await KworkMonitor(api, feedback=True).poll()

    asyncio.run(run())


def test_remarking_an_order_entry_does_not_repeat_notification():
    async def run():
        data = page(orders=[dict(id=4, status=1, unread_tracks=2)])
        api = client(data, data, data)
        api.user_reviews.return_value = {"response": []}
        api.get_tracks.side_effect = [
            {"response": {"messages": [dict(id=7, from_id=2, is_unread=b)]}}
            for b in [True, False, True]
        ]
        m = KworkMonitor(api, feedback=True)
        for _ in range(3):
            assert await m.poll() == []

    asyncio.run(run())


def test_restart_and_account_isolation(tmp_path):
    async def run():
        path = tmp_path / "monitor.db"
        changed = page(projects=[{"id": 3, "title": "alpha"}])

        async def poll(data, uid=8):
            api = client(data)
            api.get_me.return_value = Actor(id=uid)
            return await KworkMonitor(api, state_path=path).poll()

        assert await poll(page()) == []
        with pytest.raises(ValueError, match="account"):
            await poll(changed, 9)
        assert (await poll(changed))[0].type == "project.created"
        assert await poll(page()) == []
        assert await poll(changed) == []
        assert (await poll(page(projects=[{"id": 3, "title": "beta"}])))[
            0
        ].type == "project.updated"

    asyncio.run(run())


def test_restart_feedback_and_mode_mismatch(tmp_path):
    async def run():
        path = tmp_path / "feedback.db"
        api = client(page(), page(), page(), page())
        api.user_reviews.side_effect = [
            {"response": rows} for rows in [[], [{"id": 5}], [{"id": 5}]]
        ]

        async def poll(feedback=True):
            return await KworkMonitor(api, state_path=str(path), feedback=feedback).poll()

        await poll()
        with pytest.raises(ValueError, match="feedback"):
            await poll(False)
        assert (await poll())[0].type == "review.created"
        assert await poll() == []

    asyncio.run(run())


def test_checkpoint_rollback_on_error(tmp_path):
    from kwork.monitor_state import checkpoint

    path = tmp_path / "rollback.db"
    with checkpoint(path, 8, False, {"a": {"id": 1}}) as old:
        assert old is None
    with pytest.raises(RuntimeError):
        with checkpoint(path, 8, False, {"a": {"id": 2}}):
            raise RuntimeError("abort")
    with checkpoint(path, 8, False, {"a": {"id": 3}}) as old:
        assert old == {"a": {"id": 1}}


@pytest.mark.parametrize("fail", [False, True])
def test_cancelled_poll_waits_for_checkpoint_before_retry(tmp_path, monkeypatch, fail):
    import threading
    from kwork import monitor

    persist = monitor._persist
    release = threading.Event()

    async def run():
        loop = asyncio.get_running_loop()
        started = asyncio.Event()

        def delay(*args):
            loop.call_soon_threadsafe(started.set)
            assert release.wait(5)
            if fail and not args[-1].get("offer:4"):
                raise OSError("disk error")
            return persist(*args)

        monkeypatch.setattr(monitor, "_persist", delay)
        changed = page(offers=[dict(id=4)])
        api = client(page(), changed, changed)
        m = KworkMonitor(api, state_path=tmp_path / "state.db")
        first = asyncio.create_task(m.poll())
        try:
            await asyncio.wait_for(started.wait(), 3)
            first.cancel()
            await asyncio.sleep(0)
            first.cancel()
            second = asyncio.create_task(m.poll())
            await asyncio.sleep(0)
            assert api.get_monitor_page.await_count == 1
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await first
        if fail:
            assert await second == []
        else:
            assert (await second)[0].type == "offer.created"
        assert await m.poll() == []

    asyncio.run(run())


def test_client_replaced_while_committing(tmp_path, monkeypatch):
    from kwork import monitor

    persist = monitor._persist

    async def run():
        m = KworkMonitor(
            client(page(), page(offers=[dict(id=4)])), state_path=tmp_path / "state.db"
        )
        await m.poll()
        original = m.client

        def replace(*args):
            with pytest.raises(ValueError, match="cannot replace client"):
                m.client = client()
            return persist(*args)

        monkeypatch.setattr(monitor, "_persist", replace)
        assert (await m.poll())[0].type == "offer.created"
        assert m.client is original
        m.client = client(page(offers=[dict(id=4)]))
        assert await m.poll() == []

    asyncio.run(run())
