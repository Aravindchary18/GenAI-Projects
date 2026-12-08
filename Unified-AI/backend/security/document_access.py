from __future__ import annotations

from typing import Sequence

from qdrant_client import models

from security.assistant_auth import multi_user_auth_enabled


OWNER_ID_FIELD = "owner_id"
DOCUMENT_ID_FIELD = "document_id"


def document_filter(
    owner_id: str,
    *,
    document_ids: str | Sequence[str] | None = None,
    must: list | None = None,
) -> models.Filter:
    """Build a Qdrant filter scoped to one authenticated owner.

    Existing owner-less records remain visible only in legacy single-user mode.
    """
    required = list(must or [])
    if document_ids is not None:
        values = (
            [document_ids]
            if isinstance(document_ids, str)
            else list(document_ids)
        )
        if len(values) == 1:
            match = models.MatchValue(value=values[0])
        else:
            match = models.MatchAny(any=values)
        required.append(
            models.FieldCondition(
                key=DOCUMENT_ID_FIELD,
                match=match,
            )
        )

    owners = [
        models.FieldCondition(
            key=OWNER_ID_FIELD,
            match=models.MatchValue(value=owner_id),
        )
    ]
    if not multi_user_auth_enabled():
        owners.append(
            models.IsEmptyCondition(
                is_empty=models.PayloadField(key=OWNER_ID_FIELD)
            )
        )
    return models.Filter(must=required, should=owners)


def assert_documents_owned(
    qdrant,
    document_ids: Sequence[str],
    owner_id: str,
    *,
    collection_name: str = "documents",
) -> None:
    """Reject a search unless every requested ID has a chunk owned by the caller."""
    requested = set(document_ids)
    if not requested:
        raise PermissionError("Select at least one available document.")

    found: set[str] = set()
    offset = None
    while True:
        points, offset = qdrant.scroll(
            collection_name=collection_name,
            scroll_filter=document_filter(
                owner_id,
                document_ids=list(requested),
            ),
            limit=256,
            offset=offset,
            with_payload=[DOCUMENT_ID_FIELD],
            with_vectors=False,
        )
        for point in points:
            value = (point.payload or {}).get(DOCUMENT_ID_FIELD)
            if isinstance(value, str):
                found.add(value)
        if found == requested or offset is None:
            break
    if found != requested:
        raise PermissionError(
            "One or more selected documents are unavailable."
        )
