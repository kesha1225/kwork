import asyncio
import os
from datetime import datetime

from kwork import Kwork


def format_time(ts: int | None) -> str:
    return datetime.fromtimestamp(ts).strftime("%d.%m %H:%M") if ts else "—"


async def main() -> None:
    async with Kwork(login=os.environ["KWORK_LOGIN"], password=os.environ["KWORK_PASSWORD"]) as api:
        me = await api.get_me()
        print(f"Авторизован: {me.username} | Непрочитанных: {me.unread_dialog_count}")

        dialogs = await api.get_dialogs_page()
        print(f"Диалогов на первой странице: {len(dialogs)}\n")

        for d in dialogs[:5]:
            status = "🟢" if d.is_online else "⚫"
            unread = f" ({d.unread_count} новых)" if d.unread_count else ""
            msg = (d.last_message or "")[:50]
            print(f"{status} {d.username}{unread}")
            print(f"   {msg}... | {format_time(d.time)}\n")


if __name__ == "__main__":
    asyncio.run(main())
