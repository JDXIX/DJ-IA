"""Capa Infrastructure: Gestión de Caché Temporal Local con política LRU y pinning (RF-058)."""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Iterator, Optional
from uuid import UUID, uuid4

from backend.application.puertos import ICacheManagerPort
from backend.domain.entidades import EntradaCacheAudio


class AdaptadorGestorCache(ICacheManagerPort):
    def __init__(self, db_path: str, cache_dir: str, max_bytes: int = 1500 * 1024 * 1024) -> None:
        self._db_path = db_path
        self._cache_dir = cache_dir
        self._max_bytes = max_bytes
        self._lock = threading.RLock()
        os.makedirs(self._cache_dir, exist_ok=True)

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def obtener_directorio_cache(self) -> str:
        os.makedirs(self._cache_dir, exist_ok=True)
        return self._cache_dir

    def registrar_archivo(self, track_id: UUID, file_path: str, pinned: bool = False) -> EntradaCacheAudio:
        size = os.path.getsize(file_path) if os.path.isfile(file_path) else 0
        now = datetime.now(timezone.utc)
        entry = EntradaCacheAudio(
            cache_id=uuid4(),
            local_file_path=file_path,
            size_bytes=size,
            last_accessed_at=now,
            pinned_for_playback=pinned,
        )
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO cache_entries (cache_id, track_id, local_file_path, size_bytes, last_accessed_at, pinned_for_playback)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(track_id) DO UPDATE SET
                    local_file_path=excluded.local_file_path,
                    size_bytes=excluded.size_bytes,
                    last_accessed_at=excluded.last_accessed_at,
                    pinned_for_playback=excluded.pinned_for_playback
                """,
                (
                    str(entry.cache_id),
                    str(track_id),
                    file_path,
                    size,
                    now.isoformat(),
                    1 if pinned else 0,
                ),
            )
        self.aplicar_limite()
        return entry

    def establecer_fijado(self, track_id: UUID, pinned: bool) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE cache_entries SET pinned_for_playback = ?, last_accessed_at = ? WHERE track_id = ?",
                (1 if pinned else 0, datetime.now(timezone.utc).isoformat(), str(track_id)),
            )

    def obtener_ruta_cache(self, track_id: UUID) -> Optional[str]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT local_file_path FROM cache_entries WHERE track_id = ?", (str(track_id),)
            ).fetchone()
            if row and os.path.isfile(row["local_file_path"]):
                conn.execute(
                    "UPDATE cache_entries SET last_accessed_at = ? WHERE track_id = ?",
                    (datetime.now(timezone.utc).isoformat(), str(track_id)),
                )
                return row["local_file_path"]
        return None

    def aplicar_limite(self) -> int:
        removed = 0
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT track_id, local_file_path, size_bytes, pinned_for_playback FROM cache_entries ORDER BY last_accessed_at ASC"
            ).fetchall()
            total = sum(int(r["size_bytes"]) for r in rows)
            for r in rows:
                if total <= self._max_bytes:
                    break
                if int(r["pinned_for_playback"]) == 1:
                    continue
                path = r["local_file_path"]
                if os.path.isfile(path):
                    try:
                        os.remove(path)
                    except OSError:
                        continue
                conn.execute("DELETE FROM cache_entries WHERE track_id = ?", (r["track_id"],))
                total -= int(r["size_bytes"])
                removed += 1
        return removed

    def limpiar_cache_sesion(self) -> int:
        removed = 0
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT local_file_path FROM cache_entries").fetchall()
            for r in rows:
                p = r["local_file_path"]
                if os.path.isfile(p):
                    try:
                        os.remove(p)
                        removed += 1
                    except OSError:
                        pass
            conn.execute("DELETE FROM cache_entries")
        # Limpiar archivos huérfanos dentro de data/cache/
        if os.path.isdir(self._cache_dir):
            for fname in os.listdir(self._cache_dir):
                fpath = os.path.join(self._cache_dir, fname)
                if os.path.isfile(fpath):
                    try:
                        os.remove(fpath)
                        removed += 1
                    except OSError:
                        pass
        return removed
