import type {
  ChangePace,
  MusicalContextDTO,
  PartyPhase,
  PresetDTO,
  QueueItemOrigin,
  SessionStateDTO,
  SessionSummaryDTO,
  SuggestionsDTO,
  TrackDTO,
} from "./types";

async function req<T>(url: string, options?: RequestInit): Promise<T> {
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
  getSuggestions: (eventType: string, mood: string, intensity: string) =>
    req<SuggestionsDTO>(
      `/api/config/suggestions?event_type=${encodeURIComponent(eventType)}&mood=${encodeURIComponent(mood)}&intensity=${encodeURIComponent(intensity)}`
    ),

  getCurrentSession: () =>
    req<{ active: boolean; session: SessionStateDTO | null }>("/api/session/current"),

  startSession: (payload: {
    context: MusicalContextDTO;
    initial_track_id?: string | null;
    initial_track_confirmed?: boolean;
    surprise_me?: boolean;
  }) =>
    req<SessionStateDTO>("/api/session/start", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  search: (query: string, source: "all" | "youtube" | "local" = "all") =>
    req<{ results: TrackDTO[] }>(
      `/api/search?q=${encodeURIComponent(query)}&source=${source}`
    ),

  addToQueue: (track_id: string, origin: QueueItemOrigin, confirmed_by_user: boolean) =>
    req<SessionStateDTO>("/api/session/queue", {
      method: "POST",
      body: JSON.stringify({ track_id, origin, confirmed_by_user }),
    }),

  removeFromQueue: (itemId: string) =>
    req<SessionStateDTO>(`/api/session/queue/${itemId}`, { method: "DELETE" }),

  reorderQueue: (ordered_item_ids: string[]) =>
    req<SessionStateDTO>("/api/session/queue/reorder", {
      method: "PUT",
      body: JSON.stringify({ ordered_item_ids }),
    }),

  changeContext: (context: MusicalContextDTO, pace: ChangePace) =>
    req<SessionStateDTO>("/api/session/context", {
      method: "PATCH",
      body: JSON.stringify({ context, pace }),
    }),

  setPartyPhase: (phase: PartyPhase | null, locked = true) =>
    req<SessionStateDTO>("/api/session/phase", {
      method: "PATCH",
      body: JSON.stringify({ phase, locked }),
    }),

  listPresets: () => req<{ presets: PresetDTO[] }>("/api/presets"),
  savePreset: (name: string, context: MusicalContextDTO) =>
    req<PresetDTO>("/api/presets", {
      method: "POST",
      body: JSON.stringify({ name, context }),
    }),
  deletePreset: (presetId: string) =>
    req<{ deleted: boolean }>(`/api/presets/${presetId}`, { method: "DELETE" }),

  listHistory: () => req<{ history: SessionSummaryDTO[] }>("/api/history"),

  skip: () => req<SessionStateDTO>("/api/player/skip", { method: "POST" }),
  pause: () => req<SessionStateDTO>("/api/player/pause", { method: "POST" }),
  resume: () => req<SessionStateDTO>("/api/player/resume", { method: "POST" }),

  setVolume: (volume: number, muted?: boolean) =>
    req<SessionStateDTO>("/api/player/volume", {
      method: "PATCH",
      body: JSON.stringify({ volume, muted }),
    }),

  finalize: () =>
    req<{ status: string; cache_files_removed?: number }>("/api/session/finalize", {
      method: "POST",
    }),
};
