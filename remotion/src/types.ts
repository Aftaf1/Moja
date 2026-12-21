export type MetricTone = "blue" | "emerald" | "yellow";

export type BackdropConcept =
  | "spotlight_studio"
  | "isometric_grid"
  | "glossy_reflection"
  | "blueprint_terminal"
  | "gradient_mesh";

export type CameraMove = "zoom_in" | "iso_pan" | "tilt_parallax" | "pull_back";

export type PresenterPose =
  | "pointing_up"
  | "thinking_chin"
  | "explaining"
  | "thumbs_up";

export type BeatModule =
  | "browser_window"
  | "terminal_diff"
  | "comparison_cards"
  | "pillar_chart"
  | "phone_mockup"
  | "workflow_diagram";

export interface AccentPalette {
  name: string;
  primary: string;
  soft: string;
  border: string;
  secondary: string;
  secondarySoft: string;
  positive: string;
  glow: string;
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
  type: "whoosh" | "pop" | "click";
  timeSec: number;
}

export interface RelatedStory {
  headline: string;
  sourceName: string;
  sourceDomain: string;
  url: string;
  metric: string;
}

export interface StoryboardBeat {
  id: string;
  index: number;
  module: BeatModule;
  startSec: number;
  endSec: number;
  camera: CameraMove;
  pose: PresenterPose;
  narration: string;
  highlight: string;
  sfx: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  data: Record<string, any>;
}

export interface Storyboard {
  generatedAt: string;
  seed: number;
  category: string;
  tools: string[];
  concept: BackdropConcept;
  palette: AccentPalette;
  voice: string;
  voiceRate: string;
  durationSeconds: number;
  audioFile?: string;
  ttsEnabled?: boolean;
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
  emerald: "#22c55e",
  emeraldSoft: "rgba(34, 197, 94, 0.18)",
  emeraldBorder: "rgba(74, 222, 128, 0.72)",
  yellow: "#facc15",
  yellowSoft: "rgba(250, 204, 21, 0.16)",
  yellowBorder: "rgba(250, 204, 21, 0.75)",
  slateBg: "rgba(10, 16, 28, 0.78)",
  slateBorder: "rgba(148, 163, 184, 0.28)",
  textWhite: "#f8fafc",
  textMuted: "#94a3b8",
};
