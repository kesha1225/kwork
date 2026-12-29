"""Write numeric order data from the first seller page to stdout."""

import asyncio
import csv
import os
import sys
from typing import TextIO

from kwork import Kwork
from kwork.schema import MonitorPage


def export_orders(page: MonitorPage, output: TextIO) -> None:
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["id", "status", "price", "unread_tracks"])
    for order in page.orders:
        writer.writerow([order.id, order.status, order.price, order.unread_tracks])


async def main() -> None:
    async with Kwork(login=os.environ["KWORK_LOGIN"], password=os.environ["KWORK_PASSWORD"]) as api:
        export_orders(await api.get_monitor_page(), sys.stdout)


if __name__ == "__main__":
    asyncio.run(main())
