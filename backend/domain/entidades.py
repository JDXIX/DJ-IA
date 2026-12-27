"""Núcleo de Dominio: Aggregate Roots y Entities (100% Python puro, cero imports externos)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from .objetos_valor import (
    PerfilAcustico,
    EstadoDisponibilidad,
    RitmoCambio,
    NivelIntensidad,
    PlanLoopRoll,
    SaltoInterno,
    PerfilSonoridad,
    ContextoMusical,
    FaseFiesta,
    OrigenElementoCola,
    PerfilSemantico,
    EstadoSesion,
    TipoFuentePista,
    PuntoTransicion,
    EstrategiaTransicion,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


@dataclass
class EntradaCacheAudio:
    """«Entity» perteneciente al agregado Pista."""

    cache_id: UUID
    local_file_path: str
    size_bytes: int
    last_accessed_at: datetime = field(default_factory=_utcnow)
    pinned_for_playback: bool = False


@dataclass
class Pista:
    """«Aggregate Root» del Bounded Context Catálogo y Perfil Musical."""

    track_id: UUID
    source_type: TipoFuentePista
    external_id: str
    title: str
    artist: str
    duration_seconds: int
    availability: EstadoDisponibilidad
    thumbnail_url: str = ""
    acoustic_profile: Optional[PerfilAcustico] = None
    semantic_profile: PerfilSemantico = field(default_factory=PerfilSemantico)
    loudness: Optional[PerfilSonoridad] = None
    cache_entry: Optional[EntradaCacheAudio] = None

    def is_mixable(self) -> bool:
        """RN-12: solo es mezclable cuando existe acceso real al audio para procesarla."""
        return self.availability == EstadoDisponibilidad.MIXABLE

    def matches_auto_duration_filter(self) -> bool:
        """RN-15: recomendaciones automáticas excluyen < 45 s y > 600 s (10 min)."""
        if self.duration_seconds <= 0:
            return False
        return 45 <= self.duration_seconds <= 600

    def update_loudness(self, loudness: PerfilSonoridad) -> None:
        self.loudness = loudness


@dataclass
class ElementoCola:
    """«Entity» perteneciente al agregado Sesion."""

    item_id: UUID
    track_id: UUID
    position: int
    origin: OrigenElementoCola
    confirmed_by_user: bool
    added_at: datetime = field(default_factory=_utcnow)

    def is_user_request(self) -> bool:
        return self.origin in (
            OrigenElementoCola.USER_NEXT,
            OrigenElementoCola.USER_QUEUE,
            OrigenElementoCola.USER_MIX_NOW,
        )


@dataclass
class PlanTransicion:
    """«Entity» perteneciente al agregado Sesion."""

    plan_id: UUID
    from_track_id: UUID
    to_track_id: UUID
    strategy: EstrategiaTransicion
    out_point: PuntoTransicion
    in_point: PuntoTransicion
    tempo_adjust_ratio: float
    target_duration_seconds: int
    reason: str
    use_bass_swap: bool = True
    use_hpf_sweep: bool = False
    use_echo_out: bool = False
    use_vocal_blend: bool = False
    internal_jump: Optional[SaltoInterno] = None
    loop_roll: Optional[PlanLoopRoll] = None


@dataclass
class EventoSesion:
    """«Entity» perteneciente al agregado Sesion (memoria cronológica RF-028)."""

    event_id: UUID
    action_type: str  # PLAYED, SKIPPED, REQUESTED, CONTEXT_CHANGED, PHASE_CHANGED, OFFLINE, RECOVERED
    track_id: Optional[UUID] = None
    occurred_at: datetime = field(default_factory=_utcnow)
    details: str = ""


@dataclass
class Sesion:
    """«Aggregate Root» del Bounded Context Sesión."""

    session_id: UUID
    status: EstadoSesion
    context: ContextoMusical
    party_phase: FaseFiesta = FaseFiesta.WARMUP
    phase_locked: bool = False  # Si el usuario fija/sostiene una fase (p. ej. PEAK)
    active_deck: str = "A"
    current_track_id: Optional[UUID] = None
    master_volume: float = 0.85
    muted: bool = False
    offline_mode: bool = False
    pending_pace: Optional[RitmoCambio] = None
    started_at: datetime = field(default_factory=_utcnow)
    updated_at: datetime = field(default_factory=_utcnow)
    queue: list[ElementoCola] = field(default_factory=list)
    active_transition_plan: Optional[PlanTransicion] = None
    events: list[EventoSesion] = field(default_factory=list)

    def establecer_fase_fiesta(self, phase: FaseFiesta, locked: bool = True) -> None:
        self.party_phase = phase
        self.phase_locked = locked
        self.record_event(
            EventoSesion(
                event_id=uuid4(),
                action_type="PHASE_CHANGED",
                details=f"phase={phase.value}, locked={locked}",
            )
        )
        self.updated_at = _utcnow()

    def advance_phase_if_auto(self) -> None:
        """Ajusta el ciclo de fases al nivel elegido y a la situación cuando está en automático."""
        if self.phase_locked:
            return
        played_count = sum(1 for e in self.events if e.action_type == "PLAYED")
        tramos = self._tramos_fase_automaticos()
        if played_count == 0:
            new_phase = FaseFiesta.WARMUP
        else:
            posicion = (played_count - 1) % sum(duracion for _, duracion in tramos)
            new_phase = tramos[-1][0]
            for fase, duracion in tramos:
                if posicion < duracion:
                    new_phase = fase
                    break
                posicion -= duracion

        if new_phase != self.party_phase:
            self.party_phase = new_phase
            self.record_event(
                EventoSesion(
                    event_id=uuid4(),
                    action_type="PHASE_CHANGED",
                    details=f"auto_phase={new_phase.value}",
                )
            )

    def _tramos_fase_automaticos(self) -> tuple[tuple[FaseFiesta, int], ...]:
        if self.context.intensity == NivelIntensidad.CALM:
            return (
                (FaseFiesta.WARMUP, 4),
                (FaseFiesta.BUILDUP, 5),
                (FaseFiesta.COOLDOWN, 4),
            )
        if self.context.intensity == NivelIntensidad.HIGH:
            return (
                (FaseFiesta.WARMUP, 2),
                (FaseFiesta.BUILDUP, 3),
                (FaseFiesta.PEAK, 7),
                (FaseFiesta.COOLDOWN, 2),
            )
        if self.context.intensity == NivelIntensidad.MODERATE:
            return (
                (FaseFiesta.WARMUP, 3),
                (FaseFiesta.BUILDUP, 4),
                (FaseFiesta.PEAK, 5),
                (FaseFiesta.COOLDOWN, 3),
            )

        texto_ambiente = self._normalizar_contexto(self.context.mood)
        texto_evento = self._normalizar_contexto(self.context.event_type)
        ambientes_suaves = ("tranquil", "relaj", "seren", "suave", "chill", "descanso", "nostalg")
        ambientes_intensos = ("energet", "intens", "bailable", "fiest")
        eventos_suaves = ("desayuno", "trabajo", "estudio", "manejar", "lectura", "yoga")
        eventos_intensos = ("fiesta", "deporte", "entrenar", "gimnasio", "discoteca", "celebracion")

        if any(palabra in texto_ambiente for palabra in ambientes_suaves):
            return (
                (FaseFiesta.WARMUP, 4),
                (FaseFiesta.BUILDUP, 5),
                (FaseFiesta.COOLDOWN, 4),
            )
        if any(palabra in texto_ambiente for palabra in ambientes_intensos):
            return (
                (FaseFiesta.WARMUP, 2),
                (FaseFiesta.BUILDUP, 3),
                (FaseFiesta.PEAK, 7),
                (FaseFiesta.COOLDOWN, 2),
            )
        if any(palabra in texto_evento for palabra in eventos_suaves):
            return (
                (FaseFiesta.WARMUP, 4),
                (FaseFiesta.BUILDUP, 5),
                (FaseFiesta.COOLDOWN, 4),
            )
        if any(palabra in texto_evento for palabra in eventos_intensos):
            return (
                (FaseFiesta.WARMUP, 2),
                (FaseFiesta.BUILDUP, 3),
                (FaseFiesta.PEAK, 7),
                (FaseFiesta.COOLDOWN, 2),
            )
        return (
            (FaseFiesta.WARMUP, 3),
            (FaseFiesta.BUILDUP, 4),
            (FaseFiesta.PEAK, 5),
            (FaseFiesta.COOLDOWN, 3),
        )

    @staticmethod
    def _normalizar_contexto(texto: str) -> str:
        return (
            texto.strip().lower().replace("á", "a").replace("é", "e").replace("í", "i")
            .replace("ó", "o").replace("ú", "u").replace("ñ", "n")
        )

    def cambiar_contexto(self, new_context: ContextoMusical, pace: RitmoCambio) -> None:
        """RF-010, RF-050, RN-08: actualiza contexto y limpia solo sugerencias IA sustituibles."""
        self.context = new_context
        self.pending_pace = pace
        self.queue = [item for item in self.queue if item.is_user_request()]
        self._reindex_queue()
        self.record_event(
            EventoSesion(
                event_id=uuid4(),
                action_type="CONTEXT_CHANGED",
                details=f"event={new_context.event_type}, mood={new_context.mood}, intensity={new_context.intensity.value}, pace={pace.value}",
            )
        )
        self.updated_at = _utcnow()

    def enqueue_track(
        self,
        track_id: UUID,
        origin: OrigenElementoCola,
        confirmed_by_user: bool = True,
    ) -> ElementoCola:
        """RF-047, RF-048, RN-05, RN-08: prioriza pedidos manuales sin romper continuidad."""
        if origin != OrigenElementoCola.AI_AUTO and not confirmed_by_user:
            raise ValueError("Toda acción manual debe estar confirmada por el usuario (RN-05)")

        item = ElementoCola(
            item_id=uuid4(),
            track_id=track_id,
            position=len(self.queue),
            origin=origin,
            confirmed_by_user=confirmed_by_user,
        )

        if origin in (OrigenElementoCola.USER_MIX_NOW, OrigenElementoCola.USER_NEXT):
            insert_idx = 0
            if origin == OrigenElementoCola.USER_NEXT:
                while insert_idx < len(self.queue) and self.queue[insert_idx].origin == OrigenElementoCola.USER_MIX_NOW:
                    insert_idx += 1
            self.queue.insert(insert_idx, item)
        elif origin == OrigenElementoCola.USER_QUEUE:
            insert_idx = 0
            while insert_idx < len(self.queue) and self.queue[insert_idx].is_user_request():
                insert_idx += 1
            self.queue.insert(insert_idx, item)
        else:
            self.queue.append(item)

        self._reindex_queue()
        if item.is_user_request():
            self.record_event(
                EventoSesion(
                    event_id=uuid4(),
                    action_type="REQUESTED",
                    track_id=track_id,
                    details=origin.value,
                )
            )
        self.updated_at = _utcnow()
        return item

    def remove_queue_item(self, item_id: UUID) -> bool:
        """RF-049: eliminación directa en 1 clic."""
        before = len(self.queue)
        self.queue = [i for i in self.queue if i.item_id != item_id]
        if len(self.queue) != before:
            self._reindex_queue()
            self.updated_at = _utcnow()
            return True
        return False

    def reordenar_cola(self, ordered_item_ids: list[UUID]) -> None:
        by_id = {item.item_id: item for item in self.queue}
        new_queue = [by_id[iid] for iid in ordered_item_ids if iid in by_id]
        included = {item.item_id for item in new_queue}
        new_queue.extend(item for item in self.queue if item.item_id not in included)
        self.queue = new_queue
        self._reindex_queue()
        self.updated_at = _utcnow()

    def pop_next_queue_item(self) -> Optional[ElementoCola]:
        if not self.queue:
            return None
        nxt = self.queue.pop(0)
        self._reindex_queue()
        self.updated_at = _utcnow()
        return nxt

    def record_event(self, event: EventoSesion) -> None:
        self.events.append(event)
        self.updated_at = _utcnow()

    def played_track_ids(self) -> set[UUID]:
        return {
            e.track_id
            for e in self.events
            if e.track_id is not None and e.action_type in ("PLAYED", "SKIPPED")
        }

    def skipped_track_ids(self) -> set[UUID]:
        return {e.track_id for e in self.events if e.track_id is not None and e.action_type == "SKIPPED"}

    def establecer_volumen(self, volume: float, muted: Optional[bool] = None) -> None:
        self.master_volume = max(0.0, min(1.0, float(volume)))
        if muted is not None:
            self.muted = muted
        self.updated_at = _utcnow()

    def finalize(self) -> None:
        self.status = EstadoSesion.ENDED
        self.active_transition_plan = None
        self.queue.clear()
        self.updated_at = _utcnow()

    def _reindex_queue(self) -> None:
        for idx, item in enumerate(self.queue):
            item.position = idx
