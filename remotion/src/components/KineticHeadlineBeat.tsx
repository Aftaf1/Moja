import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PALETTE, WordTiming } from "../types";
import {
  formatStatDisplay,
  getWordEmphasisPulse,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";
import { GlassCard } from "./GlassCard";

interface KineticHeadlineBeatProps {
  data: {
    kicker?: string;
    headline?: string;
    keywords?: string[];
    subline?: string;
    domain?: string;
    statBadge?: string;
  };
  palette: AccentPalette;
  startSec: number;
  wordTimings?: WordTiming[];
  hookIntensity?: "normal" | "high" | "ultra";
}

const cleanTok = (s: string) => s.toLowerCase().replace(/[^a-z0-9%$]/g, "");

/**
 * Beat 1 Pattern-Interrupt Hook floating inside the MojaWire Holographic Glass Frame:
 * - Already crisp & visible on Frame 0 with instant accent glow flash + hookIntensity scale
 * - Sweeping gradient highlight across high-stakes tension keywords
 * - Safely bounded above the middle selection-box captions
 */
export const KineticHeadlineBeat: React.FC<KineticHeadlineBeatProps> = ({
  data,
  palette,
  startSec,
  wordTimings,
  hookIntensity = "high",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / Math.max(1, fps);
  const localFrame = Math.max(0, frame - Math.max(0, startSec) * fps);

  const hookZoom = spring({
    frame: localFrame,
    fps,
    config: hookIntensity === "ultra" ? { damping: 11, stiffness: 235, mass: 0.7 } : SPRING_SNAPPY,
  });
  const sweep = spring({
    frame: Math.max(0, localFrame - 2),
    fps,
    config: SPRING_BOUNCY,
  });
  const subPop = spring({
    frame: Math.max(0, localFrame - 6),
    fps,
    config: SPRING_SNAPPY,
  });

  const startZoom = hookIntensity === "ultra" ? 1.11 : hookIntensity === "normal" ? 1.04 : 1.075;
  const flashGain = hookIntensity === "ultra" ? 1.25 : hookIntensity === "normal" ? 0.65 : 1.0;

  // Frame-1 holographic flash pulse
  const frame1Flash = Math.min(
    1,
    interpolate(localFrame, [0, 12], [1, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    }) * flashGain
  );
  const live = pulsingAlpha(frame, fps, 3.2);
  const emphasis = getWordEmphasisPulse(wordTimings, time, data?.keywords);
  const scale = interpolate(hookZoom, [0, 1], [startZoom, 1.0]) + emphasis * 0.025;

  const words = (data?.headline ?? "").split(/\s+/).filter(Boolean);
  const kwTokens = new Set(
    (data?.keywords ?? [])
      .flatMap((k) => k.split(/\s+/))
      .map(cleanTok)
      .filter((t) => t.length >= 2 || /\d/.test(t))
  );

  return (
    <div
      style={{
        width: "100%",
        transform: `scale(${scale})`,
        transformOrigin: "50% 42%",
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard
        palette={palette}
        flash={frame1Flash}
        accentColor={palette.glow}
        style={{ padding: "36px 38px" }}
      >
        <div
          style={{
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            textAlign: "center",
          }}
        >
          {/* Top kicker telemetry pill */}
          <div
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 10,
              backgroundColor: palette.soft,
              padding: "8px 20px",
              borderRadius: 999,
              marginBottom: 24,
              boxShadow: `0 0 26px ${palette.glow}`,
            }}
          >
            <span
              style={{
                width: 9,
                height: 9,
                borderRadius: 99,
                backgroundColor: palette.primary,
                boxShadow: `0 0 12px ${palette.primary}`,
                opacity: live,
              }}
            />
            <span
              style={{
                color: palette.primary,
                fontSize: 18,
                fontWeight: 900,
                letterSpacing: 1.8,
              }}
            >
              {data?.kicker ?? "BREAKING BRIEF"}
            </span>
          </div>

          {/* Punchy kinetic hook headline with bright highlight sweep */}
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              justifyContent: "center",
              alignItems: "center",
              columnGap: 14,
              rowGap: 12,
              maxWidth: 880,
              fontSize: 62,
              fontWeight: 900,
              lineHeight: 1.13,
              letterSpacing: -1.5,
              color: "#f8fafc",
              textShadow: "0 12px 34px rgba(0, 0, 0, 0.72)",
            }}
          >
            {words.map((w, i) => {
              const isKw = kwTokens.has(cleanTok(w));
              const wPop = spring({
                frame: Math.max(0, localFrame - i * 1.4),
                fps,
                config: SPRING_SNAPPY,
              });
              if (!isKw) {
                return (
                  <span
                    key={i}
                    style={{
                      display: "inline-block",
                      transform: `translateY(${interpolate(wPop, [0, 1], [14, 0])}px)`,
                      opacity: interpolate(wPop, [0, 0.25, 1], [0.68, 1, 1]),
                    }}
                  >
                    {w}
                  </span>
                );
              }

              const sweepPct = Math.max(0, Math.min(1, sweep)) * 100;
              return (
                <span
                  key={i}
                  style={{
                    position: "relative",
                    display: "inline-block",
                    padding: "3px 15px 6px 15px",
                    color: sweepPct > 42 ? "#040810" : "#ffffff",
                    transform: `translateY(${interpolate(wPop, [0, 1], [14, 0])}px) scale(${1 + emphasis * 0.05})`,
                  }}
                >
                  <span
                    style={{
                      position: "absolute",
                      inset: 0,
                      borderRadius: 14,
                      background: `linear-gradient(95deg, ${palette.primary} 0%, ${palette.secondary} 100%)`,
                      clipPath: `inset(0 ${100 - sweepPct}% 0 0 round 14px)`,
                      boxShadow: `0 10px 36px ${palette.glow}`,
                      zIndex: 0,
                    }}
                  />
                  <span style={{ position: "relative", zIndex: 1 }}>{w}</span>
                </span>
              );
            })}
          </div>

          {/* Story context subline + concrete metric & source domain */}
          <div
            style={{
              marginTop: 28,
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              gap: 14,
              opacity: subPop,
              transform: `translateY(${interpolate(subPop, [0, 1], [14, 0])}px)`,
            }}
          >
            {data?.subline ? (
              <div
                style={{
                  maxWidth: 790,
                  color: "rgba(226, 232, 240, 0.84)",
                  fontSize: 23,
                  fontWeight: 600,
                  lineHeight: 1.32,
                }}
              >
                {data.subline}
              </div>
            ) : null}

            <div style={{ display: "flex", alignItems: "center", gap: 14 }}>
              {data?.statBadge ? (
                <span
                  style={{
                    backgroundColor: "rgba(15, 23, 42, 0.82)",
                    border: `1px solid ${palette.border}`,
                    color: PALETTE.textWhite,
                    fontSize: 17,
                    fontWeight: 800,
                    letterSpacing: 1.1,
                    padding: "6px 16px",
                    borderRadius: 999,
                    boxShadow: `0 8px 24px rgba(0,0,0,0.45)`,
                  }}
                >
                  {formatStatDisplay(data.statBadge)}
                </span>
              ) : null}
              {data?.domain ? (
                <span
                  style={{
                    color: palette.secondary,
                    fontSize: 18,
                    fontWeight: 700,
                    fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
                  }}
                >
                  {data.domain}
                </span>
              ) : null}
            </div>
          </div>
        </div>
      </GlassCard>
    </div>
  );
};
