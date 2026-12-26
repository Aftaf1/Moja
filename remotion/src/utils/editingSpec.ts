import React from "react";
import { BadgeStyle, FontStyle, PanDirection } from "../types";

export function getFontFamily(fontStyle?: FontStyle): string {
  if (fontStyle === "mono_tech") {
    return "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace";
  }
  if (fontStyle === "space_grotesk") {
    return "'Space Grotesk', 'Inter', -apple-system, BlinkMacSystemFont, sans-serif";
  }
  if (fontStyle === "editorial_tight") {
    return "'Inter', 'Helvetica Neue', Arial, sans-serif";
  }
  return "Inter, -apple-system, BlinkMacSystemFont, sans-serif";
}

export function getFontLetterSpacing(fontStyle?: FontStyle, base = -1.0): number {
  if (fontStyle === "mono_tech") return base - 0.6;
  if (fontStyle === "editorial_tight") return base - 1.2;
  if (fontStyle === "space_grotesk") return base - 0.4;
  return base;
}

export function getBadgeStyle(
  badgeStyle: BadgeStyle | undefined,
  primary: string,
  secondary: string
): React.CSSProperties {
  if (badgeStyle === "sharp_tag") {
    return {
      borderRadius: 6,
      backgroundColor: "rgba(8, 12, 24, 0.78)",
      border: `1.5px solid ${primary}`,
      borderLeft: `5px solid ${secondary}`,
    };
  }
  if (badgeStyle === "outline_glow") {
    return {
      borderRadius: 999,
      backgroundColor: "rgba(8, 12, 24, 0.35)",
      border: `1.5px solid ${primary}`,
      boxShadow: `0 0 22px ${primary}66, inset 0 0 12px ${primary}33`,
    };
  }
  if (badgeStyle === "neon_bar") {
    return {
      borderRadius: 10,
      background: `linear-gradient(95deg, ${primary}28 0%, rgba(8, 12, 24, 0.78) 100%)`,
      border: `1px solid ${primary}88`,
      boxShadow: `0 8px 24px ${primary}44`,
    };
  }
  return {
    borderRadius: 999,
    backgroundColor: "rgba(8, 12, 24, 0.62)",
    border: `1px solid ${primary}`,
    backdropFilter: "blur(16px)",
  };
}

export function getPanOffset(
  panDirection: PanDirection | undefined,
  progress: number,
  index: number,
  amp = 22
): { x: number; y: number } {
  const p = Math.max(0, Math.min(1, progress)) - 0.5;
  const dir =
    panDirection === "alternating"
      ? (["left", "right", "up", "down"][index % 4] as PanDirection)
      : panDirection || "center";
  if (dir === "left") return { x: -p * amp * 2, y: 0 };
  if (dir === "right") return { x: p * amp * 2, y: 0 };
  if (dir === "up") return { x: 0, y: -p * amp * 1.4 };
  if (dir === "down") return { x: 0, y: p * amp * 1.4 };
  return { x: 0, y: 0 };
}

export function getImpactShake(
  enabled: boolean | undefined,
  localFrame: number,
  durationFrames = 9,
  amp = 7
): { x: number; y: number } {
  if (!enabled || localFrame < 0 || localFrame >= durationFrames) {
    return { x: 0, y: 0 };
  }
  const decay = 1 - localFrame / durationFrames;
  return {
    x: Math.sin(localFrame * 3.1) * amp * decay,
    y: Math.cos(localFrame * 2.7) * (amp * 0.6) * decay,
  };
}

export function isValidHex(c?: string): boolean {
  return typeof c === "string" && /^#[0-9a-fA-F]{6}$/.test(c.trim());
}
