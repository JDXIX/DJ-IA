export type IntensityLevel = "CALM" | "MODERATE" | "HIGH" | "AUTOMATIC";
export type PartyPhase = "WARMUP" | "BUILDUP" | "PEAK" | "COOLDOWN";
export type ChangePace = "GRADUAL" | "AS_SOON_AS_POSSIBLE";
export type QueueItemOrigin = "USER_NEXT" | "USER_QUEUE" | "USER_MIX_NOW" | "AI_AUTO";
export type AvailabilityStatus = "DISCOVERABLE" | "PLAYABLE_ONLY" | "MIXABLE" | "UNAVAILABLE";

export interface MusicalContextDTO {
  event_type: string;
  mood: string;
  intensity: IntensityLevel;
  genres: string[];
  artists: string[];
  allow_artist_set: boolean;
}

export interface TrackDTO {
  track_id: string;
  source_type: "YOUTUBE" | "LOCAL_FILE";
  external_id: string;
  title: string;
  artist: string;
  duration_seconds: number;
  thumbnail_url: string;
  availability: AvailabilityStatus;
  bpm: number | null;
  camelot_key?: string | null;
  drop_seconds?: number | null;
  energy: number | null;
  rhythm_stability: number | null;
  lufs: number | null;
}

export interface QueueItemDTO {
  item_id: string;
  track_id: string;
  position: number;
  origin: QueueItemOrigin;
  confirmed_by_user: boolean;
  title: string;
  artist: string;
  duration_seconds: number;
  source_type: "YOUTUBE" | "LOCAL_FILE";
  thumbnail_url: string;
}

export interface TransitionPlanDTO {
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
  internal_jump?: {
    from_seconds: number;
    to_seconds: number;
    reason: string;
  } | null;
}

export interface PlaybackStateDTO {
  active_deck: string;
  playing: boolean;
  paused: boolean;
  in_transition: boolean;
  position_seconds: number;
  duration_seconds: number;
  master_volume: number;
  muted: boolean;
  next_preloaded: boolean;
}

export interface SessionStateDTO {
  session_id: string;
  status: string;
  party_phase: PartyPhase;
  phase_locked: boolean;
  active_deck: string;
  master_volume: number;
  muted: boolean;
  offline_mode: boolean;
  notice: string;
  context: MusicalContextDTO;
  current_track: TrackDTO | null;
  next_track: TrackDTO | null;
  next_state: "IDLE" | "PREPARING" | "READY";
  transition_plan: TransitionPlanDTO | null;
  playback: PlaybackStateDTO;
  queue: QueueItemDTO[];
}

export interface SuggestionsDTO {
  event_type: string;
  mood: string;
  intensity: string;
  genres: string[];
  artists: string[];
  region_default: string;
}

export interface PresetDTO {
  preset_id: string;
  name: string;
  context: MusicalContextDTO;
  created_at: string;
}

export interface SessionSummaryDTO {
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
