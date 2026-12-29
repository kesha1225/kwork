"""Notify one Telegram chat of newly observed projects. Never submit offers."""

import asyncio
import os

import aiohttp

from kwork import Kwork, KworkMonitor, MonitorEvent


def notification(event: MonitorEvent, min_price: int) -> str | None:
    if event.type != "project.created":
        return None
    price = event.data.get("price")
    if price is None or price < min_price:
        return None
    return f"Kwork: проект №{event.subject_id}, бюджет {price} руб."


async def main() -> None:
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat = os.environ["TELEGRAM_CHAT_ID"]
    minimum = int(os.getenv("MIN_PRICE", "0"))
    async with (
        Kwork(login=os.environ["KWORK_LOGIN"], password=os.environ["KWORK_PASSWORD"]) as api,
        aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15)) as telegram,
    ):
        async for event in KworkMonitor(api, interval=180):
            text = notification(event, minimum)
            if text is None:
                continue
            try:
                async with telegram.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={"chat_id": chat, "text": text},
                    allow_redirects=False,
                ) as response:
                    if response.status != 200 or not (await response.json()).get("ok"):
                        raise SystemExit("Telegram rejected the message.")
            except (aiohttp.ClientError, TimeoutError, ValueError):
                # Never print an exception containing the bot token in the URL.
                raise SystemExit("Telegram request failed.") from None


if __name__ == "__main__":
    asyncio.run(main())
