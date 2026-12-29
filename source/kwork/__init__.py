from kwork.api import KworkAPI
from kwork.bot import KworkBot
from kwork.client import KworkClient
from kwork.monitor import KworkMonitor, MonitorEvent
from kwork.web_client import KworkWebClient, WebLoginResult

Kwork = KworkClient

__all__ = (
    "Kwork",
    "KworkAPI",
    "KworkMonitor",
    "MonitorEvent",
    "KworkBot",
    "KworkClient",
    "KworkWebClient",
    "WebLoginResult",
)
