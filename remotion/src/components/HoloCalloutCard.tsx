import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, BeatSubFrame } from "../types";
import {
  formatStatDisplay,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";

interface HoloCalloutCardProps {
  subFrame: BeatSubFrame;
  palette: AccentPalette;
  domain?: string;
}

/**
 * Floating Oversized Stat/Fact Spotlight (~1.2-2.2s micro-frame):
 * Frameless massive gradient metric over a radial halo + compact caption plate
 * beneath — sharp contrast against window, comparison, and flow cards.
 */
export const HoloCalloutCard: React.FC<HoloCalloutCardProps> = ({
  subFrame,
  palette,
  domain,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const localFrame = Math.max(0, frame - subFrame.startSec * fps);
  const totalFrames = Math.max(12, (subFrame.endSec - subFrame.startSec) * fps);

  const punch = spring({ frame: localFrame, fps, config: SPRING_BOUNCY });
  const statPop = spring({ frame: Math.max(0, localFrame - 2), fps, config: SPRING_BOUNCY });
  const detailPop = spring({ frame: Math.max(0, localFrame - 5), fps, config: SPRING_SNAPPY });

  const barProg = interpolate(localFrame, [0, totalFrames], [0.1, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const live = pulsingAlpha(frame, fps, 3.2);

  const hero = formatStatDisplay((subFrame.statValue || subFrame.eyebrow || "").trim());
  const isLongHero = hero.length > 10;
  const cleanEyebrow = (subFrame.eyebrow || "").trim();
  const showEyebrow = cleanEyebrow.length > 0 && !/detail$/i.test(cleanEyebrow);

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        padding: "36px 24px 20px 24px",
        opacity: interpolate(punch, [0, 0.28, 1], [0.8, 1, 1]),
        transform: `scale(${interpolate(punch, [0, 1], [0.9, 1.0])}) translateY(${interpolate(
          punch,
          [0, 1],
          [16, 0]
        )}px)`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        textAlign: "center",
      }}
    >
      {/* Dramatic floating backlight halo (no rectangle border!) */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: 20,
          left: "12%",
          right: "12%",
          height: 290,
          borderRadius: "50%",
          background: `radial-gradient(ellipse, ${palette.glow} 0%, transparent 72%)`,
          filter: "blur(60px)",
          opacity: 0.72,
          pointerEvents: "none",
        }}
      />

      {showEyebrow && (
        <div
          style={{
            position: "relative",
            zIndex: 2,
            display: "inline-flex",
            alignItems: "center",
            gap: 10,
            padding: "8px 22px",
            borderRadius: 999,
            backgroundColor: palette.primary,
            color: "#050811",
            fontSize: 18,
            fontWeight: 900,
            letterSpacing: 2.0,
            marginBottom: 18,
            boxShadow: `0 8px 28px ${palette.glow}`,
          }}
        >
          <span
            style={{
              width: 8,
              height: 8,
              borderRadius: 99,
              backgroundColor: "#050811",
              opacity: live,
            }}
          />
          {cleanEyebrow}
        </div>
      )}

      {/* Oversized hero figure / phrase */}
      <div
        style={{
          position: "relative",
          zIndex: 2,
          fontSize: isLongHero ? 82 : 118,
          fontWeight: 900,
          lineHeight: 0.98,
          letterSpacing: -3.0,
          background: `linear-gradient(100deg, #ffffff 15%, ${palette.primary} 62%, ${palette.secondary} 100%)`,
          WebkitBackgroundClip: "text",
          WebkitTextFillColor: "transparent",
          filter: `drop-shadow(0 12px 38px ${palette.glow})`,
          transform: `scale(${interpolate(statPop, [0, 1], [0.85, 1.0])})`,
        }}
      >
        {hero}
      </div>

      {subFrame.statLabel ? (
        <div
          style={{
            position: "relative",
            zIndex: 2,
            marginTop: 14,
            color: "#f8fafc",
            fontSize: 24,
            fontWeight: 900,
            letterSpacing: 2.8,
            textShadow: "0 6px 20px rgba(0,0,0,0.8)",
          }}
        >
          {subFrame.statLabel}
        </div>
      ) : null}

      {/* Sleek compact floating pill caption */}
      <div
        style={{
          position: "relative",
          zIndex: 2,
          marginTop: 32,
          maxWidth: 880,
          padding: "20px 34px",
          borderRadius: 22,
          backgroundColor: "rgba(0, 0, 0, 0.56)",
          borderLeft: `6px solid ${palette.primary}`,
          backdropFilter: "blur(18px)",
          color: "#f8fafc",
          fontSize: 31,
          fontWeight: 800,
          lineHeight: 1.28,
          boxShadow: "0 18px 46px rgba(0,0,0,0.48)",
          opacity: interpolate(detailPop, [0, 1], [0.7, 1]),
          transform: `translateY(${interpolate(detailPop, [0, 1], [12, 0])}px)`,
        }}
      >
        {subFrame.detail || subFrame.headline}
        {domain ? (
          <div
            style={{
              marginTop: 8,
              color: palette.primary,
              fontSize: 17,
              fontWeight: 700,
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
            }}
          >
            {domain}
          </div>
        ) : null}
      </div>

      {/* Slim progress tick */}
      <div
        style={{
          position: "relative",
          zIndex: 2,
          marginTop: 20,
          width: 320,
          height: 5,
          borderRadius: 99,
          backgroundColor: "rgba(255,255,255,0.18)",
          overflow: "hidden",
        }}
      >
        <div
          style={{
            width: `${Math.round(barProg * 100)}%`,
            height: "100%",
            background: `linear-gradient(90deg, ${palette.primary}, ${palette.secondary})`,
          }}
        />
      </div>
    </div>
  );
};
