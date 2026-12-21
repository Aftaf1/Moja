import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PALETTE, WordTiming } from "../types";
import {
  getWordEmphasisPulse,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";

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
}

const cleanTok = (s: string) => s.toLowerCase().replace(/[^a-z0-9%$]/g, "");

/**
 * Frame-1 visual hook module: starts ALREADY in motion with a snappy
 * scale 1.08 -> 1.0 settle and a bright sweeping highlight bar across the
 * 1–3 keyword hook phrase.
 */
export const KineticHeadlineBeat: React.FC<KineticHeadlineBeatProps> = ({
  data,
  palette,
  startSec,
  wordTimings,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / Math.max(1, fps);
  const localFrame = Math.max(0, frame - Math.max(0, startSec) * fps);

  // Already readable on frame 0 — snappy spring zoom 1.08 -> 1.0
  const hookZoom = spring({
    frame: localFrame,
    fps,
    config: SPRING_SNAPPY,
  });
  const sweep = spring({
    frame: Math.max(0, localFrame - 3),
    fps,
    config: SPRING_BOUNCY,
  });
  const subPop = spring({
    frame: Math.max(0, localFrame - 8),
    fps,
    config: SPRING_SNAPPY,
  });

  const live = pulsingAlpha(frame, fps, 3.0);
  const emphasis = getWordEmphasisPulse(wordTimings, time, data?.keywords);
  const scale = interpolate(hookZoom, [0, 1], [1.08, 1.0]) + emphasis * 0.028;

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
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        textAlign: "center",
        padding: "24px 12px",
      }}
    >
      {/* Top kicker badge */}
      <div
        style={{
          display: "inline-flex",
          alignItems: "center",
          gap: 10,
          backgroundColor: palette.soft,
          padding: "9px 22px",
          borderRadius: 999,
          marginBottom: 28,
          boxShadow: `0 0 28px ${palette.glow}`,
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
            fontSize: 19,
            fontWeight: 900,
            letterSpacing: 1.8,
          }}
        >
          {data?.kicker ?? "BREAKING BRIEF"}
        </span>
      </div>

      {/* Punchy full-bleed kinetic hook headline with bright highlight sweep */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          columnGap: 16,
          rowGap: 14,
          maxWidth: 960,
          fontSize: 74,
          fontWeight: 900,
          lineHeight: 1.12,
          letterSpacing: -1.8,
          color: "#f8fafc",
          textShadow: "0 14px 44px rgba(0, 0, 0, 0.72)",
        }}
      >
        {words.map((w, i) => {
          const isKw = kwTokens.has(cleanTok(w));
          const wPop = spring({
            frame: Math.max(0, localFrame - i * 1.5),
            fps,
            config: SPRING_SNAPPY,
          });
          if (!isKw) {
            return (
              <span
                key={i}
                style={{
                  display: "inline-block",
                  transform: `translateY(${interpolate(wPop, [0, 1], [18, 0])}px)`,
                  opacity: interpolate(wPop, [0, 0.25, 1], [0.55, 1, 1]),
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
                padding: "4px 16px 8px 16px",
                color: sweepPct > 42 ? "#040810" : "#ffffff",
                transform: `translateY(${interpolate(wPop, [0, 1], [16, 0])}px) scale(${1 + emphasis * 0.05})`,
              }}
            >
              <span
                style={{
                  position: "absolute",
                  inset: 0,
                  borderRadius: 16,
                  background: `linear-gradient(95deg, ${palette.primary} 0%, ${palette.secondary} 100%)`,
                  clipPath: `inset(0 ${100 - sweepPct}% 0 0 round 16px)`,
                  boxShadow: `0 10px 42px ${palette.glow}`,
                  zIndex: 0,
                }}
              />
              <span style={{ position: "relative", zIndex: 1 }}>{w}</span>
            </span>
          );
        })}
      </div>

      {/* Subtle article context line + stat chip beneath hook */}
      <div
        style={{
          marginTop: 34,
          display: "flex",
          flexDirection: "column",
          alignItems: "center",
          gap: 14,
          opacity: subPop,
          transform: `translateY(${interpolate(subPop, [0, 1], [18, 0])}px)`,
        }}
      >
        {data?.subline ? (
          <div
            style={{
              maxWidth: 820,
              color: "rgba(226, 232, 240, 0.78)",
              fontSize: 25,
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
                backgroundColor: "rgba(15, 23, 42, 0.76)",
                color: PALETTE.textWhite,
                fontSize: 18,
                fontWeight: 800,
                letterSpacing: 1.1,
                padding: "7px 18px",
                borderRadius: 999,
                boxShadow: "0 10px 26px rgba(0,0,0,0.4)",
              }}
            >
              {data.statBadge}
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
  );
};
