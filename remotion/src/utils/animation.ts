import { SpringConfig } from "remotion";

export const SPRING_SNAPPY: Partial<SpringConfig> = {
  damping: 13,
  stiffness: 210,
  mass: 0.72,
};

export const SPRING_BOUNCY: Partial<SpringConfig> = {
  damping: 11,
  stiffness: 190,
  mass: 0.78,
};

export const SPRING_SMOOTH: Partial<SpringConfig> = {
  damping: 16,
  stiffness: 140,
  mass: 0.85,
};

/**
 * Animates numeric values inside formatted labels like "100%", "+100%", "-15%",
 * "14.2K", "1573 PTS", or "$20/mo" from 0 up to the target value.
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
