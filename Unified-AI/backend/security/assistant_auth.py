
from __future__ import annotations

import json
import os
import re
import secrets
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Iterator

from fastapi import Header, HTTPException, status


_MIN_TOKEN_LENGTH = 32
_OWNER_ID_RE = re.compile(r"^[A-Za-z0-9._@:-]{1,120}$")
_CURRENT_OWNER_ID: ContextVar[str | None] = ContextVar(
    "unified_ai_current_owner_id",
    default=None,
)


def _owner_id(value: str) -> str:
    if not isinstance(value, str) or not _OWNER_ID_RE.fullmatch(value):
        raise ValueError(
            "Configured owner IDs must be 1 to 120 safe identifier characters."
        )
    return value


def multi_user_auth_enabled() -> bool:
    return bool(os.getenv("ASSISTANT_API_TOKENS", "").strip())


def default_owner_id() -> str:
    return _owner_id(os.getenv("ASSISTANT_OWNER_ID", "local-user").strip())


def _configured_tokens() -> dict[str, str]:
    raw = os.getenv("ASSISTANT_API_TOKENS", "").strip()
    try:
        values = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Assistant token mapping is invalid.",
        ) from exc
    if not isinstance(values, dict) or not values:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Assistant token mapping must be a non-empty JSON object.",
        )
    configured: dict[str, str] = {}
    try:
        for token, owner in values.items():
            if not isinstance(token, str) or len(token) < _MIN_TOKEN_LENGTH:
                raise ValueError("Configured tokens must be at least 32 characters.")
            configured[token] = _owner_id(owner)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Assistant token mapping contains an invalid entry.",
        ) from exc
    return configured


@contextmanager
def authenticated_identity(owner_id: str) -> Iterator[None]:
    """Propagate a server-validated identity through internal tool calls."""
    resolved = _owner_id(owner_id)
    token = _CURRENT_OWNER_ID.set(resolved)
    try:
        yield
    finally:
        _CURRENT_OWNER_ID.reset(token)


def current_owner_id() -> str:
    """Return the authenticated request identity, with legacy single-user fallback."""
    owner = _CURRENT_OWNER_ID.get()
    if owner:
        return owner
    if multi_user_auth_enabled():
        raise PermissionError("An authenticated owner identity is required.")
    return default_owner_id()


def require_assistant_token(
    supplied_token: str | None = Header(default=None, alias="X-Assistant-Token"),
) -> str:
    """Authenticate a configured token and return its stable server-side owner ID."""
    if multi_user_auth_enabled():
        configured = _configured_tokens()
        matched_owner = None
        for expected_token, owner_id in configured.items():
            if supplied_token and secrets.compare_digest(
                supplied_token, expected_token
            ):
                matched_owner = owner_id
        if matched_owner is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing assistant API token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return matched_owner

    expected_token = os.getenv("ASSISTANT_API_TOKEN", "").strip()
    if len(expected_token) < _MIN_TOKEN_LENGTH:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "Private assistant APIs are disabled. Configure a random "
                "ASSISTANT_API_TOKEN of at least 32 characters in the backend environment."
            ),
        )

    if not supplied_token or not secrets.compare_digest(
        supplied_token, expected_token
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing assistant API token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        return default_owner_id()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Configured assistant owner identity is invalid.",
        ) from exc
