from uuid import UUID

from fastapi import APIRouter

from src.auth.deps import CurrentUser
from src.core.database import DbSession
from src.core.schemas import ApiResponse
from src.favorites import service
from src.favorites.schemas import FavoriteCheckOut, FavoriteOut, MyFavoriteOut

# Nested under a specific route: /api/routes/{route_id}/favorites
nested_router = APIRouter(prefix="/api/routes/{route_id}/favorites", tags=["Favorites"])

# Flat, about the current user's favorites: /api/favorites
flat_router = APIRouter(prefix="/api/favorites", tags=["Favorites"])


@nested_router.post(
    "",
    status_code=201,
    response_model=ApiResponse[FavoriteOut],
    response_model_exclude_unset=True,
)
def add_favorite(route_id: UUID, user: CurrentUser, db: DbSession):
    favorite = service.add_favorite(db, user.id, str(route_id))
    return ApiResponse[FavoriteOut](
        success=True, data=favorite, message="Route added to favorites successfully"
    )


@nested_router.delete(
    "",
    response_model=ApiResponse[None],
    response_model_exclude_unset=True,
)
def remove_favorite(route_id: UUID, user: CurrentUser, db: DbSession):
    service.remove_favorite(db, user.id, str(route_id))
    return ApiResponse[None](
        success=True, message="Route removed from favorites successfully"
    )


@flat_router.get(
    "",
    response_model=ApiResponse[list[MyFavoriteOut]],
    response_model_exclude_unset=True,
)
def get_user_favorites(user: CurrentUser, db: DbSession):
    favorites = service.get_user_favorites(db, user.id)
    return ApiResponse[list[MyFavoriteOut]](
        success=True, data=favorites, count=len(favorites)
    )


@flat_router.get(
    "/check/{route_id}",
    response_model=ApiResponse[FavoriteCheckOut],
    response_model_exclude_unset=True,
)
def check_favorite(route_id: UUID, user: CurrentUser, db: DbSession):
    result = service.check_favorite(db, user.id, str(route_id))
    return ApiResponse[FavoriteCheckOut](success=True, data=result)
