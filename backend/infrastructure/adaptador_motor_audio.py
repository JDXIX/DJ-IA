"""Capa Infrastructure: Motor DSP de DJ Real 100% CPU Portable (Deck A / Deck B).
- Salida única principal vía sounddevice (PortAudio/WASAPI) -> sobrevive a recargas web (RF-062).
- EQ de 3 bandas con estado continuo (Low <250 Hz, Mid 250-3500 Hz, High >3500 Hz) + Bass-Swap en el golpe 1.
- HPF Sweep + Echo-Out para tensión y cambios de ritmo/género (FILTER_ECHO_DROP / SHORT_CUT).
- Vocal/Beat Blend portable vía HPSS ligero (librosa.effects.hpss) solo sobre la ventana de transición.
- Edición interna temporal no destructiva (intro -> coro, RF-041, RN-11) con micro-crossfade.
- Normalización de loudness (-14 LUFS) + soft-limiter tanh (RF-060, RNF-02).
- Time-stretching pitch-preserving vía ffmpeg rubberband/atempo (RF-036).
"""
from __future__ import annotations

import logging
import math
import os
import subprocess
import tempfile
import threading
from dataclasses import dataclass, field
from typing import Callable, Optional
from uuid import UUID

import librosa
import numpy as np
import scipy.signal as sig
import sounddevice as sd
import soundfile as sf
from pedalboard import Delay, LadderFilter, Pedalboard, Reverb

from backend.application.puertos import IAudioEnginePort
from backend.domain.entidades import PlanTransicion
from backend.domain.objetos_valor import SaltoInterno, EstrategiaTransicion
from .localizador_ffmpeg import find_ffmpeg_binary

logger = logging.getLogger("dj_ia.audio_engine")

SAMPLE_RATE = 44100
CHANNELS = 2
BLOCK_SIZE = 2048


class _RackEfectos:
    def __init__(self) -> None:
        self._filtro = LadderFilter(mode=LadderFilter.LPF12, cutoff_hz=20000.0, resonance=0.7)
        self._retardo = Delay(delay_seconds=0.5, feedback=0.35, mix=0.0)
        self._reverberacion = Reverb(wet_level=0.0, dry_level=1.0)
        self._cadena = Pedalboard([self._filtro, self._retardo, self._reverberacion])
        self._lock = threading.Lock()
        self._controles: dict[str, object] = {
            "filtro": "ninguno",
            "corte_hz": 1000.0,
            "resonancia": 0.7,
            "eco": 0.0,
            "reverb": 0.0,
            "bpm": 120.0,
        }

    def configurar(self, controles: dict[str, object]) -> dict[str, object]:
        with self._lock:
            self._controles.update(controles)
            filtro = str(self._controles["filtro"])
            self._filtro.mode = (
                LadderFilter.HPF24
                if filtro == "pasa_altos"
                else LadderFilter.LPF24
                if filtro == "pasa_bajos"
                else LadderFilter.LPF12
            )
            self._filtro.cutoff_hz = (
                float(self._controles["corte_hz"]) if filtro != "ninguno" else 20000.0
            )
            self._filtro.resonance = float(self._controles["resonancia"])
            bpm = max(40.0, min(240.0, float(self._controles["bpm"])))
            self._retardo.delay_seconds = 60.0 / bpm
            self._retardo.mix = float(self._controles["eco"]) * 0.45
            nivel_reverb = float(self._controles["reverb"]) * 0.35
            self._reverberacion.wet_level = nivel_reverb
            self._reverberacion.dry_level = 1.0 - nivel_reverb * 0.5
            return dict(self._controles)

    def obtener_controles(self) -> dict[str, object]:
        with self._lock:
            return dict(self._controles)

    def procesar(self, bloque: np.ndarray) -> np.ndarray:
        with self._lock:
            salida = self._cadena.process(bloque.T, sample_rate=SAMPLE_RATE, reset=False)
        return salida.T.astype(np.float32, copy=False)


class _ThreeBandSplitter:
    """Divisor Butterworth de 3 bandas con estado SOS continuo (cero clics entre bloques)."""

    def __init__(self, sr: int = SAMPLE_RATE, low_hz: float = 250.0, high_hz: float = 3500.0) -> None:
        self._sos_low = sig.butter(4, low_hz, btype="lowpass", fs=sr, output="sos")
        self._sos_high = sig.butter(4, high_hz, btype="highpass", fs=sr, output="sos")
        self._zi_low = np.zeros((self._sos_low.shape[0], 2, CHANNELS), dtype=np.float64)
        self._zi_high = np.zeros((self._sos_high.shape[0], 2, CHANNELS), dtype=np.float64)

    def reset(self) -> None:
        self._zi_low.fill(0.0)
        self._zi_high.fill(0.0)

    def split(self, x: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        x64 = x.astype(np.float64, copy=False)
        low, self._zi_low = sig.sosfilt(self._sos_low, x64, axis=0, zi=self._zi_low)
        high, self._zi_high = sig.sosfilt(self._sos_high, x64, axis=0, zi=self._zi_high)
        mid = x64 - low - high
        return low.astype(np.float32), mid.astype(np.float32), high.astype(np.float32)


class _EchoBuffer:
    """Línea de retardo estéreo tipo echo-out DJ sincronizable (~0.35 s, feedback controlado)."""

    def __init__(self, delay_seconds: float = 0.35, sr: int = SAMPLE_RATE) -> None:
        self._size = max(1, int(delay_seconds * sr))
        self._buf = np.zeros((self._size, CHANNELS), dtype=np.float32)
        self._idx = 0

    def reset(self) -> None:
        self._buf.fill(0.0)
        self._idx = 0

    def process(self, x: np.ndarray, wet: float, feedback: float = 0.45) -> np.ndarray:
        """Procesamiento vectorizado por bloques (sin bucles por muestra en callback de audio)."""
        n = len(x)
        if wet <= 0.001 or n == 0:
            return x
        buf = self._buf
        size = self._size
        idx = self._idx
        # Leer bloque retardado con wrap-around vectorizado
        end = idx + n
        if end <= size:
            delayed = buf[idx:end].copy()
            buf[idx:end] = x + delayed * feedback
            self._idx = end % size
        else:
            first = size - idx
            second = n - first
            delayed = np.vstack([buf[idx:size], buf[0:second]])
            updated = x + delayed * feedback
            buf[idx:size] = updated[:first]
            buf[0:second] = updated[first:]
            self._idx = second % size
        return (x * (1.0 - wet * 0.5) + delayed * wet).astype(np.float32)


@dataclass
class _DeckBuffer:
    track_id: UUID
    samples: np.ndarray  # shape (N, 2), float32
    position: int = 0
    gain_linear: float = 1.0
    internal_jump: Optional[SaltoInterno] = None
    jump_done: bool = False
    # Opcional: versión filtrada percusiva/vocal (HPSS) de los primeros 12 s para blend creativo
    percussive_intro: Optional[np.ndarray] = None
    eq: _ThreeBandSplitter = field(default_factory=_ThreeBandSplitter)

    @property
    def duration_seconds(self) -> float:
        return len(self.samples) / float(SAMPLE_RATE)

    @property
    def position_seconds(self) -> float:
        return self.position / float(SAMPLE_RATE)


class AdaptadorMotorAudio(IAudioEnginePort):
    def __init__(self, headless: bool = False, ffmpeg_path: Optional[str] = None) -> None:
        self._headless = headless
        self._ffmpeg = ffmpeg_path
        if self._ffmpeg is None:
            try:
                self._ffmpeg = find_ffmpeg_binary("ffmpeg")
            except FileNotFoundError:
                self._ffmpeg = None

        self._lock = threading.RLock()
        self._lock_volumen = threading.RLock()
        self._lock_mesa = threading.RLock()
        self._decks: dict[str, Optional[_DeckBuffer]] = {"A": None, "B": None}
        self._active_deck: str = "A"
        self._next_deck: Optional[str] = None
        self._pending_plan: Optional[PlanTransicion] = None
        self._echo = _EchoBuffer(delay_seconds=0.35, sr=SAMPLE_RATE)
        self._rack_efectos = _RackEfectos()
        self._eq_maestra = _ThreeBandSplitter()
        self._ganancias_eq = {"bajos_db": 0.0, "medios_db": 0.0, "agudos_db": 0.0}
        self._crossfader_manual: Optional[float] = None
        self._fundido_busqueda_frames = 0

        self._playing: bool = False
        self._paused: bool = False
        self._master_volume: float = 0.85
        self._muted: bool = False

        self._in_transition: bool = False
        self._transition_total_frames: int = 0
        self._transition_elapsed_frames: int = 0

        self._fadeout_total_frames: int = 0
        self._fadeout_elapsed_frames: int = 0

        self._on_track_changed: Optional[Callable[[UUID, str], None]] = None
        self._stream: Optional[sd.OutputStream] = None

    def establecer_al_cambiar_pista(self, callback: Callable[[UUID, str], None]) -> None:
        self._on_track_changed = callback

    def iniciar_pista(
        self,
        deck: str,
        wav_path: str,
        track_id: UUID,
        gain_db: float,
        cue_in: float = 0.0,
    ) -> None:
        buf = self._load_pcm_buffer(wav_path, track_id, gain_db, cue_in)
        with self._lock:
            self._decks[deck] = buf
            other = "B" if deck == "A" else "A"
            self._decks[other] = None
            self._active_deck = deck
            self._next_deck = None
            self._pending_plan = None
            self._in_transition = False
            self._fadeout_total_frames = 0
            self._echo.reset()
            self._playing = True
            self._paused = False
        self._ensure_stream_started()

    def precargar_siguiente(
        self,
        deck: str,
        wav_path: str,
        track_id: UUID,
        gain_db: float,
        plan: PlanTransicion,
    ) -> None:
        target_wav = wav_path
        temp_ts_file: Optional[str] = None
        try:
            if (
                plan.strategy in (EstrategiaTransicion.BEATMATCH_EQ_SWAP, EstrategiaTransicion.VOCAL_BEAT_BLEND)
                and abs(plan.tempo_adjust_ratio - 1.0) >= 0.005
                and self._ffmpeg
            ):
                temp_ts_file = self._apply_pitch_preserving_timestretch(wav_path, plan.tempo_adjust_ratio)
                target_wav = temp_ts_file
            buf = self._load_pcm_buffer(target_wav, track_id, gain_db, plan.in_point.position_seconds)
            buf.internal_jump = plan.internal_jump

            # Si es blend creativo vocal/beat, separar percusión de los primeros 10 s con HPSS ligero en CPU
            if plan.use_vocal_blend:
                buf.percussive_intro = self._extract_percussive_intro(buf.samples, buf.position, seconds=10.0)
        finally:
            if temp_ts_file and os.path.isfile(temp_ts_file):
                try:
                    os.remove(temp_ts_file)
                except OSError:
                    pass

        with self._lock:
            self._decks[deck] = buf
            self._next_deck = deck
            self._pending_plan = plan

    def cancelar_precarga(self) -> None:
        with self._lock:
            if not self._in_transition and self._next_deck:
                self._decks[self._next_deck] = None
                self._next_deck = None
                self._pending_plan = None

    def activar_transicion_inmediata(self, duration_seconds: float = 3.5) -> bool:
        with self._lock:
            if not self._playing or self._next_deck is None or self._decks[self._next_deck] is None:
                return False
            if self._in_transition:
                return True
            self._echo.reset()
            self._in_transition = True
            self._transition_total_frames = max(SAMPLE_RATE, int(duration_seconds * SAMPLE_RATE))
            self._transition_elapsed_frames = 0
            return True

    def pausar(self) -> None:
        with self._lock:
            self._paused = True

    def reanudar(self) -> None:
        with self._lock:
            self._paused = False
            if self._decks[self._active_deck] is not None:
                self._playing = True
        self._ensure_stream_started()

    def establecer_volumen(self, volume: float, muted: bool) -> None:
        with self._lock_volumen:
            self._master_volume = max(0.0, min(1.0, float(volume)))
            self._muted = bool(muted)

    def establecer_controles_mesa(self, controles: dict[str, object]) -> None:
        datos = dict(controles)
        tiene_crossfader = "crossfader" in datos
        crossfader = datos.pop("crossfader", None)
        with self._lock_mesa:
            if tiene_crossfader:
                self._crossfader_manual = (
                    None if crossfader is None else max(0.0, min(1.0, float(crossfader)))
                )
            for banda in ("bajos_db", "medios_db", "agudos_db"):
                if banda in datos:
                    self._ganancias_eq[banda] = max(-12.0, min(12.0, float(datos[banda])))
                    datos.pop(banda)
        if datos:
            self._rack_efectos.configurar(datos)

    def buscar_posicion(self, posicion_segundos: float) -> float:
        with self._lock:
            activo = self._decks[self._active_deck]
            if activo is None:
                raise RuntimeError("No hay una pista activa para cambiar su posición.")
            posicion = max(0.0, min(float(posicion_segundos), activo.duration_seconds))
            activo.position = min(len(activo.samples), int(posicion * SAMPLE_RATE))
            activo.jump_done = True
            activo.eq.reset()
            self._fundido_busqueda_frames = int(0.02 * SAMPLE_RATE)
            return activo.position_seconds

    def desvanecer_y_detener(self, duration_seconds: float = 1.5) -> None:
        with self._lock:
            if not self._playing or self._headless:
                self._stop_immediately_locked()
                return
            self._fadeout_total_frames = max(1, int(duration_seconds * SAMPLE_RATE))
            self._fadeout_elapsed_frames = 0

        threading.Event().wait(min(duration_seconds + 0.15, 2.0))
        with self._lock:
            self._stop_immediately_locked()

    def obtener_estado_reproduccion(self) -> dict[str, object]:
        with self._lock:
            active = self._decks[self._active_deck]
            with self._lock_mesa:
                controles = dict(self._ganancias_eq)
                controles["crossfader"] = self._crossfader_manual
            controles.update(self._rack_efectos.obtener_controles())
            return {
                "active_deck": self._active_deck,
                "playing": self._playing and not self._paused,
                "paused": self._paused,
                "in_transition": self._in_transition,
                "position_seconds": round(active.position_seconds, 2) if active else 0.0,
                "duration_seconds": round(active.duration_seconds, 2) if active else 0.0,
                "master_volume": self._master_volume,
                "muted": self._muted,
                "next_preloaded": self._next_deck is not None and self._decks[self._next_deck] is not None,
                "mixer_controls": controles,
            }

    def renderizar_bloque(self, frames: int) -> np.ndarray:
        """Mezcla DSP sample-accurate: EQ 3 bandas Bass-Swap, HPF sweep, Echo-out, Vocal Blend, Internal Jump."""
        out = np.zeros((frames, CHANNELS), dtype=np.float32)
        completed_change: Optional[tuple[UUID, str]] = None

        with self._lock:
            if not self._playing or self._paused:
                return out

            active = self._decks[self._active_deck]
            if active is None:
                self._playing = False
                return out

            prefijo = np.zeros((0, CHANNELS), dtype=np.float32)
            frames_render = frames
            if (
                not self._in_transition
                and self._next_deck is not None
                and self._decks[self._next_deck] is not None
                and self._pending_plan is not None
            ):
                punto_salida = min(
                    self._pending_plan.out_point.position_seconds,
                    active.duration_seconds - float(self._pending_plan.target_duration_seconds),
                )
                fotograma_salida = max(0, int(round(punto_salida * SAMPLE_RATE)))
                frames_hasta_salida = max(0, fotograma_salida - active.position)
                if frames_hasta_salida < frames:
                    if frames_hasta_salida:
                        prefijo = (
                            self._read_deck_frames_with_jump(active, frames_hasta_salida)
                            * active.gain_linear
                        )
                    frames_render = frames - frames_hasta_salida
                    self._echo.reset()
                    self._in_transition = True
                    self._transition_total_frames = max(
                        SAMPLE_RATE, int(self._pending_plan.target_duration_seconds * SAMPLE_RATE)
                    )
                    self._transition_elapsed_frames = 0

            with self._lock_mesa:
                crossfader_manual = self._crossfader_manual
            if (
                not self._in_transition
                and crossfader_manual is not None
                and self._next_deck is not None
                and self._decks[self._next_deck] is not None
            ):
                self._in_transition = True
                self._transition_total_frames = max(
                    SAMPLE_RATE,
                    int((self._pending_plan.target_duration_seconds if self._pending_plan else 5) * SAMPLE_RATE),
                )
                self._transition_elapsed_frames = 0

            # Lectura con soporte de edición interna no destructiva (intro -> coro, RF-041)
            chunk_a = self._read_deck_frames_with_jump(active, frames_render) * active.gain_linear

            if self._in_transition and self._next_deck and self._decks[self._next_deck] is not None:
                nxt = self._decks[self._next_deck]
                assert nxt is not None
                plan = self._pending_plan
                use_bass_swap = plan.use_bass_swap if plan else True
                use_hpf_sweep = plan.use_hpf_sweep if plan else False
                use_echo_out = plan.use_echo_out if plan else False
                use_vocal_blend = plan.use_vocal_blend if plan else False

                t_start = self._transition_elapsed_frames
                t_total = max(1, self._transition_total_frames)
                with self._lock_mesa:
                    crossfader = self._crossfader_manual
                if crossfader is None:
                    p = float(min(1.0, (t_start + frames_render * 0.5) / float(t_total)))
                    t_idx = np.arange(t_start, t_start + frames_render, dtype=np.float32)
                    progress = np.clip(t_idx / float(t_total), 0.0, 1.0)
                else:
                    p = crossfader
                    progress = np.full(frames_render, p, dtype=np.float32)

                # Leer Deck B (en vocal_blend los primeros compases mezclan capa percusiva sobre la voz de A)
                chunk_b = self._read_deck_frames_with_jump(nxt, frames_render) * nxt.gain_linear
                if use_vocal_blend and nxt.percussive_intro is not None and p < 0.55:
                    perc_end = min(len(nxt.percussive_intro), t_start + frames_render)
                    perc_avail = max(0, perc_end - t_start)
                    if perc_avail > 0:
                        perc_seg = np.zeros_like(chunk_b)
                        perc_seg[:perc_avail] = nxt.percussive_intro[t_start:perc_end] * nxt.gain_linear
                        blend_w = float(max(0.0, 1.0 - p / 0.55))
                        chunk_b = chunk_b * (1.0 - blend_w) + perc_seg * blend_w

                if use_bass_swap or use_hpf_sweep:
                    low_a, mid_a, high_a = active.eq.split(chunk_a)
                    low_b, mid_b, high_b = nxt.eq.split(chunk_b)

                    # Bass-Swap en el downbeat central (p=0.50 con rampa suave de 0.08)
                    swap = np.clip((progress - 0.46) / 0.08, 0.0, 1.0)[:, None]
                    low_gain_a = (1.0 - swap)
                    low_gain_b = 0.08 + 0.92 * swap

                    # Medios/agudos de potencia constante
                    mid_gain_a = np.cos(progress * (math.pi * 0.5))[:, None]
                    mid_gain_b = np.sin(progress * (math.pi * 0.5))[:, None]

                    # HPF sweep sobre Deck A (simula barrido paso-altos reduciendo bajos y luego medios)
                    if use_hpf_sweep:
                        hpf_cut = np.clip(progress * 1.4, 0.0, 1.0)[:, None]
                        low_gain_a = low_gain_a * (1.0 - hpf_cut)
                        mid_gain_a = mid_gain_a * (1.0 - 0.45 * np.clip(progress - 0.35, 0.0, 1.0)[:, None])

                    proc_a = low_a * low_gain_a + mid_a * mid_gain_a + high_a * mid_gain_a
                    proc_b = low_b * low_gain_b + mid_b * mid_gain_b + high_b * mid_gain_b
                else:
                    fade_out = np.cos(progress * (math.pi * 0.5))[:, None]
                    fade_in = np.sin(progress * (math.pi * 0.5))[:, None]
                    proc_a = chunk_a * fade_out
                    proc_b = chunk_b * fade_in

                if use_echo_out:
                    echo_wet = float(max(0.0, min(0.65, (p - 0.25) * 0.9)))
                    proc_a = self._echo.process(proc_a, wet=echo_wet, feedback=0.45)

                mixed = proc_a + proc_b

                if crossfader is None:
                    self._transition_elapsed_frames += frames_render
                if (
                    (crossfader is None and self._transition_elapsed_frames >= self._transition_total_frames)
                    or (crossfader is not None and crossfader >= 1.0)
                ):
                    old_deck = self._active_deck
                    self._active_deck = self._next_deck
                    self._decks[old_deck] = None
                    self._next_deck = None
                    self._pending_plan = None
                    self._in_transition = False
                    self._echo.reset()
                    completed_change = (nxt.track_id, self._active_deck)
                    with self._lock_mesa:
                        self._crossfader_manual = None
            else:
                mixed = chunk_a
                if active.position >= len(active.samples):
                    if self._next_deck and self._decks[self._next_deck] is not None:
                        nxt = self._decks[self._next_deck]
                        assert nxt is not None
                        old_deck = self._active_deck
                        self._active_deck = self._next_deck
                        self._decks[old_deck] = None
                        self._next_deck = None
                        self._pending_plan = None
                        completed_change = (nxt.track_id, self._active_deck)
                    else:
                        self._playing = False

            if prefijo.size:
                mixed = np.concatenate((prefijo, mixed), axis=0)

            # Fade-out de cierre de sesión (RF-061)
            if self._fadeout_total_frames > 0:
                f_idx = np.arange(
                    self._fadeout_elapsed_frames, self._fadeout_elapsed_frames + len(mixed), dtype=np.float32
                )
                f_gain = np.clip(1.0 - (f_idx / float(self._fadeout_total_frames)), 0.0, 1.0)[:, None]
                mixed = mixed * f_gain
                self._fadeout_elapsed_frames += len(mixed)
                if self._fadeout_elapsed_frames >= self._fadeout_total_frames:
                    self._playing = False

            with self._lock_mesa:
                ganancias_eq = dict(self._ganancias_eq)
            bajos, medios, agudos = self._eq_maestra.split(mixed)
            mixed = (
                bajos * (10.0 ** (ganancias_eq["bajos_db"] / 20.0))
                + medios * (10.0 ** (ganancias_eq["medios_db"] / 20.0))
                + agudos * (10.0 ** (ganancias_eq["agudos_db"] / 20.0))
            )
            mixed = self._rack_efectos.procesar(mixed)

            with self._lock_volumen:
                muted = self._muted
                master_volume = self._master_volume
            vol = 0.0 if muted else master_volume
            out = np.tanh(mixed * vol).astype(np.float32)
            if self._fundido_busqueda_frames > 0:
                cantidad = min(len(out), self._fundido_busqueda_frames)
                rampa = np.linspace(0.0, 1.0, cantidad, dtype=np.float32)[:, None]
                out[:cantidad] *= rampa
                self._fundido_busqueda_frames -= cantidad

        if completed_change is not None and self._on_track_changed is not None:
            tid, new_deck = completed_change
            threading.Thread(target=self._on_track_changed, args=(tid, new_deck), daemon=True).start()

        return out

    # ==================== Internos ====================

    def _read_deck_frames_with_jump(self, deck: _DeckBuffer, frames: int) -> np.ndarray:
        """Lee muestras aplicando opcionalmente salto interno temporal intro->coro (micro-crossfade 60 ms)."""
        jump = deck.internal_jump
        if jump is not None and not deck.jump_done:
            jump_from = int(jump.from_seconds * SAMPLE_RATE)
            jump_to = int(jump.to_seconds * SAMPLE_RATE)
            if deck.position >= jump_from and jump_to < len(deck.samples) - SAMPLE_RATE:
                deck.jump_done = True
                xfade = min(frames, int(0.06 * SAMPLE_RATE))
                old_seg = self._read_deck_frames(deck, xfade)
                deck.position = jump_to
                deck.eq.reset()
                new_seg = self._read_deck_frames(deck, frames)
                if xfade > 0 and len(new_seg) >= xfade:
                    ramp = np.linspace(0.0, 1.0, xfade, dtype=np.float32)[:, None]
                    new_seg[:xfade] = old_seg * (1.0 - ramp) + new_seg[:xfade] * ramp
                return new_seg
        return self._read_deck_frames(deck, frames)

    @staticmethod
    def _extract_percussive_intro(samples: np.ndarray, start_pos: int, seconds: float = 10.0) -> Optional[np.ndarray]:
        """Separación armónico/percusiva ligera en CPU (HPSS) para blend creativo vocal sobre beat."""
        try:
            win = int(seconds * SAMPLE_RATE)
            end = min(len(samples), start_pos + win)
            if end - start_pos < SAMPLE_RATE * 2:
                return None
            seg = samples[start_pos:end]
            # Procesar a 22.05 kHz mono para rapidez (<0.5 s en CPU) y reconstruir estéreo suave
            mono = np.mean(seg, axis=1)
            mono_22k = librosa.resample(mono, orig_sr=SAMPLE_RATE, target_sr=22050)
            _, perc_22k = librosa.effects.hpss(mono_22k)
            perc_44k = librosa.resample(perc_22k, orig_sr=22050, target_sr=SAMPLE_RATE)
            # Ajustar longitud exacta
            if len(perc_44k) < len(seg):
                perc_44k = np.pad(perc_44k, (0, len(seg) - len(perc_44k)))
            else:
                perc_44k = perc_44k[: len(seg)]
            return np.stack([perc_44k, perc_44k], axis=1).astype(np.float32)
        except Exception as exc:
            logger.debug("HPSS intro omitido (usará mezcla EQ estándar): %s", exc)
            return None

    def _ensure_stream_started(self) -> None:
        if self._headless:
            return
        with self._lock:
            if self._stream is not None and self._stream.active:
                return
            try:
                self._stream = sd.OutputStream(
                    samplerate=SAMPLE_RATE,
                    channels=CHANNELS,
                    dtype="float32",
                    blocksize=BLOCK_SIZE,
                    callback=self._sd_callback,
                )
                self._stream.start()
            except Exception as exc:
                logger.error("No se pudo iniciar la salida de audio sounddevice: %s", exc)

    def _sd_callback(self, outdata: np.ndarray, frames: int, time_info: object, status: object) -> None:
        outdata[:] = self.renderizar_bloque(frames)

    def _stop_immediately_locked(self) -> None:
        self._playing = False
        self._paused = False
        self._in_transition = False
        self._fadeout_total_frames = 0
        self._decks = {"A": None, "B": None}
        self._next_deck = None
        self._pending_plan = None
        self._echo.reset()
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None

    @staticmethod
    def _read_deck_frames(deck: _DeckBuffer, frames: int) -> np.ndarray:
        end = min(len(deck.samples), deck.position + frames)
        avail = end - deck.position
        if avail <= 0:
            return np.zeros((frames, CHANNELS), dtype=np.float32)
        chunk = deck.samples[deck.position : end]
        deck.position = end
        if avail < frames:
            pad = np.zeros((frames - avail, CHANNELS), dtype=np.float32)
            return np.vstack([chunk, pad])
        return chunk

    @staticmethod
    def _load_pcm_buffer(wav_path: str, track_id: UUID, gain_db: float, cue_in: float) -> _DeckBuffer:
        data, sr = sf.read(wav_path, dtype="float32")
        if data.ndim == 1:
            data = np.stack([data, data], axis=1)
        elif data.shape[1] > 2:
            data = data[:, :2]
        start_frame = int(max(0.0, cue_in) * sr)
        if start_frame >= len(data):
            start_frame = 0
        gain_linear = float(10.0 ** (gain_db / 20.0))
        return _DeckBuffer(track_id=track_id, samples=data, position=start_frame, gain_linear=gain_linear)

    def _apply_pitch_preserving_timestretch(self, wav_path: str, ratio: float) -> str:
        assert self._ffmpeg is not None
        safe_ratio = max(0.88, min(1.12, float(ratio)))
        fd, tmp_out = tempfile.mkstemp(prefix="djia_ts_", suffix=".wav")
        os.close(fd)
        for filt in (f"rubberband=tempo={safe_ratio:.4f}", f"atempo={safe_ratio:.4f}"):
            res = subprocess.run(
                [
                    self._ffmpeg,
                    "-y",
                    "-hide_banner",
                    "-loglevel",
                    "error",
                    "-i",
                    wav_path,
                    "-af",
                    filt,
                    "-ar",
                    str(SAMPLE_RATE),
                    "-ac",
                    str(CHANNELS),
                    tmp_out,
                ],
                capture_output=True,
                timeout=90,
            )
            if res.returncode == 0 and os.path.isfile(tmp_out) and os.path.getsize(tmp_out) > 1024:
                return tmp_out
        return wav_path
