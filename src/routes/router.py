from typing import Annotated

from fastapi import APIRouter, Query

from src.core.database import DbSession
from src.core.schemas import ApiResponse
from src.routes import service
from src.routes.schemas import RouteDetailOut, RouteListItem

router = APIRouter(prefix="/api/routes", tags=["Routes"])


@router.get(
    "",
    response_model=ApiResponse[list[RouteListItem]],
    response_model_exclude_unset=True,
)
def list_routes(db: DbSession):
    routes = service.list_routes(db)
    return ApiResponse[list[RouteListItem]](
        success=True, data=routes, count=len(routes)
    )


@router.get(
    "/{slug}",
    response_model=ApiResponse[RouteDetailOut],
    response_model_exclude_unset=True,
)
def get_route_by_slug(
    slug: str,
    db: DbSession,
    reviews_page: Annotated[int, Query(ge=1, alias="reviewsPage")] = 1,
    reviews_limit: Annotated[int, Query(ge=1, le=100, alias="reviewsLimit")] = 20,
    photos_limit: Annotated[int, Query(ge=1, le=100, alias="photosLimit")] = 20,
):
    route = service.get_route_by_slug(
        db, slug, reviews_page, reviews_limit, photos_limit
    )
    return ApiResponse[RouteDetailOut](success=True, data=route)
