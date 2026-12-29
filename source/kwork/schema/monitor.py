from pydantic import BaseModel, PositiveInt

from kwork.schema.connects import Connects
from kwork.schema.dialog import DialogMessage
from kwork.schema.project import WantWorker


class WorkerOrder(BaseModel):
    id: PositiveInt
    status: int
    kwork_title: str | None = None
    display_title: str | None = None
    deadline: int | None = None
    unread_tracks: int | None = None
    price: float | None = None
    in_work: bool | None = None
    is_cancel_request: bool | None = None


class WorkerOffer(BaseModel):
    id: PositiveInt
    status: str | None = None
    want_id: int | None = None
    order_id: int | None = None
    is_actual: bool | None = None
    is_read: bool | None = None
    price: float | None = None
    duration: int | None = None
    title: str | None = None


class MonitorPage(BaseModel):
    projects: list[WantWorker]
    connects: Connects
    dialogs: list[DialogMessage]
    orders: list[WorkerOrder]
    offers: list[WorkerOffer]
