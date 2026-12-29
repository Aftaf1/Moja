export type MetricTone = "blue" | "emerald" | "yellow" | "cyan" | "coral";

export type StoryTheme =
  | "ai_research"
  | "outage_drama"
  | "dev_tools"
  | "benchmarks_funding"
  | "safety_policy"
  | "debate_opinion"
  | "open_source"
  | "product_launch"
  | "hardware_infra";

export type BackdropConcept =
  | "indigo_nebula"
  | "crimson_alert"
  | "cobalt_cyber"
  | "emerald_markets"
  | "slate_architect"
  | "amber_hardware"
  // legacy aliases kept for backward compatibility with older props
  | "mobile_apps"
  | "coding_dev"
  | "funding_markets"
  | "ai_research_3d"
  | "safety_policy"
  | "hardware_infra"
  | "neural_blueprint"
  | "isometric_terminal"
  | "glossy_floor"
  | "spotlight_amber"
  | "editorial_slate"
  | "charcoal_blueprint"
  | "studio_spotlight"
  | "spotlight_studio"
  | "isometric_grid"
  | "glossy_reflection"
  | "blueprint_terminal"
  | "gradient_mesh";

export type CameraMove = "zoom_in" | "iso_pan" | "tilt_parallax" | "pull_back";

export type TransitionStyle = "whip_slide" | "scale_through" | "blur_swap" | "flash_cut" | "hard_cut";

export type CaptionAnimationStyle =
  | "selection_snap"
  | "pop_bounce"
  | "slide_rise"
  | "pulse_glow";

export type ZoomIntensity = "subtle" | "medium" | "high";

export type SfxDensity = "low" | "medium" | "high";

export type CardEntranceStyle =
  | "spring_punch"
  | "slide_whip"
  | "scale_snap"
  | "blur_glide";

export type HookIntensity = "normal" | "high" | "ultra";

export type EndingStyle =
  | "comment_bait_split"
  | "seamless_loop"
  | "hybrid_loop_split";

export type LayoutTemplate =
  | "stacked_comparison"
  | "orbiting_icons_hero"
  | "bento_stat_grid"
  | "timeline_cards"
  | "terminal_code_focus";

export type HostPosition = "left" | "right" | "corner" | "pip" | "center_bottom";

export type BackgroundPreset =
  | "ambient_glow_mesh"
  | "moving_dot_grid"
  | "cyber_energy_rings"
  | "gradient_aurora"
  | "subtle_particles";

export type CutRhythm = "steady" | "punchy" | "rapid" | "accelerating";

export type PanDirection = "left" | "right" | "up" | "down" | "alternating" | "center";

export type FontStyle = "inter_bold" | "space_grotesk" | "mono_tech" | "editorial_tight";

export type BadgeStyle = "pill" | "sharp_tag" | "outline_glow" | "neon_bar";

export type BgmMood =
  | "ambient_pulse"
  | "urgent_news"
  | "cyber_drive"
  | "minimal_focus"
  | "optimistic_tech";

export type SfxPack =
  | "crisp_minimal"
  | "cyber_glitch"
  | "cinematic_impact"
  | "editorial_soft";

export interface OptimizationRules {
  // Layout & Composition
  layoutTemplate?: LayoutTemplate;
  splitRatio?: number;
  hostPosition?: HostPosition;
  // Backgrounds & Visuals
  backgroundPreset?: BackgroundPreset;
  dominantBg?: string;
  accentPrimary?: string;
  accentSecondary?: string;
  glowIntensity?: number;
  vignetteOpacity?: number;
  // Pacing & Camera
  maxMicroFrameHoldSec?: number;
  visualChangeSec?: number;
  cutRhythm?: CutRhythm;
  zoomIntensity?: ZoomIntensity;
  panDirection?: PanDirection;
  cameraShakeOnImpact?: boolean;
  // Motion & Transitions
  cardEntranceStyle?: CardEntranceStyle;
  transitionStyle?: TransitionStyle;
  svgStrokeDraw?: boolean;
  particleBurstOnTransition?: boolean;
  // Typography & Captions
  fontStyle?: FontStyle;
  captionAnimation?: CaptionAnimationStyle;
  highlightColor?: string;
  badgeStyle?: BadgeStyle;
  textWordCountMax?: number;
  keywordPopScale?: number;
  // Audio & SFX Mix (non-voice)
  bgmMood?: BgmMood;
  bgmVolumeDb?: number;
  sfxDensity?: SfxDensity;
  sfxPack?: SfxPack;
  duckingDepthDb?: number;
  // Story Structure & Packaging
  hookIntensity?: HookIntensity;
  introHookSec?: number;
  chapterBeatSec?: number;
  endingStyle?: EndingStyle | string;
  preferredBackgroundPool?: string[];
}

export type HookArchetype =
  | "curiosity_twist"
  | "direct_question"
  | "if_you_use"
  | "stat_shock"
  | "in_medias_res";

export type PresenterPose =
  | "pointing_up"
  | "thinking_chin"
  | "explaining"
  | "thumbs_up";

export type BeatModule =
  | "kinetic_headline"
  | "browser_window"
  | "terminal_diff"
  | "comparison_cards"
  | "pillar_chart"
  | "phone_mockup"
  | "workflow_diagram"
  | "timeline_scrubber"
  | "quote_debate"
  | "closing_split";

export interface AccentPalette {
  name: string;
  primary: string;
  soft: string;
  border: string;
  secondary: string;
  secondarySoft: string;
  positive: string;
  glow: string;
  bgTop?: string;
  bgMid?: string;
  bgBot?: string;
}

export interface MetricItem {
  label: string;
  value: string;
  tone?: MetricTone;
}

export interface ComparisonData {
  title: string;
  leftLabel: string;
  leftValue: string;
  rightLabel: string;
  rightValue: string;
  badge: string;
  footnote: string;
}

export interface StepItem {
  num: number;
  label: string;
  desc: string;
  heightPct: number;
}

export interface CaptionBeat {
  start: number;
  end: number;
  text: string;
  highlight: string;
  beatIndex?: number;
}

export interface WordTiming {
  word: string;
  start: number;
  end: number;
  beatIndex?: number;
}

export interface SfxEvent {
  type: string;
  file?: string;
  timeSec: number;
  volumeDb?: number;
  reason?: string;
}

export interface RelatedStory {
  headline: string;
  sourceName: string;
  sourceDomain: string;
  url: string;
  metric: string;
}

export interface BeatSubFrame {
  index: number;
  mode: "hook_flash" | "main_card" | "zoom_callout" | "stage_focus" | "proof_flash" | "loop_bridge";
  startSec: number;
  endSec: number;
  wordStart?: number;
  wordEnd?: number;
  eyebrow: string;
  headline: string;
  statValue?: string;
  statLabel?: string;
  detail?: string;
  focusItemIdx?: number;
  cameraZoom?: number;
  poseCue?: PresenterPose;
  sfx?: string;
}

export interface StoryboardBeat {
  id: string;
  index: number;
  module: BeatModule;
  startSec: number;
  endSec: number;
  camera: CameraMove;
  transition?: TransitionStyle;
  pose: PresenterPose;
  narration: string;
  highlight: string;
  emphasisWords?: string[];
  sfx: string;
  subFrames?: BeatSubFrame[];
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  data: Record<string, any>;
}

export type SceneBlockType =
  | "KineticHookSlam"
  | "Perspective3DStage"
  | "DataSplitScene"
  | "SpotlightCropScene";

export interface SceneBlockEvent {
  index: number;
  blockType: SceneBlockType;
  startSec: number;
  endSec: number;
  transition?: "hard_cut" | "whip_slide" | "scale_punch" | "flash" | string;
  accentHex?: string;
  cameraMode?: string;
}

export interface SfxCue {
  type: "whoosh" | "riser" | "impact_hit" | "ui_pop" | string;
  file: string;
  timeSec: number;
  volume?: number;
  reason?: string;
}

export interface BlenderStageAsset {
  kind: "glb" | "mp4" | "webm";
  filename: string;
  publicPath: string;
  sourcePath?: string;
}

export interface ReferenceBlueprint {
  schema_version?: number;
  role?: string;
  available?: boolean;
  duration_sec?: number;
  cut_timestamps?: number[];
  cut_count?: number;
  cuts_per_min?: number;
  avg_shot_duration_sec?: number;
  visual_density?: {
    avg_edge_density?: number;
    avg_frame_coverage_ratio?: number;
    avg_subject_clusters?: number;
    density_curve?: Array<{ sec: number; edge_density: number; coverage_ratio: number; clusters: number }>;
  };
  depth_motion_profile?: {
    parallax_score?: number;
    layer_separation_ratio?: number;
    avg_flow_magnitude?: number;
    dominant_camera_mode?: string;
    per_sec?: Array<{ sec: number; center_flow: number; edge_flow: number; parallax_ratio: number }>;
  };
  transition_types?: {
    events?: Array<{ sec: number; type: string; diff_score: number; luma_delta: number }>;
    counts?: Record<string, number>;
    dominant?: string;
  };
  typography_zones?: {
    text_zone_ratio?: number;
    top_band_ratio?: number;
    mid_band_ratio?: number;
    bottom_band_ratio?: number;
    primary_text_zone?: string;
    safe_zones?: Record<string, [number, number]>;
  };
  dominant_palette?: {
    hex_codes?: string[];
    primary_hex?: string;
    secondary_hex?: string;
    background_hex?: string;
    contrast_curve?: Array<{ sec: number; mean_luma: number; contrast_std: number; dynamic_range: number }>;
  };
  motion_energy_curve?: Array<{ sec: number; motion_energy: number; peak_delta: number }>;
  sfx_timestamps?: number[];
  audio_transients?: {
    has_audio?: boolean;
    peak_count?: number;
    peaks_per_min?: number;
    peaks?: Array<{ sec: number; strength: number; band: string; suggested_sfx: string }>;
    rms_mean_db?: number;
  };
  recommended_pacing?: {
    target_cuts_per_min?: number;
    target_shot_duration_sec?: number;
    hard_cut_ratio?: number;
    hook_energy_0_2s?: number;
  };
}

export interface Storyboard {
  generatedAt: string;
  seed: number;
  category: string;
  theme?: StoryTheme;
  themeLabel?: string;
  hookStyle?: HookArchetype | string;
  hookKeywords?: string[];
  sceneSequence?: BeatModule[];
  tools: string[];
  concept: BackdropConcept;
  palette: AccentPalette;
  optimizationRules?: OptimizationRules;
  driveBlueprint?: ReferenceBlueprint | null;
  viralBlueprint?: ReferenceBlueprint | null;
  cutTimestamps?: number[];
  sceneBlocks?: SceneBlockEvent[];
  sfxCues?: SfxCue[];
  blenderAssets?: BlenderStageAsset[];
  voice: string;
  voiceRate: string;
  durationSeconds: number;
  audioFile?: string;
  ttsEnabled?: boolean;
  ambientBed?: {
    theme: string;
    baseDb: number;
    sidechainDucked: boolean;
  };
  lead: {
    headline: string;
    sourceName: string;
    sourceDomain: string;
    url: string;
    summary: string;
  };
  beats: StoryboardBeat[];
  wordTimings: WordTiming[];
  captions: CaptionBeat[];
  sfxEvents: SfxEvent[];
}

export const PALETTE = {
  blue: "#3b82f6",
  blueSoft: "rgba(59, 130, 246, 0.22)",
  blueBorder: "rgba(96, 165, 250, 0.85)",
  cyan: "#22d3ee",
  emerald: "#22c55e",
  emeraldSoft: "rgba(34, 197, 94, 0.18)",
  emeraldBorder: "rgba(74, 222, 128, 0.72)",
  yellow: "#facc15",
  yellowSoft: "rgba(250, 204, 21, 0.16)",
  yellowBorder: "rgba(250, 204, 21, 0.75)",
  coral: "#fb7185",
  slateBg: "rgba(10, 16, 28, 0.78)",
  slateBorder: "rgba(148, 163, 184, 0.28)",
  textWhite: "#f8fafc",
  textMuted: "#94a3b8",
};
