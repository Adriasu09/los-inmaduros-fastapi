from typing import Annotated

from clerk_backend_api.security import AuthenticateRequestOptions
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from src.auth.models import User, UserRole
from src.auth.service import clerk, get_or_create_user
from src.core.database import DbSession
from src.core.exceptions import ForbiddenError, UnauthorizedError

# auto_error=False: if the header is missing we decide the error (401 + envelope),
# instead of FastAPI's default 403 with {"detail": ...}
bearer_scheme = HTTPBearer(auto_error=False)

# The optional Bearer credentials, shared by get_current_user and optional_auth
BearerCredentials = Annotated[
    HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
]


def get_current_user(
    request: Request,
    credentials: BearerCredentials,
    db: DbSession,
) -> User:
    """Validate the Clerk JWT and return the local user (creating it on first login)."""
    if credentials is None:
        raise UnauthorizedError("No authentication token provided")

    state = clerk.authenticate_request(request, AuthenticateRequestOptions())
    if not state.is_signed_in or state.payload is None:
        raise UnauthorizedError("Invalid authentication token")

    return get_or_create_user(db, state.payload["sub"])


# Reusable dependency alias (D12 Annotated style): `user: CurrentUser` in an
# endpoint instead of `user: User = Depends(get_current_user)`.
CurrentUser = Annotated[User, Depends(get_current_user)]


def require_admin(user: CurrentUser) -> User:
    """Require an authenticated user with the ADMIN role."""
    if user.role != UserRole.ADMIN:
        raise ForbiddenError("Admin access required")
    return user


def optional_auth(
    request: Request,
    credentials: BearerCredentials,
    db: DbSession,
) -> User | None:
    """Return the user if a valid token is present, None otherwise. Never raises."""
    if credentials is None:
        return None

    state = clerk.authenticate_request(request, AuthenticateRequestOptions())
    if not state.is_signed_in or state.payload is None:
        return None

    return get_or_create_user(db, state.payload["sub"])
