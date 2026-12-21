import { SpringConfig } from "remotion";
import { WordTiming } from "../types";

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

/**
 * Animates numeric values inside formatted labels like "100%", "+100%", "-15%",
 * "14.2K", "490 PTS", or "$20/mo" from 0 up to the target value.
 */
export function formatCountUp(raw: string, progress: number): string {
  if (!raw) return "";
  const p = Math.max(0, Math.min(1, progress));
  if (p >= 0.995) return raw;

  const m = raw.match(/^([^0-9]*)(\d+(?:\.\d+)?)(.*)$/);
  if (!m) return raw;

  const [, prefix, numStr, suffix] = m;
  const target = parseFloat(numStr);
  if (!Number.isFinite(target)) return raw;

  const hasDecimal = numStr.includes(".");
  const eased = 1 - Math.pow(1 - p, 3);
  const current = target * eased;
  const formatted = hasDecimal
    ? current.toFixed(numStr.split(".")[1].length)
    : Math.round(current).toString();
  return `${prefix}${formatted}${suffix}`;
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
