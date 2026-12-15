from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Query, Request

from src.auth.deps import CurrentUser
from src.common.rate_limit import CREATION_LIMIT, CREATION_LIMIT_MESSAGE, limiter
from src.core.database import DbSession
from src.core.schemas import ApiResponse
from src.route_calls import service
from src.route_calls.models import RouteCallStatus, RoutePace
from src.route_calls.schemas import (
    RouteCallCreateIn,
    RouteCallDetailOut,
    RouteCallOut,
    RouteCallUpdateIn,
)

router = APIRouter(prefix="/api/route-calls", tags=["Route Calls"])


@router.post(
    "",
    status_code=201,
    response_model=ApiResponse[RouteCallOut],
    response_model_exclude_unset=True,
)
@limiter.limit(CREATION_LIMIT, error_message=CREATION_LIMIT_MESSAGE)
def create_route_call(
    request: Request,
    data: RouteCallCreateIn,
    background_tasks: BackgroundTasks,
    user: CurrentUser,
    db: DbSession,
):
    route_call = service.create_route_call(db, user.id, data, background_tasks)
    return ApiResponse[RouteCallOut](
        success=True, data=route_call, message="Route call created successfully"
    )


@router.get(
    "",
    response_model=ApiResponse[list[RouteCallOut]],
    response_model_exclude_unset=True,
)
def list_route_calls(
    db: DbSession,
    status: RouteCallStatus | None = None,
    organizer_id: Annotated[str | None, Query(alias="organizerId")] = None,
    route_id: Annotated[str | None, Query(alias="routeId")] = None,
    upcoming: bool | None = None,
    pace: RoutePace | None = None,
    month: Annotated[
        str | None, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    ] = None,
    page: Annotated[int, Query(ge=1)] = 1,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
):
    route_calls, pagination = service.list_route_calls(
        db,
        status=status,
        organizer_id=organizer_id,
        route_id=route_id,
        upcoming=upcoming,
        pace=pace,
        month=month,
        page=page,
        limit=limit,
    )
    return ApiResponse[list[RouteCallOut]](
        success=True, data=route_calls, pagination=pagination
    )


@router.get(
    "/{route_call_id}",
    response_model=ApiResponse[RouteCallDetailOut],
    response_model_exclude_unset=True,
)
def get_route_call_by_id(route_call_id: UUID, db: DbSession):
    route_call = service.get_route_call_by_id(db, str(route_call_id))
    return ApiResponse[RouteCallDetailOut](success=True, data=route_call)


@router.patch(
    "/{route_call_id}",
    response_model=ApiResponse[RouteCallOut],
    response_model_exclude_unset=True,
)
def update_route_call(
    route_call_id: UUID,
    data: RouteCallUpdateIn,
    background_tasks: BackgroundTasks,
    user: CurrentUser,
    db: DbSession,
):
    route_call = service.update_route_call(
        db, str(route_call_id), user.id, data, background_tasks
    )
    return ApiResponse[RouteCallOut](
        success=True, data=route_call, message="Route call updated successfully"
    )


@router.patch(
    "/{route_call_id}/cancel",
    response_model=ApiResponse[RouteCallOut],
    response_model_exclude_unset=True,
)
def cancel_route_call(
    route_call_id: UUID,
    background_tasks: BackgroundTasks,
    user: CurrentUser,
    db: DbSession,
):
    route_call = service.cancel_route_call(
        db, str(route_call_id), user.id, user.role, background_tasks
    )
    return ApiResponse[RouteCallOut](
        success=True, data=route_call, message="Route call cancelled successfully"
    )


@router.delete(
    "/{route_call_id}",
    response_model=ApiResponse[dict],
    response_model_exclude_unset=True,
)
def delete_route_call(
    route_call_id: UUID,
    background_tasks: BackgroundTasks,
    user: CurrentUser,
    db: DbSession,
):
    service.delete_route_call(
        db, str(route_call_id), user.id, user.role, background_tasks
    )
    return ApiResponse[dict](success=True, message="Route call deleted successfully")
