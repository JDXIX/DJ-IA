"""Núcleo de Dominio: Value Objects y Enumerations (100% Python puro, cero imports externos)."""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class EstadoSesion(str, Enum):
    CONFIGURING = "CONFIGURING"
    ACTIVE = "ACTIVE"
    PAUSED = "PAUSED"
    OFFLINE_FALLBACK = "OFFLINE_FALLBACK"
    FINALIZING = "FINALIZING"
    ENDED = "ENDED"


class NivelIntensidad(str, Enum):
    CALM = "CALM"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    AUTOMATIC = "AUTOMATIC"


class FaseFiesta(str, Enum):
    """Fases reales de evolución de la reunión/fiesta (escalado de ritmo y energía)."""

    WARMUP = "WARMUP"        # Calentamiento: entrada suave, groovy
    BUILDUP = "BUILDUP"      # Subida: escalando BPM y energía
    PEAK = "PEAK"            # Pico / Clímax: perreo intenso, drops, cortes dinámicos
    COOLDOWN = "COOLDOWN"    # Respiro controlado antes del siguiente pico


class EstrategiaTransicion(str, Enum):
    BEATMATCH_EQ_SWAP = "BEATMATCH_EQ_SWAP"      # Beatmatch + time-stretch + EQ 3 bandas Bass-Swap en downbeat
    VOCAL_BEAT_BLEND = "VOCAL_BEAT_BLEND"        # Mezcla creativa: vocal/armónico sobre beat compatible en Camelot+BPM
    FILTER_ECHO_DROP = "FILTER_ECHO_DROP"        # Tensión HPF + Echo-out + entrada explosiva al drop/coro
    PHRASE_CROSSFADE = "PHRASE_CROSSFADE"        # Crossfade por frase de potencia constante
    SHORT_CUT = "SHORT_CUT"                      # Transición rápida limpia (Mezclar ahora / Siguiente)
    SAFE_FALLBACK = "SAFE_FALLBACK"              # Alternativa conservadora para ritmos irregulares (cánticos)


class EstadoDisponibilidad(str, Enum):
    DISCOVERABLE = "DISCOVERABLE"
    PLAYABLE_ONLY = "PLAYABLE_ONLY"
    MIXABLE = "MIXABLE"
    UNAVAILABLE = "UNAVAILABLE"


class OrigenElementoCola(str, Enum):
    USER_NEXT = "USER_NEXT"
    USER_QUEUE = "USER_QUEUE"
    USER_MIX_NOW = "USER_MIX_NOW"
    AI_AUTO = "AI_AUTO"


class RitmoCambio(str, Enum):
    GRADUAL = "GRADUAL"
    AS_SOON_AS_POSSIBLE = "AS_SOON_AS_POSSIBLE"


class TipoFuentePista(str, Enum):
    YOUTUBE = "YOUTUBE"
    SOUNDCLOUD = "SOUNDCLOUD"
    LOCAL_FILE = "LOCAL_FILE"


@dataclass(frozen=True)
class SeccionPista:
    """Sección estructural detectada de una pista (RF-040): intro, verse, chorus_drop, breakdown, outro."""

    label: str
    start_seconds: float
    end_seconds: float
    energy: float


@dataclass(frozen=True)
class SaltoInterno:
    """Edición interna temporal no destructiva (RF-041, RN-11): ej. intro -> coro."""

    from_seconds: float
    to_seconds: float
    reason: str


@dataclass(frozen=True)
class PlanLoopRoll:
    inicio_segundos: float
    fin_segundos: float
    repeticiones: int


@dataclass(frozen=True)
class ContextoMusical:
    """Contexto multidimensional independiente: evento + emoción + intensidad + preferencias (RN-01, RN-02)."""

    event_type: str
    mood: str
    intensity: NivelIntensidad
    genres: tuple[str, ...] = field(default_factory=tuple)
    artists: tuple[str, ...] = field(default_factory=tuple)
    allow_artist_set: bool = True  # RN-16: se permite encadenar canciones o sets completos del mismo artista

    def __post_init__(self) -> None:
        if not self.event_type or not self.event_type.strip():
            raise ValueError("event_type no puede estar vacío")
        if not self.mood or not self.mood.strip():
            raise ValueError("mood no puede estar vacío")


@dataclass(frozen=True)
class PerfilAcustico:
    bpm: float
    rhythm_stability: float  # 0.0 (irregular, p. ej. cántico) a 1.0 (muy estable)
    energy_score: float  # 0.0 (tranquilo) a 1.0 (muy energético)
    camelot_key: str = ""  # Rueda de Camelot (1A..12B) para mezcla armónica (RF-027)
    beat_timestamps: tuple[float, ...] = field(default_factory=tuple)
    downbeat_timestamps: tuple[float, ...] = field(default_factory=tuple)
    sections: tuple[SeccionPista, ...] = field(default_factory=tuple)
    cue_in_seconds: float = 0.0
    drop_seconds: float = 0.0  # Inicio del primer coro/drop de alta energía
    cue_out_seconds: float = 0.0


@dataclass(frozen=True)
class PerfilSemantico:
    detected_genres: tuple[str, ...] = field(default_factory=tuple)
    detected_moods: tuple[str, ...] = field(default_factory=tuple)
    region_tag: str = "LATAM_EC"
    source_keywords: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class PerfilSonoridad:
    integrated_lufs: float
    true_peak_db: float
    gain_adjustment_db: float  # Ajuste hacia -14.0 LUFS (RF-060)


@dataclass(frozen=True)
class PuntoTransicion:
    position_seconds: float
    bar_index: int
    confidence: float  # 0.0 a 1.0
