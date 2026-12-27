"""Capa Infrastructure: Repositorio SQLite local ACID con migraciones seguras, favoritos (RF-011) e historial (RF-056)."""
from __future__ import annotations

import json
import os
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator, Optional
from uuid import UUID, uuid4

from backend.application.puertos import (
    IDecisionLogRepository,
    IPresetAndHistoryRepository,
    ISessionRepository,
    ITrackRepository,
)
from backend.domain.entidades import (
    EntradaCacheAudio,
    ElementoCola,
    Sesion,
    EventoSesion,
    Pista,
    PlanTransicion,
)
from backend.domain.objetos_valor import (
    PerfilAcustico,
    EstadoDisponibilidad,
    RitmoCambio,
    NivelIntensidad,
    SaltoInterno,
    PerfilSonoridad,
    ContextoMusical,
    FaseFiesta,
    OrigenElementoCola,
    PerfilSemantico,
    EstadoSesion,
    SeccionPista,
    TipoFuentePista,
    PuntoTransicion,
    EstrategiaTransicion,
)


def _iso(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).isoformat()


def _parse_dt(val: str) -> datetime:
    return datetime.fromisoformat(val)


class RepositorioSQLite(
    ISessionRepository,
    ITrackRepository,
    IDecisionLogRepository,
    IPresetAndHistoryRepository,
):
    """Implementa los repositorios de salida con SQLite local ACID y migraciones aditivas seguras."""

    def __init__(self, db_path: str) -> None:
        self._db_path = db_path
        os.makedirs(os.path.dirname(os.path.abspath(db_path)), exist_ok=True)
        self._lock = threading.RLock()
        self._init_schema()

    @contextmanager
    def _connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self._db_path, check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        try:
            with conn:
                yield conn
        finally:
            conn.close()

    def _ensure_column(self, conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
        cols = {row["name"] for row in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if column not in cols:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS sessions (
                    session_id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    mood TEXT NOT NULL,
                    intensity TEXT NOT NULL,
                    genres_json TEXT NOT NULL,
                    artists_json TEXT NOT NULL,
                    allow_artist_set INTEGER NOT NULL DEFAULT 1,
                    party_phase TEXT NOT NULL DEFAULT 'WARMUP',
                    phase_locked INTEGER NOT NULL DEFAULT 0,
                    active_deck TEXT NOT NULL DEFAULT 'A',
                    current_track_id TEXT,
                    master_volume REAL NOT NULL DEFAULT 0.85,
                    muted INTEGER NOT NULL DEFAULT 0,
                    offline_mode INTEGER NOT NULL DEFAULT 0,
                    pending_pace TEXT,
                    transition_plan_json TEXT,
                    started_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS tracks (
                    track_id TEXT PRIMARY KEY,
                    source_type TEXT NOT NULL,
                    external_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    artist TEXT NOT NULL,
                    duration_seconds INTEGER NOT NULL,
                    thumbnail_url TEXT NOT NULL DEFAULT '',
                    availability TEXT NOT NULL,
                    UNIQUE(source_type, external_id)
                );

                CREATE TABLE IF NOT EXISTS musical_profiles (
                    track_id TEXT PRIMARY KEY REFERENCES tracks(track_id) ON DELETE CASCADE,
                    bpm REAL,
                    rhythm_stability REAL,
                    energy_score REAL,
                    camelot_key TEXT NOT NULL DEFAULT '',
                    beat_timestamps_json TEXT,
                    downbeats_json TEXT,
                    sections_json TEXT,
                    drop_seconds REAL,
                    cue_in_seconds REAL,
                    cue_out_seconds REAL,
                    integrated_lufs REAL,
                    true_peak_db REAL,
                    gain_adjustment_db REAL,
                    detected_genres_json TEXT NOT NULL DEFAULT '[]',
                    detected_moods_json TEXT NOT NULL DEFAULT '[]',
                    region_tag TEXT NOT NULL DEFAULT 'LATAM_EC',
                    source_keywords_json TEXT NOT NULL DEFAULT '[]'
                );

                CREATE TABLE IF NOT EXISTS queue_items (
                    item_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
                    track_id TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    origin TEXT NOT NULL,
                    confirmed_by_user INTEGER NOT NULL DEFAULT 0,
                    added_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS session_events (
                    event_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
                    track_id TEXT,
                    action_type TEXT NOT NULL,
                    details TEXT NOT NULL DEFAULT '',
                    occurred_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS cache_entries (
                    cache_id TEXT PRIMARY KEY,
                    track_id TEXT NOT NULL UNIQUE REFERENCES tracks(track_id) ON DELETE CASCADE,
                    local_file_path TEXT NOT NULL,
                    size_bytes INTEGER NOT NULL,
                    last_accessed_at TEXT NOT NULL,
                    pinned_for_playback INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS decision_logs (
                    log_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL REFERENCES sessions(session_id) ON DELETE CASCADE,
                    from_track_id TEXT,
                    to_track_id TEXT NOT NULL,
                    strategy TEXT NOT NULL,
                    score_breakdown_json TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS favorite_presets (
                    preset_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    mood TEXT NOT NULL,
                    intensity TEXT NOT NULL,
                    genres_json TEXT NOT NULL DEFAULT '[]',
                    artists_json TEXT NOT NULL DEFAULT '[]',
                    allow_artist_set INTEGER NOT NULL DEFAULT 1,
                    created_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS session_summaries (
                    summary_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    event_type TEXT NOT NULL,
                    mood TEXT NOT NULL,
                    intensity TEXT NOT NULL,
                    tracks_played INTEGER NOT NULL,
                    tracks_skipped INTEGER NOT NULL,
                    tracks_requested INTEGER NOT NULL,
                    top_artists_json TEXT NOT NULL DEFAULT '[]',
                    started_at TEXT NOT NULL,
                    ended_at TEXT NOT NULL
                );
                """
            )
            # Migraciones aditivas seguras para BDs creadas con v1.0
            self._ensure_column(conn, "sessions", "party_phase", "TEXT NOT NULL DEFAULT 'WARMUP'")
            self._ensure_column(conn, "sessions", "phase_locked", "INTEGER NOT NULL DEFAULT 0")
            self._ensure_column(conn, "musical_profiles", "camelot_key", "TEXT NOT NULL DEFAULT ''")
            self._ensure_column(conn, "musical_profiles", "downbeats_json", "TEXT")
            self._ensure_column(conn, "musical_profiles", "sections_json", "TEXT")
            self._ensure_column(conn, "musical_profiles", "drop_seconds", "REAL")

    # ==================== Save dispatch ====================

    def save(self, obj: Any) -> None:
        if isinstance(obj, Sesion):
            self._save_session(obj)
        elif isinstance(obj, Pista):
            self._save_track(obj)
        else:
            raise TypeError(f"Tipo no soportado en RepositorioSQLite.save: {type(obj)}")

    def _save_session(self, session: Sesion) -> None:
        plan_json = None
        if session.active_transition_plan is not None:
            p = session.active_transition_plan
            plan_json = json.dumps(
                {
                    "plan_id": str(p.plan_id),
                    "from_track_id": str(p.from_track_id),
                    "to_track_id": str(p.to_track_id),
                    "strategy": p.strategy.value,
                    "out_point": {
                        "position_seconds": p.out_point.position_seconds,
                        "bar_index": p.out_point.bar_index,
                        "confidence": p.out_point.confidence,
                    },
                    "in_point": {
                        "position_seconds": p.in_point.position_seconds,
                        "bar_index": p.in_point.bar_index,
                        "confidence": p.in_point.confidence,
                    },
                    "tempo_adjust_ratio": p.tempo_adjust_ratio,
                    "target_duration_seconds": p.target_duration_seconds,
                    "reason": p.reason,
                    "use_bass_swap": p.use_bass_swap,
                    "use_hpf_sweep": p.use_hpf_sweep,
                    "use_echo_out": p.use_echo_out,
                    "use_vocal_blend": p.use_vocal_blend,
                    "internal_jump": (
                        {
                            "from_seconds": p.internal_jump.from_seconds,
                            "to_seconds": p.internal_jump.to_seconds,
                            "reason": p.internal_jump.reason,
                        }
                        if p.internal_jump
                        else None
                    ),
                }
            )

        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO sessions (
                    session_id, status, event_type, mood, intensity,
                    genres_json, artists_json, allow_artist_set,
                    party_phase, phase_locked,
                    active_deck, current_track_id, master_volume, muted,
                    offline_mode, pending_pace, transition_plan_json,
                    started_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(session_id) DO UPDATE SET
                    status=excluded.status,
                    event_type=excluded.event_type,
                    mood=excluded.mood,
                    intensity=excluded.intensity,
                    genres_json=excluded.genres_json,
                    artists_json=excluded.artists_json,
                    allow_artist_set=excluded.allow_artist_set,
                    party_phase=excluded.party_phase,
                    phase_locked=excluded.phase_locked,
                    active_deck=excluded.active_deck,
                    current_track_id=excluded.current_track_id,
                    master_volume=excluded.master_volume,
                    muted=excluded.muted,
                    offline_mode=excluded.offline_mode,
                    pending_pace=excluded.pending_pace,
                    transition_plan_json=excluded.transition_plan_json,
                    updated_at=excluded.updated_at
                """,
                (
                    str(session.session_id),
                    session.status.value,
                    session.context.event_type,
                    session.context.mood,
                    session.context.intensity.value,
                    json.dumps(list(session.context.genres)),
                    json.dumps(list(session.context.artists)),
                    1 if session.context.allow_artist_set else 0,
                    session.party_phase.value,
                    1 if session.phase_locked else 0,
                    session.active_deck,
                    str(session.current_track_id) if session.current_track_id else None,
                    session.master_volume,
                    1 if session.muted else 0,
                    1 if session.offline_mode else 0,
                    session.pending_pace.value if session.pending_pace else None,
                    plan_json,
                    _iso(session.started_at),
                    _iso(session.updated_at),
                ),
            )
            conn.execute("DELETE FROM queue_items WHERE session_id = ?", (str(session.session_id),))
            for item in session.queue:
                conn.execute(
                    """
                    INSERT INTO queue_items (item_id, session_id, track_id, position, origin, confirmed_by_user, added_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(item.item_id),
                        str(session.session_id),
                        str(item.track_id),
                        item.position,
                        item.origin.value,
                        1 if item.confirmed_by_user else 0,
                        _iso(item.added_at),
                    ),
                )
            for ev in session.events:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO session_events (event_id, session_id, track_id, action_type, details, occurred_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(ev.event_id),
                        str(session.session_id),
                        str(ev.track_id) if ev.track_id else None,
                        ev.action_type,
                        ev.details,
                        _iso(ev.occurred_at),
                    ),
                )

    def get_active(self) -> Optional[Sesion]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM sessions WHERE status NOT IN ('ENDED') ORDER BY updated_at DESC LIMIT 1"
            ).fetchone()
            return self._hydrate_session(conn, row) if row else None

    def get_by_id(self, entity_id: UUID) -> Optional[Any]:
        with self._lock, self._connect() as conn:
            t_row = conn.execute("SELECT * FROM tracks WHERE track_id = ?", (str(entity_id),)).fetchone()
            if t_row is not None:
                return self._hydrate_track(conn, t_row)
            s_row = conn.execute("SELECT * FROM sessions WHERE session_id = ?", (str(entity_id),)).fetchone()
            if s_row is not None:
                return self._hydrate_session(conn, s_row)
            return None

    def _hydrate_session(self, conn: sqlite3.Connection, row: sqlite3.Row) -> Sesion:
        sid = UUID(row["session_id"])
        ctx = ContextoMusical(
            event_type=row["event_type"],
            mood=row["mood"],
            intensity=NivelIntensidad(row["intensity"]),
            genres=tuple(json.loads(row["genres_json"])),
            artists=tuple(json.loads(row["artists_json"])),
            allow_artist_set=bool(row["allow_artist_set"]),
        )
        q_rows = conn.execute(
            "SELECT * FROM queue_items WHERE session_id = ? ORDER BY position ASC", (str(sid),)
        ).fetchall()
        queue = [
            ElementoCola(
                item_id=UUID(qr["item_id"]),
                track_id=UUID(qr["track_id"]),
                position=int(qr["position"]),
                origin=OrigenElementoCola(qr["origin"]),
                confirmed_by_user=bool(qr["confirmed_by_user"]),
                added_at=_parse_dt(qr["added_at"]),
            )
            for qr in q_rows
        ]
        ev_rows = conn.execute(
            "SELECT * FROM session_events WHERE session_id = ? ORDER BY occurred_at ASC", (str(sid),)
        ).fetchall()
        events = [
            EventoSesion(
                event_id=UUID(er["event_id"]),
                track_id=UUID(er["track_id"]) if er["track_id"] else None,
                action_type=er["action_type"],
                details=er["details"],
                occurred_at=_parse_dt(er["occurred_at"]),
            )
            for er in ev_rows
        ]
        plan = None
        if row["transition_plan_json"]:
            pd = json.loads(row["transition_plan_json"])
            ij = pd.get("internal_jump")
            plan = PlanTransicion(
                plan_id=UUID(pd["plan_id"]),
                from_track_id=UUID(pd["from_track_id"]),
                to_track_id=UUID(pd["to_track_id"]),
                strategy=EstrategiaTransicion(pd["strategy"]),
                out_point=PuntoTransicion(**pd["out_point"]),
                in_point=PuntoTransicion(**pd["in_point"]),
                tempo_adjust_ratio=float(pd["tempo_adjust_ratio"]),
                target_duration_seconds=int(pd["target_duration_seconds"]),
                reason=pd["reason"],
                use_bass_swap=bool(pd.get("use_bass_swap", True)),
                use_hpf_sweep=bool(pd.get("use_hpf_sweep", False)),
                use_echo_out=bool(pd.get("use_echo_out", False)),
                use_vocal_blend=bool(pd.get("use_vocal_blend", False)),
                internal_jump=SaltoInterno(**ij) if ij else None,
            )
        phase_str = row["party_phase"] if "party_phase" in row.keys() and row["party_phase"] else "WARMUP"
        phase_locked = bool(row["phase_locked"]) if "phase_locked" in row.keys() else False
        return Sesion(
            session_id=sid,
            status=EstadoSesion(row["status"]),
            context=ctx,
            party_phase=FaseFiesta(phase_str),
            phase_locked=phase_locked,
            active_deck=row["active_deck"],
            current_track_id=UUID(row["current_track_id"]) if row["current_track_id"] else None,
            master_volume=float(row["master_volume"]),
            muted=bool(row["muted"]),
            offline_mode=bool(row["offline_mode"]),
            pending_pace=RitmoCambio(row["pending_pace"]) if row["pending_pace"] else None,
            started_at=_parse_dt(row["started_at"]),
            updated_at=_parse_dt(row["updated_at"]),
            queue=queue,
            active_transition_plan=plan,
            events=events,
        )

    # ==================== ITrackRepository ====================

    def _save_track(self, track: Pista) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO tracks (track_id, source_type, external_id, title, artist, duration_seconds, thumbnail_url, availability)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(track_id) DO UPDATE SET
                    title=excluded.title,
                    artist=excluded.artist,
                    duration_seconds=excluded.duration_seconds,
                    thumbnail_url=excluded.thumbnail_url,
                    availability=excluded.availability
                """,
                (
                    str(track.track_id),
                    track.source_type.value,
                    track.external_id,
                    track.title,
                    track.artist,
                    track.duration_seconds,
                    track.thumbnail_url,
                    track.availability.value,
                ),
            )
            ap = track.acoustic_profile
            lp = track.loudness
            sp = track.semantic_profile
            sections_json = (
                json.dumps(
                    [
                        {
                            "label": s.label,
                            "start_seconds": s.start_seconds,
                            "end_seconds": s.end_seconds,
                            "energy": s.energy,
                        }
                        for s in ap.sections
                    ]
                )
                if ap
                else None
            )
            conn.execute(
                """
                INSERT INTO musical_profiles (
                    track_id, bpm, rhythm_stability, energy_score, camelot_key,
                    beat_timestamps_json, downbeats_json, sections_json, drop_seconds,
                    cue_in_seconds, cue_out_seconds, integrated_lufs, true_peak_db, gain_adjustment_db,
                    detected_genres_json, detected_moods_json, region_tag, source_keywords_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(track_id) DO UPDATE SET
                    bpm=excluded.bpm,
                    rhythm_stability=excluded.rhythm_stability,
                    energy_score=excluded.energy_score,
                    camelot_key=excluded.camelot_key,
                    beat_timestamps_json=excluded.beat_timestamps_json,
                    downbeats_json=excluded.downbeats_json,
                    sections_json=excluded.sections_json,
                    drop_seconds=excluded.drop_seconds,
                    cue_in_seconds=excluded.cue_in_seconds,
                    cue_out_seconds=excluded.cue_out_seconds,
                    integrated_lufs=excluded.integrated_lufs,
                    true_peak_db=excluded.true_peak_db,
                    gain_adjustment_db=excluded.gain_adjustment_db,
                    detected_genres_json=excluded.detected_genres_json,
                    detected_moods_json=excluded.detected_moods_json,
                    region_tag=excluded.region_tag,
                    source_keywords_json=excluded.source_keywords_json
                """,
                (
                    str(track.track_id),
                    ap.bpm if ap else None,
                    ap.rhythm_stability if ap else None,
                    ap.energy_score if ap else None,
                    ap.camelot_key if ap else "",
                    json.dumps(list(ap.beat_timestamps)) if ap else None,
                    json.dumps(list(ap.downbeat_timestamps)) if ap else None,
                    sections_json,
                    ap.drop_seconds if ap else None,
                    ap.cue_in_seconds if ap else None,
                    ap.cue_out_seconds if ap else None,
                    lp.integrated_lufs if lp else None,
                    lp.true_peak_db if lp else None,
                    lp.gain_adjustment_db if lp else None,
                    json.dumps(list(sp.detected_genres)),
                    json.dumps(list(sp.detected_moods)),
                    sp.region_tag,
                    json.dumps(list(sp.source_keywords)),
                ),
            )

    def get_by_external(self, source_type: str, external_id: str) -> Optional[Pista]:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM tracks WHERE source_type = ? AND external_id = ?",
                (source_type, external_id),
            ).fetchone()
            return self._hydrate_track(conn, row) if row else None

    def list_all(self, limit: int = 200) -> list[Pista]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM tracks LIMIT ?", (limit,)).fetchall()
            return [self._hydrate_track(conn, r) for r in rows]

    def list_cached_or_local(self) -> list[Pista]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT DISTINCT t.* FROM tracks t
                LEFT JOIN cache_entries c ON t.track_id = c.track_id
                WHERE t.source_type = 'LOCAL_FILE' OR c.local_file_path IS NOT NULL
                """
            ).fetchall()
            tracks = [self._hydrate_track(conn, r) for r in rows]
            return [
                t
                for t in tracks
                if (t.cache_entry and os.path.isfile(t.cache_entry.local_file_path))
                or (t.source_type == TipoFuentePista.LOCAL_FILE and os.path.isfile(t.external_id))
            ]

    def _hydrate_track(self, conn: sqlite3.Connection, row: sqlite3.Row) -> Pista:
        tid = UUID(row["track_id"])
        pr = conn.execute("SELECT * FROM musical_profiles WHERE track_id = ?", (str(tid),)).fetchone()
        cr = conn.execute("SELECT * FROM cache_entries WHERE track_id = ?", (str(tid),)).fetchone()

        acoustic = None
        loudness = None
        semantic = PerfilSemantico()
        if pr is not None:
            if pr["bpm"] is not None:
                raw_sections = json.loads(pr["sections_json"] or "[]") if "sections_json" in pr.keys() else []
                sections = tuple(SeccionPista(**s) for s in raw_sections)
                downbeats = tuple(json.loads(pr["downbeats_json"] or "[]")) if "downbeats_json" in pr.keys() else ()
                acoustic = PerfilAcustico(
                    bpm=float(pr["bpm"]),
                    rhythm_stability=float(pr["rhythm_stability"] or 0.0),
                    energy_score=float(pr["energy_score"] or 0.5),
                    camelot_key=(pr["camelot_key"] or "") if "camelot_key" in pr.keys() else "",
                    beat_timestamps=tuple(json.loads(pr["beat_timestamps_json"] or "[]")),
                    downbeat_timestamps=downbeats,
                    sections=sections,
                    cue_in_seconds=float(pr["cue_in_seconds"] or 0.0),
                    drop_seconds=float(pr["drop_seconds"] or 0.0) if "drop_seconds" in pr.keys() else 0.0,
                    cue_out_seconds=float(pr["cue_out_seconds"] or 0.0),
                )
            if pr["integrated_lufs"] is not None:
                loudness = PerfilSonoridad(
                    integrated_lufs=float(pr["integrated_lufs"]),
                    true_peak_db=float(pr["true_peak_db"] or -1.0),
                    gain_adjustment_db=float(pr["gain_adjustment_db"] or 0.0),
                )
            semantic = PerfilSemantico(
                detected_genres=tuple(json.loads(pr["detected_genres_json"] or "[]")),
                detected_moods=tuple(json.loads(pr["detected_moods_json"] or "[]")),
                region_tag=pr["region_tag"] or "LATAM_EC",
                source_keywords=tuple(json.loads(pr["source_keywords_json"] or "[]")),
            )

        cache_entry = None
        if cr is not None:
            cache_entry = EntradaCacheAudio(
                cache_id=UUID(cr["cache_id"]),
                local_file_path=cr["local_file_path"],
                size_bytes=int(cr["size_bytes"]),
                last_accessed_at=_parse_dt(cr["last_accessed_at"]),
                pinned_for_playback=bool(cr["pinned_for_playback"]),
            )

        return Pista(
            track_id=tid,
            source_type=TipoFuentePista(row["source_type"]),
            external_id=row["external_id"],
            title=row["title"],
            artist=row["artist"],
            duration_seconds=int(row["duration_seconds"]),
            thumbnail_url=row["thumbnail_url"] or "",
            availability=EstadoDisponibilidad(row["availability"]),
            acoustic_profile=acoustic,
            semantic_profile=semantic,
            loudness=loudness,
            cache_entry=cache_entry,
        )

    # ==================== IDecisionLogRepository ====================

    def log_decision(
        self,
        session_id: UUID,
        from_track_id: Optional[UUID],
        to_track_id: UUID,
        strategy: str,
        score_breakdown: dict[str, Any],
        reason: str,
    ) -> None:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO decision_logs (log_id, session_id, from_track_id, to_track_id, strategy, score_breakdown_json, reason, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    str(session_id),
                    str(from_track_id) if from_track_id else None,
                    str(to_track_id),
                    strategy,
                    json.dumps(score_breakdown),
                    reason,
                    _iso(datetime.now(timezone.utc)),
                ),
            )

    # ==================== IPresetAndHistoryRepository (RF-011, RF-056) ====================

    def guardar_preajuste(self, name: str, context: ContextoMusical) -> dict[str, Any]:
        pid = str(uuid4())
        now = _iso(datetime.now(timezone.utc))
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO favorite_presets (preset_id, name, event_type, mood, intensity, genres_json, artists_json, allow_artist_set, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    pid,
                    name.strip(),
                    context.event_type,
                    context.mood,
                    context.intensity.value,
                    json.dumps(list(context.genres)),
                    json.dumps(list(context.artists)),
                    1 if context.allow_artist_set else 0,
                    now,
                ),
            )
        return {
            "preset_id": pid,
            "name": name.strip(),
            "context": {
                "event_type": context.event_type,
                "mood": context.mood,
                "intensity": context.intensity.value,
                "genres": list(context.genres),
                "artists": list(context.artists),
                "allow_artist_set": context.allow_artist_set,
            },
            "created_at": now,
        }

    def listar_preajustes(self) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM favorite_presets ORDER BY created_at DESC").fetchall()
            return [
                {
                    "preset_id": r["preset_id"],
                    "name": r["name"],
                    "context": {
                        "event_type": r["event_type"],
                        "mood": r["mood"],
                        "intensity": r["intensity"],
                        "genres": json.loads(r["genres_json"]),
                        "artists": json.loads(r["artists_json"]),
                        "allow_artist_set": bool(r["allow_artist_set"]),
                    },
                    "created_at": r["created_at"],
                }
                for r in rows
            ]

    def eliminar_preajuste(self, preset_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute("DELETE FROM favorite_presets WHERE preset_id = ?", (preset_id,))
            return cur.rowcount > 0

    def save_session_summary(self, session: Sesion, top_artists: list[str]) -> dict[str, Any]:
        sid = str(uuid4())
        played = sum(1 for e in session.events if e.action_type == "PLAYED")
        skipped = sum(1 for e in session.events if e.action_type == "SKIPPED")
        requested = sum(1 for e in session.events if e.action_type == "REQUESTED")
        ended = _iso(datetime.now(timezone.utc))
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO session_summaries (summary_id, session_id, event_type, mood, intensity, tracks_played, tracks_skipped, tracks_requested, top_artists_json, started_at, ended_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    sid,
                    str(session.session_id),
                    session.context.event_type,
                    session.context.mood,
                    session.context.intensity.value,
                    played,
                    skipped,
                    requested,
                    json.dumps(top_artists[:8]),
                    _iso(session.started_at),
                    ended,
                ),
            )
        return {
            "summary_id": sid,
            "event_type": session.context.event_type,
            "mood": session.context.mood,
            "intensity": session.context.intensity.value,
            "tracks_played": played,
            "tracks_skipped": skipped,
            "tracks_requested": requested,
            "top_artists": top_artists[:8],
            "started_at": _iso(session.started_at),
            "ended_at": ended,
        }

    def list_session_summaries(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM session_summaries ORDER BY ended_at DESC LIMIT ?", (limit,)
            ).fetchall()
            return [
                {
                    "summary_id": r["summary_id"],
                    "event_type": r["event_type"],
                    "mood": r["mood"],
                    "intensity": r["intensity"],
                    "tracks_played": int(r["tracks_played"]),
                    "tracks_skipped": int(r["tracks_skipped"]),
                    "tracks_requested": int(r["tracks_requested"]),
                    "top_artists": json.loads(r["top_artists_json"]),
                    "started_at": r["started_at"],
                    "ended_at": r["ended_at"],
                }
                for r in rows
            ]
