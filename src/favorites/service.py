from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, aliased

from src.core.exceptions import ConflictError, NotFoundError
from src.favorites.models import Favorite
from src.favorites.schemas import FavoriteCheckOut, FavoriteOut, MyFavoriteOut
from src.routes.models import Route
from src.routes.service import _route_with_aggregates_query, _to_route_list_item

ALREADY_FAVORITE_MESSAGE = "Route is already in your favorites"


def _get_favorite(db: Session, user_id: str, route_id: str) -> Favorite | None:
    """Fetch the single row for the (route_id, user_id) unique, if any."""
    return db.execute(
        select(Favorite).where(
            Favorite.route_id == route_id,
            Favorite.user_id == user_id,
        )
    ).scalar_one_or_none()


def _ensure_route_exists(db: Session, route_id: str) -> None:
    if db.get(Route, route_id) is None:
        raise NotFoundError("Route not found")


def add_favorite(db: Session, user_id: str, route_id: str) -> FavoriteOut:
    """Add a route to my favorites: 404 if the route is missing, 409 if repeated."""
    _ensure_route_exists(db, route_id)
    if _get_favorite(db, user_id, route_id) is not None:
        raise ConflictError(ALREADY_FAVORITE_MESSAGE)

    favorite = Favorite(user_id=user_id, route_id=route_id)
    db.add(favorite)
    try:
        db.commit()
    except IntegrityError:
        # Lost a double-click race: a parallel request inserted the same
        # (routeId, userId) between our check and our commit. The unique
        # index is the real guard; translate its violation to a 409, not a 500.
        db.rollback()
        raise ConflictError(ALREADY_FAVORITE_MESSAGE) from None
    return FavoriteOut.model_validate(favorite)


def remove_favorite(db: Session, user_id: str, route_id: str) -> None:
    """Remove a route from my favorites. Like Express, the route is not checked."""
    favorite = _get_favorite(db, user_id, route_id)
    if favorite is None:
        raise NotFoundError("Favorite not found")
    db.delete(favorite)
    db.commit()


def check_favorite(db: Session, user_id: str, route_id: str) -> FavoriteCheckOut:
    """Is this route in my favorites? 404 if the route does not exist."""
    _ensure_route_exists(db, route_id)
    return FavoriteCheckOut(
        is_favorite=_get_favorite(db, user_id, route_id) is not None
    )


def get_user_favorites(db: Session, user_id: str) -> list[MyFavoriteOut]:
    """My favorites, newest first, each with its route in catalogue shape (D27)."""
    # Join an ALIAS of Favorite: the aggregates query counts `favorites` rows in
    # a scalar subquery, and joining the plain table would auto-correlate that
    # subquery away (no FROM left). Same lesson as get_user_attendances.
    my_favorite = aliased(Favorite)
    rows = db.execute(
        _route_with_aggregates_query()
        .add_columns(my_favorite)
        .join(my_favorite, my_favorite.route_id == Route.id)
        .where(my_favorite.user_id == user_id)
        .order_by(my_favorite.created_at.desc())
    ).all()

    return [
        MyFavoriteOut(
            id=favorite.id,
            route_id=favorite.route_id,
            user_id=favorite.user_id,
            created_at=favorite.created_at,
            route=_to_route_list_item(*route_row),
        )
        for *route_row, favorite in rows
    ]
