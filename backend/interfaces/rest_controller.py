"""Capa Interfaces: Controlador REST FastAPI (solo traduce datos e invoca IInputPort)."""
from __future__ import annotations

from typing import Any
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query

from backend.application.ports import (
    AddQueueCommand,
    ChangeContextCommand,
    ISessionUseCasePort,
    StartSessionCommand,
)
from .dtos import (
    AddQueueRequest,
    ChangeContextRequest,
    PhaseRequest,
    ReorderQueueRequest,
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
    def get_suggestions(
        event_type: str = Query(default="Fiesta"),
        mood: str = Query(default="Alegre"),
        intensity: str = Query(default="MODERATE"),
    ) -> dict[str, Any]:
        return use_cases.get_suggestions(event_type, mood, intensity)

    @router.post("/session/start")
    def start_session(req: StartSessionRequest) -> dict[str, Any]:
        try:
            cmd = StartSessionCommand(
                context=req.context.to_domain(),
                initial_track_id=req.initial_track_id,
                initial_track_confirmed=req.initial_track_confirmed,
                surprise_me=req.surprise_me,
            )
            return use_cases.start_session(cmd)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    @router.get("/session/current")
    def get_current_session() -> dict[str, Any]:
        state = use_cases.get_current_session()
        return {"active": state is not None, "session": state}

    @router.patch("/session/context")
    def change_context(req: ChangeContextRequest) -> dict[str, Any]:
        try:
            cmd = ChangeContextCommand(context=req.context.to_domain(), pace=req.pace)
            return use_cases.change_context(cmd)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/search")
    def search_catalog(
        q: str = Query(..., min_length=1),
        source: str = Query(default="all", pattern="^(all|youtube|local)$"),
    ) -> dict[str, Any]:
        return {"results": use_cases.search_catalog(q, source=source)}

    @router.post("/session/queue")
    def add_to_queue(req: AddQueueRequest) -> dict[str, Any]:
        try:
            cmd = AddQueueCommand(
                track_id=req.track_id,
                origin=req.origin,
                confirmed_by_user=req.confirmed_by_user,
            )
            return use_cases.add_to_queue(cmd)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.delete("/session/queue/{item_id}")
    def remove_from_queue(item_id: UUID) -> dict[str, Any]:
        try:
            return use_cases.remove_from_queue(item_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.put("/session/queue/reorder")
    def reorder_queue(req: ReorderQueueRequest) -> dict[str, Any]:
        try:
            return use_cases.reorder_queue(req.ordered_item_ids)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/player/skip")
    def skip_current() -> dict[str, Any]:
        try:
            return use_cases.skip_current()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/player/pause")
    def pause() -> dict[str, Any]:
        try:
            return use_cases.pause()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.post("/player/resume")
    def resume() -> dict[str, Any]:
        try:
            return use_cases.resume()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.patch("/player/volume")
    def set_volume(req: VolumeRequest) -> dict[str, Any]:
        try:
            return use_cases.set_volume(req.volume, req.muted)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.patch("/session/phase")
    def set_party_phase(req: PhaseRequest) -> dict[str, Any]:
        try:
            return use_cases.set_party_phase(req.phase, locked=req.locked)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.get("/presets")
    def list_presets() -> dict[str, Any]:
        return {"presets": use_cases.list_presets()}

    @router.post("/presets")
    def save_preset(req: SavePresetRequest) -> dict[str, Any]:
        try:
            return use_cases.save_preset(req.name, req.context.to_domain())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @router.delete("/presets/{preset_id}")
    def delete_preset(preset_id: str) -> dict[str, Any]:
        return {"deleted": use_cases.delete_preset(preset_id)}

    @router.get("/history")
    def list_history() -> dict[str, Any]:
        return {"history": use_cases.list_history()}

    @router.post("/session/finalize")
    def finalize_session() -> dict[str, Any]:
        return use_cases.finalize_session()

    return router
