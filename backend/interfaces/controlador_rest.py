"""Capa Interfaces: Controlador REST FastAPI (solo traduce datos e invoca IInputPort)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from backend.application.puertos import (
    ComandoAgregarCola,
    ComandoCambiarContexto,
    ISessionUseCasePort,
    ComandoIniciarSesion,
)
from .dto import (
    AddQueueRequest,
    BuscarPosicionRequest,
    ChangeContextRequest,
    ControlesMesaRequest,
    LoopRollRequest,
    PadRequest,
    PhaseRequest,
    ReorderQueueRequest,
    SepararStemsRequest,
    SavePresetRequest,
    StartSessionRequest,
    VolumeRequest,
)


def create_rest_router(use_cases: ISessionUseCasePort) -> APIRouter:
    router = APIRouter(prefix="/api", tags=["DJ IA"])

    @router.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "dj-ia-local"}

    @router.get("/config/suggestions")
    def obtener_sugerencias(
        event_type: str = Query(default="Fiesta"),
        mood: str = Query(default="Alegre"),
        intensity: str = Query(default="MODERATE"),
    ) -> dict[str, Any]:
        return use_cases.obtener_sugerencias(event_type, mood, intensity)

    @router.post("/session/start")
    def iniciar_sesion(req: StartSessionRequest) -> dict[str, Any]:
        try:
            cmd = ComandoIniciarSesion(
                context=req.context.to_domain(),
                initial_track_id=req.initial_track_id,
                initial_track_confirmed=req.initial_track_confirmed,
                surprise_me=req.surprise_me,
            )
            return use_cases.iniciar_sesion(cmd)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @router.get("/session/current")
    def obtener_sesion_actual() -> dict[str, Any]:
        state = use_cases.obtener_sesion_actual()
        return {"active": state is not None, "session": state}

    @router.patch("/session/context")
    def cambiar_contexto(req: ChangeContextRequest) -> dict[str, Any]:
        try:
            cmd = ComandoCambiarContexto(context=req.context.to_domain(), pace=req.pace)
            return use_cases.cambiar_contexto(cmd)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/search")
    def buscar_catalogo(
        q: str = Query(..., min_length=1),
        source: str = Query(default="all", pattern="^(all|youtube|soundcloud|local)$"),
    ) -> dict[str, Any]:
        return {"results": use_cases.buscar_catalogo(q, source=source)}

    @router.post("/session/queue")
    def agregar_a_cola(req: AddQueueRequest) -> dict[str, Any]:
        try:
            cmd = ComandoAgregarCola(
                track_id=req.track_id,
                origin=req.origin,
                confirmed_by_user=req.confirmed_by_user,
            )
            return use_cases.agregar_a_cola(cmd)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.delete("/session/queue/{item_id}")
    def quitar_de_cola(item_id: UUID) -> dict[str, Any]:
        try:
            return use_cases.quitar_de_cola(item_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.put("/session/queue/reorder")
    def reordenar_cola(req: ReorderQueueRequest) -> dict[str, Any]:
        try:
            return use_cases.reordenar_cola(req.ordered_item_ids)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/player/skip")
    def saltar_actual() -> dict[str, Any]:
        try:
            return use_cases.saltar_actual()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/player/pause")
    def pausar() -> dict[str, Any]:
        try:
            return use_cases.pausar()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/player/resume")
    def reanudar() -> dict[str, Any]:
        try:
            return use_cases.reanudar()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.patch("/player/volume")
    def establecer_volumen(req: VolumeRequest) -> dict[str, Any]:
        try:
            return use_cases.establecer_volumen(req.volume, req.muted)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.patch("/player/mixer")
    def establecer_controles_mesa(req: ControlesMesaRequest) -> dict[str, Any]:
        try:
            return use_cases.establecer_controles_mesa(req.model_dump(exclude_unset=True))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.patch("/player/seek")
    def buscar_posicion(req: BuscarPosicionRequest) -> dict[str, Any]:
        try:
            return use_cases.buscar_posicion(req.posicion_segundos)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post("/player/loop-roll")
    def disparar_loop_roll(req: LoopRollRequest) -> dict[str, Any]:
        try:
            return use_cases.disparar_loop_roll(req.barras, req.repeticiones)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.post("/player/pad")
    def disparar_pad(req: PadRequest) -> dict[str, Any]:
        try:
            return use_cases.disparar_pad(req.nombre)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/player/stems")
    def separar_stems(req: SepararStemsRequest) -> dict[str, Any]:
        try:
            return use_cases.separar_stems_actual(req.usar_demucs)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc

    @router.patch("/session/phase")
    def establecer_fase_fiesta(req: PhaseRequest) -> dict[str, Any]:
        try:
            return use_cases.establecer_fase_fiesta(req.phase, locked=req.locked)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/presets")
    def listar_preajustes() -> dict[str, Any]:
        return {"presets": use_cases.listar_preajustes()}

    @router.post("/presets")
    def guardar_preajuste(req: SavePresetRequest) -> dict[str, Any]:
        try:
            return use_cases.guardar_preajuste(req.name, req.context.to_domain())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.delete("/presets/{preset_id}")
    def eliminar_preajuste(preset_id: str) -> dict[str, Any]:
        return {"deleted": use_cases.eliminar_preajuste(preset_id)}

    @router.get("/history")
    def listar_historial() -> dict[str, Any]:
        return {"history": use_cases.listar_historial()}

    @router.post("/session/finalize")
    def finalizar_sesion() -> dict[str, Any]:
        return use_cases.finalizar_sesion()

    return router
