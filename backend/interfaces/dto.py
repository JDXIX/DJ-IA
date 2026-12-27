"""Capa Interfaces: DTOs Pydantic v2 (traducción estricta JSON <-> Application Commands/Queries)."""
from __future__ import annotations

from typing import Literal, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from backend.domain.objetos_valor import RitmoCambio, NivelIntensidad, ContextoMusical, FaseFiesta, OrigenElementoCola


class ContextDTO(BaseModel):
    event_type: str = Field(..., min_length=1, max_length=80)
    mood: str = Field(..., min_length=1, max_length=80)
    intensity: NivelIntensidad = NivelIntensidad.MODERATE
    genres: list[str] = Field(default_factory=list)
    artists: list[str] = Field(default_factory=list)
    allow_artist_set: bool = True

    def to_domain(self) -> ContextoMusical:
        return ContextoMusical(
            event_type=self.event_type.strip(),
            mood=self.mood.strip(),
            intensity=self.intensity,
            genres=tuple(g.strip() for g in self.genres if g.strip()),
            artists=tuple(a.strip() for a in self.artists if a.strip()),
            allow_artist_set=self.allow_artist_set,
        )


class StartSessionRequest(BaseModel):
    context: ContextDTO
    initial_track_id: Optional[UUID] = None
    initial_track_confirmed: bool = False
    surprise_me: bool = False


class AddQueueRequest(BaseModel):
    track_id: UUID
    origin: OrigenElementoCola
    confirmed_by_user: bool = False


class ReorderQueueRequest(BaseModel):
    ordered_item_ids: list[UUID]


class ChangeContextRequest(BaseModel):
    context: ContextDTO
    pace: RitmoCambio


class VolumeRequest(BaseModel):
    volume: float = Field(..., ge=0.0, le=1.0)
    muted: Optional[bool] = None


class ControlesMesaRequest(BaseModel):
    crossfader: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    bajos_db: Optional[float] = Field(default=None, ge=-12.0, le=12.0)
    medios_db: Optional[float] = Field(default=None, ge=-12.0, le=12.0)
    agudos_db: Optional[float] = Field(default=None, ge=-12.0, le=12.0)
    filtro: Optional[Literal["ninguno", "pasa_altos", "pasa_bajos"]] = None
    corte_hz: Optional[float] = Field(default=None, ge=20.0, le=20000.0)
    resonancia: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    eco: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    reverb: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class BuscarPosicionRequest(BaseModel):
    posicion_segundos: float = Field(..., ge=0.0)


class LoopRollRequest(BaseModel):
    barras: Literal[1, 2, 4, 8]
    repeticiones: int = Field(default=2, ge=1, le=8)


class PadRequest(BaseModel):
    nombre: Literal["subida", "impacto", "transicion"]


class SepararStemsRequest(BaseModel):
    usar_demucs: bool = False


class PhaseRequest(BaseModel):
    phase: Optional[FaseFiesta] = None
    locked: bool = True


class SavePresetRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=80)
    context: ContextDTO
