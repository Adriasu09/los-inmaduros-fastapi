from datetime import timedelta

import pytest
from sqlalchemy import event, func, select

from src.core.database import utcnow
from src.favorites import service
from src.favorites.models import Favorite
from src.routes.models import Route

RANDOM_UUID = "00000000-0000-0000-0000-000000000000"


@pytest.fixture()
def favoriter(as_user, db_session):
    """The authenticated fake user, persisted: favorites reference its userId FK."""
    db_session.add(as_user)
    db_session.commit()  # savepoint, evaporates on rollback
    return as_user


def _routes(db_session, n: int) -> list[Route]:
    """The first n real routes (the 17 production routes are always there)."""
    return list(db_session.scalars(select(Route).order_by(Route.name).limit(n)))


def make_favorite(db_session, route, user, created_at=None) -> Favorite:
    """Synthetic favorite inside the savepoint bubble.

    created_at is set explicitly because the column's server default
    (CURRENT_TIMESTAMP) is the TRANSACTION start time in Postgres: every row
    created inside one test would share it, and "newest first" could not be
    asserted deterministically.
    """
    favorite = Favorite(
        route_id=route.id, user_id=user.id, created_at=created_at or utcnow()
    )
    db_session.add(favorite)
    db_session.commit()
    return favorite


def _count_rows(db_session, route_id, user_id) -> int:
    return db_session.execute(
        select(func.count())
        .select_from(Favorite)
        .where(Favorite.route_id == route_id, Favorite.user_id == user_id)
    ).scalar_one()


# --- POST /api/routes/{route_id}/favorites -----------------------------------


def test_add_favorite_returns_201_flat(client_db, favoriter, db_session):
    [route] = _routes(db_session, 1)

    response = client_db.post(f"/api/routes/{route.id}/favorites")

    assert response.status_code == 201
    body = response.json()
    assert body["message"] == "Route added to favorites successfully"
    data = body["data"]
    assert data["routeId"] == route.id
    assert data["userId"] == favoriter.id
    # D27: POST returns the flat favorite — no embedded route
    assert set(data) == {"id", "routeId", "userId", "createdAt"}
    assert _count_rows(db_session, route.id, favoriter.id) == 1


def test_add_favorite_twice_returns_409(client_db, favoriter, db_session):
    [route] = _routes(db_session, 1)
    make_favorite(db_session, route, favoriter)

    response = client_db.post(f"/api/routes/{route.id}/favorites")

    assert response.status_code == 409
    assert response.json()["message"] == "Route is already in your favorites"
    assert _count_rows(db_session, route.id, favoriter.id) == 1


def test_add_favorite_race_on_unique_index_returns_409(
    client_db, favoriter, db_session, monkeypatch
):
    # Simulate the double-click race: the pre-check does NOT see the row that a
    # parallel request already inserted, so the INSERT hits the unique index.
    [route] = _routes(db_session, 1)
    make_favorite(db_session, route, favoriter)
    monkeypatch.setattr(service, "_get_favorite", lambda *args: None)

    response = client_db.post(f"/api/routes/{route.id}/favorites")

    assert response.status_code == 409  # not a 500
    assert response.json()["message"] == "Route is already in your favorites"
    assert _count_rows(db_session, route.id, favoriter.id) == 1


def test_add_favorite_unknown_route_returns_404(client_db, favoriter):
    response = client_db.post(f"/api/routes/{RANDOM_UUID}/favorites")

    assert response.status_code == 404
    assert response.json()["message"] == "Route not found"


def test_add_favorite_malformed_id_returns_400(client_db, favoriter):
    response = client_db.post("/api/routes/not-a-uuid/favorites")

    assert response.status_code == 400
    assert response.json()["success"] is False


def test_add_favorite_without_auth_returns_401(client_db, db_session):
    [route] = _routes(db_session, 1)

    response = client_db.post(f"/api/routes/{route.id}/favorites")

    assert response.status_code == 401
    assert response.json()["success"] is False


# --- DELETE /api/routes/{route_id}/favorites ---------------------------------


def test_remove_favorite_returns_200_without_data(client_db, favoriter, db_session):
    [route] = _routes(db_session, 1)
    make_favorite(db_session, route, favoriter)

    response = client_db.delete(f"/api/routes/{route.id}/favorites")

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "message": "Route removed from favorites successfully",
    }
    assert _count_rows(db_session, route.id, favoriter.id) == 0


def test_remove_not_favorited_returns_404(client_db, favoriter, db_session):
    [route] = _routes(db_session, 1)

    response = client_db.delete(f"/api/routes/{route.id}/favorites")

    assert response.status_code == 404
    assert response.json()["message"] == "Favorite not found"


# --- GET /api/favorites -------------------------------------------------------


def test_list_my_favorites_newest_first_with_catalogue_route(
    client_db, favoriter, db_session, make_user
):
    older_route, newer_route, other_route = _routes(db_session, 3)
    now = utcnow()
    make_favorite(db_session, older_route, favoriter, now - timedelta(hours=2))
    make_favorite(db_session, newer_route, favoriter, now - timedelta(hours=1))
    make_favorite(db_session, other_route, make_user(), now)  # someone else's

    response = client_db.get("/api/favorites")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 2
    assert [f["routeId"] for f in body["data"]] == [newer_route.id, older_route.id]

    # D27: the embedded route has EXACTLY the catalogue item shape and values
    catalogue = {r["id"]: r for r in client_db.get("/api/routes").json()["data"]}
    assert body["data"][0]["route"] == catalogue[newer_route.id]


def test_list_my_favorites_empty(client_db, favoriter):
    response = client_db.get("/api/favorites")

    assert response.status_code == 200
    assert response.json()["data"] == []
    assert response.json()["count"] == 0


def test_list_my_favorites_is_a_single_sql_query(favoriter, db_session):
    for route in _routes(db_session, 3):
        make_favorite(db_session, route, favoriter)
    # Read the id BEFORE listening: after commit() the object is expired, and
    # touching favoriter.id would reload the user row (a SELECT that is the
    # test's, not the service's).
    user_id = favoriter.id
    statements = []

    def track(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    engine = db_session.get_bind().engine
    event.listen(engine, "before_cursor_execute", track)
    try:
        service.get_user_favorites(db_session, user_id)
    finally:
        event.remove(engine, "before_cursor_execute", track)

    selects = [s for s in statements if s.lstrip().upper().startswith("SELECT")]
    assert len(selects) == 1, f"N+1 regression! {len(selects)} SELECTs: {selects}"


# --- GET /api/favorites/check/{route_id} --------------------------------------


@pytest.mark.parametrize("is_favorite", [True, False], ids=["favorite", "not-favorite"])
def test_check_favorite(client_db, favoriter, db_session, is_favorite):
    [route] = _routes(db_session, 1)
    if is_favorite:
        make_favorite(db_session, route, favoriter)

    response = client_db.get(f"/api/favorites/check/{route.id}")

    assert response.status_code == 200
    assert response.json()["data"] == {"isFavorite": is_favorite}


def test_check_unknown_route_returns_404(client_db, favoriter):
    response = client_db.get(f"/api/favorites/check/{RANDOM_UUID}")

    assert response.status_code == 404
    assert response.json()["message"] == "Route not found"
