"""Servicios puros de Dominio: Scoring Híbrido + Rueda de Camelot + Fases + Planificador DJ Real.
Cero imports externos (solo Python estándar).
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional
from uuid import uuid4

from .entidades import Sesion, Pista, PlanTransicion
from .objetos_valor import (
    NivelIntensidad,
    PlanLoopRoll,
    SaltoInterno,
    FaseFiesta,
    PuntoTransicion,
    EstrategiaTransicion,
)


def compatibilidad_camelot(key_a: str, key_b: str) -> float:
    """Evalúa compatibilidad armónica en la Rueda de Camelot (1A..12B) (RF-027)."""
    if not key_a or not key_b:
        return 0.65
    try:
        num_a, mode_a = int(key_a[:-1]), key_a[-1].upper()
        num_b, mode_b = int(key_b[:-1]), key_b[-1].upper()
    except (ValueError, IndexError):
        return 0.65

    if num_a == num_b and mode_a == mode_b:
        return 1.0
    diff = min((num_a - num_b) % 12, (num_b - num_a) % 12)
    if (diff == 1 and mode_a == mode_b) or (diff == 0 and mode_a != mode_b):
        return 0.92
    if diff == 2 and mode_a == mode_b:
        return 0.78
    return 0.40


@dataclass(frozen=True)
class PistaPuntuada:
    track: Pista
    total_score: float
    breakdown: dict[str, float]
    reason: str


class ServicioPuntuacionPistas:
    """Capa 3 de Inteligencia Musical: puntúa candidatos con fases de reunión, escalado BPM y Camelot."""

    def target_energy_for_session(self, session: Sesion) -> float:
        base_by_phase = {
            FaseFiesta.WARMUP: 0.52,
            FaseFiesta.BUILDUP: 0.70,
            FaseFiesta.PEAK: 0.88,
            FaseFiesta.COOLDOWN: 0.58,
        }
        intensity = session.context.intensity
        if intensity == NivelIntensidad.AUTOMATIC:
            return base_by_phase.get(session.party_phase, 0.70)
        if intensity == NivelIntensidad.CALM:
            return 0.36
        if intensity == NivelIntensidad.MODERATE:
            return 0.62 if session.party_phase != FaseFiesta.PEAK else 0.72
        return 0.88

    def score_candidates(
        self,
        session: Sesion,
        current_track: Optional[Pista],
        candidates: list[Pista],
        enforce_auto_duration: bool = True,
    ) -> list[PistaPuntuada]:
        played_ids = session.played_track_ids()
        queued_ids = {q.track_id for q in session.queue}
        if current_track is not None:
            played_ids.add(current_track.track_id)

        target_energy = self.target_energy_for_session(session)
        ctx_genres = {g.lower().strip() for g in session.context.genres if g.strip()}
        ctx_artists = {a.lower().strip() for a in session.context.artists if a.strip()}
        ctx_mood = session.context.mood.lower().strip()

        scored: list[PistaPuntuada] = []
        for cand in candidates:
            if not cand.is_mixable():
                continue
            if cand.track_id in played_ids or cand.track_id in queued_ids:
                continue
            if enforce_auto_duration and not cand.matches_auto_duration_filter():
                continue

            cand_moods = {m.lower() for m in cand.semantic_profile.detected_moods}
            cand_genres = {g.lower() for g in cand.semantic_profile.detected_genres}
            title_artist = f"{cand.title} {cand.artist}".lower()

            mood_score = 1.0 if (ctx_mood in cand_moods or ctx_mood in title_artist) else 0.45
            if ctx_genres:
                genre_hit = any(g in cand_genres or g in title_artist for g in ctx_genres)
                genre_score = 1.0 if genre_hit else 0.25
            else:
                genre_score = 0.70

            artist_score = 0.60
            if ctx_artists:
                if any(a in cand.artist.lower() or a in cand.title.lower() for a in ctx_artists):
                    artist_score = 1.0
            elif current_track and session.context.allow_artist_set:
                if cand.artist.lower().strip() == current_track.artist.lower().strip() and cand.artist.strip():
                    artist_score = 0.85

            if cand.acoustic_profile is not None:
                energy_diff = abs(cand.acoustic_profile.energy_score - target_energy)
                energy_score = max(0.0, 1.0 - energy_diff)
            else:
                energy_score = 0.55

            bpm_score = 0.65
            harmonic_score = 0.65
            if current_track and current_track.acoustic_profile and cand.acoustic_profile:
                bpm_a = current_track.acoustic_profile.bpm
                bpm_b = cand.acoustic_profile.bpm
                if bpm_a > 0 and bpm_b > 0:
                    ratio = min(bpm_a, bpm_b) / max(bpm_a, bpm_b)
                    ratio_ht = min(bpm_a, bpm_b * 2) / max(bpm_a, bpm_b * 2)
                    bpm_score = max(0.2, min(1.0, max(ratio, ratio_ht)))
                    if session.party_phase in (FaseFiesta.BUILDUP, FaseFiesta.PEAK) and 0 <= (bpm_b - bpm_a) <= 6.0:
                        bpm_score = min(1.0, bpm_score + 0.08)
                harmonic_score = compatibilidad_camelot(
                    current_track.acoustic_profile.camelot_key,
                    cand.acoustic_profile.camelot_key,
                )

            total = (
                0.24 * mood_score
                + 0.20 * genre_score
                + 0.14 * artist_score
                + 0.14 * energy_score
                + 0.16 * bpm_score
                + 0.12 * harmonic_score
            )
            breakdown = {
                "mood": round(mood_score, 3),
                "genre": round(genre_score, 3),
                "artist": round(artist_score, 3),
                "energy": round(energy_score, 3),
                "bpm": round(bpm_score, 3),
                "harmonic": round(harmonic_score, 3),
            }
            reason = (
                f"fase={session.party_phase.value} · score={total:.2f} "
                f"(bpm={bpm_score:.2f}, camelot={harmonic_score:.2f}, energia={energy_score:.2f})"
            )
            scored.append(PistaPuntuada(track=cand, total_score=total, breakdown=breakdown, reason=reason))

        scored.sort(key=lambda s: s.total_score, reverse=True)
        return scored


class ServicioPlanificadorTransiciones:
    """Planificador de mezclas DJ reales (downbeat, EQ Bass-Swap, HPF+Echo, Vocal Blend, Intro->Coro)."""

    MAX_BEATMATCH_BPM_DIFF_RATIO = 0.08
    MIN_RHYTHM_STABILITY = 0.62

    def plan_transition(
        self,
        from_track: Pista,
        to_track: Pista,
        intensity: NivelIntensidad,
        party_phase: FaseFiesta = FaseFiesta.BUILDUP,
        urgent: bool = False,
        current_position_seconds: float = 0.0,
    ) -> PlanTransicion:
        dur_a = max(10, from_track.duration_seconds)
        prof_a = from_track.acoustic_profile
        prof_b = to_track.acoustic_profile

        in_sec = self._choose_entry_point(prof_b, intensity, party_phase)
        internal_jump = self._plan_internal_jump(prof_b, in_sec, intensity, party_phase)

        if urgent:
            out_sec = min(float(dur_a - 4), max(current_position_seconds + 2.0, 4.0))
            return PlanTransicion(
                plan_id=uuid4(),
                from_track_id=from_track.track_id,
                to_track_id=to_track.track_id,
                strategy=EstrategiaTransicion.SHORT_CUT,
                out_point=PuntoTransicion(position_seconds=round(out_sec, 2), bar_index=0, confidence=0.88),
                in_point=PuntoTransicion(position_seconds=round(in_sec, 2), bar_index=0, confidence=0.88),
                tempo_adjust_ratio=1.0,
                target_duration_seconds=4,
                reason="Solicitud urgente: corte limpio con HPF + echo-out (4 s).",
                use_bass_swap=True,
                use_hpf_sweep=True,
                use_echo_out=True,
                internal_jump=internal_jump,
            )

        if party_phase == FaseFiesta.PEAK or intensity == NivelIntensidad.HIGH:
            dynamic_ratio = 0.62
        elif party_phase == FaseFiesta.BUILDUP or intensity == NivelIntensidad.MODERATE:
            dynamic_ratio = 0.72
        else:
            dynamic_ratio = 0.82

        default_out = max(35.0, min(float(dur_a - 12), dur_a * dynamic_ratio))
        if prof_a and prof_a.cue_out_seconds > 20.0:
            out_sec = min(default_out, prof_a.cue_out_seconds)
        else:
            out_sec = default_out
        if current_position_seconds > 0 and out_sec <= current_position_seconds + 6.0:
            out_sec = min(float(dur_a - 5), current_position_seconds + 8.0)

        if prof_a and prof_b and prof_a.bpm > 40 and prof_b.bpm > 40:
            stable_both = (
                prof_a.rhythm_stability >= self.MIN_RHYTHM_STABILITY
                and prof_b.rhythm_stability >= self.MIN_RHYTHM_STABILITY
            )
            bpm_diff_ratio = abs(prof_a.bpm - prof_b.bpm) / prof_a.bpm
            harmonic = compatibilidad_camelot(prof_a.camelot_key, prof_b.camelot_key)

            grid_a = prof_a.downbeat_timestamps or prof_a.beat_timestamps
            grid_b = prof_b.downbeat_timestamps or prof_b.beat_timestamps
            aligned_out = self._snap_to_grid(out_sec, grid_a)
            aligned_in = self._snap_to_grid(in_sec, grid_b)

            if stable_both and bpm_diff_ratio <= self.MAX_BEATMATCH_BPM_DIFF_RATIO:
                ratio = round(prof_a.bpm / prof_b.bpm, 4)
                if party_phase in (FaseFiesta.PEAK, FaseFiesta.BUILDUP) and harmonic >= 0.92:
                    return PlanTransicion(
                        plan_id=uuid4(),
                        from_track_id=from_track.track_id,
                        to_track_id=to_track.track_id,
                        strategy=EstrategiaTransicion.VOCAL_BEAT_BLEND,
                        out_point=PuntoTransicion(position_seconds=round(aligned_out, 2), bar_index=0, confidence=0.95),
                        in_point=PuntoTransicion(position_seconds=round(aligned_in, 2), bar_index=0, confidence=0.95),
                        tempo_adjust_ratio=ratio,
                        target_duration_seconds=10,
                        reason=(
                            f"Blend creativo Vocal/Beat en downbeat: BPM {prof_a.bpm:.1f}->{prof_b.bpm:.1f} "
                            f"(ratio={ratio:.3f}), Camelot {prof_a.camelot_key}->{prof_b.camelot_key} "
                            "con EQ Bass-Swap."
                        ),
                        use_bass_swap=True,
                        use_hpf_sweep=False,
                        use_echo_out=False,
                        use_vocal_blend=True,
                        internal_jump=internal_jump,
                    )

                return PlanTransicion(
                    plan_id=uuid4(),
                    from_track_id=from_track.track_id,
                    to_track_id=to_track.track_id,
                    strategy=EstrategiaTransicion.BEATMATCH_EQ_SWAP,
                    out_point=PuntoTransicion(position_seconds=round(aligned_out, 2), bar_index=0, confidence=0.93),
                    in_point=PuntoTransicion(position_seconds=round(aligned_in, 2), bar_index=0, confidence=0.93),
                    tempo_adjust_ratio=ratio,
                    target_duration_seconds=8,
                    reason=(
                        f"Beatmatch en downbeat + EQ Bass-Swap: BPM {prof_a.bpm:.1f}->{prof_b.bpm:.1f} "
                        f"(ratio={ratio:.3f}), Camelot {prof_a.camelot_key or '?'}->{prof_b.camelot_key or '?'}."
                    ),
                    use_bass_swap=True,
                    use_hpf_sweep=False,
                    use_echo_out=False,
                    internal_jump=internal_jump,
                )

            if stable_both and bpm_diff_ratio <= 0.25:
                return PlanTransicion(
                    plan_id=uuid4(),
                    from_track_id=from_track.track_id,
                    to_track_id=to_track.track_id,
                    strategy=EstrategiaTransicion.FILTER_ECHO_DROP,
                    out_point=PuntoTransicion(position_seconds=round(aligned_out, 2), bar_index=0, confidence=0.84),
                    in_point=PuntoTransicion(position_seconds=round(aligned_in, 2), bar_index=0, confidence=0.84),
                    tempo_adjust_ratio=1.0,
                    target_duration_seconds=6,
                    reason=(
                        f"Cambio de ritmo/género ({prof_a.bpm:.1f}->{prof_b.bpm:.1f} BPM): "
                        "barrido HPF + Echo-out y entrada directa al coro/drop."
                    ),
                    use_bass_swap=True,
                    use_hpf_sweep=True,
                    use_echo_out=True,
                    internal_jump=internal_jump,
                )

        return PlanTransicion(
            plan_id=uuid4(),
            from_track_id=from_track.track_id,
            to_track_id=to_track.track_id,
            strategy=EstrategiaTransicion.SAFE_FALLBACK,
            out_point=PuntoTransicion(position_seconds=round(out_sec, 2), bar_index=0, confidence=0.72),
            in_point=PuntoTransicion(position_seconds=round(in_sec, 2), bar_index=0, confidence=0.72),
            tempo_adjust_ratio=1.0,
            target_duration_seconds=5,
            reason="Ritmo irregular o salto amplio: transición segura con fade suave y echo ligero (5 s).",
            use_bass_swap=False,
            use_hpf_sweep=False,
            use_echo_out=True,
        )

    @staticmethod
    def _choose_entry_point(
        prof_b: Optional[object],
        intensity: NivelIntensidad,
        party_phase: FaseFiesta,
    ) -> float:
        if prof_b is None:
            return 0.0
        cue_in = float(getattr(prof_b, "cue_in_seconds", 0.0) or 0.0)
        drop_sec = float(getattr(prof_b, "drop_seconds", 0.0) or 0.0)
        if (party_phase == FaseFiesta.PEAK or intensity == NivelIntensidad.HIGH) and drop_sec > cue_in + 14.0:
            return max(cue_in, drop_sec - 6.0)
        return cue_in

    @staticmethod
    def _plan_internal_jump(
        prof_b: Optional[object],
        entry_sec: float,
        intensity: NivelIntensidad,
        party_phase: FaseFiesta,
    ) -> Optional[SaltoInterno]:
        """RF-041: edición interna temporal intro -> coro sin alterar archivo original."""
        if prof_b is None:
            return None
        if party_phase != FaseFiesta.PEAK and intensity != NivelIntensidad.HIGH:
            return None
        sections = getattr(prof_b, "sections", ()) or ()
        chorus = next((s for s in sections if s.label == "chorus_drop" and s.start_seconds > entry_sec + 22.0), None)
        if chorus is not None:
            grid = tuple(getattr(prof_b, "downbeat_timestamps", ()) or getattr(prof_b, "beat_timestamps", ()) or ())
            inicio_salto = entry_sec + 16.0
            candidatos_inicio = [tiempo for tiempo in grid if inicio_salto <= tiempo < chorus.start_seconds]
            if candidatos_inicio:
                inicio_salto = candidatos_inicio[0]
            candidatos_coro = [tiempo for tiempo in grid if abs(tiempo - chorus.start_seconds) <= 0.75]
            inicio_coro = min(candidatos_coro, key=lambda tiempo: abs(tiempo - chorus.start_seconds)) if candidatos_coro else chorus.start_seconds
            if inicio_coro <= inicio_salto:
                return None
            return SaltoInterno(
                from_seconds=round(inicio_salto, 2),
                to_seconds=round(inicio_coro, 2),
                reason="Edición interna al downbeat (RF-041): enlace temporal hacia el coro/drop.",
            )
        return None

    def planificar_loop_roll(
        self,
        pista: Pista,
        posicion_actual: float,
        fase: FaseFiesta,
        punto_salida: float,
    ) -> Optional[PlanLoopRoll]:
        if fase != FaseFiesta.BUILDUP or pista.acoustic_profile is None:
            return None
        perfil = pista.acoustic_profile
        if perfil.bpm < 60.0 or perfil.bpm > 200.0 or perfil.rhythm_stability < self.MIN_RHYTHM_STABILITY:
            return None
        siguiente_drop = next(
            (
                seccion.start_seconds
                for seccion in perfil.sections
                if seccion.label == "chorus_drop"
                and posicion_actual + 5.0 < seccion.start_seconds <= posicion_actual + 35.0
            ),
            None,
        )
        if siguiente_drop is None or siguiente_drop > punto_salida:
            return None
        duracion_compas = 240.0 / perfil.bpm
        inicio = siguiente_drop - duracion_compas
        if inicio <= posicion_actual + 1.0:
            return None
        return PlanLoopRoll(
            inicio_segundos=round(inicio, 3),
            fin_segundos=round(siguiente_drop, 3),
            repeticiones=2,
        )

    @staticmethod
    def _snap_to_grid(target: float, grid: tuple[float, ...]) -> float:
        if not grid:
            return target
        return min(grid, key=lambda b: abs(b - target))
