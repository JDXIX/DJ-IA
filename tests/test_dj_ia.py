"""Suite de pruebas automatizadas de DJ IA (Etapa 4: Pruebas completas de producción).
Verifica cumplimiento estricto de requisitos.md v1.2 y diseno.md:
- Pureza inviolable de backend/domain/ (cero imports de frameworks ni infraestructura).
- Reglas RN-01..RN-16 (sets de mismo artista permitidos, filtros <45s/>10min solo en auto, confirmación manual).
- Rueda de Camelot (RF-027), fases de la fiesta (WARMUP -> BUILDUP -> PEAK -> COOLDOWN) y escalado de BPM.
- ServicioPlanificadorTransiciones (VOCAL_BEAT_BLEND, BEATMATCH_EQ_SWAP, FILTER_ECHO_DROP, SAFE_FALLBACK, intro->coro RF-041).
- Motor DSP real (EQ 3 bandas Bass-Swap, HPF sweep, Echo-Out, Vocal Blend, internal jump) sin NaN/clipping/silencios.
- RepositorioSQLite ACID, migraciones seguras, favoritos (RF-011), historial (RF-056) y caché LRU (RF-058).
- API REST + WebSocket end-to-end.
"""
from __future__ import annotations

import ast
import pathlib
import threading
from uuid import UUID, uuid4

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from backend.domain.entidades import Sesion, EventoSesion, Pista, PlanTransicion
from backend.domain.servicios import (
    PistaPuntuada,
    ServicioPuntuacionPistas,
    ServicioPlanificadorTransiciones,
    compatibilidad_camelot,
)
from backend.domain.objetos_valor import (
    PerfilAcustico,
    EstadoDisponibilidad,
    RitmoCambio,
    NivelIntensidad,
    ContextoMusical,
    RitmoCambio,
    FaseFiesta,
    OrigenElementoCola,
    PerfilSemantico,
    PlanLoopRoll,
    PuntoTransicion,
    SaltoInterno,
    EstadoSesion,
    SeccionPista,
    TipoFuentePista,
    EstrategiaTransicion,
)
from backend.infrastructure.adaptador_analizador_audio import AdaptadorAnalizadorAudio
from backend.infrastructure.adaptador_motor_audio import AdaptadorMotorAudio, SAMPLE_RATE
from backend.infrastructure.adaptador_gestor_cache import AdaptadorGestorCache
from backend.application.casos_uso import OrquestadorSesionDJ
from backend.infrastructure.repositorio_sqlite import RepositorioSQLite
from backend.main import create_app


def _make_club_wav(path: pathlib.Path, freq: float = 220.0, duration_s: float = 10.0, amp: float = 0.25) -> str:
    t = np.linspace(0.0, duration_s, int(SAMPLE_RATE * duration_s), endpoint=False, dtype=np.float32)
    kick = 0.5 * np.sin(2 * np.pi * 65.0 * t) * (np.sin(2 * np.pi * 2.0 * t) > 0.75).astype(np.float32)
    melody = amp * np.sin(2 * np.pi * freq * t)
    wave = np.clip(kick + melody, -0.95, 0.95).astype(np.float32)
    stereo = np.stack([wave, wave], axis=1)
    sf.write(str(path), stereo, SAMPLE_RATE, subtype="PCM_16")
    return str(path)


def test_domain_layer_has_zero_external_imports():
    forbidden = {
        "fastapi", "uvicorn", "pydantic", "sqlite3", "yt_dlp",
        "librosa", "scipy", "numpy", "pyloudnorm", "sounddevice", "soundfile", "httpx",
    }
    domain_dir = pathlib.Path(__file__).resolve().parent.parent / "backend" / "domain"
    for py_file in domain_dir.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert alias.name.split(".")[0] not in forbidden, f"{py_file.name} importa {alias.name}"
            elif isinstance(node, ast.ImportFrom) and node.module:
                assert node.module.split(".")[0] not in forbidden, f"{py_file.name} importa {node.module}"


def test_camelot_and_party_phase_progression():
    assert compatibilidad_camelot("8A", "8A") == 1.0
    assert compatibilidad_camelot("8A", "9A") == 0.92
    assert compatibilidad_camelot("8A", "8B") == 0.92
    assert compatibilidad_camelot("8A", "2A") == 0.40

    ctx = ContextoMusical("Fiesta", "Energético", NivelIntensidad.AUTOMATIC, ("Dancehall",), ("Jombriel",))
    session = Sesion(uuid4(), EstadoSesion.ACTIVE, ctx)
    assert session.party_phase == FaseFiesta.WARMUP

    for _ in range(4):
        session.record_event(EventoSesion(uuid4(), "PLAYED", uuid4()))
    session.advance_phase_if_auto()
    assert session.party_phase == FaseFiesta.BUILDUP

    for _ in range(4):
        session.record_event(EventoSesion(uuid4(), "PLAYED", uuid4()))
    session.advance_phase_if_auto()
    assert session.party_phase == FaseFiesta.PEAK

    session.establecer_fase_fiesta(FaseFiesta.COOLDOWN, locked=True)
    session.advance_phase_if_auto()
    assert session.party_phase == FaseFiesta.COOLDOWN  # Bloqueada por usuario


def test_fases_automaticas_se_adaptan_a_calma_y_alta_energia():
    def crear_sesion(evento: str, ambiente: str) -> Sesion:
        contexto = ContextoMusical(evento, ambiente, NivelIntensidad.AUTOMATIC)
        return Sesion(uuid4(), EstadoSesion.ACTIVE, contexto)

    sesion_calma = crear_sesion("Trabajo en casa", "Tranquilo")
    for _ in range(13):
        sesion_calma.record_event(EventoSesion(uuid4(), "PLAYED", uuid4()))
        sesion_calma.advance_phase_if_auto()
    assert sesion_calma.party_phase == FaseFiesta.COOLDOWN
    assert all(
        evento.details != "auto_phase=PEAK"
        for evento in sesion_calma.events
        if evento.action_type == "PHASE_CHANGED"
    )

    sesion_activa = crear_sesion("Entrenar", "Energético")
    for _ in range(6):
        sesion_activa.record_event(EventoSesion(uuid4(), "PLAYED", uuid4()))
        sesion_activa.advance_phase_if_auto()
    assert sesion_activa.party_phase == FaseFiesta.PEAK

    sesion_sentimental = crear_sesion("Fiesta", "Despecho")
    sesion_sentimental.party_phase = FaseFiesta.PEAK
    assert ServicioPuntuacionPistas().target_energy_for_session(sesion_sentimental) == pytest.approx(0.78)


def test_puntuacion_bpm_sigue_fase_y_familia_de_genero():
    servicio = ServicioPuntuacionPistas()
    pista_actual = Pista(
        uuid4(),
        TipoFuentePista.LOCAL_FILE,
        "actual.wav",
        "Tema actual",
        "Artista",
        180,
        EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(100.0, 0.95, 0.62),
        semantic_profile=PerfilSemantico(("Dancehall",), ()),
    )
    candidatas = [
        Pista(
            uuid4(),
            TipoFuentePista.LOCAL_FILE,
            f"{bpm}.wav",
            f"Tema {bpm}",
            "Artista distinto",
            180,
            EstadoDisponibilidad.MIXABLE,
            acoustic_profile=PerfilAcustico(float(bpm), 0.95, 0.62),
            semantic_profile=PerfilSemantico(("Dancehall",), ()),
        )
        for bpm in (96, 100, 104)
    ]

    sesion = Sesion(
        uuid4(),
        EstadoSesion.ACTIVE,
        ContextoMusical("Fiesta", "Energetico", NivelIntensidad.MODERATE, ("Dancehall",)),
        party_phase=FaseFiesta.BUILDUP,
    )
    subida = servicio.score_candidates(sesion, pista_actual, candidatas)
    assert subida[0].track.acoustic_profile.bpm == 104.0

    sesion.party_phase = FaseFiesta.COOLDOWN
    respiro = servicio.score_candidates(sesion, pista_actual, candidatas)
    assert respiro[0].track.acoustic_profile.bpm == 96.0


def test_cambio_gradual_limita_paso_y_se_limpia_al_alcanzar_objetivo():
    servicio = ServicioPuntuacionPistas()
    pista_actual = Pista(
        uuid4(),
        TipoFuentePista.LOCAL_FILE,
        "actual.wav",
        "Tema actual",
        "Artista",
        180,
        EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(100.0, 0.9, 0.30),
    )
    sesion = Sesion(
        uuid4(),
        EstadoSesion.ACTIVE,
        ContextoMusical("Reunión", "Alegre", NivelIntensidad.MODERATE),
        party_phase=FaseFiesta.BUILDUP,
        pending_pace=RitmoCambio.GRADUAL,
    )

    assert servicio.target_energy_for_session(sesion, pista_actual=pista_actual) == pytest.approx(0.38)
    sesion.pending_pace = RitmoCambio.AS_SOON_AS_POSSIBLE
    assert servicio.target_energy_for_session(sesion, pista_actual=pista_actual) == pytest.approx(0.62)

    orquestador = OrquestadorSesionDJ.__new__(OrquestadorSesionDJ)
    orquestador._scoring = servicio
    sesion.pending_pace = RitmoCambio.GRADUAL
    pista_objetivo = Pista(
        uuid4(),
        TipoFuentePista.LOCAL_FILE,
        "objetivo.wav",
        "Tema objetivo",
        "Artista",
        180,
        EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(104.0, 0.9, 0.66),
    )
    orquestador._finalizar_cambio_gradual(sesion, pista_objetivo)
    assert sesion.pending_pace is None
    sesion.pending_pace = RitmoCambio.AS_SOON_AS_POSSIBLE
    orquestador._finalizar_cambio_gradual(sesion, None)
    assert sesion.pending_pace is None


def test_omisiones_reducen_gradualmente_peso_de_genero_y_artista():
    servicio = ServicioPuntuacionPistas()
    sesion = Sesion(
        uuid4(),
        EstadoSesion.ACTIVE,
        ContextoMusical(
            "Fiesta",
            "Energetico",
            NivelIntensidad.AUTOMATIC,
            ("Regueton",),
            ("Artista omitido",),
        ),
    )
    omitida = Pista(
        uuid4(),
        TipoFuentePista.LOCAL_FILE,
        "omitida.wav",
        "Tema omitido",
        "Artista omitido",
        180,
        EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(100.0, 0.9, 0.25),
        semantic_profile=PerfilSemantico(("Regueton",), ("energetico",)),
    )
    candidata = Pista(
        uuid4(),
        TipoFuentePista.LOCAL_FILE,
        "candidata.wav",
        "Tema candidato",
        "Artista omitido",
        180,
        EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(100.0, 0.9, 0.7),
        semantic_profile=PerfilSemantico(("Regueton",), ("energetico",)),
    )

    sin_omisiones = servicio.score_candidates(sesion, None, [candidata])[0]
    una_omision = servicio.score_candidates(sesion, None, [candidata], pistas_omitidas=[omitida])[0]
    dos_omisiones = servicio.score_candidates(
        sesion, None, [candidata], pistas_omitidas=[omitida, omitida]
    )[0]

    assert una_omision.breakdown["genre"] < sin_omisiones.breakdown["genre"]
    assert dos_omisiones.breakdown["genre"] < una_omision.breakdown["genre"]
    assert una_omision.breakdown["artist"] < sin_omisiones.breakdown["artist"]
    assert dos_omisiones.breakdown["artist"] < una_omision.breakdown["artist"]


def test_sugerencias_personalizadas_consideran_evento_e_intensidad():
    analizador = AdaptadorAnalizadorAudio()
    desayuno = analizador.suggest_preferences("Desayuno de domingo", "Alegre", "AUTOMATIC")
    entrenamiento = analizador.suggest_preferences("Entrenar fuerza", "Alegre", "HIGH")

    assert desayuno["intensity"] == "AUTOMATIC"
    assert "Acústico Latino" in desayuno["genres"]
    assert "Lo-Fi / Chill" in desayuno["genres"]
    assert "Dancehall" in entrenamiento["genres"]
    assert "Jombriel" in entrenamiento["artists"]


def test_busquedas_automaticas_incluyen_fase_y_eliminan_consultas_repetidas():
    sesion = Sesion(
        uuid4(),
        EstadoSesion.ACTIVE,
        ContextoMusical(
            "Reunión de amigos",
            "Alegre",
            NivelIntensidad.AUTOMATIC,
            ("Salsa", "Salsa"),
            ("Grupo Niche", "Grupo Niche"),
        ),
        party_phase=FaseFiesta.BUILDUP,
    )

    consultas = OrquestadorSesionDJ._build_discovery_queries(sesion)

    assert len(consultas) == 2
    assert all("subida gradual" in consulta for consulta in consultas)
    assert all("Reunión de amigos" in consulta for consulta in consultas)
    assert any("Grupo Niche" in consulta for consulta in consultas)


def test_omisiones_recientes_se_reinician_al_cambiar_contexto():
    pista_antigua = Pista(
        uuid4(), TipoFuentePista.LOCAL_FILE, "antigua.wav", "Antigua", "Artista", 180,
        EstadoDisponibilidad.MIXABLE,
    )
    pista_omitida = Pista(
        uuid4(), TipoFuentePista.LOCAL_FILE, "omitida.wav", "Omitida", "Artista", 180,
        EstadoDisponibilidad.MIXABLE,
    )
    indice_pistas = {pista.track_id: pista for pista in (pista_antigua, pista_omitida)}

    class _RepositorioPistas:
        def get_by_id(self, identificador: UUID) -> Pista | None:
            return indice_pistas.get(identificador)

    orquestador = OrquestadorSesionDJ.__new__(OrquestadorSesionDJ)
    orquestador._track_repo = _RepositorioPistas()
    sesion = Sesion(
        uuid4(),
        EstadoSesion.ACTIVE,
        ContextoMusical("Fiesta", "Alegre", NivelIntensidad.AUTOMATIC),
        events=[
            EventoSesion(uuid4(), "SKIPPED", pista_antigua.track_id),
            EventoSesion(uuid4(), "CONTEXT_CHANGED"),
            EventoSesion(uuid4(), "SKIPPED", pista_omitida.track_id),
        ],
    )

    recientes = orquestador._obtener_pistas_omitidas_recientes(sesion)

    assert [pista.track_id for pista in recientes] == [pista_omitida.track_id]


def test_descubrimiento_automatico_elimina_pistas_repetidas_entre_busquedas():
    pista = Pista(
        uuid4(),
        TipoFuentePista.YOUTUBE,
        "video-unico",
        "Cancion de salsa",
        "Artista",
        180,
        EstadoDisponibilidad.MIXABLE,
    )

    class _FuenteMusical:
        def __init__(self) -> None:
            self.consultas: list[str] = []

        def search(self, consulta: str, max_results: int = 6) -> list[Pista]:
            self.consultas.append(consulta)
            return [pista]

    class _RepositorioPistas:
        def __init__(self) -> None:
            self.por_origen: dict[tuple[str, str], Pista] = {}

        def get_by_external(self, origen: str, identificador: str) -> Pista | None:
            return self.por_origen.get((origen, identificador))

        def get_by_id(self, identificador: UUID) -> Pista | None:
            return None

        def save(self, pista_guardada: Pista) -> None:
            self.por_origen[(pista_guardada.source_type.value, pista_guardada.external_id)] = pista_guardada

    class _AnalizadorFalso:
        def classify_semantics(self, titulo: str, artista: str, query_hint: str = "") -> PerfilSemantico:
            return PerfilSemantico(("Salsa",), ("alegre",))

    class _PuntuacionContada:
        def __init__(self) -> None:
            self.cantidad_candidatas = 0

        def score_candidates(
            self,
            session: Sesion,
            current_track: Pista | None,
            candidates: list[Pista],
            enforce_auto_duration: bool = True,
            pistas_omitidas: list[Pista] | None = None,
        ) -> list[PistaPuntuada]:
            self.cantidad_candidatas = len(candidates)
            return ServicioPuntuacionPistas().score_candidates(
                session,
                current_track,
                candidates,
                enforce_auto_duration,
                pistas_omitidas,
            )

    orquestador = OrquestadorSesionDJ.__new__(OrquestadorSesionDJ)
    orquestador._session = None
    orquestador._connectivity = type("_Conexion", (), {"esta_en_linea": lambda _self: True})()
    orquestador._youtube_source = _FuenteMusical()
    orquestador._track_repo = _RepositorioPistas()
    orquestador._analyzer = _AnalizadorFalso()
    orquestador._scoring = _PuntuacionContada()
    sesion = Sesion(
        uuid4(),
        EstadoSesion.ACTIVE,
        ContextoMusical(
            "Reunión",
            "Alegre",
            NivelIntensidad.AUTOMATIC,
            ("Salsa",),
            ("Artista",),
        ),
    )

    seleccionada = orquestador._discover_best_candidate(sesion, None)

    assert seleccionada is not None
    assert seleccionada.track_id == pista.track_id
    assert len(orquestador._youtube_source.consultas) == 2
    assert orquestador._scoring.cantidad_candidatas == 1


def test_rules_multidimensional_context_artist_sets_and_duration_filter():
    ctx = ContextoMusical("Fiesta", "Despecho", NivelIntensidad.HIGH, ("Vallenato Romántico",), ("Marqués",), True)
    session = Sesion(uuid4(), EstadoSesion.ACTIVE, ctx)

    t_current = Pista(
        uuid4(), TipoFuentePista.YOUTUBE, "m1", "Marqués - Tema 1", "Marqués", 210,
        EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(bpm=102.0, rhythm_stability=0.9, energy_score=0.7, camelot_key="8A"),
        semantic_profile=PerfilSemantico(("Vallenato Romántico",), ("despecho",)),
    )
    t_same_artist = Pista(
        uuid4(), TipoFuentePista.YOUTUBE, "m2", "Marqués - Tema 2", "Marqués", 225,
        EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(bpm=104.0, rhythm_stability=0.91, energy_score=0.75, camelot_key="9A"),
        semantic_profile=PerfilSemantico(("Vallenato Romántico",), ("despecho",)),
    )
    t_short = Pista(uuid4(), TipoFuentePista.YOUTUBE, "s1", "Short", "Marqués", 20, EstadoDisponibilidad.MIXABLE)
    t_mix = Pista(uuid4(), TipoFuentePista.YOUTUBE, "x1", "Mix 1h", "Marqués", 3600, EstadoDisponibilidad.MIXABLE)

    ranked = ServicioPuntuacionPistas().score_candidates(session, t_current, [t_current, t_same_artist, t_short, t_mix], True)
    assert len(ranked) == 1
    assert ranked[0].track.track_id == t_same_artist.track_id


def test_transition_planner_all_dj_strategies():
    planner = ServicioPlanificadorTransiciones()
    sections_b = (
        SeccionPista("intro", 0.0, 20.0, 0.3),
        SeccionPista("verse", 20.0, 48.0, 0.55),
        SeccionPista("chorus_drop", 48.0, 80.0, 0.95),
    )

    t_a = Pista(
        uuid4(), TipoFuentePista.YOUTUBE, "a", "Jombriel A", "Jombriel", 200, EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(bpm=95.0, rhythm_stability=0.95, energy_score=0.82, camelot_key="8A"),
    )
    # 1. VOCAL_BEAT_BLEND (BPM cercano + Camelot adyacente en PEAK)
    t_blend = Pista(
        uuid4(), TipoFuentePista.YOUTUBE, "b", "Lalocura B", "Lalocura", 195, EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(
            bpm=97.0, rhythm_stability=0.93, energy_score=0.88, camelot_key="9A",
            sections=sections_b, drop_seconds=48.0,
        ),
    )
    p_blend = planner.plan_transition(t_a, t_blend, NivelIntensidad.HIGH, party_phase=FaseFiesta.PEAK)
    assert p_blend.strategy == EstrategiaTransicion.VOCAL_BEAT_BLEND
    assert p_blend.use_bass_swap is True and p_blend.use_vocal_blend is True
    assert p_blend.in_point.position_seconds >= 40.0  # Entra cerca del drop/coro en PEAK

    # 2. BEATMATCH_EQ_SWAP (BPM cercano + Camelot no adyacente)
    t_eq = Pista(
        uuid4(), TipoFuentePista.YOUTUBE, "e", "Tema EQ", "Artista", 195, EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(bpm=98.0, rhythm_stability=0.92, energy_score=0.80, camelot_key="2A"),
    )
    p_eq = planner.plan_transition(t_a, t_eq, NivelIntensidad.MODERATE, party_phase=FaseFiesta.WARMUP)
    assert p_eq.strategy == EstrategiaTransicion.BEATMATCH_EQ_SWAP
    assert p_eq.use_bass_swap is True

    # 3. FILTER_ECHO_DROP (salto moderado de BPM / cambio de género)
    t_jump = Pista(
        uuid4(), TipoFuentePista.YOUTUBE, "j", "Salsa", "Niche", 210, EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(bpm=112.0, rhythm_stability=0.90, energy_score=0.85, camelot_key="4B"),
    )
    p_hpf = planner.plan_transition(t_a, t_jump, NivelIntensidad.HIGH, party_phase=FaseFiesta.PEAK)
    assert p_hpf.strategy == EstrategiaTransicion.FILTER_ECHO_DROP
    assert p_hpf.use_hpf_sweep is True and p_hpf.use_echo_out is True

    # 4. SAFE_FALLBACK (cántico irregular)
    t_chant = Pista(
        uuid4(), TipoFuentePista.YOUTUBE, "c", "Muerte Blanca LDU", "LDU", 90, EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(bpm=134.0, rhythm_stability=0.30, energy_score=0.92),
    )
    p_safe = planner.plan_transition(t_a, t_chant, NivelIntensidad.HIGH, party_phase=FaseFiesta.PEAK)
    assert p_safe.strategy == EstrategiaTransicion.SAFE_FALLBACK


def test_planificador_loop_roll_y_corte_al_downbeat():
    planner = ServicioPlanificadorTransiciones()
    pista = Pista(
        uuid4(),
        TipoFuentePista.LOCAL_FILE,
        "pista.wav",
        "Tema de prueba",
        "Artista",
        180,
        EstadoDisponibilidad.MIXABLE,
        acoustic_profile=PerfilAcustico(
            bpm=120.0,
            rhythm_stability=0.9,
            energy_score=0.8,
            beat_timestamps=tuple(float(seg) for seg in range(0, 61)),
            downbeat_timestamps=tuple(float(seg) for seg in range(0, 61, 2)),
            sections=(SeccionPista("chorus_drop", 24.0, 48.0, 0.95),),
        ),
    )

    loop = planner.planificar_loop_roll(pista, 4.0, FaseFiesta.BUILDUP, 60.0)
    assert loop is not None
    assert (loop.inicio_segundos, loop.fin_segundos, loop.repeticiones) == (22.0, 24.0, 2)
    assert planner.planificar_loop_roll(pista, 4.0, FaseFiesta.PEAK, 60.0) is None
    assert planner.planificar_loop_roll(pista, 4.0, FaseFiesta.BUILDUP, 23.0) is None

    perfil_salto = PerfilAcustico(
        bpm=120.0,
        rhythm_stability=0.9,
        energy_score=0.8,
        beat_timestamps=tuple(float(seg) for seg in range(0, 61)),
        downbeat_timestamps=tuple(float(seg) for seg in range(0, 61, 2)),
        sections=(SeccionPista("chorus_drop", 40.0, 58.0, 0.95),),
    )
    salto = planner._plan_internal_jump(
        perfil_salto,
        entry_sec=10.0,
        intensity=NivelIntensidad.HIGH,
        party_phase=FaseFiesta.PEAK,
    )
    assert salto is not None
    assert salto.from_seconds == 26.0
    assert salto.to_seconds == 40.0


def test_dsp_engine_bass_swap_hpf_echo_and_vocal_blend(tmp_path: pathlib.Path):
    wav_a = _make_club_wav(tmp_path / "a.wav", freq=220.0, duration_s=10.0, amp=0.18)
    wav_b = _make_club_wav(tmp_path / "b.wav", freq=330.0, duration_s=10.0, amp=0.30)

    analyzer = AdaptadorAnalizadorAudio()
    ac_a, loud_a = analyzer.analyze_audio(wav_a)
    ac_b, loud_b = analyzer.analyze_audio(wav_b)
    assert ac_a.camelot_key != ""
    assert len(ac_a.sections) >= 1

    engine = AdaptadorMotorAudio(headless=True)
    id_a, id_b = uuid4(), uuid4()
    engine.iniciar_pista("A", wav_a, id_a, gain_db=loud_a.gain_adjustment_db)

    planner = ServicioPlanificadorTransiciones()
    t_a = Pista(id_a, TipoFuentePista.LOCAL_FILE, wav_a, "A", "Art", 10, EstadoDisponibilidad.MIXABLE, acoustic_profile=ac_a)
    t_b = Pista(id_b, TipoFuentePista.LOCAL_FILE, wav_b, "B", "Art", 10, EstadoDisponibilidad.MIXABLE, acoustic_profile=ac_b)
    plan = planner.plan_transition(t_a, t_b, NivelIntensidad.HIGH, party_phase=FaseFiesta.PEAK, urgent=False)
    # Forzar flags DSP completos para cubrir EQ Bass-Swap + HPF + Echo-out + Vocal Blend en renderizar_bloque
    plan.use_bass_swap = True
    plan.use_hpf_sweep = True
    plan.use_echo_out = True
    plan.use_vocal_blend = True

    engine.precargar_siguiente("B", wav_b, id_b, gain_db=loud_b.gain_adjustment_db, plan=plan)
    assert engine.activar_transicion_inmediata(duration_seconds=1.2) is True

    blocks = [engine.renderizar_bloque(2048) for _ in range(32)]
    full = np.vstack(blocks)
    assert np.all(np.isfinite(full))
    assert float(np.max(np.abs(full))) <= 1.0
    assert float(np.sqrt(np.mean(full**2))) > 0.05
    assert engine.obtener_estado_reproduccion()["active_deck"] == "B"


def test_mesa_dj_controles_y_seek_con_limites(tmp_path: pathlib.Path):
    ruta_audio = _make_club_wav(tmp_path / "mesa.wav", duration_s=4.0)
    motor = AdaptadorMotorAudio(headless=True)
    motor.iniciar_pista("A", ruta_audio, uuid4(), gain_db=0.0)

    motor.establecer_controles_mesa({
        "crossfader": 1.5,
        "bajos_db": 14.0,
        "medios_db": -14.0,
        "filtro": "pasa_bajos",
        "corte_hz": 800.0,
        "eco": 0.4,
        "reverb": 0.2,
    })
    controles = motor.obtener_estado_reproduccion()["mixer_controls"]
    assert controles["crossfader"] == 1.0
    assert controles["bajos_db"] == 12.0
    assert controles["medios_db"] == -12.0
    assert controles["filtro"] == "pasa_bajos"
    assert controles["eco"] == 0.4
    assert controles["reverb"] == 0.2

    # Ajustar EQ o FX sin enviar crossfader debe preservar el crossfader actual
    motor.establecer_controles_mesa({"bajos_db": 3.0})
    controles_actualizados = motor.obtener_estado_reproduccion()["mixer_controls"]
    assert controles_actualizados["bajos_db"] == 3.0
    assert controles_actualizados["crossfader"] == 1.0

    assert motor.buscar_posicion(-3.0) == 0.0
    assert motor.buscar_posicion(20.0) == pytest.approx(4.0, abs=1 / SAMPLE_RATE)


def test_motor_loop_roll_y_pads_generados_sin_cortes(tmp_path: pathlib.Path):
    ruta_audio = _make_club_wav(tmp_path / "loop.wav", duration_s=8.0)
    motor = AdaptadorMotorAudio(headless=True)
    motor.iniciar_pista("A", ruta_audio, uuid4(), gain_db=0.0)
    motor.establecer_controles_mesa({"bpm": 240.0})
    assert all(np.all(np.isfinite(pad)) and np.any(pad) for pad in motor._pads.values())

    with pytest.raises(ValueError, match="loop-roll"):
        motor.disparar_loop_roll(3, 2)
    motor.disparar_loop_roll(1, 2)
    assert motor.obtener_estado_reproduccion()["loop_roll_active"] is True
    bloque = motor.renderizar_bloque(int(1.1 * SAMPLE_RATE))
    assert np.all(np.isfinite(bloque))
    assert motor.obtener_estado_reproduccion()["loop_roll_remaining"] == 1

    motor.disparar_pad("impacto")
    assert motor.obtener_estado_reproduccion()["pad_active"] is True
    audio_pad = motor.renderizar_bloque(512)
    assert np.all(np.isfinite(audio_pad))
    assert float(np.max(np.abs(audio_pad))) > 0.0
    motor.renderizar_bloque(SAMPLE_RATE)
    assert motor.obtener_estado_reproduccion()["pad_active"] is False
    with pytest.raises(ValueError, match="desconocido"):
        motor.disparar_pad("alarma")

    motor_automatico = AdaptadorMotorAudio(headless=True)
    motor_automatico.iniciar_pista("A", ruta_audio, uuid4(), gain_db=0.0)
    plan = PlanTransicion(
        plan_id=uuid4(),
        from_track_id=uuid4(),
        to_track_id=uuid4(),
        strategy=EstrategiaTransicion.SAFE_FALLBACK,
        out_point=PuntoTransicion(6.0, 0, 1.0),
        in_point=PuntoTransicion(0.0, 0, 1.0),
        tempo_adjust_ratio=1.0,
        target_duration_seconds=6,
        reason="Prueba de loop-roll automatico.",
        loop_roll=PlanLoopRoll(2.0, 3.0, 2),
    )
    motor_automatico.precargar_siguiente("B", ruta_audio, uuid4(), 0.0, plan)
    estado = motor_automatico.obtener_estado_reproduccion()
    assert estado["loop_roll_active"] is True
    assert estado["loop_roll_remaining"] == 2


def test_corte_interno_aplica_fundido_en_downbeat(tmp_path: pathlib.Path):
    ruta_audio = _make_club_wav(tmp_path / "corte.wav", duration_s=8.0)
    motor = AdaptadorMotorAudio(headless=True)
    deck = motor._load_pcm_buffer(ruta_audio, uuid4(), gain_db=0.0, cue_in=0.0)
    deck.position = SAMPLE_RATE
    deck.internal_jump = SaltoInterno(1.0, 5.0, "Coro")

    bloque = motor._read_deck_frames_with_jump(deck, 4096)
    assert bloque.shape == (4096, 2)
    assert np.all(np.isfinite(bloque))
    assert deck.jump_done is True
    assert deck.position == 5 * SAMPLE_RATE + 4096


def test_separacion_hpss_y_demucs_opcional(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path):
    ruta_audio = _make_club_wav(tmp_path / "capas.wav", duration_s=4.0)
    analizador = AdaptadorAnalizadorAudio()
    rutas = analizador.separar_stems(ruta_audio, str(tmp_path))

    assert set(rutas) == {"armonica", "percusiva"}
    for ruta in rutas.values():
        audio, frecuencia = sf.read(ruta, dtype="float32")
        assert frecuencia == SAMPLE_RATE
        assert audio.shape == (4 * SAMPLE_RATE, 2)
        assert np.all(np.isfinite(audio))
        assert float(np.max(np.abs(audio))) > 0.0

    monkeypatch.setattr(
        "backend.infrastructure.adaptador_analizador_audio.importlib.util.find_spec",
        lambda nombre: None,
    )
    with pytest.raises(RuntimeError, match="Demucs es opcional"):
        analizador.separar_stems(ruta_audio, str(tmp_path), usar_demucs=True)
    carpeta_anterior = pathlib.Path(rutas["armonica"]).parent
    assert carpeta_anterior.is_dir()
    assert len(list(tmp_path.glob("stems_*"))) == 1

    def separar_hpss_fallido(_ruta_audio: str, _carpeta_salida: pathlib.Path) -> dict[str, str]:
        raise RuntimeError("Fallo de separacion simulado.")

    monkeypatch.setattr(analizador, "_separar_con_hpss", separar_hpss_fallido)
    with pytest.raises(RuntimeError, match="Fallo de separacion simulado"):
        analizador.separar_stems(ruta_audio, str(tmp_path))
    assert carpeta_anterior.is_dir()
    assert len(list(tmp_path.glob("stems_*"))) == 1

    def separar_hpss_falso(_ruta_audio: str, carpeta_salida: pathlib.Path) -> dict[str, str]:
        ruta = carpeta_salida / "armonica.wav"
        ruta.write_bytes(b"audio")
        return {"armonica": str(ruta)}

    monkeypatch.setattr(analizador, "_separar_con_hpss", separar_hpss_falso)
    rutas_nuevas = analizador.separar_stems(ruta_audio, str(tmp_path))

    assert not carpeta_anterior.exists()
    assert pathlib.Path(rutas_nuevas["armonica"]).is_file()
    assert len(list(tmp_path.glob("stems_*"))) == 1
    analizador.limpiar_separacion_actual()
    assert list(tmp_path.glob("stems_*")) == []


def test_sqlite_presets_history_and_cache_lru(tmp_path: pathlib.Path):
    db_path = str(tmp_path / "dj_ia.db")
    cache_dir = str(tmp_path / "cache")
    repo = RepositorioSQLite(db_path)

    ctx = ContextoMusical("Fiesta", "Despecho", NivelIntensidad.MODERATE, ("Vallenato",), ("Marqués",))
    saved = repo.guardar_preajuste("Noche de Despecho", ctx)
    assert len(repo.listar_preajustes()) == 1
    assert repo.eliminar_preajuste(saved["preset_id"]) is True
    assert len(repo.listar_preajustes()) == 0

    session = Sesion(uuid4(), EstadoSesion.ACTIVE, ctx, party_phase=FaseFiesta.PEAK, phase_locked=True)
    session.record_event(EventoSesion(uuid4(), "PLAYED", uuid4()))
    repo.save(session)

    recovered = repo.get_active()
    assert recovered is not None
    assert recovered.party_phase == FaseFiesta.PEAK
    assert recovered.phase_locked is True

    repo.save_session_summary(session, ["Marqués"])
    hist = repo.list_session_summaries()
    assert len(hist) == 1 and hist[0]["top_artists"] == ["Marqués"]

    cache_mgr = AdaptadorGestorCache(db_path=db_path, cache_dir=cache_dir, max_bytes=5000)
    t1 = Pista(uuid4(), TipoFuentePista.YOUTUBE, "x1", "T1", "A", 180, EstadoDisponibilidad.MIXABLE)
    t2 = Pista(uuid4(), TipoFuentePista.YOUTUBE, "x2", "T2", "A", 180, EstadoDisponibilidad.MIXABLE)
    repo.save(t1)
    repo.save(t2)
    f1 = tmp_path / "cache" / "f1.wav"
    f2 = tmp_path / "cache" / "f2.wav"
    f1.write_bytes(b"0" * 4000)
    f2.write_bytes(b"1" * 4000)
    cache_mgr.registrar_archivo(t1.track_id, str(f1), pinned=False)
    cache_mgr.registrar_archivo(t2.track_id, str(f2), pinned=True)
    assert not f1.exists() and f2.exists()
    assert cache_mgr.limpiar_cache_sesion() >= 1


def test_rest_presets_history_and_websocket(tmp_path: pathlib.Path):
    app = create_app(data_dir=str(tmp_path / "data"), headless_audio=True)
    client = TestClient(app)

    assert client.get("/api/health").status_code == 200
    assert client.post("/api/player/loop-roll", json={"barras": 3}).status_code == 422
    assert client.post("/api/player/pad", json={"nombre": "sirena"}).status_code == 422
    assert client.post("/api/player/loop-roll", json={"barras": 1}).status_code == 400
    assert client.post("/api/player/pad", json={"nombre": "impacto"}).status_code == 400
    assert client.post("/api/player/stems", json={}).status_code == 400
    assert client.get("/api/presets").json()["presets"] == []
    assert client.get("/api/history").json()["history"] == []

    r_p = client.post(
        "/api/presets",
        json={
            "name": "Perreo Esmeraldeño",
            "context": {
                "event_type": "Fiesta",
                "mood": "Energético",
                "intensity": "AUTOMATIC",
                "genres": ["Dancehall", "Perreo Ecuatoriano"],
                "artists": ["Jombriel", "Lalocura"],
                "allow_artist_set": True,
            },
        },
    )
    assert r_p.status_code == 200
    pid = r_p.json()["preset_id"]
    assert len(client.get("/api/presets").json()["presets"]) == 1
    assert client.delete(f"/api/presets/{pid}").json()["deleted"] is True

    with client.websocket_connect("/ws/session") as ws:
        assert ws.receive_json()["event"] == "tick"


def test_youtube_adapter_extractor_args_y_manejo_errores(monkeypatch: pytest.MonkeyPatch, tmp_path: pathlib.Path):
    from backend.infrastructure.adaptador_youtube import AdaptadorYouTube

    adapter = AdaptadorYouTube(ffmpeg_path="ffmpeg")
    opts_default = adapter.construir_opciones_descarga(str(tmp_path / "base"))
    assert opts_default["extractor_args"] == {"youtube": {"player_client": ["mweb", "web_embedded"]}}

    opts_custom = adapter.construir_opciones_descarga(str(tmp_path / "base"), ["android"])
    assert opts_custom["extractor_args"] == {"youtube": {"player_client": ["android"]}}

    adapter_custom = AdaptadorYouTube(ffmpeg_path="ffmpeg", clientes_extraccion=["tv", "mweb"])
    assert adapter_custom.construir_opciones_descarga(str(tmp_path / "base"))["extractor_args"] == {
        "youtube": {"player_client": ["tv", "mweb"]}
    }

    # Si falla la descarga en todos los perfiles, debe mantener el RuntimeError actual
    intentos: list[object] = []

    class _FakeYoutubeDL:
        def __init__(self, opts: dict[str, object]) -> None:
            intentos.append(opts.get("extractor_args"))

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def download(self, urls: list[str]) -> None:
            raise Exception("HTTP Error 403: Forbidden")

    monkeypatch.setattr("backend.infrastructure.adaptador_youtube.yt_dlp.YoutubeDL", _FakeYoutubeDL)
    pista = Pista(uuid4(), TipoFuentePista.YOUTUBE, "abc123", "Tema Prueba", "Artista", 180, EstadoDisponibilidad.MIXABLE)
    with pytest.raises(RuntimeError, match="YouTube no permitió obtener el audio"):
        adapter.obtener_archivo_audio(pista, str(tmp_path))

    assert intentos[0] == {"youtube": {"player_client": ["mweb", "web_embedded"]}}


def test_adaptador_soundcloud_busca_url_y_rechaza_url_no_compatible(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: pathlib.Path,
):
    from backend.infrastructure.adaptador_youtube import AdaptadorSoundCloud

    consultas: list[str] = []

    class _YoutubeDLFalso:
        def __init__(self, opciones: dict[str, object]) -> None:
            pass

        def __enter__(self):
            return self

        def __exit__(self, tipo_error, error, traza):
            return False

        def extract_info(self, consulta: str, download: bool = False) -> dict[str, object]:
            consultas.append(consulta)
            return {
                "entries": [{
                    "id": "pista-1",
                    "webpage_url": "https://soundcloud.com/artista/tema",
                    "title": "Tema de prueba",
                    "user": {"username": "Artista"},
                    "duration": 180,
                }]
            }

    monkeypatch.setattr("backend.infrastructure.adaptador_youtube.yt_dlp.YoutubeDL", _YoutubeDLFalso)
    adaptador = AdaptadorSoundCloud(ffmpeg_path="ffmpeg")
    resultados = adaptador.search("tema de prueba", max_results=3)

    assert consultas == ["scsearch3:tema de prueba"]
    assert len(resultados) == 1
    assert resultados[0].source_type == TipoFuentePista.SOUNDCLOUD
    assert resultados[0].external_id == "https://soundcloud.com/artista/tema"
    assert resultados[0].artist == "Artista"

    pista_incompatible = Pista(
        uuid4(),
        TipoFuentePista.SOUNDCLOUD,
        "https://youtube.com/watch?v=abc",
        "Pista no compatible",
        "Artista",
        180,
        EstadoDisponibilidad.MIXABLE,
    )
    with pytest.raises(RuntimeError, match="URL compatible"):
        adaptador.obtener_archivo_audio(pista_incompatible, str(tmp_path))


def test_fallback_multi_fuente_solo_acepta_coincidencia_musical(monkeypatch: pytest.MonkeyPatch):
    class _FuenteFalsa:
        def __init__(self, pistas: list[Pista]) -> None:
            self.pistas = pistas

        def search(self, consulta: str, max_results: int = 6) -> list[Pista]:
            return self.pistas

    class _RepositorioFalso:
        def __init__(self) -> None:
            self.guardadas: list[Pista] = []

        def save(self, pista: Pista) -> None:
            self.guardadas.append(pista)

    class _AnalizadorFalso:
        def classify_semantics(self, titulo: str, artista: str, query_hint: str) -> PerfilSemantico:
            return PerfilSemantico((), ())

    original = Pista(
        uuid4(),
        TipoFuentePista.YOUTUBE,
        "video-original",
        "Tema Original",
        "Artista Prueba",
        180,
        EstadoDisponibilidad.MIXABLE,
    )
    coincidencia = Pista(
        uuid4(),
        TipoFuentePista.SOUNDCLOUD,
        "https://soundcloud.com/artista/tema-original",
        "Tema Original",
        "Artista Prueba",
        184,
        EstadoDisponibilidad.MIXABLE,
    )
    orquestador = OrquestadorSesionDJ.__new__(OrquestadorSesionDJ)
    orquestador._youtube_source = _FuenteFalsa([])
    orquestador._soundcloud_source = _FuenteFalsa([coincidencia])
    orquestador._track_repo = _RepositorioFalso()
    orquestador._analyzer = _AnalizadorFalso()
    monkeypatch.setattr(
        orquestador,
        "_ensure_track_ready",
        lambda pista, pinned: ("audio-alternativo.wav", pista),
    )

    preparada = orquestador._intentar_preparar_alternativa_sin_drm(original, pinned=True)
    assert preparada is not None
    assert preparada[0] == "audio-alternativo.wav"
    assert preparada[1].source_type == TipoFuentePista.SOUNDCLOUD
    assert preparada[1].semantic_profile == PerfilSemantico((), ())

    orquestador._soundcloud_source = _FuenteFalsa([
        Pista(
            uuid4(),
            TipoFuentePista.SOUNDCLOUD,
            "https://soundcloud.com/otro/no-relacionado",
            "Cancion Distinta",
            "Otro Artista",
            180,
            EstadoDisponibilidad.MIXABLE,
        )
    ])
    assert orquestador._buscar_alternativa_sin_drm(original) is None


def test_volumen_no_bloqueado_por_lock_principal_del_motor():
    engine = AdaptadorMotorAudio(headless=True)
    lock_adquirido = threading.Event()
    lock_liberado = threading.Event()

    def sostener_lock_principal() -> None:
        with engine._lock:
            lock_adquirido.set()
            lock_liberado.wait(timeout=1.0)

    hilo = threading.Thread(target=sostener_lock_principal)
    hilo.start()
    assert lock_adquirido.wait(timeout=1.0)

    engine.establecer_volumen(0.25, False)
    assert engine._master_volume == 0.25
    lock_liberado.set()
    hilo.join(timeout=1.0)


def test_precalentamiento_acustico_usa_librosa_sin_romper_arranque(monkeypatch: pytest.MonkeyPatch):
    import backend.infrastructure.adaptador_analizador_audio as modulo_analizador

    llamadas: list[str] = []

    def beat_track_fake(**_kwargs: object) -> tuple[np.ndarray, np.ndarray]:
        llamadas.append("beats")
        return np.zeros(1), np.zeros(1)

    def chroma_fake(**_kwargs: object) -> np.ndarray:
        llamadas.append("chroma")
        return np.zeros((12, 1))

    monkeypatch.setattr(modulo_analizador.librosa.beat, "beat_track", beat_track_fake)
    monkeypatch.setattr(modulo_analizador.librosa.feature, "chroma_stft", chroma_fake)

    modulo_analizador.AdaptadorAnalizadorAudio._precalentar_motor_acustico()

    assert llamadas == ["beats", "chroma"]


def test_motor_bypass_transparente_sin_eq_ni_fx(tmp_path: pathlib.Path):
    from backend.infrastructure.adaptador_motor_audio import _limitar_transparente

    ruta_audio = _make_club_wav(tmp_path / "nitido.wav", freq=440.0, duration_s=2.0, amp=0.5)
    muestras_orig, _ = sf.read(ruta_audio, dtype="float32")

    motor = AdaptadorMotorAudio(headless=True)
    motor.establecer_volumen(1.0, False)
    motor.iniciar_pista("A", ruta_audio, uuid4(), gain_db=0.0)
    bloque = motor.renderizar_bloque(2048)

    # Sin EQ ni FX activos y bajo el umbral 0.92, el audio debe salir 100 % fiel al original
    np.testing.assert_allclose(bloque, muestras_orig[:2048], atol=1e-5)

    # Picos extremos por encima de 0.92 se limitan suavemente dentro de [-1.0, 1.0]
    picos = np.array([[0.5, -0.5], [2.5, -2.5]], dtype=np.float32)
    limitados = _limitar_transparente(picos)
    np.testing.assert_allclose(limitados[0], picos[0], atol=1e-6)
    assert float(np.max(np.abs(limitados))) <= 1.0
    assert float(limitados[1, 0]) > 0.92


def test_recuperacion_sesion_en_pausa_y_recarga_al_reanudar(tmp_path: pathlib.Path):
    from backend.main import create_app

    local_dir = tmp_path / "local_music"
    local_dir.mkdir(parents=True, exist_ok=True)
    _make_club_wav(local_dir / "Marques - Tema Recuperable.wav", freq=260.0, duration_s=5.0)

    # 1. Crear sesión activa en la primera instancia
    app1 = create_app(data_dir=str(tmp_path), headless_audio=True)
    client1 = TestClient(app1)
    r_search = client1.get("/api/search", params={"q": "Recuperable", "source": "local"})
    assert r_search.status_code == 200
    tid = r_search.json()["results"][0]["track_id"]
    r_start = client1.post(
        "/api/session/start",
        json={
            "context": {
                "event_type": "Estudio",
                "mood": "Tranquilo",
                "intensity": "CALM",
            },
            "surprise_me": False,
            "initial_track_id": tid,
            "initial_track_confirmed": True,
        },
    )
    assert r_start.status_code == 200

    # 2. Simular reinicio del servidor (nueva instancia con el mismo SQLite y motor en blanco)
    app2 = create_app(data_dir=str(tmp_path), headless_audio=True)
    client2 = TestClient(app2)
    r_cur = client2.get("/api/session/current")
    assert r_cur.status_code == 200
    assert r_cur.json()["active"] is True
    estado_recuperado = r_cur.json()["session"]
    assert estado_recuperado["status"] == "PAUSED"
    assert estado_recuperado["playback"]["paused"] is True
    assert "recuperada en pausa" in estado_recuperado["notice"].lower()

    # 3. Al pulsar Reanudar, recarga la pista en el motor y vuelve a reproducir
    r_resume = client2.post("/api/player/resume")
    assert r_resume.status_code == 200
    estado_activo = r_resume.json()
    assert estado_activo["status"] in ("ACTIVE", "OFFLINE_FALLBACK")
    assert estado_activo["playback"]["playing"] is True
    assert estado_activo["playback"]["duration_seconds"] > 0.0
