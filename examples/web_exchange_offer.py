"""Submit one real offer only after explicit confirmation."""

import argparse
import asyncio
import os
from pathlib import Path

from kwork import Kwork


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", type=int, required=True)
    parser.add_argument("--price", type=int, required=True)
    parser.add_argument("--days", type=int, required=True)
    parser.add_argument("--title", required=True)
    parser.add_argument("--description", type=Path, required=True)
    parser.add_argument("--send", action="store_true", help="Submit the offer and spend connects")
    args = parser.parse_args()
    description = args.description.read_text(encoding="utf-8").strip()
    if (
        min(args.project, args.price, args.days) < 1
        or len(description) < 150
        or not args.title.strip()
    ):
        parser.error("Use positive numbers, a title and at least 150 characters of description.")
    if not args.send:
        print(f"Preview only: #{args.project}, {args.price} RUB, {args.days} days")
        print(args.title, description, sep="\n")
        return
    async with Kwork(login=os.environ["KWORK_LOGIN"], password=os.environ["KWORK_PASSWORD"]) as api:
        await api.web_login(url_to_redirect="/exchange")
        result = await api.web.submit_exchange_offer(
            project_id=args.project,
            description=description,
            kwork_duration=args.days,
            kwork_price=args.price,
            kwork_name=args.title,
        )
        print("HTTP:", result["status"], "Check offer status on Kwork before retrying.")


if __name__ == "__main__":
    asyncio.run(main())
