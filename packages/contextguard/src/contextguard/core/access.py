"""Document attributes carried in chunk metadata: access lists and disclosure tags.

Chunk metadata is a flat ``dict[str, str]`` (the frozen contract), so list-valued
attributes are stored comma-separated. These helpers are the one place that
encodes and decodes them, shared by ingestion, retrieval, and the guard so the
SQL push-down and the in-memory checks can never disagree.

Document-level access (fail-closed by construction): a document with an empty
access list is open to everyone the per-chunk policy admits; a document with a
non-empty list is reachable only by a listed user or a member of a listed group.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping

ACCESS_GROUPS_KEY = "access_groups"
ACCESS_USERS_KEY = "access_users"
TAGS_KEY = "tags"
PROJECT_KEY = "project"


def split_list(value: str | None) -> list[str]:
    """Decode a comma-separated metadata value into a clean, ordered list."""
    if not value:
        return []
    seen: list[str] = []
    for part in value.split(","):
        item = part.strip()
        if item and item not in seen:
            seen.append(item)
    return seen


def join_list(values: Iterable[str]) -> str:
    """Encode a list for chunk metadata (inverse of :func:`split_list`)."""
    return ",".join(split_list(",".join(values)))


def access_lists(metadata: Mapping[str, str]) -> tuple[list[str], list[str]]:
    """Return ``(groups, users)`` the document is restricted to (empty = open)."""
    return (
        split_list(metadata.get(ACCESS_GROUPS_KEY)),
        split_list(metadata.get(ACCESS_USERS_KEY)),
    )


def is_restricted(metadata: Mapping[str, str]) -> bool:
    """True when the document carries a document-level access list."""
    groups, users = access_lists(metadata)
    return bool(groups or users)


def can_access(metadata: Mapping[str, str], sub: str | None, groups: Iterable[str]) -> bool:
    """Whether ``sub`` (a member of ``groups``) may read this document.

    Open documents are readable by anyone; restricted documents require the user
    to be listed directly or to share at least one group with the access list.
    An unknown caller (``sub is None``, no groups) only ever reaches open
    documents.
    """
    allowed_groups, allowed_users = access_lists(metadata)
    if not allowed_groups and not allowed_users:
        return True
    if sub is not None and sub in allowed_users:
        return True
    return bool(set(allowed_groups) & set(groups))


__all__ = [
    "ACCESS_GROUPS_KEY",
    "ACCESS_USERS_KEY",
    "PROJECT_KEY",
    "TAGS_KEY",
    "access_lists",
    "can_access",
    "is_restricted",
    "join_list",
    "split_list",
]
