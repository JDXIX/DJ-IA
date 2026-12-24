"""Capa Application: Puertos ABC (IInputPort / IOutputPort) y Commands/Queries (Clean Architecture + DIP)."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable, Optional
from uuid import UUID

from backend.domain.entities import AudioCacheEntry, Session, Track, TransitionPlan
from backend.domain.value_objects import (
    AcousticProfile,
    ChangePace,
    LoudnessProfile,
    MusicalContext,
    PartyPhase,
    QueueItemOrigin,
    SemanticProfile,
)


@dataclass(frozen=True)
class StartSessionCommand:
    context: MusicalContext
    initial_track_id: Optional[UUID] = None
    initial_track_confirmed: bool = False
    surprise_me: bool = False


@dataclass(frozen=True)
class AddQueueCommand:
    track_id: UUID
    origin: QueueItemOrigin
    confirmed_by_user: bool


@dataclass(frozen=True)
class ChangeContextCommand:
    context: MusicalContext
    pace: ChangePace


# ==================== IInputPort ====================


class ISessionUseCasePort(ABC):
    @abstractmethod
    def get_suggestions(self, event_type: str, mood: str, intensity: str) -> dict[str, Any]:
        ...

    @abstractmethod
    def start_session(self, cmd: StartSessionCommand) -> dict[str, Any]:
        ...

    @abstractmethod
    def get_current_session(self) -> Optional[dict[str, Any]]:
        ...

    @abstractmethod
    def search_catalog(self, query: str, source: str = "all") -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def add_to_queue(self, cmd: AddQueueCommand) -> dict[str, Any]:
        ...

    @abstractmethod
    def remove_from_queue(self, item_id: UUID) -> dict[str, Any]:
        ...

    @abstractmethod
    def reorder_queue(self, ordered_item_ids: list[UUID]) -> dict[str, Any]:
        ...

    @abstractmethod
    def change_context(self, cmd: ChangeContextCommand) -> dict[str, Any]:
        ...

    @abstractmethod
    def skip_current(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def pause(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def resume(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def set_volume(self, volume: float, muted: Optional[bool] = None) -> dict[str, Any]:
        ...

    @abstractmethod
    def set_party_phase(self, phase: Optional[PartyPhase], locked: bool = True) -> dict[str, Any]:
        ...

    @abstractmethod
    def list_presets(self) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def save_preset(self, name: str, context: MusicalContext) -> dict[str, Any]:
        ...

    @abstractmethod
    def delete_preset(self, preset_id: str) -> bool:
        ...

    @abstractmethod
    def list_history(self) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def finalize_session(self) -> dict[str, Any]:
        ...


# ==================== IOutputPort ====================


class ISessionRepository(ABC):
    @abstractmethod
    def save(self, session: Session) -> None:
        ...

    @abstractmethod
    def get_active(self) -> Optional[Session]:
        ...

    @abstractmethod
    def get_by_id(self, session_id: UUID) -> Optional[Session]:
        ...


class ITrackRepository(ABC):
    @abstractmethod
    def save(self, track: Track) -> None:
        ...

    @abstractmethod
    def get_by_id(self, track_id: UUID) -> Optional[Track]:
        ...

    @abstractmethod
    def get_by_external(self, source_type: str, external_id: str) -> Optional[Track]:
        ...

    @abstractmethod
    def list_all(self, limit: int = 200) -> list[Track]:
        ...

    @abstractmethod
    def list_cached_or_local(self) -> list[Track]:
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
    def save_preset(self, name: str, context: MusicalContext) -> dict[str, Any]:
        ...

    @abstractmethod
    def list_presets(self) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def delete_preset(self, preset_id: str) -> bool:
        ...

    @abstractmethod
    def save_session_summary(self, session: Session, top_artists: list[str]) -> dict[str, Any]:
        ...

    @abstractmethod
    def list_session_summaries(self, limit: int = 20) -> list[dict[str, Any]]:
        ...


class IMediaSourcePort(ABC):
    @abstractmethod
    def search(self, query: str, max_results: int = 8) -> list[Track]:
        ...

    @abstractmethod
    def fetch_audio_file(self, track: Track, target_dir: str) -> str:
        """Descarga o resuelve la pista a un archivo WAV PCM 44.1 kHz estéreo procesable."""
        ...


class IAudioAnalyzerPort(ABC):
    @abstractmethod
    def analyze_audio(self, wav_path: str) -> tuple[AcousticProfile, LoudnessProfile]:
        ...

    @abstractmethod
    def classify_semantics(self, title: str, artist: str, query_hint: str = "") -> SemanticProfile:
        ...

    @abstractmethod
    def suggest_preferences(self, event_type: str, mood: str, intensity: str) -> dict[str, Any]:
        ...


class IAudioEnginePort(ABC):
    @abstractmethod
    def start_track(self, deck: str, wav_path: str, track_id: UUID, gain_db: float, cue_in: float = 0.0) -> None:
        ...

    @abstractmethod
    def preload_next(
        self,
        deck: str,
        wav_path: str,
        track_id: UUID,
        gain_db: float,
        plan: TransitionPlan,
    ) -> None:
        ...

    @abstractmethod
    def cancel_preload(self) -> None:
        ...

    @abstractmethod
    def trigger_immediate_transition(self, duration_seconds: float = 3.5) -> bool:
        ...

    @abstractmethod
    def pause(self) -> None:
        ...

    @abstractmethod
    def resume(self) -> None:
        ...

    @abstractmethod
    def set_volume(self, volume: float, muted: bool) -> None:
        ...

    @abstractmethod
    def fade_out_and_stop(self, duration_seconds: float = 1.5) -> None:
        ...

    @abstractmethod
    def get_playback_state(self) -> dict[str, Any]:
        ...

    @abstractmethod
    def set_on_track_changed(self, callback: Callable[[UUID, str], None]) -> None:
        ...


class ICacheManagerPort(ABC):
    @abstractmethod
    def get_cache_dir(self) -> str:
        ...

    @abstractmethod
    def register_file(self, track_id: UUID, file_path: str, pinned: bool = False) -> AudioCacheEntry:
        ...

    @abstractmethod
    def set_pinned(self, track_id: UUID, pinned: bool) -> None:
        ...

    @abstractmethod
    def get_cached_path(self, track_id: UUID) -> Optional[str]:
        ...

    @abstractmethod
    def enforce_limit(self) -> int:
        ...

    @abstractmethod
    def clear_session_cache(self) -> int:
        ...


class IConnectivityPort(ABC):
    @abstractmethod
    def is_online(self) -> bool:
        ...


class IEventPublisherPort(ABC):
    @abstractmethod
    def publish(self, event_type: str, payload: dict[str, Any]) -> None:
        ...
