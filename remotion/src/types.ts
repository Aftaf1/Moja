export type MetricTone = "blue" | "emerald" | "yellow";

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
}

export interface RelatedStory {
  headline: string;
  sourceName: string;
  sourceDomain: string;
  url: string;
  metric: string;
}

export interface NewsLead {
  headline: string;
  summary: string;
  sourceName: string;
  sourceDomain: string;
  url: string;
  publishedAt: string;
  points: number;
  comments: number;
  stars: number;
  metrics: MetricItem[];
  comparison: ComparisonData;
  badges: string[];
  steps: StepItem[];
  captions: CaptionBeat[];
}

export interface VideoMeta {
  title: string;
  description: string;
  tags: string[];
  hashtags: string[];
  durationSeconds: number;
  stageLoopSeconds?: number;
}

export interface NewsData {
  generatedAt: string;
  lead: NewsLead;
  relatedStories: RelatedStory[];
  video: VideoMeta;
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
