from datetime import UTC, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, PlainSerializer
from pydantic.alias_generators import to_camel


class CamelModel(BaseModel):
    """Base for all contract-facing schemas: snake_case inside, camelCase outside."""

    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        from_attributes=True,
    )


class Pagination(CamelModel):
    """Pagination block, exactly as the Express API returns it (camelCase)."""

    page: int
    limit: int
    total_count: int
    total_pages: int
    has_next_page: bool
    has_previous_page: bool


class ApiResponse[T](BaseModel):
    """Envelope for ALL API responses — the frontend depends on this shape.

    `[T]` (PEP 695, Python 3.12) declares the generic "hole": T is whatever
    type `data` carries in each response (e.g. ApiResponse[RouteListItem]).
    """

    success: bool
    data: T | None = None
    message: str | None = None
    count: int | None = None
    pagination: Pagination | None = None


def _serialize_utc_z(dt: datetime) -> str:
    """Emit a datetime exactly like JS Date.toISOString(): '...T...sssZ'.

    Handles BOTH naive (assumed UTC) and aware datetimes: an aware value is
    converted to UTC and stripped of tzinfo first, so we never emit a malformed
    double offset like '...000+00:00Z' (which JS parses as Invalid Date).
    """
    if dt.tzinfo is not None:
        dt = dt.astimezone(UTC).replace(tzinfo=None)
    return dt.isoformat(timespec="milliseconds") + "Z"


UTCDateTime = Annotated[datetime, PlainSerializer(_serialize_utc_z, return_type=str)]


def _normalize_to_naive_utc(value: object) -> object:
    """Convert incoming aware datetimes to naive UTC (project storage convention)."""
    if isinstance(value, datetime) and value.tzinfo is not None:
        return value.astimezone(UTC).replace(tzinfo=None)
    return value


UTCDateTimeIn = Annotated[datetime, AfterValidator(_normalize_to_naive_utc)]
