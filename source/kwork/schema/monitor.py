from typing import Annotated

from pydantic import (
    BaseModel,
    BeforeValidator,
    Field,
    NonNegativeFloat,
    NonNegativeInt,
    PositiveInt,
)

from kwork.schema.connects import Connects
from kwork.schema.dialog import DialogMessage
from kwork.schema.project import WantWorker


def _number(value: object) -> object:
    if isinstance(value, bool):
        raise ValueError("expected a number, not a boolean")
    return value


_FeedID = Annotated[PositiveInt, BeforeValidator(_number)]


_Count = Annotated[NonNegativeInt, BeforeValidator(_number)]
_Price = Annotated[NonNegativeFloat, BeforeValidator(_number), Field(allow_inf_nan=False)]


class WorkerOrder(BaseModel):
    id: _FeedID
    status: Annotated[int, BeforeValidator(_number)]
    kwork_title: str | None = None
    display_title: str | None = None
    deadline: _Count | None = None
    unread_tracks: _Count | None = None
    price: _Price | None = None
    in_work: bool | None = None
    is_cancel_request: bool | None = None


class WorkerOffer(BaseModel):
    id: _FeedID
    status: str | None = None
    want_id: _Count | None = None
    order_id: _Count | None = None
    is_actual: bool | None = None
    is_read: bool | None = None
    price: _Price | None = None
    duration: _Count | None = None
    title: str | None = None


class MonitorPage(BaseModel):
    projects: list[WantWorker]
    connects: Connects
    dialogs: list[DialogMessage]
    orders: list[WorkerOrder]
    offers: list[WorkerOffer]
