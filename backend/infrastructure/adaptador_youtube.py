"""Capa Infrastructure: Adaptador YouTube (yt-dlp + ffmpeg) — fuente principal P0 (RF-016)."""
from __future__ import annotations

from collections.abc import Sequence
import os
import pathlib
import subprocess
from uuid import uuid4

import yt_dlp

from backend.application.puertos import IMediaSourcePort
from backend.domain.entidades import Pista
from backend.domain.objetos_valor import EstadoDisponibilidad, TipoFuentePista
from .localizador_ffmpeg import find_ffmpeg_binary

CLIENTES_EXTRACCION_YOUTUBE_DEFECTO: tuple[str, ...] = ("mweb", "web_embedded")


class AdaptadorYouTube(IMediaSourcePort):
    def __init__(
        self,
        ffmpeg_path: str | None = None,
        clientes_extraccion: Sequence[str] | None = None,
    ) -> None:
        self._ffmpeg = ffmpeg_path or find_ffmpeg_binary("ffmpeg")
        self._clientes_extraccion: list[str] = (
            list(clientes_extraccion)
            if clientes_extraccion is not None
            else list(CLIENTES_EXTRACCION_YOUTUBE_DEFECTO)
        )

    def construir_opciones_descarga(
        self,
        ruta_base: str,
        clientes_extraccion: Sequence[str] | None = None,
    ) -> dict[str, object]:
        """Construye las opciones de yt-dlp para descargar audio y extraer WAV."""
        clientes = (
            list(self._clientes_extraccion)
            if clientes_extraccion is None
            else list(clientes_extraccion)
        )
        dl_opts: dict[str, object] = {
            "quiet": True,
            "no_warnings": True,
            "format": "bestaudio/best",
            "outtmpl": f"{ruta_base}.%(ext)s",
            "ffmpeg_location": str(pathlib.Path(self._ffmpeg).parent),
            "retries": 2,
            "fragment_retries": 2,
            "postprocessors": [
                {
                    "key": "FFmpegExtractAudio",
                    "preferredcodec": "wav",
                    "preferredquality": "0",
                }
            ],
        }
        if clientes:
            dl_opts["extractor_args"] = {"youtube": {"player_client": clientes}}
        return dl_opts

    def search(self, query: str, max_results: int = 8) -> list[Pista]:
        opts = {
            "quiet": True,
            "no_warnings": True,
            "extract_flat": True,
            "skip_download": True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch{max_results}:{query}", download=False)
            entries = info.get("entries", []) if info else []

        tracks: list[Pista] = []
        for entry in entries:
            if not entry:
                continue
            vid = entry.get("id")
            title = (entry.get("title") or "Sin título").strip()
            artist = (entry.get("channel") or entry.get("uploader") or "YouTube").strip()
            dur = int(entry.get("duration") or 0)
            is_live = bool(entry.get("is_live") or entry.get("live_status") == "is_live")
            thumb = ""
            thumbs = entry.get("thumbnails") or []
            if thumbs and isinstance(thumbs, list):
                thumb = thumbs[-1].get("url", "")
            elif entry.get("thumbnail"):
                thumb = str(entry["thumbnail"])

            if not vid:
                availability = EstadoDisponibilidad.UNAVAILABLE
            elif is_live:
                availability = EstadoDisponibilidad.PLAYABLE_ONLY
            else:
                availability = EstadoDisponibilidad.MIXABLE

            tracks.append(
                Pista(
                    track_id=uuid4(),
                    source_type=TipoFuentePista.YOUTUBE,
                    external_id=str(vid),
                    title=title,
                    artist=artist,
                    duration_seconds=dur,
                    thumbnail_url=thumb,
                    availability=availability,
                )
            )
        return tracks

    def obtener_archivo_audio(self, track: Pista, target_dir: str) -> str:
        os.makedirs(target_dir, exist_ok=True)
        url = f"https://www.youtube.com/watch?v={track.external_id}"
        raw_base = os.path.join(target_dir, f"yt_{track.external_id}_raw")
        final_wav = os.path.join(target_dir, f"yt_{track.external_id}_44k.wav")
        if os.path.isfile(final_wav):
            return final_wav

        # Intento con clientes configurados (por defecto ['mweb', 'web_embedded'])
        # + reintento multi-cliente oficial de yt-dlp para evitar HTTP 403
        perfiles_base: list[list[str]] = [
            list(self._clientes_extraccion),
            ["android", "tv"],
            ["ios", "mweb"],
            [],
        ]
        client_profiles: list[list[str]] = []
        for perfil in perfiles_base:
            if perfil not in client_profiles:
                client_profiles.append(perfil)

        last_err: Exception | None = None
        drm_blocked = False
        for clients in client_profiles:
            dl_opts = self.construir_opciones_descarga(raw_base, clients)
            try:
                with yt_dlp.YoutubeDL(dl_opts) as ydl:
                    ydl.download([url])
                if os.path.isfile(f"{raw_base}.wav"):
                    last_err = None
                    break
            except Exception as exc:
                last_err = exc
                if "drm" in str(exc).lower():
                    drm_blocked = True
                for leftover in os.listdir(target_dir):
                    if leftover.startswith(f"yt_{track.external_id}_raw"):
                        try:
                            os.remove(os.path.join(target_dir, leftover))
                        except OSError:
                            pass

        raw_wav = f"{raw_base}.wav"
        if last_err is not None or not os.path.isfile(raw_wav):
            if drm_blocked:
                raise RuntimeError(
                    f"«{track.title}» está protegido con DRM en YouTube y no puede procesarse para mezcla (RN-12). "
                    "Elige otra versión del tema o pulsa «Sorpréndeme, DJ IA»."
                )
            raise RuntimeError(
                f"YouTube no permitió obtener el audio de «{track.title}». "
                "Elige otra versión o pulsa «Sorpréndeme, DJ IA»."
            )

        try:
            subprocess.run(
                [
                    self._ffmpeg,
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-i",
                    raw_wav,
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    "-c:a",
                    "pcm_s16le",
                    final_wav,
                ],
                check=True,
                timeout=120,
            )
        finally:
            if os.path.isfile(raw_wav):
                try:
                    os.remove(raw_wav)
                except OSError:
                    pass

        return final_wav
