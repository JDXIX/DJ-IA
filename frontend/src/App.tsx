import { useEffect, useRef, useState } from "react";
import { api } from "./api";
import type {
  RitmoCambio,
  NivelIntensidad,
  ContextoMusicalDTO,
  ControlesMesaDTO,
  FaseFiesta,
  PreajusteDTO,
  OrigenElementoCola,
  EstadoSesionDTO,
  ResumenSesionDTO,
  PistaDTO,
} from "./types";

const EVENTS = [
  "Fiesta",
  "Reunión de amigos",
  "Cumpleaños",
  "Celebración deportiva",
  "Celebración",
];

const MOODS = [
  "Alegre",
  "Despecho",
  "Nostálgico",
  "Romántico",
  "Energético",
  "Tranquilo",
];

const INTENSITIES: { value: NivelIntensidad; label: string }[] = [
  { value: "CALM", label: "Tranquila" },
  { value: "MODERATE", label: "Moderada" },
  { value: "HIGH", label: "Alta" },
  { value: "AUTOMATIC", label: "Automática" },
];

const PHASES: { value: FaseFiesta; label: string }[] = [
  { value: "WARMUP", label: "Calentamiento" },
  { value: "BUILDUP", label: "Subida" },
  { value: "PEAK", label: "Pico / Clímax" },
  { value: "COOLDOWN", label: "Respiro" },
];

type Screen = "home" | "setup" | "first_track" | "live";

interface ConfirmModalState {
  title: string;
  message: string;
  confirmLabel: string;
  danger?: boolean;
  onConfirm: () => Promise<void> | void;
}

function formatearTiempo(sec: number): string {
  const s = Math.max(0, Math.floor(sec || 0));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${m}:${r.toString().padStart(2, "0")}`;
}

function etiquetaDisponibilidad(av: PistaDTO["availability"]): { text: string; ok: boolean } {
  if (av === "MIXABLE") return { text: "Mezclable", ok: true };
  if (av === "PLAYABLE_ONLY") return { text: "Solo reproducible (en vivo)", ok: false };
  if (av === "DISCOVERABLE") return { text: "Descubrible", ok: false };
  return { text: "No disponible", ok: false };
}

function etiquetaFuentePista(fuente: PistaDTO["source_type"]): string {
  if (fuente === "YOUTUBE") return "YouTube";
  if (fuente === "SOUNDCLOUD") return "SoundCloud";
  return "Biblioteca local";
}

export default function App() {
  const [screen, setScreen] = useState<Screen>("home");
  const [session, setSession] = useState<EstadoSesionDTO | null>(null);
  const [error, setError] = useState<string>("");
  const [infoMsg, setInfoMsg] = useState<string>("");
  const [busy, setBusy] = useState<boolean>(false);

  // Setup state
  const [eventType, setEventType] = useState("Fiesta");
  const [customEvent, setCustomEvent] = useState("");
  const [mood, setMood] = useState("Alegre");
  const [customMood, setCustomMood] = useState("");
  const [intensity, setIntensity] = useState<NivelIntensidad>("AUTOMATIC");
  const [suggestedGenres, setSuggestedGenres] = useState<string[]>([]);
  const [suggestedArtists, setSuggestedArtists] = useState<string[]>([]);
  const [selectedGenres, setSelectedGenres] = useState<string[]>([]);
  const [selectedArtists, setSelectedArtists] = useState<string[]>([]);
  const [customGenre, setCustomGenre] = useState("");
  const [customArtist, setCustomArtist] = useState("");
  const [allowArtistSet, setAllowArtistSet] = useState(true);

  // Presets & History (RF-011, RF-056)
  const [presets, setPresets] = useState<PreajusteDTO[]>([]);
  const [history, setHistory] = useState<ResumenSesionDTO[]>([]);
  const [presetName, setPresetName] = useState("");

  // Search state
  const [searchQuery, setSearchQuery] = useState("");
  const [fuenteBusqueda, setFuenteBusqueda] = useState<"all" | "youtube" | "soundcloud" | "local">("all");
  const [searchResults, setSearchResults] = useState<PistaDTO[]>([]);
  const [searching, setSearching] = useState(false);

  // Live sub-panel
  const [liveTab, setLiveTab] = useState<"queue" | "buscar" | "context">("queue");
  const [livePace, setLivePace] = useState<RitmoCambio>("GRADUAL");
  const [localVol, setLocalVol] = useState<number | null>(null);
  const volTimerRef = useRef<number | null>(null);
  const [mesaAbierta, setMesaAbierta] = useState(false);
  const [controlesMesa, setControlesMesa] = useState<ControlesMesaDTO>({
    crossfader: null,
    bajos_db: 0,
    medios_db: 0,
    agudos_db: 0,
    filtro: "ninguno",
    corte_hz: 1000,
    resonancia: 0.7,
    eco: 0,
    reverb: 0,
    bpm: 120,
  });
  const [valorPosicionPista, setValorPosicionPista] = useState(0);
  const busquedaActivaRef = useRef(false);
  const temporizadorMesaRef = useRef<number | null>(null);
  const [separandoStems, setSeparandoStems] = useState(false);
  const [resultadoStems, setResultadoStems] = useState("");

  const [modal, setModal] = useState<ConfirmModalState | null>(null);
  const wsRef = useRef<WebSocket | null>(null);

  useEffect(() => {
    api
      .obtenerSesionActual()
      .then((res) => {
        if (res.active && res.session) {
          setSession(res.session);
          sincronizarContextoFormulario(res.session.context);
          setScreen("live");
        }
      })
      .catch(() => {});
    actualizarDatosInicio();
  }, []);

  function actualizarDatosInicio() {
    api.listarPreajustes().then((r) => setPresets(r.presets)).catch(() => {});
    api.listarHistorial().then((r) => setHistory(r.history)).catch(() => {});
  }

  useEffect(() => {
    if (!busquedaActivaRef.current && session?.playback) {
      setValorPosicionPista(session.playback.position_seconds);
    }
  }, [session?.playback?.position_seconds]);

  useEffect(() => {
    if (session?.playback?.mixer_controls) {
      setControlesMesa(session.playback.mixer_controls);
    }
    busquedaActivaRef.current = false;
  }, [session?.session_id]);

  useEffect(() => {
    const handler = (e: BeforeUnloadEvent) => {
      if (session && session.status !== "ENDED") {
        e.preventDefault();
        e.returnValue = "";
      }
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [session]);

  useEffect(() => {
    if (screen !== "live") {
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      return;
    }
    const proto = window.location.protocol === "https:" ? "wss" : "ws";
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/session`);
    wsRef.current = ws;
    ws.onmessage = (ev) => {
      try {
        const msg = JSON.parse(ev.data);
        if (msg.event === "session_finalized") {
          setSession(null);
          actualizarDatosInicio();
          setScreen("home");
          return;
        }
        if (msg.data) {
          setSession(msg.data as EstadoSesionDTO);
        }
      } catch {
        // ignore
      }
    };
    return () => {
      ws.close();
      wsRef.current = null;
    };
  }, [screen]);

  useEffect(() => {
    if (screen !== "setup" && !(screen === "live" && liveTab === "context")) return;
    const ev = customEvent.trim() || eventType;
    const md = customMood.trim() || mood;
    const timer = window.setTimeout(() => {
      api
        .obtenerSugerencias(ev, md, intensity)
        .then((s) => {
          setSuggestedGenres(s.genres);
          setSuggestedArtists(s.artists);
        })
        .catch(() => {});
    }, 350);
    return () => window.clearTimeout(timer);
  }, [eventType, customEvent, mood, customMood, intensity, screen, liveTab]);

  function sincronizarContextoFormulario(ctx: ContextoMusicalDTO) {
    if (EVENTS.includes(ctx.event_type)) {
      setEventType(ctx.event_type);
      setCustomEvent("");
    } else {
      setCustomEvent(ctx.event_type);
    }
    if (MOODS.includes(ctx.mood)) {
      setMood(ctx.mood);
      setCustomMood("");
    } else {
      setCustomMood(ctx.mood);
    }
    setIntensity(ctx.intensity);
    setSelectedGenres(ctx.genres);
    setSelectedArtists(ctx.artists);
    setAllowArtistSet(ctx.allow_artist_set);
  }

  function construirContexto(): ContextoMusicalDTO {
    return {
      event_type: customEvent.trim() || eventType,
      mood: customMood.trim() || mood,
      intensity,
      genres: selectedGenres,
      artists: selectedArtists,
      allow_artist_set: allowArtistSet,
    };
  }

  function alternarElemento(list: string[], setList: (v: string[]) => void, value: string) {
    if (list.includes(value)) {
      setList(list.filter((x) => x !== value));
    } else {
      setList([...list, value]);
    }
  }

  async function manejarGuardarPreajuste() {
    if (!presetName.trim()) return;
    setError("");
    try {
      await api.guardarPreajuste(presetName.trim(), construirContexto());
      setPresetName("");
      setInfoMsg("Configuración guardada en Favoritas.");
      actualizarDatosInicio();
      setTimeout(() => setInfoMsg(""), 3000);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function ejecutarBusqueda() {
    if (!searchQuery.trim()) return;
    setError("");
    setSearching(true);
    try {
      const res = await api.buscar(searchQuery.trim(), fuenteBusqueda);
      setSearchResults(res.results);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSearching(false);
    }
  }

  function actualizarControlesMesa(cambios: Partial<ControlesMesaDTO>) {
    setControlesMesa((actuales) => ({ ...actuales, ...cambios }));
    if (temporizadorMesaRef.current) window.clearTimeout(temporizadorMesaRef.current);
    temporizadorMesaRef.current = window.setTimeout(() => {
      api.establecerControlesMesa(cambios).then(setSession).catch((e) => setError((e as Error).message));
    }, 80);
  }

  function aplicarPosicionPista() {
    busquedaActivaRef.current = false;
    api.buscarPosicionPista(valorPosicionPista).then(setSession).catch((e) => setError((e as Error).message));
  }

  function dispararLoopRoll(barras: 1 | 2 | 4 | 8) {
    api.dispararLoopRoll(barras).then(setSession).catch((e) => setError((e as Error).message));
  }

  function dispararPad(nombre: "subida" | "impacto" | "transicion") {
    api.dispararPad(nombre).then(setSession).catch((e) => setError((e as Error).message));
  }

  async function separarStemsActuales(usarDemucs: boolean) {
    setSeparandoStems(true);
    setResultadoStems("");
    try {
      const resultado = await api.separarStems(usarDemucs);
      setResultadoStems(`${resultado.metodo}: ${resultado.componentes.join(", ")}`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSeparandoStems(false);
    }
  }

  async function manejarInicioSorprendente() {
    setError("");
    setBusy(true);
    try {
      const st = await api.iniciarSesion({ context: construirContexto(), surprise_me: true });
      setSession(st);
      setScreen("live");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function solicitarConfirmarPista(track: PistaDTO) {
    setModal({
      title: "Confirmar primera canción",
      message: `¿Deseas iniciar la sesión con «${track.title}» (${track.artist})?`,
      confirmLabel: "Iniciar con esta canción",
      onConfirm: async () => {
        setModal(null);
        setError("");
        setBusy(true);
        try {
          const st = await api.iniciarSesion({
            context: construirContexto(),
            initial_track_id: track.track_id,
            initial_track_confirmed: true,
            surprise_me: false,
          });
          setSession(st);
          setScreen("live");
        } catch (e) {
          setError((e as Error).message);
        } finally {
          setBusy(false);
        }
      },
    });
  }

  function solicitarConfirmarAccionCola(track: PistaDTO, origin: OrigenElementoCola, label: string) {
    setModal({
      title: `Confirmar: ${label}`,
      message: `¿Confirmas aplicar «${label}» con «${track.title}» (${track.artist})? La canción actual seguirá sonando mientras se prepara.`,
      confirmLabel: label,
      onConfirm: async () => {
        setModal(null);
        setError("");
        try {
          const st = await api.agregarACola(track.track_id, origin, true);
          setSession(st);
          setLiveTab("queue");
        } catch (e) {
          setError((e as Error).message);
        }
      },
    });
  }

  async function manejarAplicarContextoEnVivo() {
    setError("");
    try {
      const st = await api.cambiarContexto(construirContexto(), livePace);
      setSession(st);
      setLiveTab("queue");
    } catch (e) {
      setError((e as Error).message);
    }
  }

  async function manejarMoverCola(index: number, dir: -1 | 1) {
    if (!session) return;
    const ids = session.queue.map((q) => q.item_id);
    const target = index + dir;
    if (target < 0 || target >= ids.length) return;
    [ids[index], ids[target]] = [ids[target], ids[index]];
    try {
      const st = await api.reordenarCola(ids);
      setSession(st);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  function solicitarFinalizar(restart: boolean) {
    setModal({
      title: restart ? "Confirmar nueva sesión" : "Confirmar finalizar sesión",
      message: restart
        ? "Se guardará el resumen en el historial, se hará fade-out suave, se limpiará el caché temporal y podrás configurar una nueva sesión."
        : "Se guardará el resumen en el historial, se hará fade-out suave y se limpiarán los archivos temporales.",
      confirmLabel: restart ? "Iniciar nueva sesión" : "Finalizar sesión",
      danger: true,
      onConfirm: async () => {
        setModal(null);
        setBusy(true);
        try {
          await api.finalizar();
          setSession(null);
          setSearchResults([]);
          actualizarDatosInicio();
          setScreen(restart ? "setup" : "home");
        } catch (e) {
          setError((e as Error).message);
        } finally {
          setBusy(false);
        }
      },
    });
  }

  const playback = session?.playback;
  const pct =
    playback && playback.duration_seconds > 0
      ? Math.min(100, (playback.position_seconds / playback.duration_seconds) * 100)
      : 0;

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <h1>DJ IA</h1>
          <span>Mezcla DJ autónoma local · EQ Bass-Swap · Camelot · $0</span>
        </div>
        {session && screen === "live" && (
          <div className="row">
            <span className="badge">
              {session.context.event_type} · {session.context.mood} · {session.context.intensity}
            </span>
            <button className="btn btn-sm" onClick={() => solicitarFinalizar(true)}>
              Nueva sesión
            </button>
            <button className="btn btn-sm btn-danger" onClick={() => solicitarFinalizar(false)}>
              Finalizar sesión
            </button>
          </div>
        )}
      </header>

      {error && <div className="banner banner-error">{error}</div>}
      {infoMsg && <div className="banner banner-ok" style={{ background: "#e6f4ea", color: "#146c43", border: "1px solid #a3cfbb" }}>{infoMsg}</div>}
      {session?.offline_mode && (
        <div className="banner banner-warn">
          Modo sin internet activo: reproduciendo desde caché y biblioteca local. YouTube se retomará automáticamente al volver la conexión.
        </div>
      )}
      {session?.notice && !session.offline_mode && (
        <div className="banner banner-warn">{session.notice}</div>
      )}

      {/* ==================== PANTALLA 1: INICIO ==================== */}
      {screen === "home" && (
        <>
          <div className="card hero">
            <h2>Tu DJ autónomo para fiestas y reuniones</h2>
            <p>
              Configura evento, ambiente e intensidad sin crear cuentas. DJ IA analiza BPM, tonalidad Camelot, drops y volumen, escala el ritmo por fases y ejecuta mezclas con EQ Bass-Swap, HPF/Echo-out y blend creativo.
            </p>
            <button className="btn btn-primary" onClick={() => setScreen("setup")}>
              Iniciar sesión musical
            </button>
          </div>

          {presets.length > 0 && (
            <div className="card">
              <h3>Configuraciones favoritas</h3>
              {presets.map((p) => (
                <div key={p.preset_id} className="list-item">
                  <div>
                    <strong>{p.name}</strong>
                    <div style={{ fontSize: 12.5, color: "var(--muted)" }}>
                      {p.context.event_type} · {p.context.mood} · {p.context.intensity}
                    </div>
                  </div>
                  <div className="row">
                    <button
                      className="btn btn-sm btn-primary"
                      onClick={() => {
                        sincronizarContextoFormulario(p.context);
                        setScreen("setup");
                      }}
                    >
                      Usar
                    </button>
                    <button
                      className="btn btn-sm"
                      onClick={() => api.eliminarPreajuste(p.preset_id).then(actualizarDatosInicio)}
                    >
                      ✕
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}

          {history.length > 0 && (
            <div className="card">
              <h3>Historial de sesiones recientes</h3>
              {history.slice(0, 6).map((h) => (
                <div key={h.summary_id} className="list-item">
                  <div>
                    <strong>
                      {h.event_type} · {h.mood}
                    </strong>
                    <div style={{ fontSize: 12.5, color: "var(--muted)" }}>
                      {h.tracks_played} reproducidas · {h.tracks_requested} pedidas · {h.tracks_skipped} omitidas
                      {h.top_artists.length > 0 ? ` · Top: ${h.top_artists.slice(0, 3).join(", ")}` : ""}
                    </div>
                  </div>
                  <span className="badge">{new Date(h.ended_at).toLocaleDateString()}</span>
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {/* ==================== PANTALLA 2: CONFIGURACIÓN ==================== */}
      {screen === "setup" && (
        <div className="card">
          <h2>Configura el ambiente de la sesión</h2>

          <h3>1. Tipo de evento</h3>
          <div className="chip-grid">
            {EVENTS.map((ev) => (
              <button
                key={ev}
                className={`chip ${!customEvent && eventType === ev ? "selected" : ""}`}
                onClick={() => {
                  setEventType(ev);
                  setCustomEvent("");
                }}
              >
                {ev}
              </button>
            ))}
          </div>
          <div className="row" style={{ marginBottom: 16 }}>
            <input
              className="input"
              placeholder="O escribe un evento personalizado..."
              value={customEvent}
              onChange={(e) => setCustomEvent(e.target.value)}
            />
          </div>

          <h3>2. Ambiente emocional (independiente del evento)</h3>
          <div className="chip-grid">
            {MOODS.map((m) => (
              <button
                key={m}
                className={`chip ${!customMood && mood === m ? "selected" : ""}`}
                onClick={() => {
                  setMood(m);
                  setCustomMood("");
                }}
              >
                {m}
              </button>
            ))}
          </div>
          <div className="row" style={{ marginBottom: 16 }}>
            <input
              className="input"
              placeholder="O escribe una emoción personalizada..."
              value={customMood}
              onChange={(e) => setCustomMood(e.target.value)}
            />
          </div>

          <h3>3. Intensidad musical</h3>
          <div className="chip-grid" style={{ marginBottom: 18 }}>
            {INTENSITIES.map((it) => (
              <button
                key={it.value}
                className={`chip ${intensity === it.value ? "selected" : ""}`}
                onClick={() => setIntensity(it.value)}
              >
                {it.label}
              </button>
            ))}
          </div>

          <h3>4. Géneros sugeridos (editables)</h3>
          <div className="chip-grid">
            {Array.from(new Set([...suggestedGenres, ...selectedGenres])).map((g) => (
              <button
                key={g}
                className={`chip ${selectedGenres.includes(g) ? "selected" : ""}`}
                onClick={() => alternarElemento(selectedGenres, setSelectedGenres, g)}
              >
                {g}
              </button>
            ))}
          </div>
          <div className="row" style={{ marginBottom: 16 }}>
            <input
              className="input"
              placeholder="Añadir cualquier género (ej. Dancehall, Perreo, Rock, Chicha)..."
              value={customGenre}
              onChange={(e) => setCustomGenre(e.target.value)}
            />
            <button
              className="btn"
              onClick={() => {
                if (customGenre.trim()) {
                  alternarElemento(selectedGenres, setSelectedGenres, customGenre.trim());
                  setCustomGenre("");
                }
              }}
            >
              Añadir género
            </button>
          </div>

          <h3>5. Artistas sugeridos (puedes armar sets de un mismo artista)</h3>
          <div className="chip-grid">
            {Array.from(new Set([...suggestedArtists, ...selectedArtists])).map((a) => (
              <button
                key={a}
                className={`chip ${selectedArtists.includes(a) ? "selected" : ""}`}
                onClick={() => alternarElemento(selectedArtists, setSelectedArtists, a)}
              >
                {a}
              </button>
            ))}
          </div>
          <div className="row" style={{ marginBottom: 16 }}>
            <input
              className="input"
              placeholder="Añadir artista (ej. Marqués, Jombriel, Lalocura, Muerte Blanca LDU)..."
              value={customArtist}
              onChange={(e) => setCustomArtist(e.target.value)}
            />
            <button
              className="btn"
              onClick={() => {
                if (customArtist.trim()) {
                  alternarElemento(selectedArtists, setSelectedArtists, customArtist.trim());
                  setCustomArtist("");
                }
              }}
            >
              Añadir artista
            </button>
          </div>

          <label className="row" style={{ marginBottom: 16, fontSize: 13.5 }}>
            <input
              type="checkbox"
              checked={allowArtistSet}
              onChange={(e) => setAllowArtistSet(e.target.checked)}
            />
            Permitir encadenar canciones o sets completos del mismo artista
          </label>

          <div className="row" style={{ marginBottom: 20 }}>
            <input
              className="input"
              placeholder="Guardar esta configuración como favorita (nombre)..."
              value={presetName}
              onChange={(e) => setPresetName(e.target.value)}
            />
            <button className="btn" disabled={!presetName.trim()} onClick={manejarGuardarPreajuste}>
              Guardar favorita
            </button>
          </div>

          <div className="row" style={{ justifyContent: "space-between" }}>
            <button className="btn" onClick={() => setScreen("home")}>
              Volver
            </button>
            <div className="row">
              <button className="btn" onClick={() => setScreen("first_track")}>
                Elegir primera canción
              </button>
              <button className="btn btn-primary" disabled={busy} onClick={manejarInicioSorprendente}>
                {busy ? "Preparando sesión..." : "Sorpréndeme, DJ IA"}
              </button>
            </div>
          </div>
        </div>
      )}

      {/* ==================== PANTALLA 3: PRIMERA CANCIÓN ==================== */}
      {screen === "first_track" && (
        <div className="card">
          <h2>Elige la primera canción</h2>
          <div className="row" style={{ marginBottom: 16 }}>
            <select className="input" value={fuenteBusqueda} onChange={(e) => setFuenteBusqueda(e.target.value as typeof fuenteBusqueda)}>
              <option value="all">Todas las fuentes</option>
              <option value="youtube">YouTube</option>
              <option value="soundcloud">SoundCloud</option>
              <option value="local">Biblioteca local</option>
            </select>
            <input
              className="input"
              placeholder="Busca por nombre, artista, remix o cántico..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              onKeyDown={(e) => e.key === "Enter" && ejecutarBusqueda()}
            />
            <button className="btn btn-primary" disabled={searching} onClick={ejecutarBusqueda}>
              {searching ? "Buscando..." : "Buscar"}
            </button>
            <button className="btn" disabled={busy} onClick={manejarInicioSorprendente}>
              {busy ? "Preparando..." : "Sorpréndeme, DJ IA"}
            </button>
          </div>

          {searchResults.map((tr) => {
            const av = etiquetaDisponibilidad(tr.availability);
            return (
              <div key={tr.track_id} className="list-item">
                <div className="row" style={{ flex: 1 }}>
                  {tr.thumbnail_url && <img src={tr.thumbnail_url} alt="" className="thumb" />}
                  <div>
                    <strong>{tr.title}</strong>
                    <div style={{ fontSize: 13, color: "var(--muted)" }}>
                      {tr.artist} · {formatearTiempo(tr.duration_seconds)} · {etiquetaFuentePista(tr.source_type)}
                    </div>
                    <span className={`badge ${av.ok ? "badge-ok" : "badge-warn"}`}>{av.text}</span>
                  </div>
                </div>
                <button
                  className="btn btn-primary btn-sm"
                  disabled={!av.ok || busy}
                  onClick={() => solicitarConfirmarPista(tr)}
                >
                  Iniciar con esta
                </button>
              </div>
            );
          })}

          <div style={{ marginTop: 16 }}>
            <button className="btn" onClick={() => setScreen("setup")}>
              Volver a configuración
            </button>
          </div>
        </div>
      )}

      {/* ==================== PANTALLA 4: SESIÓN EN VIVO ==================== */}
      {screen === "live" && session && (
        <>
          {/* Barra de Fase de la Reunión */}
          <div className="card" style={{ padding: "12px 18px" }}>
            <div className="row" style={{ justifyContent: "space-between" }}>
              <div className="row">
                <strong style={{ fontSize: 13.5 }}>Fase de la reunión:</strong>
                {PHASES.map((ph) => (
                  <button
                    key={ph.value}
                    className={`chip ${session.party_phase === ph.value ? "selected" : ""}`}
                    onClick={() => api.establecerFaseFiesta(ph.value, true).then(setSession)}
                  >
                    {ph.label}
                  </button>
                ))}
              </div>
              <button
                className={`btn btn-sm ${!session.phase_locked ? "btn-primary" : ""}`}
                onClick={() => api.establecerFaseFiesta(null, false).then(setSession)}
              >
                {session.phase_locked ? "Volver a Auto" : "Escalado Auto activo"}
              </button>
            </div>
          </div>

          <div className="live-grid">
            <div>
              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 10 }}>
                  <h2 style={{ margin: 0 }}>En vivo · Deck {session.active_deck}</h2>
                  {playback?.in_transition && <span className="badge badge-ok">Mezclando ahora</span>}
                </div>

                {session.current_track ? (
                  <>
                    <div className="now-playing">
                      {session.current_track.thumbnail_url && (
                        <img src={session.current_track.thumbnail_url} alt="" className="thumb" />
                      )}
                      <div>
                        <strong style={{ fontSize: 18 }}>{session.current_track.title}</strong>
                        <div style={{ color: "var(--muted)", marginTop: 4 }}>
                          {session.current_track.artist} · {etiquetaFuentePista(session.current_track.source_type)}
                        </div>
                        <div className="row" style={{ marginTop: 6 }}>
                          {session.current_track.bpm && (
                            <span className="badge">{session.current_track.bpm.toFixed(1)} BPM</span>
                          )}
                          {session.current_track.camelot_key && (
                            <span className="badge">Camelot {session.current_track.camelot_key}</span>
                          )}
                          {session.current_track.lufs !== null && (
                            <span className="badge">-14 LUFS</span>
                          )}
                        </div>
                      </div>
                    </div>

                    <div className="progress-track">
                      <div className="progress-fill" style={{ width: `${pct}%` }} />
                    </div>
                    <div className="row control-posicion">
                      <input
                        type="range"
                        aria-label="Buscar posición de la pista"
                        min={0}
                        max={playback?.duration_seconds ?? session.current_track.duration_seconds}
                        step={0.1}
                        value={Math.min(
                          valorPosicionPista,
                          playback?.duration_seconds ?? session.current_track.duration_seconds
                        )}
                        onPointerDown={() => { busquedaActivaRef.current = true; }}
                        onChange={(e) => setValorPosicionPista(Number(e.target.value))}
                        onPointerUp={aplicarPosicionPista}
                        onKeyUp={aplicarPosicionPista}
                      />
                      <button className="btn btn-sm" onClick={aplicarPosicionPista}>Ir</button>
                    </div>
                    <div className="meta-row">
                      <span>{formatearTiempo(valorPosicionPista)}</span>
                      <span>{formatearTiempo(playback?.duration_seconds ?? session.current_track.duration_seconds)}</span>
                    </div>
                  </>
                ) : (
                  <p style={{ color: "var(--muted)" }}>Preparando pista inicial...</p>
                )}

                <div className="row" style={{ marginTop: 16, justifyContent: "space-between" }}>
                  <div className="row">
                    {playback?.paused ? (
                      <button className="btn btn-primary" onClick={() => api.reanudar().then(setSession)}>
                        Reanudar
                      </button>
                    ) : (
                      <button className="btn" onClick={() => api.pausar().then(setSession)}>
                        Pausar
                      </button>
                    )}
                    <button
                      className="btn btn-primary"
                      title="Saltar pista actual en 1 clic con transición rápida"
                      onClick={() => api.saltar().then(setSession)}
                    >
                      Siguiente ⏭
                    </button>
                  </div>

                  <div className="row">
                    <button
                      className="btn btn-sm"
                      onClick={() => api.establecerVolumen(session.master_volume, !session.muted).then(setSession)}
                    >
                      {session.muted ? "Activar sonido" : "Silenciar"}
                    </button>
                    <input
                      type="range"
                      min={0}
                      max={1}
                      step={0.05}
                      value={session.muted ? 0 : (localVol ?? session.master_volume)}
                      onChange={(e) => {
                        const v = parseFloat(e.target.value);
                        setLocalVol(v);
                        if (volTimerRef.current) window.clearTimeout(volTimerRef.current);
                        volTimerRef.current = window.setTimeout(() => {
                          api.establecerVolumen(v, false).then((st) => {
                            setSession(st);
                            setLocalVol(null);
                          });
                        }, 80);
                      }}
                    />
                  </div>
                </div>
              </div>

              <div className="card">
                <button
                  className="btn"
                  aria-expanded={mesaAbierta}
                  onClick={() => setMesaAbierta((abierta) => !abierta)}
                >
                  {mesaAbierta ? "Ocultar mesa DJ" : "Ver mesa DJ"}
                </button>
                {mesaAbierta && (
                  <div className="mesa-dj">
                    <h3>Mesa de mezcla en vivo</h3>
                    <div className="control-mezcla">
                      <label htmlFor="crossfader">Crossfader · Deck actual ↔ siguiente</label>
                      <input
                        id="crossfader"
                        type="range"
                        min={0}
                        max={1}
                        step={0.01}
                        disabled={!playback?.next_preloaded}
                        value={controlesMesa.crossfader ?? 0}
                        onChange={(e) => actualizarControlesMesa({ crossfader: Number(e.target.value) })}
                      />
                      <button className="btn btn-sm" onClick={() => actualizarControlesMesa({ crossfader: null })}>
                        Automático
                      </button>
                    </div>
                    {([
                      ["bajos_db", "Bajos"],
                      ["medios_db", "Medios"],
                      ["agudos_db", "Agudos"],
                    ] as const).map(([banda, etiqueta]) => (
                      <div className="control-mezcla" key={banda}>
                        <label htmlFor={banda}>{etiqueta} ({controlesMesa[banda].toFixed(1)} dB)</label>
                        <input
                          id={banda}
                          type="range"
                          min={-12}
                          max={12}
                          step={0.5}
                          value={controlesMesa[banda]}
                          onChange={(e) => actualizarControlesMesa({ [banda]: Number(e.target.value) })}
                        />
                      </div>
                    ))}
                    <div className="control-mezcla">
                      <label htmlFor="tipo-filtro">Filtro resonante</label>
                      <select
                        id="tipo-filtro"
                        className="input"
                        value={controlesMesa.filtro}
                        onChange={(e) => actualizarControlesMesa({ filtro: e.target.value as ControlesMesaDTO["filtro"] })}
                      >
                        <option value="ninguno">Desactivado</option>
                        <option value="pasa_altos">Paso-altos</option>
                        <option value="pasa_bajos">Paso-bajos</option>
                      </select>
                    </div>
                    <div className="control-mezcla">
                      <label htmlFor="frecuencia-filtro">Frecuencia de corte: {Math.round(controlesMesa.corte_hz)} Hz</label>
                      <input
                        id="frecuencia-filtro"
                        type="range"
                        min={40}
                        max={16000}
                        step={10}
                        value={controlesMesa.corte_hz}
                        onChange={(e) => actualizarControlesMesa({ corte_hz: Number(e.target.value) })}
                      />
                    </div>
                    <div className="control-mezcla">
                      <label htmlFor="resonancia-filtro">Resonancia: {controlesMesa.resonancia.toFixed(2)}</label>
                      <input
                        id="resonancia-filtro"
                        type="range"
                        min={0}
                        max={1}
                        step={0.05}
                        value={controlesMesa.resonancia}
                        onChange={(e) => actualizarControlesMesa({ resonancia: Number(e.target.value) })}
                      />
                    </div>
                    {([
                      ["eco", "Eco sincronizado al BPM"],
                      ["reverb", "Reverberación"],
                    ] as const).map(([efecto, etiqueta]) => (
                      <div className="control-mezcla" key={efecto}>
                        <label htmlFor={efecto}>{etiqueta}: {Math.round(controlesMesa[efecto] * 100)}%</label>
                        <input
                          id={efecto}
                          type="range"
                          min={0}
                          max={1}
                          step={0.05}
                          value={controlesMesa[efecto]}
                          onChange={(e) => actualizarControlesMesa({ [efecto]: Number(e.target.value) })}
                        />
                      </div>
                    ))}
                    <div className="control-mezcla">
                      <label>Loop-roll para buildup</label>
                      <div className="fila-pads">
                        {([1, 2, 4] as const).map((barras) => (
                          <button
                            className="btn btn-sm"
                            key={barras}
                            disabled={!session.playback.playing}
                            onClick={() => dispararLoopRoll(barras)}
                          >
                            {barras} compás{barras > 1 ? "es" : ""}
                          </button>
                        ))}
                      </div>
                      <span className="texto-secundario">
                        {session.playback.loop_roll_active
                          ? `Loop activo · ${session.playback.loop_roll_remaining} repeticiones`
                          : "El loop se repite dos veces y se libera automáticamente."}
                      </span>
                    </div>
                    <div className="control-mezcla">
                      <label>Sampler · sonidos generados localmente</label>
                      <div className="fila-pads">
                        {([
                          ["subida", "Subida"],
                          ["impacto", "Impacto"],
                          ["transicion", "Transición"],
                        ] as const).map(([nombre, etiqueta]) => (
                          <button
                            className="btn btn-sm"
                            key={nombre}
                            disabled={!session.playback.playing}
                            onClick={() => dispararPad(nombre)}
                          >
                            {etiqueta}
                          </button>
                        ))}
                      </div>
                    </div>
                    <div className="control-mezcla">
                      <label>Separación de capas para mezcla</label>
                      <div className="fila-pads">
                        <button
                          className="btn btn-sm"
                          disabled={!session.playback.playing || separandoStems}
                          onClick={() => separarStemsActuales(false)}
                        >
                          {separandoStems ? "Separando..." : "HPSS · CPU"}
                        </button>
                        <button
                          className="btn btn-sm"
                          disabled={!session.playback.playing || separandoStems}
                          onClick={() => separarStemsActuales(true)}
                        >
                          Demucs · opcional
                        </button>
                      </div>
                      <span className="texto-secundario">
                        Demucs puede obtener voces, percusión, bajo y otros instrumentos; podría descargar su modelo al primer uso.
                      </span>
                      {resultadoStems && <span className="texto-secundario">{resultadoStems}</span>}
                    </div>
                  </div>
                )}
              </div>

              <div className="card">
                <div className="row" style={{ justifyContent: "space-between", marginBottom: 8 }}>
                  <h3 style={{ margin: 0 }}>Siguiente pista y mezcla DJ</h3>
                  <span className={`badge ${session.next_state === "READY" ? "badge-ok" : "badge-warn"}`}>
                    {session.next_state === "READY"
                      ? "Lista para mezclar"
                      : session.next_state === "PREPARING"
                      ? "Preparando en 2.º plano..."
                      : "Seleccionando..."}
                  </span>
                </div>
                {session.next_track ? (
                  <div>
                    <strong>{session.next_track.title}</strong> — {session.next_track.artist}
                    <div className="row" style={{ marginTop: 6 }}>
                      {session.next_track.bpm && (
                        <span className="badge">{session.next_track.bpm.toFixed(1)} BPM</span>
                      )}
                      {session.next_track.camelot_key && (
                        <span className="badge">Camelot {session.next_track.camelot_key}</span>
                      )}
                      {session.transition_plan?.use_bass_swap && (
                        <span className="badge badge-ok">EQ Bass-Swap</span>
                      )}
                      {session.transition_plan?.use_hpf_sweep && (
                        <span className="badge badge-ok">HPF Sweep</span>
                      )}
                      {session.transition_plan?.use_echo_out && (
                        <span className="badge badge-ok">Echo-Out</span>
                      )}
                      {session.transition_plan?.use_vocal_blend && (
                        <span className="badge badge-ok">Vocal/Beat Blend</span>
                      )}
                      {session.transition_plan?.loop_roll && (
                        <span className="badge badge-ok">
                          Loop-roll antes del drop · {session.transition_plan.loop_roll.repeticiones} repeticiones
                        </span>
                      )}
                      {session.transition_plan?.internal_jump && (
                        <span className="badge badge-ok">Salto Intro→Coro</span>
                      )}
                    </div>
                    {session.transition_plan && (
                      <div style={{ marginTop: 8, fontSize: 13, color: "var(--muted)" }}>
                        <div>
                          Estrategia: <strong>{session.transition_plan.strategy}</strong> · Salida en{" "}
                          {formatearTiempo(session.transition_plan.out_seconds)} ({session.transition_plan.duration_seconds} s)
                        </div>
                        <div>{session.transition_plan.reason}</div>
                      </div>
                    )}
                  </div>
                ) : (
                  <p style={{ color: "var(--muted)", margin: 0 }}>
                    DJ IA está evaluando la mejor siguiente pista para la fase y el contexto actual.
                  </p>
                )}
              </div>
            </div>

            <div className="card">
              <div className="tabs">
                <button
                  className={`btn btn-sm ${liveTab === "queue" ? "btn-primary" : ""}`}
                  onClick={() => setLiveTab("queue")}
                >
                  Cola ({session.queue.length})
                </button>
                <button
                  className={`btn btn-sm ${liveTab === "buscar" ? "btn-primary" : ""}`}
                  onClick={() => setLiveTab("buscar")}
                >
                  Buscar canción
                </button>
                <button
                  className={`btn btn-sm ${liveTab === "context" ? "btn-primary" : ""}`}
                  onClick={() => {
                    sincronizarContextoFormulario(session.context);
                    setLiveTab("context");
                  }}
                >
                  Cambiar ambiente
                </button>
              </div>

              {liveTab === "queue" && (
                <div>
                  {session.queue.length === 0 ? (
                    <p style={{ color: "var(--muted)" }}>
                      La cola se llenará automáticamente con las selecciones de DJ IA o tus pedidos manuales.
                    </p>
                  ) : (
                    session.queue.map((item, idx) => (
                      <div key={item.item_id} className="list-item">
                        <div>
                          <strong>{item.title}</strong>
                          <div style={{ fontSize: 12.5, color: "var(--muted)" }}>
                            {item.artist} · {formatearTiempo(item.duration_seconds)} ·{" "}
                            <span className="badge">
                              {item.origin === "AI_AUTO" ? "DJ IA" : "Pedido manual"}
                            </span>
                          </div>
                        </div>
                        <div className="row">
                          <button
                            className="btn btn-sm"
                            disabled={idx === 0}
                            onClick={() => manejarMoverCola(idx, -1)}
                          >
                            ↑
                          </button>
                          <button
                            className="btn btn-sm"
                            disabled={idx === session.queue.length - 1}
                            onClick={() => manejarMoverCola(idx, 1)}
                          >
                            ↓
                          </button>
                          <button
                            className="btn btn-sm"
                            title="Eliminar de la cola en 1 clic"
                            onClick={() => api.quitarDeCola(item.item_id).then(setSession)}
                          >
                            ✕
                          </button>
                        </div>
                      </div>
                    ))
                  )}
                </div>
              )}

              {liveTab === "buscar" && (
                <div>
                  <div className="row" style={{ marginBottom: 12 }}>
                    <select className="input" value={fuenteBusqueda} onChange={(e) => setFuenteBusqueda(e.target.value as typeof fuenteBusqueda)}>
                      <option value="all">Todas las fuentes</option>
                      <option value="youtube">YouTube</option>
                      <option value="soundcloud">SoundCloud</option>
                      <option value="local">Biblioteca local</option>
                    </select>
                    <input
                      className="input"
                      placeholder="Buscar sin detener la música..."
                      value={searchQuery}
                      onChange={(e) => setSearchQuery(e.target.value)}
                      onKeyDown={(e) => e.key === "Enter" && ejecutarBusqueda()}
                    />
                    <button className="btn btn-primary btn-sm" disabled={searching} onClick={ejecutarBusqueda}>
                      {searching ? "..." : "Buscar"}
                    </button>
                  </div>
                  {searchResults.map((tr) => {
                    const av = etiquetaDisponibilidad(tr.availability);
                    return (
                      <div key={tr.track_id} className="list-item" style={{ flexDirection: "column", alignItems: "stretch" }}>
                        <div>
                          <strong>{tr.title}</strong>
                          <div style={{ fontSize: 12.5, color: "var(--muted)" }}>
                            {tr.artist} · {formatearTiempo(tr.duration_seconds)} ·{" "}
                            <span className={`badge ${av.ok ? "badge-ok" : "badge-warn"}`}>{av.text}</span>
                          </div>
                        </div>
                        <div className="row" style={{ marginTop: 6 }}>
                          <button
                            className="btn btn-sm btn-primary"
                            disabled={!av.ok}
                            onClick={() => solicitarConfirmarAccionCola(tr, "USER_NEXT", "Siguiente")}
                          >
                            Siguiente
                          </button>
                          <button
                            className="btn btn-sm"
                            disabled={!av.ok}
                            onClick={() => solicitarConfirmarAccionCola(tr, "USER_QUEUE", "Agregar a cola")}
                          >
                            Agregar a cola
                          </button>
                          <button
                            className="btn btn-sm"
                            disabled={!av.ok}
                            onClick={() => solicitarConfirmarAccionCola(tr, "USER_MIX_NOW", "Mezclar ahora")}
                          >
                            Mezclar ahora
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}

              {liveTab === "context" && (
                <div>
                  <div style={{ marginBottom: 10 }}>
                    <strong>Ambiente emocional</strong>
                    <div className="chip-grid" style={{ marginTop: 6 }}>
                      {MOODS.map((m) => (
                        <button
                          key={m}
                          className={`chip ${!customMood && mood === m ? "selected" : ""}`}
                          onClick={() => {
                            setMood(m);
                            setCustomMood("");
                          }}
                        >
                          {m}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div style={{ marginBottom: 12 }}>
                    <strong>Intensidad</strong>
                    <div className="chip-grid" style={{ marginTop: 6 }}>
                      {INTENSITIES.map((it) => (
                        <button
                          key={it.value}
                          className={`chip ${intensity === it.value ? "selected" : ""}`}
                          onClick={() => setIntensity(it.value)}
                        >
                          {it.label}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div style={{ marginBottom: 14 }}>
                    <strong>¿Cómo aplicar el cambio? (RF-010 / RF-050)</strong>
                    <div className="chip-grid" style={{ marginTop: 6 }}>
                      <button
                        className={`chip ${livePace === "GRADUAL" ? "selected" : ""}`}
                        onClick={() => setLivePace("GRADUAL")}
                      >
                        Cambio gradual
                      </button>
                      <button
                        className={`chip ${livePace === "AS_SOON_AS_POSSIBLE" ? "selected" : ""}`}
                        onClick={() => setLivePace("AS_SOON_AS_POSSIBLE")}
                      >
                        Lo antes posible
                      </button>
                    </div>
                  </div>

                  <button className="btn btn-primary" onClick={manejarAplicarContextoEnVivo}>
                    Aplicar nuevo ambiente
                  </button>
                </div>
              )}
            </div>
          </div>
        </>
      )}

      {modal && (
        <div className="modal-backdrop">
          <div className="modal">
            <h3>{modal.title}</h3>
            <p style={{ color: "var(--muted)" }}>{modal.message}</p>
            <div className="modal-actions">
              <button className="btn" onClick={() => setModal(null)}>
                Cancelar
              </button>
              <button
                className={`btn ${modal.danger ? "btn-danger" : "btn-primary"}`}
                onClick={() => modal.onConfirm()}
              >
                {modal.confirmLabel}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
