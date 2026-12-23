import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, WordTiming } from "../types";
import {
  formatStatDisplay,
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
  hookIntensity?: "normal" | "high" | "ultra";
}

const cleanTok = (s: string) => s.toLowerCase().replace(/[^a-z0-9%$]/g, "");

/**
 * Beat 1 Hook: Frameless full-width kinetic punch poster directly over the
 * animated story backdrop (NO enclosing dark-green box!), with instant zoom
 * impact, angled gradient keyword plates, and bold accent divider bar.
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
    frame: Math.max(0, localFrame - 5),
    fps,
    config: SPRING_SNAPPY,
  });

  const startZoom = hookIntensity === "ultra" ? 1.14 : hookIntensity === "normal" ? 1.05 : 1.09;
  const flashGain = hookIntensity === "ultra" ? 1.2 : hookIntensity === "normal" ? 0.6 : 0.95;
  const frame1Flash = Math.min(
    1,
    interpolate(localFrame, [0, 11], [1, 0], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    }) * flashGain
  );
  const live = pulsingAlpha(frame, fps, 3.6);
  const emphasis = getWordEmphasisPulse(wordTimings, time, data?.keywords);
  const scale = interpolate(hookZoom, [0, 1], [startZoom, 1.0]) + emphasis * 0.028;

  const words = (data?.headline ?? "").split(/\s+/).filter(Boolean);
  const kwTokens = new Set(
    (data?.keywords ?? [])
      .flatMap((k) => k.split(/\s+/))
      .map(cleanTok)
      .filter((t) => t.length >= 2 || /\d/.test(t))
  );

  const statBadge = formatStatDisplay((data?.statBadge || "").trim());

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        padding: "46px 18px 28px 18px",
        transform: `scale(${scale})`,
        transformOrigin: "50% 42%",
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        textAlign: "center",
      }}
    >
      {/* Opening radial burst glow (no rectangle border!) */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          inset: "0% 4%",
          borderRadius: "50%",
          background: `radial-gradient(ellipse at center, ${palette.primary}${
            Math.round((0.26 + frame1Flash * 0.34) * 255)
              .toString(16)
              .padStart(2, "0")
          } 0%, transparent 72%)`,
          filter: "blur(56px)",
          pointerEvents: "none",
          zIndex: 0,
        }}
      />

      {/* Top crisp pill kicker */}
      <div
        style={{
          position: "relative",
          zIndex: 2,
          display: "inline-flex",
          alignItems: "center",
          gap: 12,
          marginBottom: 26,
          padding: "10px 24px",
          borderRadius: 999,
          backgroundColor: "rgba(0, 0, 0, 0.38)",
          border: `1.5px solid ${palette.primary}`,
          boxShadow: `0 0 28px ${palette.glow}`,
        }}
      >
        <span
          style={{
            width: 10,
            height: 10,
            borderRadius: 99,
            backgroundColor: palette.primary,
            boxShadow: `0 0 14px ${palette.primary}`,
            opacity: live,
          }}
        />
        <span
          style={{
            color: "#ffffff",
            fontSize: 19,
            fontWeight: 900,
            letterSpacing: 2.2,
          }}
        >
          {data?.kicker ?? "DAILY BRIEF"}
        </span>
      </div>

      {/* Full-width kinetic punch headline directly over animated stage */}
      <div
        style={{
          position: "relative",
          zIndex: 2,
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          columnGap: 16,
          rowGap: 16,
          maxWidth: 960,
          fontSize: words.length <= 7 ? 74 : 66,
          fontWeight: 900,
          lineHeight: 1.09,
          letterSpacing: -2.0,
          color: "#ffffff",
          textShadow: "0 14px 40px rgba(0, 0, 0, 0.85)",
        }}
      >
        {words.map((w, i) => {
          const isKw = kwTokens.has(cleanTok(w));
          const wPop = spring({
            frame: Math.max(0, localFrame - i * 1.3),
            fps,
            config: SPRING_SNAPPY,
          });
          if (!isKw) {
            return (
              <span
                key={i}
                style={{
                  display: "inline-block",
                  transform: `translateY(${interpolate(wPop, [0, 1], [16, 0])}px)`,
                  opacity: interpolate(wPop, [0, 0.25, 1], [0.74, 1, 1]),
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
                padding: "4px 18px 8px 18px",
                color: sweepPct > 42 ? "#050811" : "#ffffff",
                transform: `translateY(${interpolate(wPop, [0, 1], [16, 0])}px) rotate(-1.5deg) scale(${
                  1 + emphasis * 0.06
                })`,
                textShadow: sweepPct > 42 ? "none" : "0 12px 32px rgba(0,0,0,0.8)",
              }}
            >
              <span
                style={{
                  position: "absolute",
                  inset: 0,
                  borderRadius: 16,
                  background: `linear-gradient(100deg, ${palette.primary} 0%, ${palette.secondary} 100%)`,
                  clipPath: `inset(0 ${100 - sweepPct}% 0 0 round 16px)`,
                  boxShadow: `0 12px 42px ${palette.glow}`,
                  zIndex: 0,
                }}
              />
              <span style={{ position: "relative", zIndex: 1 }}>{w}</span>
            </span>
          );
        })}
      </div>

      {/* Sharp horizontal laser accent bar */}
      <div
        style={{
          position: "relative",
          zIndex: 2,
          marginTop: 34,
          width: `${Math.round(interpolate(subPop, [0, 1], [40, 260]))}px`,
          height: 6,
          borderRadius: 99,
          background: `linear-gradient(90deg, ${palette.primary} 0%, ${palette.secondary} 100%)`,
          boxShadow: `0 0 24px ${palette.glow}`,
        }}
      />

      {/* Crisp stat badge & root domain */}
      <div
        style={{
          position: "relative",
          zIndex: 2,
          marginTop: 26,
          display: "inline-flex",
          alignItems: "center",
          gap: 16,
          opacity: interpolate(subPop, [0, 1], [0.65, 1]),
          transform: `translateY(${interpolate(subPop, [0, 1], [12, 0])}px)`,
        }}
      >
        {statBadge ? (
          <span
            style={{
              backgroundColor: palette.primary,
              color: "#050811",
              fontSize: 24,
              fontWeight: 900,
              letterSpacing: 1.0,
              padding: "9px 22px",
              borderRadius: 999,
              boxShadow: `0 10px 30px ${palette.glow}`,
            }}
          >
            {statBadge}
          </span>
        ) : null}
        {data?.domain ? (
          <span
            style={{
              color: "rgba(255,255,255,0.88)",
              fontSize: 21,
              fontWeight: 700,
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
              textShadow: "0 4px 16px rgba(0,0,0,0.8)",
            }}
          >
            {data.domain}
          </span>
        ) : null}
      </div>
    </div>
  );
};
