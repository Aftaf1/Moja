import { Easing, SpringConfig } from "remotion";
import { CardEntranceStyle, WordTiming } from "../types";

export const SPRING_SNAPPY: Partial<SpringConfig> = {
  damping: 13,
  stiffness: 210,
  mass: 0.72,
};

export const SPRING_BOUNCY: Partial<SpringConfig> = {
  damping: 12,
  stiffness: 195,
  mass: 0.76,
};

export const SPRING_SMOOTH: Partial<SpringConfig> = {
  damping: 15,
  stiffness: 165,
  mass: 0.84,
};

export const EASE_OUT_EXPO = Easing.bezier(0.16, 1, 0.3, 1);

export function getSpringForEntrance(style?: CardEntranceStyle): Partial<SpringConfig> {
  if (style === "scale_snap") return { damping: 14, stiffness: 250, mass: 0.68 };
  if (style === "blur_glide") return { damping: 24, stiffness: 160, mass: 0.85 };
  if (style === "slide_whip") return SPRING_SNAPPY;
  return SPRING_BOUNCY;
}

/**
 * Normalizes stat and currency casing consistently:
 * "$78b" / "$78 billion" -> "$78B", "$40m" -> "$40M", "4.8k" -> "4.8K".
 */
export function formatStatDisplay(raw: string): string {
  if (!raw) return "";
  let s = raw.trim();
  s = s.replace(/(\$?\s*\d+(?:\.\d+)?)\s*(?:billion|b)\b/gi, (_, n) => `${n.replace(/\s+/g, "")}B`);
  s = s.replace(/(\$?\s*\d+(?:\.\d+)?)\s*(?:million|m)\b/gi, (_, n) => `${n.replace(/\s+/g, "")}M`);
  s = s.replace(/(\$?\s*\d+(?:\.\d+)?)\s*(?:thousand|k)\b/gi, (_, n) => `${n.replace(/\s+/g, "")}K`);
  s = s.replace(/(\$?\s*\d+(?:\.\d+)?)\s*\/mo\b/gi, (_, n) => `${n.replace(/\s+/g, "")}/MO`);
  s = s.replace(/\$\s+/g, "$");
  return s;
}

/**
 * Displays stat metrics crisply using exact story figures immediately on entrance
 * (never rolling through distorted intermediates like $11B, 16,400, 292 pts, or R1).
 */
export function formatCountUp(raw: string, _progress: number): string {
  return formatStatDisplay(raw);
}

export function pulsingAlpha(frame: number, fps: number, speed = 2.4): number {
  const t = frame / Math.max(1, fps);
  return 0.55 + 0.45 * Math.sin(t * Math.PI * speed);
}

/**
 * Returns a 0..1 emphasis pulse whenever the voiceover is actively speaking
 * one of the target keywords (numbers, metrics, entities, or hook words).
 */
export function getWordEmphasisPulse(
  wordTimings: WordTiming[] | undefined,
  timeSec: number,
  targets: string[] | undefined
): number {
  if (!wordTimings || wordTimings.length === 0 || !targets || targets.length === 0) {
    return 0;
  }
  const clean = (s: string) => s.toLowerCase().replace(/[^a-z0-9%$]/g, "");
  const targetSet = new Set(
    targets
      .flatMap((t) => t.split(/\s+/))
      .map(clean)
      .filter((t) => t.length >= 2 || /\d/.test(t))
  );
  if (targetSet.size === 0) return 0;

  let peak = 0;
  for (const w of wordTimings) {
    const cw = clean(w.word);
    if (!cw || !targetSet.has(cw)) continue;
    const mid = (w.start + w.end) * 0.5;
    const half = Math.max(0.18, (w.end - w.start) * 0.9);
    const dist = Math.abs(timeSec - mid);
    if (dist < half) {
      const p = 1 - dist / half;
      if (p > peak) peak = p;
    }
  }
  return Math.sin(peak * Math.PI * 0.5);
}
