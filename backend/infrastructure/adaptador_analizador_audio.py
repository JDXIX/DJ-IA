"""Capa Infrastructure: Análisis Acústico Avanzado 100% CPU (librosa, scipy, pyloudnorm) + Capa Semántica ES/EC.
Incluye:
- BPM, beats, downbeats (cada 4 beats) y estabilidad rítmica.
- Tonalidad y Rueda de Camelot (1A..12B) vía cromagrama + perfiles Krumhansl-Schmuckler (RF-027).
- Secciones estructurales (intro, verse, chorus_drop, breakdown, outro) y primer drop/coro (RF-040).
- Loudness EBU R128 (-14 LUFS) (RF-060).
"""
from __future__ import annotations

import atexit
import logging
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import threading
from typing import Any
from uuid import uuid4

import librosa
import numpy as np
import pyloudnorm as pyln
import soundfile as sf

from backend.application.puertos import IAudioAnalyzerPort
from backend.domain.objetos_valor import (
    PerfilAcustico,
    PerfilSonoridad,
    PerfilSemantico,
    SeccionPista,
)

logger = logging.getLogger("dj_ia.analyzer")

# Perfiles tonales Krumhansl-Schmuckler (C..B)
_MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
_MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

# Mapeo de tónica (0=C..11=B) y modo -> Rueda de Camelot
_CAMELOT_MAJOR = ["8B", "3B", "10B", "5B", "12B", "7B", "2B", "9B", "4B", "11B", "6B", "1B"]
_CAMELOT_MINOR = ["5A", "12A", "7A", "2A", "9A", "4A", "11A", "6A", "1A", "8A", "3A", "10A"]

MOOD_CATALOG: dict[str, dict[str, Any]] = {
    "alegre": {
        "genres": ["Reguetón", "Dancehall", "Cumbia", "Salsa", "Merengue", "Tecnocumbia", "Pop Latino"],
        "artists": ["Jombriel", "Lalocura", "Karol G", "Bad Bunny", "Don Medardo y sus Players", "Grupo Niche"],
    },
    "despecho": {
        "genres": ["Vallenato Romántico", "Salsa Romántica", "Bachata", "Reguetón Nostálgico", "Música Popular"],
        "artists": ["Marqués", "Binomio de Oro", "Silvestre Dangond", "Romeo Santos", "Grupo Niche", "Yeison Jiménez"],
    },
    "nostalgico": {
        "genres": ["Balada Clásica", "Vallenato Clásico", "Salsa Romántica", "Reguetón Viejo", "Pasillo / Nacional"],
        "artists": ["Marqués", "Julio Jaramillo", "Diomedes Díaz", "Maelo Ruiz", "Daddy Yankee", "Wisin & Yandel"],
    },
    "romantico": {
        "genres": ["Bachata", "Salsa Romántica", "Vallenato Romántico", "Pop Romántico"],
        "artists": ["Romeo Santos", "Marc Anthony", "Binomio de Oro", "Aventura", "Camilo"],
    },
    "energetico": {
        "genres": ["Perreo Ecuatoriano", "Dancehall", "Reguetón", "Electrónica / Guaracha", "Barras / Cánticos"],
        "artists": ["Jombriel", "Lalocura", "Lil New", "Bad Bunny", "Muerte Blanca LDU", "Feid"],
    },
    "tranquilo": {
        "genres": ["Acústico Latino", "Pop Suave", "Lo-Fi / Chill", "Bolero", "Balada"],
        "artists": ["Julio Jaramillo", "Natalia Lafourcade", "Jorge Drexler", "Carla Morrison"],
    },
}

EVENT_EXTRA: dict[str, dict[str, list[str]]] = {
    "celebracion deportiva": {
        "genres": ["Barras / Cánticos", "Cumbia Festiva", "Reguetón", "Rock Latino"],
        "artists": ["Muerte Blanca LDU", "LDU Quito", "Don Medardo y sus Players", "Jombriel"],
    },
    "cumpleanos": {
        "genres": ["Salsa", "Merengue", "Cumbia", "Reguetón"],
        "artists": ["Don Medardo y sus Players", "Grupo Niche", "Karol G", "Jombriel"],
    },
    "fiesta": {
        "genres": ["Perreo Ecuatoriano", "Dancehall", "Reguetón", "Salsa", "Cumbia", "Vallenato"],
        "artists": ["Jombriel", "Lalocura", "Lil New", "Bad Bunny", "Marqués", "Grupo Niche"],
    },
    "reunion de amigos": {
        "genres": ["Reguetón", "Dancehall", "Vallenato", "Salsa", "Pop Latino", "Rock en Español"],
        "artists": ["Marqués", "Jombriel", "Feid", "Soda Stereo", "Andrés Calamaro"],
    },
}

EVENTOS_PERSONALIZADOS: dict[str, dict[str, list[str]]] = {
    "desayuno": {
        "genres": ["Acústico Latino", "Pop Suave", "Bolero", "Salsa Romántica"],
        "artists": ["Natalia Lafourcade", "Julio Jaramillo", "Carla Morrison"],
    },
    "manana": {
        "genres": ["Acústico Latino", "Pop Suave", "Bolero", "Pasillo / Nacional"],
        "artists": ["Natalia Lafourcade", "Julio Jaramillo", "Jorge Drexler"],
    },
    "entrenar": {
        "genres": ["Reguetón", "Dancehall", "Electrónica / Guaracha", "Rock Latino"],
        "artists": ["Jombriel", "Feid", "Karol G", "Bad Bunny"],
    },
    "ejercicio": {
        "genres": ["Dancehall", "Reguetón", "Rock Latino", "Electrónica"],
        "artists": ["Feid", "Karol G", "Jombriel", "Bad Bunny"],
    },
    "gimnasio": {
        "genres": ["Reguetón", "Dancehall", "Electrónica / Guaracha", "Rock"],
        "artists": ["Jombriel", "Feid", "Karol G", "Bad Bunny"],
    },
    "manejar": {
        "genres": ["Pop Latino", "Rock en Español", "Salsa", "Vallenato"],
        "artists": ["Soda Stereo", "Andrés Calamaro", "Grupo Niche", "Marqués"],
    },
    "asado": {
        "genres": ["Cumbia", "Vallenato", "Salsa", "Merengue"],
        "artists": ["Don Medardo y sus Players", "Grupo Niche", "Binomio de Oro"],
    },
    "trabajo": {
        "genres": ["Lo-Fi / Chill", "Acústico Latino", "Pop Suave", "Jazz Latino"],
        "artists": ["Jorge Drexler", "Natalia Lafourcade", "Carla Morrison"],
    },
    "estudio": {
        "genres": ["Lo-Fi / Chill", "Acústico Latino", "Instrumental", "Pop Suave"],
        "artists": ["Jorge Drexler", "Natalia Lafourcade", "Carla Morrison"],
    },
}

KEYWORD_GENRES = {
    "regueton": "Reguetón",
    "reggaeton": "Reguetón",
    "perreo": "Perreo Ecuatoriano",
    "dancehall": "Dancehall",
    "esmeraldeno": "Dancehall",
    "vallenato": "Vallenato",
    "salsa": "Salsa",
    "bachata": "Bachata",
    "cumbia": "Cumbia",
    "tecnocumbia": "Tecnocumbia",
    "chicha": "Tecnocumbia",
    "merengue": "Merengue",
    "barra": "Barras / Cánticos",
    "cantico": "Barras / Cánticos",
    "ldu": "Barras / Cánticos",
    "muerte blanca": "Barras / Cánticos",
    "electronica": "Electrónica",
    "guaracha": "Electrónica / Guaracha",
    "rock": "Rock",
    "pop": "Pop",
    "balada": "Balada",
    "pasillo": "Pasillo / Nacional",
}

KEYWORD_MOODS = {
    "despecho": "despecho",
    "dolor": "despecho",
    "traicion": "despecho",
    "llorar": "despecho",
    "nostalg": "nostalgico",
    "recuerdo": "nostalgico",
    "clasico": "nostalgico",
    "viejo": "nostalgico",
    "romantic": "romantico",
    "amor": "romantico",
    "perreo": "energetico",
    "dancehall": "energetico",
    "barra": "energetico",
    "fiesta": "alegre",
    "alegre": "alegre",
    "baila": "alegre",
    "chill": "tranquilo",
    "acustico": "tranquilo",
}


class AdaptadorAnalizadorAudio(IAudioAnalyzerPort):
    TARGET_LUFS = -14.0

    def __init__(self) -> None:
        self._bloqueo_separacion = threading.Lock()
        self._carpeta_separacion_actual: pathlib.Path | None = None
        atexit.register(self.limpiar_separacion_actual)

    def limpiar_separacion_actual(self) -> None:
        with self._bloqueo_separacion:
            carpeta = self._carpeta_separacion_actual
            self._carpeta_separacion_actual = None
            if carpeta is not None and carpeta.is_dir():
                shutil.rmtree(carpeta)

    def iniciar_precalentamiento_acustico(self) -> None:
        """Ejecuta el calentamiento JIT de librosa fuera del arranque HTTP."""
        hilo = threading.Thread(target=self._precalentar_motor_acustico, daemon=True)
        hilo.start()

    @staticmethod
    def _precalentar_motor_acustico() -> None:
        try:
            muestra = np.zeros(22050 * 4, dtype=np.float32)
            librosa.beat.beat_track(y=muestra, sr=22050)
            librosa.feature.chroma_stft(y=muestra, sr=22050)
        except Exception as exc:
            logger.debug("Precalentamiento acústico omitido: %s", exc)

    def analyze_audio(self, wav_path: str) -> tuple[PerfilAcustico, PerfilSonoridad]:
        data, sr = sf.read(wav_path, dtype="float32")
        if data.ndim == 1:
            stereo = np.stack([data, data], axis=1)
            mono = data
        else:
            stereo = data
            mono = np.mean(data, axis=1)

        total_sec = len(mono) / float(sr) if sr > 0 else 0.0

        # 1. Loudness EBU R128 hacia -14 LUFS (RF-060)
        try:
            meter = pyln.Meter(sr)
            lufs = float(meter.integrated_loudness(stereo))
            if not np.isfinite(lufs) or lufs < -60.0:
                lufs = self.TARGET_LUFS
        except Exception:
            lufs = self.TARGET_LUFS

        peak = float(np.max(np.abs(stereo))) if len(stereo) else 0.0
        true_peak_db = float(20.0 * np.log10(max(peak, 1e-6)))
        gain_db = float(max(-12.0, min(10.0, self.TARGET_LUFS - lufs)))
        loudness = PerfilSonoridad(
            integrated_lufs=round(lufs, 2),
            true_peak_db=round(true_peak_db, 2),
            gain_adjustment_db=round(gain_db, 2),
        )

        # 2. Puntos de entrada/salida activos (recortar silencios reales)
        cue_in = 0.0
        cue_out = max(0.0, total_sec - 8.0)
        try:
            _, trim_idx = librosa.effects.trim(mono, top_db=32)
            cue_in = float(min(15.0, trim_idx[0] / float(sr)))
            active_end = float(trim_idx[1] / float(sr))
            cue_out = max(cue_in + 15.0, min(total_sec - 4.0, active_end - 6.0))
        except Exception:
            pass

        # 3. Tempo, beats, downbeats, energía, clave Camelot y secciones (ventana rápida CPU)
        clip_start = int(cue_in * sr)
        clip_end = min(len(mono), clip_start + sr * 90)
        clip = mono[clip_start:clip_end]

        bpm = 0.0
        stability = 0.0
        beat_times: tuple[float, ...] = ()
        downbeat_times: tuple[float, ...] = ()
        energy_score = 0.5
        camelot_key = ""
        sections: tuple[SeccionPista, ...] = ()
        drop_sec = cue_in

        try:
            if len(clip) > sr * 3:
                tempo, beat_frames = librosa.beat.beat_track(y=clip, sr=sr)
                bpm = float(np.atleast_1d(tempo)[0])
                bt = librosa.frames_to_time(beat_frames, sr=sr) + cue_in
                if len(bt) >= 4:
                    ibis = np.diff(bt)
                    mean_ibi = float(np.mean(ibis))
                    std_ibi = float(np.std(ibis))
                    stability = float(max(0.0, min(1.0, 1.0 - (std_ibi / (mean_ibi + 1e-6)))))
                    # Estimación de downbeats cada 4 beats (fraseo 4/4 urbano/latino)
                    downbeat_times = tuple(round(float(t), 3) for t in bt[::4][:120])
                beat_times = tuple(round(float(t), 3) for t in bt[:240])
                rms = float(np.sqrt(np.mean(clip**2)))
                energy_score = float(max(0.05, min(1.0, (rms - 0.02) / 0.22)))

                # Tonalidad y Rueda de Camelot (RF-027) usando chroma_stft (muy rápido en CPU)
                chroma_clip = clip[: min(len(clip), sr * 45)]
                camelot_key = self._estimate_camelot_key(chroma_clip, sr)

                # Detección de secciones estructurales (RF-040) sobre la pista completa
                sections, drop_sec = self._detect_sections(mono, sr, total_sec, cue_in)
        except Exception as exc:
            logger.warning("Análisis parcial en %s: %s (usará fallback seguro)", wav_path, exc)

        acoustic = PerfilAcustico(
            bpm=round(bpm, 2),
            rhythm_stability=round(stability, 3),
            energy_score=round(energy_score, 3),
            camelot_key=camelot_key,
            beat_timestamps=beat_times,
            downbeat_timestamps=downbeat_times,
            sections=sections,
            cue_in_seconds=round(cue_in, 2),
            drop_seconds=round(drop_sec, 2),
            cue_out_seconds=round(cue_out, 2),
        )
        return acoustic, loudness

    def separar_stems(
        self,
        ruta_audio: str,
        directorio_salida: str,
        usar_demucs: bool = False,
    ) -> dict[str, str]:
        if usar_demucs and importlib.util.find_spec("demucs") is None:
            raise RuntimeError(
                "Demucs es opcional y no está instalado. Usa la separación HPSS disponible en CPU."
            )
        with self._bloqueo_separacion:
            carpeta_salida = pathlib.Path(directorio_salida) / f"stems_{uuid4().hex}"
            carpeta_salida.mkdir(parents=True, exist_ok=False)
            try:
                rutas = (
                    self._separar_con_demucs(ruta_audio, carpeta_salida)
                    if usar_demucs
                    else self._separar_con_hpss(ruta_audio, carpeta_salida)
                )
            except Exception:
                shutil.rmtree(carpeta_salida)
                raise
            carpeta_anterior = self._carpeta_separacion_actual
            self._carpeta_separacion_actual = carpeta_salida
            if carpeta_anterior is not None and carpeta_anterior.is_dir():
                shutil.rmtree(carpeta_anterior)
            return rutas

    @staticmethod
    def _separar_con_hpss(wav_path: str, carpeta_salida: pathlib.Path) -> dict[str, str]:
        audio, frecuencia = sf.read(wav_path, dtype="float32")
        mono = audio if audio.ndim == 1 else np.mean(audio[:, :2], axis=1)
        mono_22k = librosa.resample(mono, orig_sr=frecuencia, target_sr=22050)
        armonica_22k, percusiva_22k = librosa.effects.hpss(mono_22k, margin=(2.0, 4.0))
        capas = {
            "armonica": librosa.resample(armonica_22k, orig_sr=22050, target_sr=frecuencia),
            "percusiva": librosa.resample(percusiva_22k, orig_sr=22050, target_sr=frecuencia),
        }
        rutas: dict[str, str] = {}
        for nombre, datos in capas.items():
            if audio.ndim > 1:
                datos = np.repeat(datos[:, None], min(audio.shape[1], 2), axis=1)
            ruta = carpeta_salida / f"{nombre}.wav"
            sf.write(str(ruta), datos, frecuencia, subtype="PCM_16")
            rutas[nombre] = str(ruta)
        return rutas

    @staticmethod
    def _separar_con_demucs(ruta_audio: str, carpeta_salida: pathlib.Path) -> dict[str, str]:
        if importlib.util.find_spec("demucs") is None:
            raise RuntimeError(
                "Demucs es opcional y no está instalado. Usa la separación HPSS disponible en CPU."
            )
        try:
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "demucs",
                    "--device",
                    "cpu",
                    "-n",
                    "htdemucs",
                    "-o",
                    str(carpeta_salida),
                    ruta_audio,
                ],
                check=True,
                timeout=1200,
                capture_output=True,
                text=True,
            )
        except subprocess.CalledProcessError as exc:
            raise RuntimeError("Demucs no pudo separar la pista solicitada.") from exc
        except subprocess.TimeoutExpired as exc:
            raise RuntimeError("La separación con Demucs superó el límite de 20 minutos.") from exc

        carpeta_stems = carpeta_salida / "htdemucs" / pathlib.Path(ruta_audio).stem
        rutas = {nombre: str(carpeta_stems / f"{nombre}.wav") for nombre in ("vocals", "drums", "bass", "other")}
        faltantes = [ruta for ruta in rutas.values() if not pathlib.Path(ruta).is_file()]
        if faltantes:
            raise RuntimeError("Demucs terminó sin generar todos los stems esperados.")
        return rutas

    def _estimate_camelot_key(self, y: np.ndarray, sr: int) -> str:
        try:
            chroma = librosa.feature.chroma_stft(y=y, sr=sr)
            profile = np.mean(chroma, axis=1)
            if np.allclose(profile, 0):
                return ""
            best_score = -2.0
            best_key = "8A"
            for root in range(12):
                maj = np.roll(_MAJOR_PROFILE, root)
                mino = np.roll(_MINOR_PROFILE, root)
                corr_maj = float(np.corrcoef(profile, maj)[0, 1])
                corr_min = float(np.corrcoef(profile, mino)[0, 1])
                if corr_maj > best_score:
                    best_score = corr_maj
                    best_key = _CAMELOT_MAJOR[root]
                if corr_min > best_score:
                    best_score = corr_min
                    best_key = _CAMELOT_MINOR[root]
            return best_key
        except Exception:
            return ""

    @staticmethod
    def _detect_sections(
        mono: np.ndarray, sr: int, total_sec: float, cue_in: float
    ) -> tuple[tuple[SeccionPista, ...], float]:
        """Divide la pista en bloques de ~8 s y etiqueta intro, verse, chorus_drop, breakdown, outro."""
        if total_sec < 32.0:
            return (
                (SeccionPista(label="chorus_drop", start_seconds=round(cue_in, 2), end_seconds=round(total_sec, 2), energy=0.7),),
                cue_in,
            )

        win_sec = 8.0
        win_len = int(win_sec * sr)
        energies: list[tuple[float, float, float]] = []
        pos = 0
        while pos < len(mono):
            end = min(len(mono), pos + win_len)
            seg = mono[pos:end]
            rms = float(np.sqrt(np.mean(seg**2))) if len(seg) else 0.0
            energies.append((pos / float(sr), end / float(sr), rms))
            pos = end

        vals = np.array([e[2] for e in energies], dtype=np.float32)
        vmax = float(np.max(vals)) if len(vals) else 1.0
        norm_vals = vals / (vmax + 1e-6)
        high_thr = float(np.percentile(norm_vals, 72))
        low_thr = float(np.percentile(norm_vals, 30))

        sections: list[SeccionPista] = []
        first_drop = cue_in
        found_drop = False
        for idx, (s_t, e_t, _) in enumerate(energies):
            en = float(norm_vals[idx])
            if s_t < 18.0 and en < high_thr:
                label = "intro"
            elif e_t > total_sec - 16.0:
                label = "outro"
            elif en >= high_thr:
                label = "chorus_drop"
                if not found_drop and s_t >= 12.0:
                    first_drop = s_t
                    found_drop = True
            elif en <= low_thr:
                label = "breakdown"
            else:
                label = "verse"
            sections.append(
                SeccionPista(
                    label=label,
                    start_seconds=round(s_t, 2),
                    end_seconds=round(e_t, 2),
                    energy=round(en, 3),
                )
            )
        return tuple(sections), round(first_drop, 2)

    def classify_semantics(self, title: str, artist: str, query_hint: str = "") -> PerfilSemantico:
        raw = f"{title} {artist} {query_hint}".lower()
        norm = (
            raw.replace("á", "a")
            .replace("é", "e")
            .replace("í", "i")
            .replace("ó", "o")
            .replace("ú", "u")
            .replace("ñ", "n")
        )
        genres: list[str] = []
        moods: list[str] = []
        for kw, g in KEYWORD_GENRES.items():
            if kw in norm and g not in genres:
                genres.append(g)
        for kw, m in KEYWORD_MOODS.items():
            if kw in norm and m not in moods:
                moods.append(m)

        if "marques" in norm:
            for m in ("despecho", "nostalgico"):
                if m not in moods:
                    moods.append(m)
        if any(a in norm for a in ("jombriel", "lalocura", "lil new")):
            for g in ("Perreo Ecuatoriano", "Dancehall"):
                if g not in genres:
                    genres.append(g)
            if "energetico" not in moods:
                moods.append("energetico")

        keywords = tuple(w for w in norm.split() if len(w) >= 3)[:12]
        return PerfilSemantico(
            detected_genres=tuple(genres),
            detected_moods=tuple(moods),
            region_tag="LATAM_EC",
            source_keywords=keywords,
        )

    def suggest_preferences(self, event_type: str, mood: str, intensity: str) -> dict[str, Any]:
        ev_key = self._norm(event_type)
        mood_key = self._norm(mood)

        base = MOOD_CATALOG.get(mood_key, MOOD_CATALOG["alegre"])
        extras = [
            datos
            for palabra, datos in EVENT_EXTRA.items()
            if palabra in ev_key
        ]
        extras.extend(
            datos
            for palabra, datos in EVENTOS_PERSONALIZADOS.items()
            if palabra in ev_key and datos not in extras
        )

        intensidad = self._norm(intensity)
        ambiente_suave = any(
            palabra in mood_key for palabra in ("tranquil", "relaj", "seren", "suave", "chill", "nostalg")
        )
        ambiente_intenso = any(
            palabra in mood_key for palabra in ("energet", "intens", "bailable", "fiest")
        )
        evento_suave = any(
            palabra in ev_key for palabra in ("desayuno", "manana", "trabajo", "estudio", "manejar", "yoga")
        )
        evento_intenso = any(
            palabra in ev_key for palabra in ("fiesta", "deporte", "entrenar", "gimnasio", "discoteca")
        )
        if intensidad == "calm" or (
            intensidad == "automatic" and (ambiente_suave or (not ambiente_intenso and evento_suave))
        ):
            perfil_intensidad = MOOD_CATALOG["tranquilo"]
        elif intensidad == "high" or (
            intensidad == "automatic" and (ambiente_intenso or (not ambiente_suave and evento_intenso))
        ):
            perfil_intensidad = MOOD_CATALOG["energetico"]
        else:
            perfil_intensidad = None

        generos: list[str] = []
        artistas: list[str] = []

        def agregar_preferencias(datos: dict[str, list[str]]) -> None:
            for genero in datos["genres"]:
                if genero not in generos:
                    generos.append(genero)
            for artista in datos["artists"]:
                if artista not in artistas:
                    artistas.append(artista)

        for extra in extras:
            agregar_preferencias(extra)
        if perfil_intensidad:
            agregar_preferencias(perfil_intensidad)
        agregar_preferencias(base)

        return {
            "event_type": event_type,
            "mood": mood,
            "intensity": intensity,
            "genres": generos[:8],
            "artists": artistas[:8],
            "region_default": "Latinoamérica / Ecuador (abierto a cualquier género o idioma)",
        }

    @staticmethod
    def _norm(text: str) -> str:
        t = text.strip().lower()
        return (
            t.replace("á", "a")
            .replace("é", "e")
            .replace("í", "i")
            .replace("ó", "o")
            .replace("ú", "u")
            .replace("ñ", "n")
        )
