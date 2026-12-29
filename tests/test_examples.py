import csv
import io
import runpy
import subprocess
import sys
from pathlib import Path

from kwork import MonitorEvent
from kwork.schema import MonitorPage


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


def test_export_does_not_include_titles_or_dialogs():
    page = MonitorPage.model_validate(
        {
            "connects": {},
            "projects": [],
            "offers": [],
            "dialogs": [{"last_message": "private"}],
            "orders": [{"id": 42, "status": 1, "price": 1000, "display_title": "=1+2"}],
        }
    )
    output = io.StringIO(newline="\r\n")
    runpy.run_path(str(EXAMPLES / "export_orders.py"))["export_orders"](page, output)
    assert list(csv.reader(output.getvalue().splitlines())) == [
        ["id", "status", "price", "unread_tracks"],
        ["42", "1", "1000.0", ""],
    ]


def test_telegram_only_announces_new_projects_in_budget():
    notification = runpy.run_path(str(EXAMPLES / "telegram_projects.py"))["notification"]
    event = MonitorEvent("project.created", 42, {"price": 5000, "description": "private"})
    assert notification(event, 5000) == "Kwork: проект №42, бюджет 5000 руб."
    assert notification(event, 5001) is None
    assert notification(MonitorEvent("project.updated", 42, event.data), 0) is None
    assert notification(MonitorEvent("message.received", 42, event.data), 0) is None
    assert notification(MonitorEvent("project.created", 42, {}), 0) is None


def test_offer_defaults_to_local_preview(tmp_path):
    description = tmp_path / "offer.txt"
    description.write_text("a" * 150)
    result = subprocess.run(
        [
            sys.executable,
            str(EXAMPLES / "web_exchange_offer.py"),
            "--project",
            "42",
            "--price",
            "5000",
            "--days",
            "3",
            "--title",
            "test",
            "--description",
            str(description),
        ],
        env={},
        capture_output=True,
        text=True,
        timeout=10,
        check=True,
    )
    assert "Preview only: #42" in result.stdout
