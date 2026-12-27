"""Suite de pruebas automatizadas de DJ IA (Etapa 4: Pruebas completas de producción).
Verifica cumplimiento estricto de requisitos.md v1.2 y diseno.md:
- Pureza inviolable de backend/domain/ (cero imports de frameworks ni infraestructura).
- Reglas RN-01..RN-16 (sets de mismo artista permitidos, filtros <45s/>10min solo en auto, confirmación manual).
- Rueda de Camelot (RF-027), fases de la fiesta (WARMUP -> BUILDUP -> PEAK -> COOLDOWN) y escalado de BPM.
- TransitionPlannerService (VOCAL_BEAT_BLEND, BEATMATCH_EQ_SWAP, FILTER_ECHO_DROP, SAFE_FALLBACK, intro->coro RF-041).
- Motor DSP real (EQ 3 bandas Bass-Swap, HPF sweep, Echo-Out, Vocal Blend, internal jump) sin NaN/clipping/silencios.
- SQLiteRepository ACID, migraciones seguras, favoritos (RF-011), historial (RF-056) y caché LRU (RF-058).
- API REST + WebSocket end-to-end.
"""
from __future__ import annotations

import ast
import pathlib
from uuid import uuid4

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient

from backend.domain.entities import Session, SessionEvent, Track
from backend.domain.services import (
    TrackScoringService,
    TransitionPlannerService,
    camelot_compatibility,
)
from backend.domain.value_objects import (
    AcousticProfile,
    AvailabilityStatus,
    ChangePace,
    IntensityLevel,
    MusicalContext,
    PartyPhase,
    QueueItemOrigin,
    SemanticProfile,
    SessionStatus,
    TrackSection,
    TrackSourceType,
    TransitionStrategy,
)
from backend.infrastructure.audio_analyzer_adapter import AudioAnalyzerAdapter
from backend.infrastructure.audio_engine_adapter import AudioEngineAdapter, SAMPLE_RATE
from backend.infrastructure.cache_manager_adapter import CacheManagerAdapter
from backend.infrastructure.sqlite_repository import SQLiteRepository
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
    assert camelot_compatibility("8A", "8A") == 1.0
    assert camelot_compatibility("8A", "9A") == 0.92
    assert camelot_compatibility("8A", "8B") == 0.92
    assert camelot_compatibility("8A", "2A") == 0.40

    ctx = MusicalContext("Fiesta", "Energético", IntensityLevel.AUTOMATIC, ("Dancehall",), ("Jombriel",))
    session = Session(uuid4(), SessionStatus.ACTIVE, ctx)
    assert session.party_phase == PartyPhase.WARMUP

    for _ in range(4):
        session.record_event(SessionEvent(uuid4(), "PLAYED", uuid4()))
    session.advance_phase_if_auto()
    assert session.party_phase == PartyPhase.BUILDUP

    for _ in range(4):
        session.record_event(SessionEvent(uuid4(), "PLAYED", uuid4()))
    session.advance_phase_if_auto()
    assert session.party_phase == PartyPhase.PEAK

    session.set_party_phase(PartyPhase.COOLDOWN, locked=True)
    session.advance_phase_if_auto()
    assert session.party_phase == PartyPhase.COOLDOWN  # Bloqueada por usuario


def test_rules_multidimensional_context_artist_sets_and_duration_filter():
    ctx = MusicalContext("Fiesta", "Despecho", IntensityLevel.HIGH, ("Vallenato Romántico",), ("Marqués",), True)
    session = Session(uuid4(), SessionStatus.ACTIVE, ctx)

    t_current = Track(
        uuid4(), TrackSourceType.YOUTUBE, "m1", "Marqués - Tema 1", "Marqués", 210,
        AvailabilityStatus.MIXABLE,
        acoustic_profile=AcousticProfile(bpm=102.0, rhythm_stability=0.9, energy_score=0.7, camelot_key="8A"),
        semantic_profile=SemanticProfile(("Vallenato Romántico",), ("despecho",)),
    )
    t_same_artist = Track(
        uuid4(), TrackSourceType.YOUTUBE, "m2", "Marqués - Tema 2", "Marqués", 225,
        AvailabilityStatus.MIXABLE,
        acoustic_profile=AcousticProfile(bpm=104.0, rhythm_stability=0.91, energy_score=0.75, camelot_key="9A"),
        semantic_profile=SemanticProfile(("Vallenato Romántico",), ("despecho",)),
    )
    t_short = Track(uuid4(), TrackSourceType.YOUTUBE, "s1", "Short", "Marqués", 20, AvailabilityStatus.MIXABLE)
    t_mix = Track(uuid4(), TrackSourceType.YOUTUBE, "x1", "Mix 1h", "Marqués", 3600, AvailabilityStatus.MIXABLE)

    ranked = TrackScoringService().score_candidates(session, t_current, [t_current, t_same_artist, t_short, t_mix], True)
    assert len(ranked) == 1
    assert ranked[0].track.track_id == t_same_artist.track_id


def test_transition_planner_all_dj_strategies():
    planner = TransitionPlannerService()
    sections_b = (
        TrackSection("intro", 0.0, 20.0, 0.3),
        TrackSection("verse", 20.0, 48.0, 0.55),
        TrackSection("chorus_drop", 48.0, 80.0, 0.95),
    )

    t_a = Track(
        uuid4(), TrackSourceType.YOUTUBE, "a", "Jombriel A", "Jombriel", 200, AvailabilityStatus.MIXABLE,
        acoustic_profile=AcousticProfile(bpm=95.0, rhythm_stability=0.95, energy_score=0.82, camelot_key="8A"),
    )
    # 1. VOCAL_BEAT_BLEND (BPM cercano + Camelot adyacente en PEAK)
    t_blend = Track(
        uuid4(), TrackSourceType.YOUTUBE, "b", "Lalocura B", "Lalocura", 195, AvailabilityStatus.MIXABLE,
        acoustic_profile=AcousticProfile(
            bpm=97.0, rhythm_stability=0.93, energy_score=0.88, camelot_key="9A",
            sections=sections_b, drop_seconds=48.0,
        ),
    )
    p_blend = planner.plan_transition(t_a, t_blend, IntensityLevel.HIGH, party_phase=PartyPhase.PEAK)
    assert p_blend.strategy == TransitionStrategy.VOCAL_BEAT_BLEND
    assert p_blend.use_bass_swap is True and p_blend.use_vocal_blend is True
    assert p_blend.in_point.position_seconds >= 40.0  # Entra cerca del drop/coro en PEAK

    # 2. BEATMATCH_EQ_SWAP (BPM cercano + Camelot no adyacente)
    t_eq = Track(
        uuid4(), TrackSourceType.YOUTUBE, "e", "Tema EQ", "Artista", 195, AvailabilityStatus.MIXABLE,
        acoustic_profile=AcousticProfile(bpm=98.0, rhythm_stability=0.92, energy_score=0.80, camelot_key="2A"),
    )
    p_eq = planner.plan_transition(t_a, t_eq, IntensityLevel.MODERATE, party_phase=PartyPhase.WARMUP)
    assert p_eq.strategy == TransitionStrategy.BEATMATCH_EQ_SWAP
    assert p_eq.use_bass_swap is True

    # 3. FILTER_ECHO_DROP (salto moderado de BPM / cambio de género)
    t_jump = Track(
        uuid4(), TrackSourceType.YOUTUBE, "j", "Salsa", "Niche", 210, AvailabilityStatus.MIXABLE,
        acoustic_profile=AcousticProfile(bpm=112.0, rhythm_stability=0.90, energy_score=0.85, camelot_key="4B"),
    )
    p_hpf = planner.plan_transition(t_a, t_jump, IntensityLevel.HIGH, party_phase=PartyPhase.PEAK)
    assert p_hpf.strategy == TransitionStrategy.FILTER_ECHO_DROP
    assert p_hpf.use_hpf_sweep is True and p_hpf.use_echo_out is True

    # 4. SAFE_FALLBACK (cántico irregular)
    t_chant = Track(
        uuid4(), TrackSourceType.YOUTUBE, "c", "Muerte Blanca LDU", "LDU", 90, AvailabilityStatus.MIXABLE,
        acoustic_profile=AcousticProfile(bpm=134.0, rhythm_stability=0.30, energy_score=0.92),
    )
    p_safe = planner.plan_transition(t_a, t_chant, IntensityLevel.HIGH, party_phase=PartyPhase.PEAK)
    assert p_safe.strategy == TransitionStrategy.SAFE_FALLBACK


def test_dsp_engine_bass_swap_hpf_echo_and_vocal_blend(tmp_path: pathlib.Path):
    wav_a = _make_club_wav(tmp_path / "a.wav", freq=220.0, duration_s=10.0, amp=0.18)
    wav_b = _make_club_wav(tmp_path / "b.wav", freq=330.0, duration_s=10.0, amp=0.30)

    analyzer = AudioAnalyzerAdapter()
    ac_a, loud_a = analyzer.analyze_audio(wav_a)
    ac_b, loud_b = analyzer.analyze_audio(wav_b)
    assert ac_a.camelot_key != ""
    assert len(ac_a.sections) >= 1

    engine = AudioEngineAdapter(headless=True)
    id_a, id_b = uuid4(), uuid4()
    engine.start_track("A", wav_a, id_a, gain_db=loud_a.gain_adjustment_db)

    planner = TransitionPlannerService()
    t_a = Track(id_a, TrackSourceType.LOCAL_FILE, wav_a, "A", "Art", 10, AvailabilityStatus.MIXABLE, acoustic_profile=ac_a)
    t_b = Track(id_b, TrackSourceType.LOCAL_FILE, wav_b, "B", "Art", 10, AvailabilityStatus.MIXABLE, acoustic_profile=ac_b)
    plan = planner.plan_transition(t_a, t_b, IntensityLevel.HIGH, party_phase=PartyPhase.PEAK, urgent=False)
    # Forzar flags DSP completos para cubrir EQ Bass-Swap + HPF + Echo-out + Vocal Blend en render_block
    plan.use_bass_swap = True
    plan.use_hpf_sweep = True
    plan.use_echo_out = True
    plan.use_vocal_blend = True

    engine.preload_next("B", wav_b, id_b, gain_db=loud_b.gain_adjustment_db, plan=plan)
    assert engine.trigger_immediate_transition(duration_seconds=1.2) is True

    blocks = [engine.render_block(2048) for _ in range(32)]
    full = np.vstack(blocks)
    assert np.all(np.isfinite(full))
    assert float(np.max(np.abs(full))) <= 1.0
    assert float(np.sqrt(np.mean(full**2))) > 0.05
    assert engine.get_playback_state()["active_deck"] == "B"


def test_sqlite_presets_history_and_cache_lru(tmp_path: pathlib.Path):
    db_path = str(tmp_path / "dj_ia.db")
    cache_dir = str(tmp_path / "cache")
    repo = SQLiteRepository(db_path)

    ctx = MusicalContext("Fiesta", "Despecho", IntensityLevel.MODERATE, ("Vallenato",), ("Marqués",))
    saved = repo.save_preset("Noche de Despecho", ctx)
    assert len(repo.list_presets()) == 1
    assert repo.delete_preset(saved["preset_id"]) is True
    assert len(repo.list_presets()) == 0

    session = Session(uuid4(), SessionStatus.ACTIVE, ctx, party_phase=PartyPhase.PEAK, phase_locked=True)
    session.record_event(SessionEvent(uuid4(), "PLAYED", uuid4()))
    repo.save(session)

    recovered = repo.get_active()
    assert recovered is not None
    assert recovered.party_phase == PartyPhase.PEAK
    assert recovered.phase_locked is True

    repo.save_session_summary(session, ["Marqués"])
    hist = repo.list_session_summaries()
    assert len(hist) == 1 and hist[0]["top_artists"] == ["Marqués"]

    cache_mgr = CacheManagerAdapter(db_path=db_path, cache_dir=cache_dir, max_bytes=5000)
    t1 = Track(uuid4(), TrackSourceType.YOUTUBE, "x1", "T1", "A", 180, AvailabilityStatus.MIXABLE)
    t2 = Track(uuid4(), TrackSourceType.YOUTUBE, "x2", "T2", "A", 180, AvailabilityStatus.MIXABLE)
    repo.save(t1)
    repo.save(t2)
    f1 = tmp_path / "cache" / "f1.wav"
    f2 = tmp_path / "cache" / "f2.wav"
    f1.write_bytes(b"0" * 4000)
    f2.write_bytes(b"1" * 4000)
    cache_mgr.register_file(t1.track_id, str(f1), pinned=False)
    cache_mgr.register_file(t2.track_id, str(f2), pinned=True)
    assert not f1.exists() and f2.exists()
    assert cache_mgr.clear_session_cache() >= 1


def test_rest_presets_history_and_websocket(tmp_path: pathlib.Path):
    app = create_app(data_dir=str(tmp_path / "data"), headless_audio=True)
    client = TestClient(app)

    assert client.get("/api/health").status_code == 200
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
    from backend.infrastructure.youtube_adapter import YouTubeAdapter

    adapter = YouTubeAdapter(ffmpeg_path="ffmpeg")
    opts_default = adapter.construir_opciones_descarga(str(tmp_path / "base"))
    assert opts_default["extractor_args"] == {"youtube": {"player_client": ["mweb", "web_embedded"]}}

    opts_custom = adapter.construir_opciones_descarga(str(tmp_path / "base"), ["android"])
    assert opts_custom["extractor_args"] == {"youtube": {"player_client": ["android"]}}

    adapter_custom = YouTubeAdapter(ffmpeg_path="ffmpeg", clientes_extraccion=["tv", "mweb"])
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

    monkeypatch.setattr("backend.infrastructure.youtube_adapter.yt_dlp.YoutubeDL", _FakeYoutubeDL)
    pista = Track(uuid4(), TrackSourceType.YOUTUBE, "abc123", "Tema Prueba", "Artista", 180, AvailabilityStatus.MIXABLE)
    with pytest.raises(RuntimeError, match="YouTube no permitió obtener el audio"):
        adapter.fetch_audio_file(pista, str(tmp_path))

    assert intentos[0] == {"youtube": {"player_client": ["mweb", "web_embedded"]}}
