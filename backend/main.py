"""Composition Root de DJ IA (Clean Architecture + DIP).
Inyecta adaptadores de infrastructure/ en application/, expone REST + WebSocket y sirve frontend/dist.
"""
from __future__ import annotations

import logging
import os
import pathlib

import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from backend.application.casos_uso import OrquestadorSesionDJ
from backend.infrastructure import (
    AdaptadorAnalizadorAudio,
    AdaptadorMotorAudio,
    AdaptadorGestorCache,
    AdaptadorConectividad,
    AdaptadorBibliotecaLocal,
    RepositorioSQLite,
    AdaptadorSoundCloud,
    AdaptadorYouTube,
)
from backend.interfaces import CentroWebSocket, create_rest_router, create_ws_router

logging.basicConfig(level=logging.INFO, format="[%(asctime)s] %(levelname)s %(name)s: %(message)s")


def create_app(
    data_dir: str | None = None,
    headless_audio: bool = False,
    cache_max_bytes: int = 1500 * 1024 * 1024,
) -> FastAPI:
    root_dir = pathlib.Path(__file__).resolve().parent.parent
    base_data = pathlib.Path(data_dir) if data_dir else root_dir / "data"
    db_path = str(base_data / "dj_ia.db")
    cache_dir = str(base_data / "cache")
    local_music_dir = str(base_data / "local_music")

    repo = RepositorioSQLite(db_path=db_path)
    cache_mgr = AdaptadorGestorCache(db_path=db_path, cache_dir=cache_dir, max_bytes=cache_max_bytes)
    yt_adapter = AdaptadorYouTube()
    sc_adapter = AdaptadorSoundCloud()
    local_adapter = AdaptadorBibliotecaLocal(music_dir=local_music_dir)
    analyzer = AdaptadorAnalizadorAudio()
    analyzer.iniciar_precalentamiento_acustico()
    audio_engine = AdaptadorMotorAudio(headless=headless_audio)
    connectivity = AdaptadorConectividad()
    ws_hub = CentroWebSocket()

    orchestrator = OrquestadorSesionDJ(
        session_repo=repo,
        track_repo=repo,
        decision_log_repo=repo,
        youtube_source=yt_adapter,
        local_source=local_adapter,
        analyzer=analyzer,
        audio_engine=audio_engine,
        cache_manager=cache_mgr,
        connectivity=connectivity,
        event_publisher=ws_hub,
        preset_history_repo=repo,
        soundcloud_source=sc_adapter,
    )

    app = FastAPI(title="DJ IA Local", version="1.0.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(create_rest_router(orchestrator))
    app.include_router(create_ws_router(ws_hub, orchestrator.obtener_sesion_actual))

    # Servir frontend compilado si existe (un solo comando para producción local)
    dist_dir = root_dir / "frontend" / "dist"
    if dist_dir.is_dir():
        assets_dir = dist_dir / "assets"
        if assets_dir.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str) -> FileResponse:
            candidate = dist_dir / full_path
            if full_path and candidate.is_file():
                return FileResponse(str(candidate))
            return FileResponse(
                str(dist_dir / "index.html"),
                headers={"Cache-Control": "no-store, no-cache, must-revalidate"},
            )

    return app


app = create_app(headless_audio=os.environ.get("DJIA_HEADLESS_AUDIO") == "1")


if __name__ == "__main__":
    uvicorn.run("backend.main:app", host="127.0.0.1", port=8000, reload=False)
