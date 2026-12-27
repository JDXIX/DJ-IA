import type {
  RitmoCambio,
  ContextoMusicalDTO,
  ControlesMesaDTO,
  FaseFiesta,
  PreajusteDTO,
  OrigenElementoCola,
  EstadoSesionDTO,
  ResumenSesionDTO,
  SugerenciasDTO,
  PistaDTO,
} from "./types";

async function solicitar<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!res.ok) {
    let msg = `Error HTTP ${res.status}`;
    try {
      const body = await res.json();
      if (body?.detail) msg = String(body.detail);
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json() as Promise<T>;
}

export const api = {
  obtenerSugerencias: (eventType: string, mood: string, intensity: string) =>
    solicitar<SugerenciasDTO>(
      `/api/config/suggestions?event_type=${encodeURIComponent(eventType)}&mood=${encodeURIComponent(mood)}&intensity=${encodeURIComponent(intensity)}`
    ),

  obtenerSesionActual: () =>
    solicitar<{ active: boolean; session: EstadoSesionDTO | null }>("/api/session/current"),

  iniciarSesion: (payload: {
    context: ContextoMusicalDTO;
    initial_track_id?: string | null;
    initial_track_confirmed?: boolean;
    surprise_me?: boolean;
  }) =>
    solicitar<EstadoSesionDTO>("/api/session/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  buscar: (query: string, source: "all" | "youtube" | "soundcloud" | "local" = "all") =>
    solicitar<{ results: PistaDTO[] }>(
      `/api/search?q=${encodeURIComponent(query)}&source=${source}`
    ),

  agregarACola: (track_id: string, origin: OrigenElementoCola, confirmed_by_user: boolean) =>
    solicitar<EstadoSesionDTO>("/api/session/queue", {
      method: "POST",
      body: JSON.stringify({ track_id, origin, confirmed_by_user }),
    }),

  quitarDeCola: (itemId: string) =>
    solicitar<EstadoSesionDTO>(`/api/session/queue/${itemId}`, { method: "DELETE" }),

  reordenarCola: (ordered_item_ids: string[]) =>
    solicitar<EstadoSesionDTO>("/api/session/queue/reorder", {
      method: "PUT",
      body: JSON.stringify({ ordered_item_ids }),
    }),

  cambiarContexto: (context: ContextoMusicalDTO, pace: RitmoCambio) =>
    solicitar<EstadoSesionDTO>("/api/session/context", {
      method: "PATCH",
      body: JSON.stringify({ context, pace }),
    }),

  establecerFaseFiesta: (phase: FaseFiesta | null, locked = true) =>
    solicitar<EstadoSesionDTO>("/api/session/phase", {
      method: "PATCH",
      body: JSON.stringify({ phase, locked }),
    }),

  listarPreajustes: () => solicitar<{ presets: PreajusteDTO[] }>("/api/presets"),
  guardarPreajuste: (name: string, context: ContextoMusicalDTO) =>
    solicitar<PreajusteDTO>("/api/presets", {
      method: "POST",
      body: JSON.stringify({ name, context }),
    }),
  eliminarPreajuste: (presetId: string) =>
    solicitar<{ deleted: boolean }>(`/api/presets/${presetId}`, { method: "DELETE" }),

  listarHistorial: () => solicitar<{ history: ResumenSesionDTO[] }>("/api/history"),

  saltar: () => solicitar<EstadoSesionDTO>("/api/player/skip", { method: "POST" }),
  pausar: () => solicitar<EstadoSesionDTO>("/api/player/pause", { method: "POST" }),
  reanudar: () => solicitar<EstadoSesionDTO>("/api/player/resume", { method: "POST" }),

  establecerVolumen: (volume: number, muted?: boolean) =>
    solicitar<EstadoSesionDTO>("/api/player/volume", {
      method: "PATCH",
      body: JSON.stringify({ volume, muted }),
    }),

  establecerControlesMesa: (controles: Partial<ControlesMesaDTO>) =>
    solicitar<EstadoSesionDTO>("/api/player/mixer", {
      method: "PATCH",
      body: JSON.stringify(controles),
    }),

  buscarPosicionPista: (posicionSegundos: number) =>
    solicitar<EstadoSesionDTO>("/api/player/seek", {
      method: "PATCH",
      body: JSON.stringify({ posicion_segundos: posicionSegundos }),
    }),

  dispararLoopRoll: (barras: 1 | 2 | 4 | 8, repeticiones = 2) =>
    solicitar<EstadoSesionDTO>("/api/player/loop-roll", {
      method: "POST",
      body: JSON.stringify({ barras, repeticiones }),
    }),

  dispararPad: (nombre: "subida" | "impacto" | "transicion") =>
    solicitar<EstadoSesionDTO>("/api/player/pad", {
      method: "POST",
      body: JSON.stringify({ nombre }),
    }),

  separarStems: (usarDemucs = false) =>
    solicitar<{ metodo: string; componentes: string[] }>("/api/player/stems", {
      method: "POST",
      body: JSON.stringify({ usar_demucs: usarDemucs }),
    }),

  finalizar: () =>
    solicitar<{ status: string; cache_files_removed?: number }>("/api/session/finalize", {
      method: "POST",
    }),
};
