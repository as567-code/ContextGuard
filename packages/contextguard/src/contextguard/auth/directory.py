"""Group directory: which access groups each user belongs to (document-level ACL).

Group membership is resolved **server-side on every request**, never carried in
the token: revoking a membership (editing ``data/groups.yaml``) takes effect on
the caller's very next request, with no token reissue. The file is re-read
whenever its modification time changes.

Fail-closed: a missing, unreadable, or malformed directory resolves every user
to *no* groups, so restricted documents become unreachable rather than open.

File format::

    groups:
      - name: mna-team
        tenant: acme
        description: Deal team cleared for M&A material.
        members: [legal@acme, admin@acme]
"""

from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

import structlog
import yaml

logger = structlog.get_logger(__name__)

DEFAULT_GROUPS_PATH = "data/groups.yaml"


@dataclass(frozen=True)
class Group:
    """One access group, scoped to a tenant."""

    name: str
    tenant: str
    members: tuple[str, ...]
    description: str = ""


@dataclass
class GroupDirectory:
    """File-backed, auto-reloading group membership lookup."""

    path: Path
    _groups: tuple[Group, ...] = field(default=(), init=False)
    _stamp: tuple[int, int] | None = field(default=None, init=False)
    _lock: threading.Lock = field(default_factory=threading.Lock, init=False)

    @classmethod
    def from_env(cls) -> GroupDirectory:
        return cls(Path(os.getenv("GROUPS_PATH", DEFAULT_GROUPS_PATH)))

    def groups(self) -> tuple[Group, ...]:
        """Current groups, reloading the file if it changed since the last read."""
        with self._lock:
            try:
                stat = self.path.stat()
                stamp = (stat.st_mtime_ns, stat.st_size)
            except OSError:
                self._groups, self._stamp = (), None
                return ()
            if stamp != self._stamp:
                self._groups = self._load()
                self._stamp = stamp
            return self._groups

    def groups_for(self, sub: str, tenant: str) -> list[str]:
        """Names of the groups ``sub`` belongs to within ``tenant`` (sorted)."""
        return sorted({g.name for g in self.groups() if g.tenant == tenant and sub in g.members})

    def _load(self) -> tuple[Group, ...]:
        try:
            raw = yaml.safe_load(self.path.read_text(encoding="utf-8")) or {}
            entries = raw.get("groups", []) if isinstance(raw, dict) else None
            if not isinstance(entries, list):
                raise ValueError("'groups' must be a list")
            return tuple(
                Group(
                    name=str(entry["name"]),
                    tenant=str(entry["tenant"]),
                    members=tuple(str(m) for m in entry.get("members", []) or []),
                    description=str(entry.get("description", "")),
                )
                for entry in entries
            )
        except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as exc:
            logger.warning("group_directory.invalid", path=str(self.path), error=str(exc))
            return ()


__all__ = ["DEFAULT_GROUPS_PATH", "Group", "GroupDirectory"]
