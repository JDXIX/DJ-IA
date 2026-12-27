"""Capa Infrastructure: Adaptador Biblioteca Local de respaldo (RF-015)."""
from __future__ import annotations

import os
import subprocess
from uuid import uuid4

import soundfile as sf

from backend.application.puertos import IMediaSourcePort
from backend.domain.entidades import Pista
from backend.domain.objetos_valor import EstadoDisponibilidad, TipoFuentePista
from .localizador_ffmpeg import find_ffmpeg_binary

AUDIO_EXTS = {".mp3", ".wav", ".flac", ".m4a", ".ogg"}


class AdaptadorBibliotecaLocal(IMediaSourcePort):
    def __init__(self, music_dir: str, ffmpeg_path: str | None = None) -> None:
        self._music_dir = music_dir
        os.makedirs(self._music_dir, exist_ok=True)
        self._ffmpeg = ffmpeg_path
        if self._ffmpeg is None:
            try:
                self._ffmpeg = find_ffmpeg_binary("ffmpeg")
            except FileNotFoundError:
                self._ffmpeg = None

    def search(self, query: str, max_results: int = 10) -> list[Pista]:
        q = query.lower().strip()
        results: list[Pista] = []
        if not os.path.isdir(self._music_dir):
            return results

        for root, _, files in os.walk(self._music_dir):
            for fname in files:
                ext = os.path.splitext(fname)[1].lower()
                if ext not in AUDIO_EXTS:
                    continue
                full_path = os.path.join(root, fname)
                stem = os.path.splitext(fname)[0]
                if q and q not in stem.lower():
                    continue
                artist, title = self._parse_filename(stem)
                dur = self._probe_duration(full_path)
                results.append(
                    Pista(
                        track_id=uuid4(),
                        source_type=TipoFuentePista.LOCAL_FILE,
                        external_id=full_path,
                        title=title,
                        artist=artist,
                        duration_seconds=dur,
                        availability=EstadoDisponibilidad.MIXABLE,
                    )
                )
                if len(results) >= max_results:
                    return results
        return results

    def obtener_archivo_audio(self, track: Pista, target_dir: str) -> str:
        src = track.external_id
        if not os.path.isfile(src):
            raise FileNotFoundError(f"Archivo local no encontrado: {src}")
        os.makedirs(target_dir, exist_ok=True)
        out_wav = os.path.join(target_dir, f"local_{track.track_id}_44k.wav")
        if os.path.isfile(out_wav):
            return out_wav

        if self._ffmpeg:
            subprocess.run(
                [
                    self._ffmpeg,
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-i",
                    src,
                    "-ar",
                    "44100",
                    "-ac",
                    "2",
                    "-c:a",
                    "pcm_s16le",
                    out_wav,
                ],
                check=True,
                timeout=60,
            )
            return out_wav
        return src

    @staticmethod
    def _parse_filename(stem: str) -> tuple[str, str]:
        if " - " in stem:
            artist, title = stem.split(" - ", 1)
            return artist.strip(), title.strip()
        return "Biblioteca Local", stem.strip()

    @staticmethod
    def _probe_duration(path: str) -> int:
        try:
            info = sf.info(path)
            return int(round(info.duration))
        except Exception:
            return 180
