export type NivelIntensidad = "CALM" | "MODERATE" | "HIGH" | "AUTOMATIC";
export type FaseFiesta = "WARMUP" | "BUILDUP" | "PEAK" | "COOLDOWN";
export type RitmoCambio = "GRADUAL" | "AS_SOON_AS_POSSIBLE";
export type OrigenElementoCola = "USER_NEXT" | "USER_QUEUE" | "USER_MIX_NOW" | "AI_AUTO";
export type EstadoDisponibilidad = "DISCOVERABLE" | "PLAYABLE_ONLY" | "MIXABLE" | "UNAVAILABLE";

export interface ContextoMusicalDTO {
  event_type: string;
  mood: string;
  intensity: NivelIntensidad;
  genres: string[];
  artists: string[];
  allow_artist_set: boolean;
}

export interface PistaDTO {
  track_id: string;
  source_type: "YOUTUBE" | "SOUNDCLOUD" | "LOCAL_FILE";
  external_id: string;
  title: string;
  artist: string;
  duration_seconds: number;
  thumbnail_url: string;
  availability: EstadoDisponibilidad;
  bpm: number | null;
  camelot_key?: string | null;
  drop_seconds?: number | null;
  energy: number | null;
  rhythm_stability: number | null;
  lufs: number | null;
}

export interface ElementoColaDTO {
  item_id: string;
  track_id: string;
  position: number;
  origin: OrigenElementoCola;
  confirmed_by_user: boolean;
  title: string;
  artist: string;
  duration_seconds: number;
  source_type: "YOUTUBE" | "SOUNDCLOUD" | "LOCAL_FILE";
  thumbnail_url: string;
}

export interface PlanTransicionDTO {
  strategy: string;
  out_seconds: number;
  in_seconds: number;
  tempo_adjust_ratio: number;
  duration_seconds: number;
  reason: string;
  use_bass_swap?: boolean;
  use_hpf_sweep?: boolean;
  use_echo_out?: boolean;
  use_vocal_blend?: boolean;
  loop_roll?: {
    inicio_segundos: number;
    fin_segundos: number;
    repeticiones: number;
  } | null;
  internal_jump?: {
    from_seconds: number;
    to_seconds: number;
    reason: string;
  } | null;
}

export interface EstadoReproduccionDTO {
  active_deck: string;
  playing: boolean;
  paused: boolean;
  in_transition: boolean;
  position_seconds: number;
  duration_seconds: number;
  master_volume: number;
  muted: boolean;
  next_preloaded: boolean;
  loop_roll_active: boolean;
  loop_roll_remaining: number;
  pad_active: boolean;
  mixer_controls: ControlesMesaDTO;
}

export interface ControlesMesaDTO {
  crossfader: number | null;
  bajos_db: number;
  medios_db: number;
  agudos_db: number;
  filtro: "ninguno" | "pasa_altos" | "pasa_bajos";
  corte_hz: number;
  resonancia: number;
  eco: number;
  reverb: number;
  bpm: number;
}

export interface EstadoSesionDTO {
  session_id: string;
  status: string;
  party_phase: FaseFiesta;
  phase_locked: boolean;
  active_deck: string;
  master_volume: number;
  muted: boolean;
  offline_mode: boolean;
  notice: string;
  context: ContextoMusicalDTO;
  current_track: PistaDTO | null;
  next_track: PistaDTO | null;
  next_state: "IDLE" | "PREPARING" | "READY";
  transition_plan: PlanTransicionDTO | null;
  playback: EstadoReproduccionDTO;
  queue: ElementoColaDTO[];
}

export interface SugerenciasDTO {
  event_type: string;
  mood: string;
  intensity: string;
  genres: string[];
  artists: string[];
  region_default: string;
}

export interface PreajusteDTO {
  preset_id: string;
  name: string;
  context: ContextoMusicalDTO;
  created_at: string;
}

export interface ResumenSesionDTO {
  summary_id: string;
  event_type: string;
  mood: string;
  intensity: string;
  tracks_played: number;
  tracks_skipped: number;
  tracks_requested: number;
  top_artists: string[];
  started_at: string;
  ended_at: string;
}
