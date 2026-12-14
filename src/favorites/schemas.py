from src.core.schemas import CamelModel, UTCDateTime
from src.routes.schemas import RouteListItem


class FavoriteOut(CamelModel):
    """Flat favorite row — what POST returns (D27) and the base of the list item."""

    id: str
    route_id: str
    user_id: str
    created_at: UTCDateTime


class MyFavoriteOut(FavoriteOut):
    """One of my favorites: base + the route with the catalogue shape (D27)."""

    route: RouteListItem


class FavoriteCheckOut(CamelModel):
    """Body of GET /api/favorites/check/{route_id}. Prefixed to keep the
    OpenAPI component name unique (attendances already has a `CheckOut`)."""

    is_favorite: bool
