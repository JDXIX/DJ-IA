"""Capa Application: Puertos ABC (IInputPort / IOutputPort) y Commands/Queries (Clean Architecture + DIP)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable, Optional
from uuid import UUID

from backend.domain.entidades import EntradaCacheAudio, Sesion, Pista, PlanTransicion
from backend.domain.objetos_valor import (
    PerfilAcustico,
    RitmoCambio,
    PerfilSonoridad,
    ContextoMusical,
    FaseFiesta,
    OrigenElementoCola,
    PerfilSemantico,
)


@dataclass(frozen=True)
class ComandoIniciarSesion:
    context: ContextoMusical
    initial_track_id: Optional[UUID] = None
    initial_track_confirmed: bool = False
    surprise_me: bool = False


@dataclass(frozen=True)
class ComandoAgregarCola:
    track_id: UUID
    origin: OrigenElementoCola
    confirmed_by_user: bool


@dataclass(frozen=True)
class ComandoCambiarContexto:
    context: ContextoMusical
    pace: RitmoCambio


# ==================== IInputPort ====================


class ISessionUseCasePort(ABC):
    @abstractmethod
    def obtener_sugerencias(self, event_type: str, mood: str, intensity: str) -> dict[str, Any]:
        ...

    @abstractmethod
    def iniciar_sesion(self, cmd: ComandoIniciarSesion) -> dict[str, Any]:
        ...

    @abstractmethod
    def obtener_sesion_actual(self) -> Optional[dict[str, Any]]:
        ...

    @abstractmethod
    def buscar_catalogo(self, query: str, source: str = "all") -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def agregar_a_cola(self, cmd: ComandoAgregarCola) -> dict[str, Any]:
        ...

    @abstractmethod
    def quitar_de_cola(self, item_id: UUID) -> dict[str, Any]:
        ...

    @abstractmethod
    def reordenar_cola(self, ordered_item_ids: list[UUID]) -> dict[str, Any]:
        ...

    @abstractmethod
    def cambiar_contexto(self, cmd: ComandoCambiarContexto) -> dict[str, Any]:
        ...

    @abstractmethod
    def saltar_actual(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def pausar(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def reanudar(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def establecer_volumen(self, volume: float, muted: Optional[bool] = None) -> dict[str, Any]:
        ...

    @abstractmethod
    def disparar_loop_roll(self, barras: int, repeticiones: int = 2) -> dict[str, Any]:
        ...

    @abstractmethod
    def disparar_pad(self, nombre: str) -> dict[str, Any]:
        ...

    @abstractmethod
    def separar_stems_actual(self, usar_demucs: bool = False) -> dict[str, Any]:
        ...

    @abstractmethod
    def establecer_fase_fiesta(self, phase: Optional[FaseFiesta], locked: bool = True) -> dict[str, Any]:
        ...

    @abstractmethod
    def listar_preajustes(self) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def guardar_preajuste(self, name: str, context: ContextoMusical) -> dict[str, Any]:
        ...

    @abstractmethod
    def eliminar_preajuste(self, preset_id: str) -> bool:
        ...

    @abstractmethod
    def listar_historial(self) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def finalizar_sesion(self) -> dict[str, Any]:
        ...


# ==================== IOutputPort ====================


class ISessionRepository(ABC):
    @abstractmethod
    def save(self, session: Sesion) -> None:
        ...

    @abstractmethod
    def get_active(self) -> Optional[Sesion]:
        ...

    @abstractmethod
    def get_by_id(self, session_id: UUID) -> Optional[Sesion]:
        ...


class ITrackRepository(ABC):
    @abstractmethod
    def save(self, track: Pista) -> None:
        ...

    @abstractmethod
    def get_by_id(self, track_id: UUID) -> Optional[Pista]:
        ...

    @abstractmethod
    def get_by_external(self, source_type: str, external_id: str) -> Optional[Pista]:
        ...

    @abstractmethod
    def list_all(self, limit: int = 200) -> list[Pista]:
        ...

    @abstractmethod
    def list_cached_or_local(self) -> list[Pista]:
        ...


class IDecisionLogRepository(ABC):
    @abstractmethod
    def log_decision(
        self,
        session_id: UUID,
        from_track_id: Optional[UUID],
        to_track_id: UUID,
        strategy: str,
        score_breakdown: dict[str, Any],
        reason: str,
    ) -> None:
        ...


class IPresetAndHistoryRepository(ABC):
    @abstractmethod
    def guardar_preajuste(self, name: str, context: ContextoMusical) -> dict[str, Any]:
        ...

    @abstractmethod
    def listar_preajustes(self) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def eliminar_preajuste(self, preset_id: str) -> bool:
        ...

    @abstractmethod
    def save_session_summary(self, session: Sesion, top_artists: list[str]) -> dict[str, Any]:
        ...

    @abstractmethod
    def list_session_summaries(self, limit: int = 20) -> list[dict[str, Any]]:
        ...


class IMediaSourcePort(ABC):
    @abstractmethod
    def search(self, query: str, max_results: int = 8) -> list[Pista]:
        ...

    @abstractmethod
    def obtener_archivo_audio(self, track: Pista, target_dir: str) -> str:
        """Descarga o resuelve la pista a un archivo WAV PCM 44.1 kHz estéreo procesable."""
        ...


class IAudioAnalyzerPort(ABC):
    @abstractmethod
    def analyze_audio(self, wav_path: str) -> tuple[PerfilAcustico, PerfilSonoridad]:
        ...

    @abstractmethod
    def separar_stems(
        self, ruta_audio: str, directorio_salida: str, usar_demucs: bool = False
    ) -> dict[str, str]:
        ...

    @abstractmethod
    def classify_semantics(self, title: str, artist: str, query_hint: str = "") -> PerfilSemantico:
        ...

    @abstractmethod
    def suggest_preferences(self, event_type: str, mood: str, intensity: str) -> dict[str, Any]:
        ...


class IAudioEnginePort(ABC):
    @abstractmethod
    def iniciar_pista(self, deck: str, wav_path: str, track_id: UUID, gain_db: float, cue_in: float = 0.0) -> None:
        ...

    @abstractmethod
    def precargar_siguiente(
        self,
        deck: str,
        wav_path: str,
        track_id: UUID,
        gain_db: float,
        plan: PlanTransicion,
    ) -> None:
        ...

    @abstractmethod
    def cancelar_precarga(self) -> None:
        ...

    @abstractmethod
    def activar_transicion_inmediata(self, duration_seconds: float = 3.5) -> bool:
        ...

    @abstractmethod
    def pausar(self) -> None:
        ...

    @abstractmethod
    def reanudar(self) -> None:
        ...

    @abstractmethod
    def establecer_volumen(self, volume: float, muted: bool) -> None:
        ...

    @abstractmethod
    def establecer_controles_mesa(self, controles: dict[str, object]) -> None:
        ...

    @abstractmethod
    def disparar_loop_roll(self, barras: int, repeticiones: int = 2) -> None:
        ...

    @abstractmethod
    def disparar_pad(self, nombre: str) -> None:
        ...

    @abstractmethod
    def buscar_posicion(self, posicion_segundos: float) -> float:
        ...

    @abstractmethod
    def desvanecer_y_detener(self, duration_seconds: float = 1.5) -> None:
        ...

    @abstractmethod
    def obtener_estado_reproduccion(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def establecer_al_cambiar_pista(self, callback: Callable[[UUID, str], None]) -> None:
        ...


class ICacheManagerPort(ABC):
    @abstractmethod
    def obtener_directorio_cache(self) -> str:
        ...

    @abstractmethod
    def registrar_archivo(self, track_id: UUID, file_path: str, pinned: bool = False) -> EntradaCacheAudio:
        ...

    @abstractmethod
    def establecer_fijado(self, track_id: UUID, pinned: bool) -> None:
        ...

    @abstractmethod
    def obtener_ruta_cache(self, track_id: UUID) -> Optional[str]:
        ...

    @abstractmethod
    def aplicar_limite(self) -> int:
        ...

    @abstractmethod
    def limpiar_cache_sesion(self) -> int:
        ...


class IConnectivityPort(ABC):
    @abstractmethod
    def esta_en_linea(self) -> bool:
        ...


class IEventPublisherPort(ABC):
    @abstractmethod
    def publicar(self, event_type: str, payload: dict[str, Any]) -> None:
        ...
