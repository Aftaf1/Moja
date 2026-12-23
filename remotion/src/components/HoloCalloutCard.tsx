import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, BeatSubFrame, PALETTE } from "../types";
import {
  formatStatDisplay,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";
import { GlassCard } from "./GlassCard";

interface HoloCalloutCardProps {
  subFrame: BeatSubFrame;
  palette: AccentPalette;
  domain?: string;
}

/**
 * Zoomed Holographic Spotlight micro-frame (~1.1-2.2s):
 * Cuts cleanly inside any beat to spotlight the exact spoken figure, entity,
 * milestone, or policy fact inside the MojaWire holographic glass frame.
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

  const punch = spring({
    frame: localFrame,
    fps,
    config: SPRING_BOUNCY,
  });
  const statPop = spring({
    frame: Math.max(0, localFrame - 2),
    fps,
    config: SPRING_BOUNCY,
  });
  const detailPop = spring({
    frame: Math.max(0, localFrame - 5),
    fps,
    config: SPRING_SNAPPY,
  });

  const countProg = interpolate(localFrame, [2, 22], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const barProg = interpolate(localFrame, [0, totalFrames], [0.12, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const flash = interpolate(localFrame, [0, 9], [1, 0], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const live = pulsingAlpha(frame, fps, 3.2);

  const hero = formatStatDisplay((subFrame.statValue || subFrame.eyebrow || "").trim());
  const isLongHero = hero.length > 10;
  const cleanEyebrow = (subFrame.eyebrow || "").trim();
  const showEyebrow =
    cleanEyebrow.length > 0 && !/detail$/i.test(cleanEyebrow);

  return (
    <div
      style={{
        width: "100%",
        opacity: interpolate(punch, [0, 0.28, 1], [0.78, 1, 1]),
        transform: `scale(${interpolate(punch, [0, 1], [0.93, 1.0])}) translateY(${interpolate(
          punch,
          [0, 1],
          [14, 0]
        )}px)`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard palette={palette} flash={flash} accentColor={palette.glow}>
        {/* Top holographic telemetry bar */}
        {(showEyebrow || domain) && (
          <div
            style={{
              display: "flex",
              justifyContent: showEyebrow ? "space-between" : "flex-end",
              alignItems: "center",
              marginBottom: 20,
            }}
          >
            {showEyebrow ? (
              <span
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 10,
                  backgroundColor: palette.soft,
                  color: palette.primary,
                  fontSize: 18,
                  fontWeight: 900,
                  letterSpacing: 1.8,
                  padding: "7px 18px",
                  borderRadius: 999,
                  boxShadow: `0 0 22px ${palette.glow}`,
                }}
              >
                <span
                  style={{
                    width: 9,
                    height: 9,
                    borderRadius: 99,
                    backgroundColor: palette.primary,
                    opacity: live,
                  }}
                />
                {cleanEyebrow}
              </span>
            ) : null}

            {domain ? (
              <span
                style={{
                  color: palette.secondary,
                  fontSize: 18,
                  fontWeight: 800,
                  fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
                }}
              >
                {domain}
              </span>
            ) : null}
          </div>
        )}

        {/* Zoomed Hero Metric / Fact Callout (exact value without roll-up artifacts) */}
        <div
          style={{
            textAlign: "center",
            padding: "14px 10px 20px 10px",
            transform: `scale(${interpolate(statPop, [0, 1], [0.88, 1.0])})`,
            opacity: interpolate(statPop, [0, 1], [0.76, 1]),
          }}
        >
          <div
            style={{
              fontSize: isLongHero ? 64 : 84,
              fontWeight: 900,
              lineHeight: 1.04,
              letterSpacing: -1.8,
              background: `linear-gradient(95deg, #ffffff 10%, ${palette.primary} 56%, ${palette.secondary} 100%)`,
              WebkitBackgroundClip: "text",
              WebkitTextFillColor: "transparent",
              filter: `drop-shadow(0 0 28px ${palette.glow})`,
            }}
          >
            {hero}
          </div>

          {subFrame.statLabel ? (
            <div
              style={{
                marginTop: 12,
                color: palette.primary,
                fontSize: 22,
                fontWeight: 900,
                letterSpacing: 2.2,
              }}
            >
              {subFrame.statLabel}
            </div>
          ) : null}
        </div>

        {/* Exact spoken context rail */}
        <div
          style={{
            marginTop: 10,
            backgroundColor: "rgba(10, 16, 30, 0.72)",
            borderLeft: `5px solid ${palette.secondary}`,
            borderRadius: "0 18px 18px 0",
            padding: "20px 26px",
            color: PALETTE.textWhite,
            fontSize: 32,
            fontWeight: 800,
            lineHeight: 1.32,
            opacity: interpolate(detailPop, [0, 1], [0.74, 1]),
            transform: `translateY(${interpolate(detailPop, [0, 1], [10, 0])}px)`,
          }}
        >
          “{subFrame.detail || subFrame.headline}”
        </div>

        {/* Sub-frame micro-telemetry scrubber line */}
        <div
          style={{
            marginTop: 22,
            height: 5,
            borderRadius: 99,
            backgroundColor: "rgba(148, 163, 184, 0.20)",
            overflow: "hidden",
          }}
        >
          <div
            style={{
              width: `${Math.round(barProg * 100)}%`,
              height: "100%",
              background: `linear-gradient(90deg, ${palette.primary}, ${palette.secondary})`,
              boxShadow: `0 0 16px ${palette.glow}`,
            }}
          />
        </div>
      </GlassCard>
    </div>
  );
};
