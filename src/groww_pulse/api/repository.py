"""Read immutable exported snapshots; a changed invalid file fails closed."""

import os
from pathlib import Path

from pydantic import ValidationError

from groww_pulse.api.contracts import DashboardSnapshot

MAX_SNAPSHOT_BYTES = 8 * 1024 * 1024


class SnapshotUnavailable(Exception):
    """No usable selected read model is available."""


class SnapshotRepository:
    def __init__(self, path: Path):
        self.path = path
        self._signature: tuple[int, int, int] | None = None
        self._snapshot: DashboardSnapshot | None = None

    def load(self) -> DashboardSnapshot:
        try:
            with self.path.open("rb") as stream:
                metadata = os.fstat(stream.fileno())
                signature = (
                    metadata.st_ino,
                    metadata.st_mtime_ns,
                    metadata.st_size,
                )
                if metadata.st_size > MAX_SNAPSHOT_BYTES:
                    raise SnapshotUnavailable
                if signature == self._signature and self._snapshot is not None:
                    return self._snapshot
                data = stream.read(MAX_SNAPSHOT_BYTES + 1)
            if len(data) > MAX_SNAPSHOT_BYTES:
                raise SnapshotUnavailable
            snapshot = DashboardSnapshot.model_validate_json(data)
            self._snapshot, self._signature = snapshot, signature
            return snapshot
        except (OSError, ValueError, ValidationError) as error:
            raise SnapshotUnavailable from error
