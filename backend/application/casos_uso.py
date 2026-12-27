"""Capa Application: Casos de uso P0 y Orquestador de Sesión DJ IA."""
from __future__ import annotations

import logging
import re
import threading
import unicodedata
from typing import Any, Optional
from uuid import UUID, uuid4

from backend.domain.entidades import Sesion, EventoSesion, Pista
from backend.domain.servicios import ServicioPuntuacionPistas, ServicioPlanificadorTransiciones
from backend.domain.objetos_valor import (
    EstadoDisponibilidad,
    RitmoCambio,
    ContextoMusical,
    FaseFiesta,
    OrigenElementoCola,
    EstadoSesion,
    TipoFuentePista,
)
from .puertos import (
    ComandoAgregarCola,
    ComandoCambiarContexto,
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
    ComandoIniciarSesion,
)

logger = logging.getLogger("dj_ia.casos_uso")


class OrquestadorSesionDJ(ISessionUseCasePort):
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
        soundcloud_source: Optional[IMediaSourcePort] = None,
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
        self._soundcloud_source = soundcloud_source

        self._scoring = ServicioPuntuacionPistas()
        self._planner = ServicioPlanificadorTransiciones()

        self._lock = threading.RLock()
        self._prep_generation = 0
        self._preparing_track_id: Optional[UUID] = None
        self._prepared_track_id: Optional[UUID] = None
        self._stems_por_pista: dict[UUID, dict[str, str]] = {}
        self._status_notice: str = ""

        # Recuperar sesión activa si existía en SQLite (RF-062)
        self._session: Optional[Sesion] = self._session_repo.get_active()
        self._audio_engine.establecer_al_cambiar_pista(self._on_engine_track_changed)
        if self._session is not None and self._session.status not in (EstadoSesion.ENDED,):
            if self._session.status != EstadoSesion.PAUSED:
                self._session.status = EstadoSesion.PAUSED
                self._session_repo.save(self._session)
            self._audio_engine.pausar()
            self._status_notice = (
                "Sesión anterior recuperada en pausa tras reiniciar el servidor. "
                "Pulsa «Reanudar» para continuar o «Finalizar sesión»."
            )

    # ==================== IInputPort ====================

    def obtener_sugerencias(self, event_type: str, mood: str, intensity: str) -> dict[str, Any]:
        return self._analyzer.suggest_preferences(event_type, mood, intensity)

    def iniciar_sesion(self, cmd: ComandoIniciarSesion) -> dict[str, Any]:
        if not cmd.surprise_me:
            if cmd.initial_track_id is None or not cmd.initial_track_confirmed:
                raise ValueError(
                    "Para iniciar manualmente debes seleccionar una pista y confirmarla en la alerta (RN-05)."
                )

        with self._lock:
            # Si había sesión previa activa, cerrarla suavemente
            if self._session is not None and self._session.status not in (EstadoSesion.ENDED,):
                self._audio_engine.desvanecer_y_detener(0.6)
                self._session.finalize()
                self._session_repo.save(self._session)

            session = Sesion(
                session_id=uuid4(),
                status=EstadoSesion.ACTIVE,
                context=cmd.context,
                active_deck="A",
            )
            self._session = session
            self._prepared_track_id = None
            self._preparing_track_id = None
            self._status_notice = ""

        # Elegir y preparar primera pista fuera del lock.
        # Descargas, análisis y red pueden tardar; no deben bloquear volumen ni controles UI.
        wav_path: Optional[str] = None
        first_track: Optional[Pista] = None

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
                    preparada = self._intentar_preparar_alternativa_sin_drm(cand, pinned=True)
                    if preparada is not None:
                        wav_path, first_track = preparada
                        break
                    cand.availability = EstadoDisponibilidad.UNAVAILABLE
                    self._track_repo.save(cand)
            if first_track is None or wav_path is None:
                with self._lock:
                    self._session = None
                raise RuntimeError(
                    "No se pudo obtener una pista procesable en YouTube ni en la biblioteca local para este contexto."
                )
        else:
            assert cmd.initial_track_id is not None
            first_track = self._track_repo.get_by_id(cmd.initial_track_id)
            if first_track is None:
                with self._lock:
                    self._session = None
                raise ValueError("La pista inicial seleccionada no existe en el catálogo.")
            if not first_track.is_mixable():
                with self._lock:
                    self._session = None
                raise ValueError("La pista seleccionada no tiene audio procesable para mezcla (RN-12).")
            try:
                wav_path, first_track = self._ensure_track_ready(first_track, pinned=True)
            except Exception as exc:
                preparada = self._intentar_preparar_alternativa_sin_drm(first_track, pinned=True)
                if preparada is not None:
                    wav_path, first_track = preparada
                else:
                    with self._lock:
                        first_track.availability = EstadoDisponibilidad.UNAVAILABLE
                        self._track_repo.save(first_track)
                        self._session = None
                    raise RuntimeError(str(exc)) from exc

        with self._lock:
            gain_db = first_track.loudness.gain_adjustment_db if first_track.loudness else 0.0
            cue_in = first_track.acoustic_profile.cue_in_seconds if first_track.acoustic_profile else 0.0

            session.current_track_id = first_track.track_id
            session.record_event(
                EventoSesion(
                    event_id=uuid4(),
                    action_type="PLAYED",
                    track_id=first_track.track_id,
                    details="initial_track",
                )
            )
            self._session_repo.save(session)
            self._audio_engine.establecer_volumen(session.master_volume, session.muted)
            self._audio_engine.iniciar_pista("A", wav_path, first_track.track_id, gain_db, cue_in)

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
            snapshot = self.obtener_sesion_actual() or {}
            self._publisher.publicar("session_started", snapshot)
            return snapshot

    def obtener_sesion_actual(self) -> Optional[dict[str, Any]]:
        with self._lock:
            if self._session is None:
                self._session = self._session_repo.get_active()
            if self._session is None or self._session.status == EstadoSesion.ENDED:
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

            playback = self._audio_engine.obtener_estado_reproduccion()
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
                        "loop_roll": (
                            {
                                "inicio_segundos": plan.loop_roll.inicio_segundos,
                                "fin_segundos": plan.loop_roll.fin_segundos,
                                "repeticiones": plan.loop_roll.repeticiones,
                            }
                            if plan.loop_roll
                            else None
                        ),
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

    def buscar_catalogo(self, query: str, source: str = "all") -> list[dict[str, Any]]:
        q = query.strip()
        if not q:
            return []
        results: list[Pista] = []
        if source in ("all", "local"):
            try:
                results.extend(self._local_source.search(q, max_results=6))
            except Exception as exc:
                logger.warning("Error buscando en biblioteca local: %s", exc)

        if source in ("all", "youtube"):
            if self._connectivity.esta_en_linea():
                try:
                    yt_tracks = self._youtube_source.search(q, max_results=8)
                    results.extend(yt_tracks)
                    self._set_offline(False)
                except Exception as exc:
                    logger.warning("Error buscando en YouTube: %s", exc)
            else:
                self._set_offline(True)

        if source in ("all", "soundcloud") and self._soundcloud_source is not None:
            if self._connectivity.esta_en_linea():
                try:
                    results.extend(self._soundcloud_source.search(q, max_results=6))
                except Exception as exc:
                    logger.warning("Error buscando en SoundCloud: %s", exc)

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

    def agregar_a_cola(self, cmd: ComandoAgregarCola) -> dict[str, Any]:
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
                self._audio_engine.cancelar_precarga()
                self._prepared_track_id = None
                self._schedule_prepare_next(urgent=(cmd.origin == OrigenElementoCola.USER_MIX_NOW))

            snapshot = self.obtener_sesion_actual() or {}
            self._publisher.publicar("queue_updated", snapshot)
            return snapshot

    def quitar_de_cola(self, item_id: UUID) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            removed_track_id = next((i.track_id for i in s.queue if i.item_id == item_id), None)
            was_first = bool(s.queue and s.queue[0].item_id == item_id)
            s.remove_queue_item(item_id)
            self._session_repo.save(s)

            if was_first or (removed_track_id and removed_track_id in (self._prepared_track_id, self._preparing_track_id)):
                self._audio_engine.cancelar_precarga()
                self._prepared_track_id = None
                self._schedule_prepare_next(urgent=False)

            snapshot = self.obtener_sesion_actual() or {}
            self._publisher.publicar("queue_updated", snapshot)
            return snapshot

    def reordenar_cola(self, ordered_item_ids: list[UUID]) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            prev_first = s.queue[0].track_id if s.queue else None
            s.reordenar_cola(ordered_item_ids)
            self._session_repo.save(s)
            new_first = s.queue[0].track_id if s.queue else None
            if new_first != prev_first:
                self._audio_engine.cancelar_precarga()
                self._prepared_track_id = None
                self._schedule_prepare_next(urgent=False)
            snapshot = self.obtener_sesion_actual() or {}
            self._publisher.publicar("queue_updated", snapshot)
            return snapshot

    def cambiar_contexto(self, cmd: ComandoCambiarContexto) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            s.cambiar_contexto(cmd.context, cmd.pace)
            self._session_repo.save(s)

            # Si no hay pedidos manuales al frente y el cambio es inmediato, cancelar precarga IA y preparar ya
            has_manual_first = bool(s.queue and s.queue[0].is_user_request())
            if not has_manual_first:
                self._audio_engine.cancelar_precarga()
                self._prepared_track_id = None
                self._schedule_prepare_next(urgent=(cmd.pace == RitmoCambio.AS_SOON_AS_POSSIBLE))

            snapshot = self.obtener_sesion_actual() or {}
            self._publisher.publicar("context_changed", snapshot)
            return snapshot

    def saltar_actual(self) -> dict[str, Any]:
        """RF-023: acción directa en 1 clic con transición rápida y limpia."""
        with self._lock:
            s = self._require_active_session()
            if s.current_track_id:
                s.record_event(
                    EventoSesion(
                        event_id=uuid4(),
                        action_type="SKIPPED",
                        track_id=s.current_track_id,
                        details="user_skip_1click",
                    )
                )
                self._session_repo.save(s)

            if self._audio_engine.activar_transicion_inmediata(duration_seconds=2.5):
                return self.obtener_sesion_actual() or {}

            # Si aún no estaba lista la siguiente pista, prepararla urgente
            self._schedule_prepare_next(urgent=True)
            return self.obtener_sesion_actual() or {}

    def pausar(self) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            s.status = EstadoSesion.PAUSED
            self._audio_engine.pausar()
            self._session_repo.save(s)
            snapshot = self.obtener_sesion_actual() or {}
            self._publisher.publicar("playback_paused", snapshot)
            return snapshot

    def reanudar(self) -> dict[str, Any]:
        pista_a_recargar: Optional[Pista] = None
        with self._lock:
            s = self._require_active_session()
            estado_motor = self._audio_engine.obtener_estado_reproduccion()
            sin_pista_en_motor = float(estado_motor.get("duration_seconds", 0.0) or 0.0) <= 0.0
            if sin_pista_en_motor and s.current_track_id is not None:
                pista_a_recargar = self._track_repo.get_by_id(s.current_track_id)

        if pista_a_recargar is not None:
            wav_path, pista_lista = self._ensure_track_ready(pista_a_recargar, pinned=True)
            with self._lock:
                s = self._require_active_session()
                gain_db = pista_lista.loudness.gain_adjustment_db if pista_lista.loudness else 0.0
                cue_in = pista_lista.acoustic_profile.cue_in_seconds if pista_lista.acoustic_profile else 0.0
                self._audio_engine.establecer_volumen(s.master_volume, s.muted)
                self._audio_engine.iniciar_pista(
                    s.active_deck,
                    wav_path,
                    pista_lista.track_id,
                    gain_db=gain_db,
                    cue_in=cue_in,
                )
                s.status = EstadoSesion.OFFLINE_FALLBACK if s.offline_mode else EstadoSesion.ACTIVE
                self._status_notice = ""
                self._session_repo.save(s)
                self._schedule_prepare_next(urgent=False)
                snapshot = self.obtener_sesion_actual() or {}
                self._publisher.publicar("playback_resumed", snapshot)
                return snapshot

        with self._lock:
            s = self._require_active_session()
            s.status = EstadoSesion.OFFLINE_FALLBACK if s.offline_mode else EstadoSesion.ACTIVE
            self._status_notice = ""
            self._audio_engine.reanudar()
            self._session_repo.save(s)
            snapshot = self.obtener_sesion_actual() or {}
            self._publisher.publicar("playback_resumed", snapshot)
            return snapshot

    def establecer_volumen(self, volume: float, muted: Optional[bool] = None) -> dict[str, Any]:
        new_vol = max(0.0, min(1.0, float(volume)))
        with self._lock:
            s = self._require_active_session()
            new_muted = s.muted if muted is None else bool(muted)

        # El motor aplica el volumen fuera del lock de sesión y sin esperas largas.
        self._audio_engine.establecer_volumen(new_vol, new_muted)
        with self._lock:
            s.establecer_volumen(new_vol, new_muted)
            self._session_repo.save(s)
            return self.obtener_sesion_actual() or {}

    def establecer_controles_mesa(self, controles: dict[str, object]) -> dict[str, Any]:
        with self._lock:
            sesion = self._require_active_session()
            pista = self._track_repo.get_by_id(sesion.current_track_id) if sesion.current_track_id else None
            perfil = pista.acoustic_profile if pista else None
            controles_actualizados = dict(controles)
            controles_actualizados["bpm"] = perfil.bpm if perfil and perfil.bpm > 0 else 120.0
        self._audio_engine.establecer_controles_mesa(controles_actualizados)
        return self.obtener_sesion_actual() or {}

    def disparar_loop_roll(self, barras: int, repeticiones: int = 2) -> dict[str, Any]:
        with self._lock:
            self._require_active_session()
        self._audio_engine.disparar_loop_roll(barras, repeticiones)
        return self.obtener_sesion_actual() or {}

    def disparar_pad(self, nombre: str) -> dict[str, Any]:
        with self._lock:
            self._require_active_session()
        self._audio_engine.disparar_pad(nombre)
        return self.obtener_sesion_actual() or {}

    def separar_stems_actual(self, usar_demucs: bool = False) -> dict[str, Any]:
        with self._lock:
            sesion = self._require_active_session()
            id_pista = sesion.current_track_id
            id_sesion = sesion.session_id
        if id_pista is None:
            raise RuntimeError("No hay una pista activa para separar.")
        ruta_audio = self._cache_manager.obtener_ruta_cache(id_pista)
        if ruta_audio is None:
            raise RuntimeError("El audio activo no está disponible en la caché para separar stems.")
        stems = self._analyzer.separar_stems(
            ruta_audio,
            self._cache_manager.obtener_directorio_cache(),
            usar_demucs=usar_demucs,
        )
        with self._lock:
            if self._session is not None and self._session.session_id == id_sesion:
                self._stems_por_pista.clear()
                self._stems_por_pista[id_pista] = stems
        return {
            "metodo": "Demucs" if usar_demucs else "HPSS",
            "componentes": list(stems),
        }

    def buscar_posicion(self, posicion_segundos: float) -> dict[str, Any]:
        with self._lock:
            self._require_active_session()
        self._audio_engine.buscar_posicion(posicion_segundos)
        return self.obtener_sesion_actual() or {}

    def establecer_fase_fiesta(self, phase: Optional[FaseFiesta], locked: bool = True) -> dict[str, Any]:
        with self._lock:
            s = self._require_active_session()
            if phase is None:
                s.phase_locked = False
                s.advance_phase_if_auto()
            else:
                s.establecer_fase_fiesta(phase, locked=locked)
            self._session_repo.save(s)
            has_manual_first = bool(s.queue and s.queue[0].is_user_request())
            if not has_manual_first:
                self._audio_engine.cancelar_precarga()
                self._prepared_track_id = None
                self._schedule_prepare_next(urgent=False)
            snapshot = self.obtener_sesion_actual() or {}
            self._publisher.publicar("phase_changed", snapshot)
            return snapshot

    def listar_preajustes(self) -> list[dict[str, Any]]:
        if self._preset_history_repo is None:
            return []
        return self._preset_history_repo.listar_preajustes()

    def guardar_preajuste(self, name: str, context: ContextoMusical) -> dict[str, Any]:
        if self._preset_history_repo is None:
            raise RuntimeError("Repositorio de favoritos no configurado.")
        if not name.strip():
            raise ValueError("El nombre del favorito no puede estar vacío.")
        return self._preset_history_repo.guardar_preajuste(name, context)

    def eliminar_preajuste(self, preset_id: str) -> bool:
        if self._preset_history_repo is None:
            return False
        return self._preset_history_repo.eliminar_preajuste(preset_id)

    def listar_historial(self) -> list[dict[str, Any]]:
        if self._preset_history_repo is None:
            return []
        return self._preset_history_repo.list_session_summaries()

    def finalizar_sesion(self) -> dict[str, Any]:
        """RF-061 + RF-058 + RF-056: guarda resumen, fade-out corto, limpia caché temporal y cierra."""
        with self._lock:
            self._prep_generation += 1
            if self._session is None:
                self._cache_manager.limpiar_cache_sesion()
                return {"status": "ENDED", "cache_cleared": True}

            s = self._session
            s.status = EstadoSesion.FINALIZING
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

            self._audio_engine.desvanecer_y_detener(duration_seconds=1.5)
            removed = self._cache_manager.limpiar_cache_sesion()
            s.finalize()
            self._session_repo.save(s)
            self._session = None
            self._prepared_track_id = None
            self._preparing_track_id = None
            self._status_notice = ""

            payload = {"status": "ENDED", "cache_files_removed": removed}
            self._publisher.publicar("session_finalized", payload)
            return payload

    # ==================== Preparación en 2.º plano y callbacks ====================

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
                if s is None or s.status in (EstadoSesion.FINALIZING, EstadoSesion.ENDED):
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
                    origin_label = OrigenElementoCola.AI_AUTO.value

            if next_track is None:
                next_track = self._discover_best_candidate(s, current_track)
                if next_track is None:
                    self._status_notice = "Sin pistas alternativas disponibles en este momento."
                    return
                with self._lock:
                    if generation != self._prep_generation or self._session is None:
                        return
                    self._session.enqueue_track(
                        next_track.track_id, OrigenElementoCola.AI_AUTO, confirmed_by_user=False
                    )
                    self._session_repo.save(self._session)

            with self._lock:
                if generation != self._prep_generation:
                    return
                self._preparing_track_id = next_track.track_id
            self._publisher.publicar("preparing_next", self.obtener_sesion_actual() or {})

            # 2. Descargar + analizar en segundo plano (sin sostener el lock)
            try:
                wav_path, ready_track = self._ensure_track_ready(next_track, pinned=True)
            except Exception as exc:
                logger.warning("Falló preparación de pista %s: %s. Buscando alternativa.", next_track.title, exc)
                alternativa = self._buscar_alternativa_sin_drm(next_track)
                # RNF-04 / RF-019: reemplazar por la misma canción en otra fuente cuando sea posible.
                next_track.availability = EstadoDisponibilidad.UNAVAILABLE
                self._track_repo.save(next_track)
                reemplazada = False
                with self._lock:
                    if self._session and self._session.queue and self._session.queue[0].track_id == next_track.track_id:
                        if alternativa is not None:
                            self._session.queue[0].track_id = alternativa.track_id
                            reemplazada = True
                        else:
                            self._session.queue.pop(0)
                        self._session_repo.save(self._session)
                    self._preparing_track_id = None
                if reemplazada:
                    self._prepare_next_worker(generation, urgent)
                    return
                if generation == self._prep_generation:
                    self._prepare_next_worker(generation, urgent)
                return

            with self._lock:
                if generation != self._prep_generation or self._session is None:
                    self._cache_manager.establecer_fijado(ready_track.track_id, False)
                    return

                playback = self._audio_engine.obtener_estado_reproduccion()
                pos_sec = float(playback.get("position_seconds", 0.0))
                plan = self._planner.plan_transition(
                    from_track=current_track,
                    to_track=ready_track,
                    intensity=self._session.context.intensity,
                    party_phase=self._session.party_phase,
                    urgent=urgent,
                    current_position_seconds=pos_sec,
                )
                plan.loop_roll = self._planner.planificar_loop_roll(
                    current_track,
                    pos_sec,
                    self._session.party_phase,
                    plan.out_point.position_seconds,
                )
                self._session.active_transition_plan = plan
                self._session_repo.save(self._session)

                target_deck = "B" if playback.get("active_deck", self._session.active_deck) == "A" else "A"
                gain_db = ready_track.loudness.gain_adjustment_db if ready_track.loudness else 0.0
                self._audio_engine.precargar_siguiente(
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
                    self._audio_engine.activar_transicion_inmediata(
                        duration_seconds=float(plan.target_duration_seconds)
                    )

            self._publisher.publicar("next_ready", self.obtener_sesion_actual() or {})
        except Exception as exc:
            logger.exception("Error inesperado en preparación anticipada: %s", exc)
            with self._lock:
                self._preparing_track_id = None

    def _on_engine_track_changed(self, new_track_id: UUID, new_active_deck: str) -> None:
        with self._lock:
            s = self._session
            if s is None or s.status in (EstadoSesion.FINALIZING, EstadoSesion.ENDED):
                return
            old_track_id = s.current_track_id
            if old_track_id:
                self._cache_manager.establecer_fijado(old_track_id, False)

            s.current_track_id = new_track_id
            s.active_deck = new_active_deck
            s.active_transition_plan = None
            if s.queue and s.queue[0].track_id == new_track_id:
                s.pop_next_queue_item()

            s.record_event(
                EventoSesion(
                    event_id=uuid4(),
                    action_type="PLAYED",
                    track_id=new_track_id,
                    details=f"deck={new_active_deck}",
                )
            )
            s.advance_phase_if_auto()
            pista_reproducida = (
                self._track_repo.get_by_id(new_track_id)
                if s.pending_pace == RitmoCambio.GRADUAL
                else None
            )
            self._finalizar_cambio_gradual(s, pista_reproducida)
            self._prepared_track_id = None
            self._session_repo.save(s)
            self._cache_manager.aplicar_limite()

        self._publisher.publicar("track_changed", self.obtener_sesion_actual() or {})
        self._schedule_prepare_next(urgent=False)

    # ==================== Helpers internos ====================

    def _discover_best_candidate(self, session: Sesion, current_track: Optional[Pista]) -> Optional[Pista]:
        online = self._connectivity.esta_en_linea()
        candidates_por_origen: dict[tuple[str, str], Pista] = {}
        pistas_omitidas = self._obtener_pistas_omitidas_recientes(session)

        if online:
            self._set_offline(False)
            queries = self._build_discovery_queries(session, current_track)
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
                        clave = (tr.source_type.value, tr.external_id.strip().lower())
                        candidates_por_origen.setdefault(clave, tr)
                except Exception as exc:
                    logger.warning("Fallo consulta YouTube '%s': %s", q, exc)
                if len(candidates_por_origen) >= 12:
                    break
        else:
            self._set_offline(True)

        candidates = list(candidates_por_origen.values())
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
            pistas_omitidas=pistas_omitidas,
        )
        return ranked[0].track if ranked else None

    @staticmethod
    def _build_discovery_queries(
        session: Sesion,
        current_track: Optional[Pista] = None,
    ) -> list[str]:
        ctx = session.context
        queries: list[str] = []
        descriptores_fase = {
            FaseFiesta.WARMUP: "entrada suave",
            FaseFiesta.BUILDUP: "subida gradual",
            FaseFiesta.PEAK: "bailable con energia",
            FaseFiesta.COOLDOWN: "respiro tranquilo",
        }
        descriptor = descriptores_fase.get(session.party_phase, "")
        artistas = list(ctx.artists[:2])
        if not artistas and current_track and ctx.allow_artist_set and current_track.artist.strip():
            artistas.append(current_track.artist.strip())
        generos = list(ctx.genres[:3])
        if not generos and current_track:
            generos = list(current_track.semantic_profile.detected_genres[:3])

        for artista in artistas:
            queries.append(
                f"{artista} {ctx.mood} {ctx.event_type} canciones {descriptor}".strip()
            )
        for genero in generos:
            queries.append(
                f"{genero} {ctx.mood} {ctx.event_type} {descriptor} audio".strip()
            )
        if not queries:
            queries.extend(
                (
                    f"musica {ctx.event_type} {ctx.mood} {descriptor} audio".strip(),
                    f"canciones para {ctx.event_type} {ctx.mood} {descriptor}".strip(),
                )
            )

        unicas: list[str] = []
        consultadas: set[str] = set()
        for consulta in queries:
            clave = " ".join(consulta.lower().split())
            if clave and clave not in consultadas:
                consultadas.add(clave)
                unicas.append(consulta)
        return unicas[:4]

    def _obtener_pistas_omitidas_recientes(
        self,
        session: Sesion,
        limite: int = 3,
    ) -> list[Pista]:
        identificadores: list[UUID] = []
        vistos: set[UUID] = set()
        reproducciones_recientes = 0
        for evento in reversed(session.events):
            if evento.action_type == "CONTEXT_CHANGED":
                break
            if evento.action_type == "PLAYED":
                reproducciones_recientes += 1
                if reproducciones_recientes >= 4:
                    break
            if (
                evento.action_type == "SKIPPED"
                and evento.track_id is not None
                and evento.track_id not in vistos
            ):
                identificadores.append(evento.track_id)
                vistos.add(evento.track_id)
                if len(identificadores) >= limite:
                    break
        return [
            pista
            for identificador in identificadores
            if (pista := self._track_repo.get_by_id(identificador)) is not None
        ]

    def _ensure_track_ready(self, track: Pista, pinned: bool) -> tuple[str, Pista]:
        cached = self._cache_manager.obtener_ruta_cache(track.track_id)
        if cached:
            wav_path = cached
            self._cache_manager.establecer_fijado(track.track_id, pinned)
        else:
            if track.source_type == TipoFuentePista.YOUTUBE:
                source = self._youtube_source
            elif track.source_type == TipoFuentePista.SOUNDCLOUD and self._soundcloud_source is not None:
                source = self._soundcloud_source
            else:
                source = self._local_source
            wav_path = source.obtener_archivo_audio(track, self._cache_manager.obtener_directorio_cache())
            entry = self._cache_manager.registrar_archivo(track.track_id, wav_path, pinned=pinned)
            track.cache_entry = entry

        if track.acoustic_profile is None or track.loudness is None:
            acoustic, loudness = self._analyzer.analyze_audio(wav_path)
            track.acoustic_profile = acoustic
            track.update_loudness(loudness)
            self._track_repo.save(track)

        return wav_path, track

    def _finalizar_cambio_gradual(
        self,
        sesion: Sesion,
        pista_reproducida: Optional[Pista],
    ) -> None:
        if sesion.pending_pace == RitmoCambio.AS_SOON_AS_POSSIBLE:
            sesion.pending_pace = None
            return
        if sesion.pending_pace != RitmoCambio.GRADUAL or pista_reproducida is None:
            return
        perfil = pista_reproducida.acoustic_profile
        if perfil is None:
            return
        objetivo = self._scoring.target_energy_for_session(sesion)
        if abs(perfil.energy_score - objetivo) <= 0.08:
            sesion.pending_pace = None

    def _buscar_alternativa_sin_drm(self, pista: Pista) -> Optional[Pista]:
        if pista.source_type != TipoFuentePista.YOUTUBE or self._soundcloud_source is None:
            return None

        consulta = f"{pista.artist} {pista.title} audio letra"
        fuentes = (self._youtube_source, self._soundcloud_source)
        tokens_objetivo = self._tokens_musicales(pista.title)
        if not tokens_objetivo:
            return None

        for fuente in fuentes:
            try:
                candidatas = fuente.search(consulta, max_results=6)
            except Exception as exc:
                logger.warning("No se pudo buscar alternativa para '%s': %s", pista.title, exc)
                continue
            for candidata in candidatas:
                if candidata.source_type == pista.source_type and candidata.external_id == pista.external_id:
                    continue
                if candidata.availability != EstadoDisponibilidad.MIXABLE:
                    continue
                tokens_resultado = self._tokens_musicales(f"{candidata.title} {candidata.artist}")
                coincidencias = len(tokens_objetivo.intersection(tokens_resultado))
                if coincidencias < max(1, (len(tokens_objetivo) + 1) // 2):
                    continue
                if pista.duration_seconds and candidata.duration_seconds:
                    if abs(pista.duration_seconds - candidata.duration_seconds) > max(45, pista.duration_seconds * 0.3):
                        continue
                candidata.semantic_profile = self._analyzer.classify_semantics(
                    candidata.title, candidata.artist, query_hint=consulta
                )
                self._track_repo.save(candidata)
                return candidata
        return None

    def _intentar_preparar_alternativa_sin_drm(
        self, pista: Pista, pinned: bool
    ) -> Optional[tuple[str, Pista]]:
        alternativa = self._buscar_alternativa_sin_drm(pista)
        if alternativa is None:
            return None
        try:
            return self._ensure_track_ready(alternativa, pinned=pinned)
        except Exception as exc:
            logger.warning("Falló la alternativa multi-fuente %s: %s", alternativa.title, exc)
            alternativa.availability = EstadoDisponibilidad.UNAVAILABLE
            self._track_repo.save(alternativa)
            self._cache_manager.establecer_fijado(alternativa.track_id, False)
            return None

    @staticmethod
    def _tokens_musicales(texto: str) -> set[str]:
        normalizado = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode("ascii").lower()
        excluidos = {"audio", "oficial", "official", "video", "letra", "lyrics", "remix", "de", "la", "el"}
        return {
            token
            for token in re.findall(r"[a-z0-9]+", normalizado)
            if len(token) > 2 and token not in excluidos
        }

    def _set_offline(self, offline: bool) -> None:
        if self._session is None:
            return
        if self._session.offline_mode != offline:
            self._session.offline_mode = offline
            self._session.status = EstadoSesion.OFFLINE_FALLBACK if offline else EstadoSesion.ACTIVE
            self._status_notice = (
                "Sin conexión a internet: reproduciendo desde caché y biblioteca local. Se retomará YouTube al volver la red."
                if offline
                else "Conexión recuperada: YouTube activo nuevamente."
            )
            self._session.record_event(
                EventoSesion(
                    event_id=uuid4(),
                    action_type="OFFLINE" if offline else "RECOVERED",
                    details=self._status_notice,
                )
            )
            self._session_repo.save(self._session)
            self._publisher.publicar("connectivity_changed", self.obtener_sesion_actual() or {})

    def _require_active_session(self) -> Sesion:
        if self._session is None or self._session.status == EstadoSesion.ENDED:
            raise ValueError("No hay una sesión musical activa.")
        return self._session

    @staticmethod
    def _track_to_dict(track: Pista) -> dict[str, Any]:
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
