"""Capa Application: Casos de uso P0 y Orquestador de Sesión DJ IA."""
from __future__ import annotations

import logging
import threading
from typing import Any, Optional
from uuid import UUID, uuid4

from backend.domain.entities import Session, SessionEvent, Track
from backend.domain.services import TrackScoringService, TransitionPlannerService
from backend.domain.value_objects import (
    AvailabilityStatus,
    ChangePace,
    MusicalContext,
    PartyPhase,
    QueueItemOrigin,
    SessionStatus,
    TrackSourceType,
)
from .ports import (
    AddQueueCommand,
    ChangeContextCommand,
    IAudioAnalyzerPort,
    IAudioEnginePort,
    ICacheManagerPort,
    IConnectivityPort,
    IDecisionLogRepository,
    IEventPublisherPort,
    IMediaSourcePort,
    IPresetAndHistoryRepository,
    ISessionRepository,
    ISessionUseCasePort,
    ITrackRepository,
    StartSessionCommand,
)

logger = logging.getLogger("dj_ia.use_cases")


class DJSessionOrchestrator(ISessionUseCasePort):
    """Implementa IInputPort orquestando Dominio y puertos IOutputPort (DIP)."""

    def __init__(
        self,
        session_repo: ISessionRepository,
        track_repo: ITrackRepository,
        decision_log_repo: IDecisionLogRepository,
        youtube_source: IMediaSourcePort,
        local_source: IMediaSourcePort,
        analyzer: IAudioAnalyzerPort,
        audio_engine: IAudioEnginePort,
        cache_manager: ICacheManagerPort,
        connectivity: IConnectivityPort,
        event_publisher: IEventPublisherPort,
        preset_history_repo: Optional[IPresetAndHistoryRepository] = None,
    ) -> None:
        self._session_repo = session_repo
        self._track_repo = track_repo
        self._decision_log_repo = decision_log_repo
        self._youtube_source = youtube_source
        self._local_source = local_source
        self._analyzer = analyzer
        self._audio_engine = audio_engine
        self._cache_manager = cache_manager
        self._connectivity = connectivity
        self._publisher = event_publisher
        self._preset_history_repo = preset_history_repo

        self._scoring = TrackScoringService()
        self._planner = TransitionPlannerService()

        self._lock = threading.RLock()
        self._prep_generation = 0
        self._preparing_track_id: Optional[UUID] = None
        self._prepared_track_id: Optional[UUID] = None
        self._status_notice: str = ""

        # Recuperar sesión activa si existía en SQLite (RF-062)
        self._session: Optional[Session] = self._session_repo.get_active()
        self._audio_engine.set_on_track_changed(self._on_engine_track_changed)

    # ==================== IInputPort ====================

    def get_suggestions(self, event_type: str, mood: str, intensity: str) -> dict[str, Any]:
        return self._analyzer.suggest_preferences(event_type, mood, intensity)

    def start_session(self, cmd: StartSessionCommand) -> dict[str, Any]:
        with self._lock:
            if not cmd.surprise_me:
                if cmd.initial_track_id is None or not cmd.initial_track_confirmed:
                    raise ValueError(
                        "Para iniciar manualmente debes seleccionar una pista y confirmarla en la alerta (RN-05)."
                    )

            # Si había sesión previa activa, cerrarla suavemente
            if self._session is not None and self._session.status not in (SessionStatus.ENDED,):
                self._audio_engine.fade_out_and_stop(0.6)
                self._session.finalize()
                self._session_repo.save(self._session)

            session = Session(
                session_id=uuid4(),
                status=SessionStatus.ACTIVE,
                context=cmd.context,
                active_deck="A",
            )
            self._session = session
            self._prepared_track_id = None
            self._preparing_track_id = None
            self._status_notice = ""

            # Elegir y preparar primera pista con resiliencia ante fallos de YouTube (RF-019, RNF-04)
            wav_path: Optional[str] = None
            first_track: Optional[Track] = None

            if cmd.surprise_me:
                for _ in range(5):
                    cand = self._discover_best_candidate(session, current_track=None)
                    if cand is None:
                        break
                    try:
                        wav_path, first_track = self._ensure_track_ready(cand, pinned=True)
                        break
                    except Exception as exc:
                        logger.warning("Falló descarga inicial de %s: %s. Probando alternativa.", cand.title, exc)
                        cand.availability = AvailabilityStatus.UNAVAILABLE
                        self._track_repo.save(cand)
                if first_track is None or wav_path is None:
                    self._session = None
                    raise RuntimeError(
                        "No se pudo obtener una pista procesable en YouTube ni en la biblioteca local para este contexto."
                    )
            else:
                assert cmd.initial_track_id is not None
                first_track = self._track_repo.get_by_id(cmd.initial_track_id)
                if first_track is None:
                    self._session = None
                    raise ValueError("La pista inicial seleccionada no existe en el catálogo.")
                if not first_track.is_mixable():
                    self._session = None
                    raise ValueError("La pista seleccionada no tiene audio procesable para mezcla (RN-12).")
                try:
                    wav_path, first_track = self._ensure_track_ready(first_track, pinned=True)
                except Exception as exc:
                    first_track.availability = AvailabilityStatus.UNAVAILABLE
                    self._track_repo.save(first_track)
                    self._session = None
                    raise RuntimeError(str(exc)) from exc
            gain_db = first_track.loudness.gain_adjustment_db if first_track.loudness else 0.0
            cue_in = first_track.acoustic_profile.cue_in_seconds if first_track.acoustic_profile else 0.0

            session.current_track_id = first_track.track_id
            session.record_event(
                SessionEvent(
                    event_id=uuid4(),
                    action_type="PLAYED",
                    track_id=first_track.track_id,
                    details="initial_track",
                )
            )
            self._session_repo.save(session)
            self._audio_engine.set_volume(session.master_volume, session.muted)
            self._audio_engine.start_track("A", wav_path, first_track.track_id, gain_db, cue_in)

            self._decision_log_repo.log_decision(
                session_id=session.session_id,
                from_track_id=None,
                to_track_id=first_track.track_id,
                strategy="INITIAL_START",
                score_breakdown={"surprise_me": cmd.surprise_me},
                reason="Inicio de sesión musical.",
            )

            # Disparar preparación anticipada en segundo plano (RF-025)
            self._schedule_prepare_next(urgent=False)
            snapshot = self.get_current_session() or {}
            self._publisher.publish("session_started", snapshot)
            return snapshot

    def get_current_session(self) -> Optional[dict[str, Any]]:
        with self._lock:
            if self._session is None:
                self._session = self._session_repo.get_active()
            if self._session is None or self._session.status == SessionStatus.ENDED:
                return None

            s = self._session
            current_track = self._track_repo.get_by_id(s.current_track_id) if s.current_track_id else None
            next_track = None
            if self._prepared_track_id:
                next_track = self._track_repo.get_by_id(self._prepared_track_id)
            elif self._preparing_track_id:
                next_track = self._track_repo.get_by_id(self._preparing_track_id)
            elif s.queue:
                next_track = self._track_repo.get_by_id(s.queue[0].track_id)

            queue_dto = []
            for item in s.queue:
                tr = self._track_repo.get_by_id(item.track_id)
                queue_dto.append(
                    {
                        "item_id": str(item.item_id),
                        "track_id": str(item.track_id),
                        "position": item.position,
                        "origin": item.origin.value,
                        "confirmed_by_user": item.confirmed_by_user,
                        "title": tr.title if tr else "Pista desconocida",
                        "artist": tr.artist if tr else "",
                        "duration_seconds": tr.duration_seconds if tr else 0,
                        "source_type": tr.source_type.value if tr else "YOUTUBE",
                        "thumbnail_url": tr.thumbnail_url if tr else "",
                    }
                )

            playback = self._audio_engine.get_playback_state()
            plan = s.active_transition_plan
            return {
                "session_id": str(s.session_id),
                "status": s.status.value,
                "party_phase": s.party_phase.value,
                "phase_locked": s.phase_locked,
                "active_deck": playback.get("active_deck", s.active_deck),
                "master_volume": s.master_volume,
                "muted": s.muted,
                "offline_mode": s.offline_mode,
                "notice": self._status_notice,
                "context": {
                    "event_type": s.context.event_type,
                    "mood": s.context.mood,
                    "intensity": s.context.intensity.value,
                    "genres": list(s.context.genres),
                    "artists": list(s.context.artists),
                    "allow_artist_set": s.context.allow_artist_set,
                },
                "current_track": self._track_to_dict(current_track) if current_track else None,
                "next_track": self._track_to_dict(next_track) if next_track else None,
                "next_state": (
                    "READY"
                    if self._prepared_track_id is not None
                    else ("PREPARING" if self._preparing_track_id is not None else "IDLE")
                ),
                "transition_plan": (
                    {
                        "strategy": plan.strategy.value,
                        "out_seconds": plan.out_point.position_seconds,
                        "in_seconds": plan.in_point.position_seconds,
                        "tempo_adjust_ratio": plan.tempo_adjust_ratio,
                        "duration_seconds": plan.target_duration_seconds,
                        "reason": plan.reason,
                        "use_bass_swap": plan.use_bass_swap,
                        "use_hpf_sweep": plan.use_hpf_sweep,
                        "use_echo_out": plan.use_echo_out,
                        "use_vocal_blend": plan.use_vocal_blend,
                        "internal_jump": (
                            {
                                "from_seconds": plan.internal_jump.from_seconds,
                                "to_seconds": plan.internal_jump.to_seconds,
                                "reason": plan.internal_jump.reason,
                            }
                            if plan.internal_jump
                            else None
                        ),
                    }
                    if plan
                    else None
                ),
                "playback": playback,
                "queue": queue_dto,
            }

    def search_catalog(self, query: str, source: str = "all") -> list[dict[str, Any]]:
        q = query.strip()
        if not q:
            return []
        results: list[Track] = []
        if source in ("all", "local"):
            try:
                results.extend(self._local_source.search(q, max_results=6))
            except Exception as exc:
                logger.warning("Error buscando en biblioteca local: %s", exc)

        if source in ("all", "youtube"):
            if self._connectivity.is_online():
                try:
                    yt_tracks = self._youtube_source.search(q, max_results=8)
                    results.extend(yt_tracks)
                    self._set_offline(False)
                except Exception as exc:
                    logger.warning("Error buscando en YouTube: %s", exc)
            else:
                self._set_offline(True)

        # Persistir en catálogo local para poder referenciarlos por track_id y enriquecer semántica
        out: list[dict[str, Any]] = []
        for tr in results:
            existing = self._track_repo.get_by_external(tr.source_type.value, tr.external_id)
            if existing is not None:
                tr = existing
            else:
                tr.semantic_profile = self._analyzer.classify_semantics(tr.title, tr.artist, query_hint=q)
                self._track_repo.save(tr)
            out.append(self._track_to_dict(tr))
        return out

    def add_to_queue(self, cmd: AddQueueCommand) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            tr = self._track_repo.get_by_id(cmd.track_id)
            if tr is None:
                raise ValueError("La pista solicitada no existe en el catálogo.")
            if not tr.is_mixable():
                raise ValueError("La pista seleccionada no puede procesarse para mezcla (RN-12).")

            item = s.enqueue_track(cmd.track_id, cmd.origin, confirmed_by_user=cmd.confirmed_by_user)
            self._session_repo.save(s)

            # Si quedó al frente de la cola, cancelar precarga previa sin cortar el deck activo (HU-06)
            if item.position == 0:
                self._audio_engine.cancel_preload()
                self._prepared_track_id = None
                self._schedule_prepare_next(urgent=(cmd.origin == QueueItemOrigin.USER_MIX_NOW))

            snapshot = self.get_current_session() or {}
            self._publisher.publish("queue_updated", snapshot)
            return snapshot

    def remove_from_queue(self, item_id: UUID) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            removed_track_id = next((i.track_id for i in s.queue if i.item_id == item_id), None)
            was_first = bool(s.queue and s.queue[0].item_id == item_id)
            s.remove_queue_item(item_id)
            self._session_repo.save(s)

            if was_first or (removed_track_id and removed_track_id in (self._prepared_track_id, self._preparing_track_id)):
                self._audio_engine.cancel_preload()
                self._prepared_track_id = None
                self._schedule_prepare_next(urgent=False)

            snapshot = self.get_current_session() or {}
            self._publisher.publish("queue_updated", snapshot)
            return snapshot

    def reorder_queue(self, ordered_item_ids: list[UUID]) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            prev_first = s.queue[0].track_id if s.queue else None
            s.reorder_queue(ordered_item_ids)
            self._session_repo.save(s)
            new_first = s.queue[0].track_id if s.queue else None
            if new_first != prev_first:
                self._audio_engine.cancel_preload()
                self._prepared_track_id = None
                self._schedule_prepare_next(urgent=False)
            snapshot = self.get_current_session() or {}
            self._publisher.publish("queue_updated", snapshot)
            return snapshot

    def change_context(self, cmd: ChangeContextCommand) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            s.change_context(cmd.context, cmd.pace)
            self._session_repo.save(s)

            # Si no hay pedidos manuales al frente y el cambio es inmediato, cancelar precarga IA y preparar ya
            has_manual_first = bool(s.queue and s.queue[0].is_user_request())
            if not has_manual_first:
                self._audio_engine.cancel_preload()
                self._prepared_track_id = None
                self._schedule_prepare_next(urgent=(cmd.pace == ChangePace.AS_SOON_AS_POSSIBLE))

            snapshot = self.get_current_session() or {}
            self._publisher.publish("context_changed", snapshot)
            return snapshot

    def skip_current(self) -> dict[str, Any]:
        """RF-023: acción directa en 1 clic con transición rápida y limpia."""
        with self._lock:
            s = self._require_active_session()
            if s.current_track_id:
                s.record_event(
                    SessionEvent(
                        event_id=uuid4(),
                        action_type="SKIPPED",
                        track_id=s.current_track_id,
                        details="user_skip_1click",
                    )
                )
                self._session_repo.save(s)

            if self._audio_engine.trigger_immediate_transition(duration_seconds=2.5):
                return self.get_current_session() or {}

            # Si aún no estaba lista la siguiente pista, prepararla urgente
            self._schedule_prepare_next(urgent=True)
            return self.get_current_session() or {}

    def pause(self) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            s.status = SessionStatus.PAUSED
            self._audio_engine.pause()
            self._session_repo.save(s)
            snapshot = self.get_current_session() or {}
            self._publisher.publish("playback_paused", snapshot)
            return snapshot

    def resume(self) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            s.status = SessionStatus.OFFLINE_FALLBACK if s.offline_mode else SessionStatus.ACTIVE
            self._audio_engine.resume()
            self._session_repo.save(s)
            snapshot = self.get_current_session() or {}
            self._publisher.publish("playback_resumed", snapshot)
            return snapshot

    def set_volume(self, volume: float, muted: Optional[bool] = None) -> dict[str, Any]:
        # Aplicar inmediatamente al motor de audio para respuesta instantánea (0 ms de delay)
        s = self._require_active_session()
        new_vol = max(0.0, min(1.0, float(volume)))
        new_muted = s.muted if muted is None else bool(muted)
        self._audio_engine.set_volume(new_vol, new_muted)
        with self._lock:
            s.set_volume(new_vol, new_muted)
            self._session_repo.save(s)
            return self.get_current_session() or {}

    def set_party_phase(self, phase: Optional[PartyPhase], locked: bool = True) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            if phase is None:
                s.phase_locked = False
                s.advance_phase_if_auto()
            else:
                s.set_party_phase(phase, locked=locked)
            self._session_repo.save(s)
            has_manual_first = bool(s.queue and s.queue[0].is_user_request())
            if not has_manual_first:
                self._audio_engine.cancel_preload()
                self._prepared_track_id = None
                self._schedule_prepare_next(urgent=False)
            snapshot = self.get_current_session() or {}
            self._publisher.publish("phase_changed", snapshot)
            return snapshot

    def list_presets(self) -> list[dict[str, Any]]:
        if self._preset_history_repo is None:
            return []
        return self._preset_history_repo.list_presets()

    def save_preset(self, name: str, context: MusicalContext) -> dict[str, Any]:
        if self._preset_history_repo is None:
            raise RuntimeError("Repositorio de favoritos no configurado.")
        if not name.strip():
            raise ValueError("El nombre del favorito no puede estar vacío.")
        return self._preset_history_repo.save_preset(name, context)

    def delete_preset(self, preset_id: str) -> bool:
        if self._preset_history_repo is None:
            return False
        return self._preset_history_repo.delete_preset(preset_id)

    def list_history(self) -> list[dict[str, Any]]:
        if self._preset_history_repo is None:
            return []
        return self._preset_history_repo.list_session_summaries()

    def finalize_session(self) -> dict[str, Any]:
        """RF-061 + RF-058 + RF-056: guarda resumen, fade-out corto, limpia caché temporal y cierra."""
        with self._lock:
            self._prep_generation += 1
            if self._session is None:
                self._cache_manager.clear_session_cache()
                return {"status": "ENDED", "cache_cleared": True}

            s = self._session
            s.status = SessionStatus.FINALIZING
            self._session_repo.save(s)

            # Guardar resumen en historial (RF-056)
            if self._preset_history_repo is not None:
                artist_counts: dict[str, int] = {}
                for ev in s.events:
                    if ev.action_type == "PLAYED" and ev.track_id:
                        tr = self._track_repo.get_by_id(ev.track_id)
                        if tr and tr.artist:
                            artist_counts[tr.artist] = artist_counts.get(tr.artist, 0) + 1
                top_artists = [a for a, _ in sorted(artist_counts.items(), key=lambda x: x[1], reverse=True)]
                self._preset_history_repo.save_session_summary(s, top_artists)

            self._audio_engine.fade_out_and_stop(duration_seconds=1.5)
            removed = self._cache_manager.clear_session_cache()
            s.finalize()
            self._session_repo.save(s)
            self._session = None
            self._prepared_track_id = None
            self._preparing_track_id = None
            self._status_notice = ""

            payload = {"status": "ENDED", "cache_files_removed": removed}
            self._publisher.publish("session_finalized", payload)
            return payload

    # ==================== Preparación en 2.º plano y Callbacks ====================

    def _schedule_prepare_next(self, urgent: bool) -> None:
        with self._lock:
            self._prep_generation += 1
            gen = self._prep_generation
        t = threading.Thread(target=self._prepare_next_worker, args=(gen, urgent), daemon=True)
        t.start()

    def _prepare_next_worker(self, generation: int, urgent: bool) -> None:
        try:
            with self._lock:
                s = self._session
                if s is None or s.status in (SessionStatus.FINALIZING, SessionStatus.ENDED):
                    return
                current_track = self._track_repo.get_by_id(s.current_track_id) if s.current_track_id else None
                if current_track is None:
                    return

                # 1. Tomar candidato del frente de la cola o descubrir uno nuevo con IA
                if s.queue:
                    next_track = self._track_repo.get_by_id(s.queue[0].track_id)
                    origin_label = s.queue[0].origin.value
                else:
                    next_track = None
                    origin_label = QueueItemOrigin.AI_AUTO.value

            if next_track is None:
                next_track = self._discover_best_candidate(s, current_track)
                if next_track is None:
                    self._status_notice = "Sin pistas alternativas disponibles en este momento."
                    return
                with self._lock:
                    if generation != self._prep_generation or self._session is None:
                        return
                    self._session.enqueue_track(
                        next_track.track_id, QueueItemOrigin.AI_AUTO, confirmed_by_user=False
                    )
                    self._session_repo.save(self._session)

            with self._lock:
                if generation != self._prep_generation:
                    return
                self._preparing_track_id = next_track.track_id
            self._publisher.publish("preparing_next", self.get_current_session() or {})

            # 2. Descargar + analizar en segundo plano (sin sostener el lock)
            try:
                wav_path, ready_track = self._ensure_track_ready(next_track, pinned=True)
            except Exception as exc:
                logger.warning("Falló preparación de pista %s: %s. Buscando alternativa.", next_track.title, exc)
                # RNF-04 / RF-019: marcar no disponible, quitar de cola y reintentar otra alternativa
                next_track.availability = AvailabilityStatus.UNAVAILABLE
                self._track_repo.save(next_track)
                with self._lock:
                    if self._session and self._session.queue and self._session.queue[0].track_id == next_track.track_id:
                        self._session.queue.pop(0)
                        self._session_repo.save(self._session)
                    self._preparing_track_id = None
                if generation == self._prep_generation:
                    self._prepare_next_worker(generation, urgent)
                return

            with self._lock:
                if generation != self._prep_generation or self._session is None:
                    self._cache_manager.set_pinned(ready_track.track_id, False)
                    return

                playback = self._audio_engine.get_playback_state()
                pos_sec = float(playback.get("position_seconds", 0.0))
                plan = self._planner.plan_transition(
                    from_track=current_track,
                    to_track=ready_track,
                    intensity=self._session.context.intensity,
                    party_phase=self._session.party_phase,
                    urgent=urgent,
                    current_position_seconds=pos_sec,
                )
                self._session.active_transition_plan = plan
                self._session_repo.save(self._session)

                target_deck = "B" if playback.get("active_deck", self._session.active_deck) == "A" else "A"
                gain_db = ready_track.loudness.gain_adjustment_db if ready_track.loudness else 0.0
                self._audio_engine.preload_next(
                    deck=target_deck,
                    wav_path=wav_path,
                    track_id=ready_track.track_id,
                    gain_db=gain_db,
                    plan=plan,
                )
                self._preparing_track_id = None
                self._prepared_track_id = ready_track.track_id

                self._decision_log_repo.log_decision(
                    session_id=self._session.session_id,
                    from_track_id=current_track.track_id,
                    to_track_id=ready_track.track_id,
                    strategy=plan.strategy.value,
                    score_breakdown={"origin": origin_label, "tempo_ratio": plan.tempo_adjust_ratio},
                    reason=plan.reason,
                )

                if urgent:
                    self._audio_engine.trigger_immediate_transition(
                        duration_seconds=float(plan.target_duration_seconds)
                    )

            self._publisher.publish("next_ready", self.get_current_session() or {})
        except Exception as exc:
            logger.exception("Error inesperado en preparación anticipada: %s", exc)
            with self._lock:
                self._preparing_track_id = None

    def _on_engine_track_changed(self, new_track_id: UUID, new_active_deck: str) -> None:
        with self._lock:
            s = self._session
            if s is None or s.status in (SessionStatus.FINALIZING, SessionStatus.ENDED):
                return
            old_track_id = s.current_track_id
            if old_track_id:
                self._cache_manager.set_pinned(old_track_id, False)

            s.current_track_id = new_track_id
            s.active_deck = new_active_deck
            s.active_transition_plan = None
            if s.queue and s.queue[0].track_id == new_track_id:
                s.pop_next_queue_item()

            s.record_event(
                SessionEvent(
                    event_id=uuid4(),
                    action_type="PLAYED",
                    track_id=new_track_id,
                    details=f"deck={new_active_deck}",
                )
            )
            s.advance_phase_if_auto()
            self._prepared_track_id = None
            self._session_repo.save(s)
            self._cache_manager.enforce_limit()

        self._publisher.publish("track_changed", self.get_current_session() or {})
        self._schedule_prepare_next(urgent=False)

    # ==================== Helpers internos ====================

    def _discover_best_candidate(self, session: Session, current_track: Optional[Track]) -> Optional[Track]:
        online = self._connectivity.is_online()
        candidates: list[Track] = []

        if online:
            self._set_offline(False)
            queries = self._build_discovery_queries(session)
            for q in queries:
                try:
                    found = self._youtube_source.search(q, max_results=6)
                    for tr in found:
                        existing = self._track_repo.get_by_external(tr.source_type.value, tr.external_id)
                        if existing is not None:
                            tr = existing
                        else:
                            tr.semantic_profile = self._analyzer.classify_semantics(
                                tr.title, tr.artist, query_hint=q
                            )
                            self._track_repo.save(tr)
                        candidates.append(tr)
                except Exception as exc:
                    logger.warning("Fallo consulta YouTube '%s': %s", q, exc)
                if len(candidates) >= 12:
                    break
        else:
            self._set_offline(True)

        # Fallback a caché local o biblioteca local (RF-059)
        if not candidates:
            candidates = self._track_repo.list_cached_or_local()
            if not candidates:
                try:
                    local_found = self._local_source.search("", max_results=20)
                    for tr in local_found:
                        tr.semantic_profile = self._analyzer.classify_semantics(tr.title, tr.artist)
                        self._track_repo.save(tr)
                    candidates = local_found
                except Exception:
                    pass

        # RN-15 estricto: NUNCA descargar mixes largos (>10 min) en recomendaciones automáticas
        filtered_candidates = [
            c
            for c in candidates
            if (not online)
            or (
                c.matches_auto_duration_filter()
                and not any(
                    bad in c.title.lower()
                    for bad in ("mega mezcla", "1 hora", "full album", "workout mix", "mix 202")
                )
            )
        ]
        ranked = self._scoring.score_candidates(
            session=session,
            current_track=current_track,
            candidates=filtered_candidates,
            enforce_auto_duration=online,
        )
        return ranked[0].track if ranked else None

    @staticmethod
    def _build_discovery_queries(session: Session) -> list[str]:
        ctx = session.context
        queries: list[str] = []
        # Si el usuario especificó artistas (RN-16: puede ser un set completo de 1 artista)
        for artist in ctx.artists[:3]:
            queries.append(f"{artist} {ctx.mood} audio oficial")
            queries.append(f"{artist} exitos")
        for genre in ctx.genres[:3]:
            queries.append(f"{genre} {ctx.mood} ecuador")
            queries.append(f"{genre} {ctx.event_type}")
        if not queries:
            queries.append(f"musica {ctx.event_type} {ctx.mood} ecuador")
            queries.append(f"{ctx.mood} fiesta latina")
        return queries[:4]

    def _ensure_track_ready(self, track: Track, pinned: bool) -> tuple[str, Track]:
        cached = self._cache_manager.get_cached_path(track.track_id)
        if cached:
            wav_path = cached
            self._cache_manager.set_pinned(track.track_id, pinned)
        else:
            source = self._youtube_source if track.source_type == TrackSourceType.YOUTUBE else self._local_source
            wav_path = source.fetch_audio_file(track, self._cache_manager.get_cache_dir())
            entry = self._cache_manager.register_file(track.track_id, wav_path, pinned=pinned)
            track.cache_entry = entry

        if track.acoustic_profile is None or track.loudness is None:
            acoustic, loudness = self._analyzer.analyze_audio(wav_path)
            track.acoustic_profile = acoustic
            track.update_loudness(loudness)
            self._track_repo.save(track)

        return wav_path, track

    def _set_offline(self, offline: bool) -> None:
        if self._session is None:
            return
        if self._session.offline_mode != offline:
            self._session.offline_mode = offline
            self._session.status = SessionStatus.OFFLINE_FALLBACK if offline else SessionStatus.ACTIVE
            self._status_notice = (
                "Sin conexión a internet: reproduciendo desde caché y biblioteca local. Se retomará YouTube al volver la red."
                if offline
                else "Conexión recuperada: YouTube activo nuevamente."
            )
            self._session.record_event(
                SessionEvent(
                    event_id=uuid4(),
                    action_type="OFFLINE" if offline else "RECOVERED",
                    details=self._status_notice,
                )
            )
            self._session_repo.save(self._session)
            self._publisher.publish("connectivity_changed", self.get_current_session() or {})

    def _require_active_session(self) -> Session:
        if self._session is None or self._session.status == SessionStatus.ENDED:
            raise ValueError("No hay una sesión musical activa.")
        return self._session

    @staticmethod
    def _track_to_dict(track: Track) -> dict[str, Any]:
        return {
            "track_id": str(track.track_id),
            "source_type": track.source_type.value,
            "external_id": track.external_id,
            "title": track.title,
            "artist": track.artist,
            "duration_seconds": track.duration_seconds,
            "thumbnail_url": track.thumbnail_url,
            "availability": track.availability.value,
            "bpm": track.acoustic_profile.bpm if track.acoustic_profile else None,
            "camelot_key": track.acoustic_profile.camelot_key if track.acoustic_profile else None,
            "drop_seconds": track.acoustic_profile.drop_seconds if track.acoustic_profile else None,
            "energy": track.acoustic_profile.energy_score if track.acoustic_profile else None,
            "rhythm_stability": track.acoustic_profile.rhythm_stability if track.acoustic_profile else None,
            "lufs": track.loudness.integrated_lufs if track.loudness else None,
        }
