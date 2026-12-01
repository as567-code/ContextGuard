"""HTTP authentication dependency: derive the user from a Bearer token (B3.2).

The single seam the request path uses to obtain the *authenticated* caller. The
``Authorization: Bearer <jwt>`` header is verified and mapped to a
:class:`UserContext`; a missing, tampered, or expired token is rejected at the
boundary with ``401`` and no internal detail. Identity is never taken from the
request body (ADR-015).

Access-group membership is then resolved from the server-side group directory
on every request (never from the token), so a revoked membership takes effect on
the caller's next request.
"""

from __future__ import annotations

from functools import lru_cache

from contextguard_contracts import UserContext
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from contextguard.auth import AuthError, decode_token
from contextguard.auth.directory import GroupDirectory

_bearer = HTTPBearer(description="Signed identity token (ADR-015 stub).")


@lru_cache
def get_group_directory() -> GroupDirectory:
    """The process-wide group directory (``GROUPS_PATH``, auto-reloading)."""
    return GroupDirectory.from_env()


def with_groups(user: UserContext, directory: GroupDirectory) -> UserContext:
    """Return ``user`` with its access groups resolved from ``directory``."""
    return user.model_copy(update={"groups": directory.groups_for(user.sub, user.tenant)})


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(_bearer),
    directory: GroupDirectory = Depends(get_group_directory),
) -> UserContext:
    """Verify the Bearer token and return the authenticated :class:`UserContext`."""
    try:
        user = decode_token(credentials.credentials)
    except AuthError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": "invalid or expired token"},
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    return with_groups(user, directory)


__all__ = ["get_current_user", "get_group_directory", "with_groups"]
