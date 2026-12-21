import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { PALETTE, StepItem } from "../types";
import { GlassCard } from "./GlassCard";

interface PillarChartCardProps {
  steps: StepItem[];
  startSec: number;
  endSec: number;
}

const PILLAR_COLORS = [
  { fill: "linear-gradient(180deg, #60a5fa 0%, #1d4ed8 100%)", glow: PALETTE.blue },
  { fill: "linear-gradient(180deg, #38bdf8 0%, #0284c7 100%)", glow: "#38bdf8" },
  { fill: "linear-gradient(180deg, #facc15 0%, #ca8a04 100%)", glow: PALETTE.yellow },
  { fill: "linear-gradient(180deg, #4ade80 0%, #15803d 100%)", glow: PALETTE.emerald },
];

export const PillarChartCard: React.FC<PillarChartCardProps> = ({
  steps,
  startSec,
  endSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  if (time < startSec || time > endSec) return null;
  const safeSteps = Array.isArray(steps) ? steps : [];

  const localFrame = frame - startSec * fps;
  const totalFrames = (endSec - startSec) * fps;

  const enter = spring({
    frame: localFrame,
    fps,
    config: { damping: 16, stiffness: 120 },
  });
  const fadeOut = interpolate(
    localFrame,
    [Math.max(0, totalFrames - 14), totalFrames],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  // Highlight active step pill sequentially across the card window
  const stepWindow = (endSec - startSec) / 4;
  const activeStep = Math.min(
    4,
    Math.max(1, Math.floor((time - startSec) / stepWindow) + 1)
  );

  return (
    <div
      style={{
        position: "absolute",
        top: 320,
        left: 62,
        right: 62,
        opacity: enter * fadeOut,
        transform: `translateY(${interpolate(enter, [0, 1], [44, 0])}px)`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard accentColor={PALETTE.blueBorder}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 24,
          }}
        >
          <span
            style={{
              color: PALETTE.textWhite,
              fontSize: 24,
              fontWeight: 900,
              letterSpacing: 1.5,
            }}
          >
            HOW IT WORKS
          </span>
          <span
            style={{
              backgroundColor: PALETTE.yellowSoft,
              border: `1.5px solid ${PALETTE.yellow}`,
              color: PALETTE.yellow,
              fontSize: 20,
              fontWeight: 900,
              letterSpacing: 1,
              padding: "6px 16px",
              borderRadius: 999,
            }}
          >
            STEP {activeStep}/4
          </span>
        </div>

        {/* Animated 4-step pillar chart */}
        <div
          style={{
            display: "flex",
            alignItems: "flex-end",
            justifyContent: "space-between",
            gap: 20,
            height: 280,
            padding: "0 6px",
            borderBottom: "2px solid rgba(148, 163, 184, 0.28)",
          }}
        >
          {safeSteps.slice(0, 4).map((step, idx) => {
            const grow = spring({
              frame: Math.max(0, localFrame - idx * 14),
              fps,
              config: { damping: 14, stiffness: 105 },
            });
            const barHeight = Math.round((step.heightPct / 100) * 240 * grow);
            const palette = PILLAR_COLORS[idx % PILLAR_COLORS.length];
            const isActive = activeStep === idx + 1;

            return (
              <div
                key={step.num}
                style={{
                  flex: 1,
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "flex-end",
                  height: "100%",
                }}
              >
                {/* Number badge floating above pillar */}
                <div
                  style={{
                    width: 44,
                    height: 44,
                    borderRadius: 999,
                    backgroundColor: isActive ? palette.glow : "rgba(15, 23, 42, 0.9)",
                    border: `2.5px solid ${palette.glow}`,
                    color: isActive ? "#050810" : PALETTE.textWhite,
                    fontSize: 24,
                    fontWeight: 900,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    marginBottom: 10,
                    boxShadow: isActive ? `0 0 22px ${palette.glow}` : "none",
                    transform: `scale(${isActive ? 1.1 : 1})`,
                  }}
                >
                  {step.num}
                </div>

                {/* Rising pillar bar */}
                <div
                  style={{
                    width: "100%",
                    height: Math.max(12, barHeight),
                    borderRadius: "14px 14px 0 0",
                    background: palette.fill,
                    boxShadow: isActive
                      ? `0 0 28px ${palette.glow}88`
                      : `0 0 10px ${palette.glow}33`,
                    position: "relative",
                    overflow: "hidden",
                  }}
                >
                  {/* Crisp glowing top cap */}
                  <div
                    style={{
                      position: "absolute",
                      top: 0,
                      left: 0,
                      right: 0,
                      height: 6,
                      backgroundColor: "rgba(255,255,255,0.6)",
                    }}
                  />
                </div>
              </div>
            );
          })}
        </div>

        {/* Concise step labels beneath each pillar */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            gap: 16,
            marginTop: 18,
          }}
        >
          {safeSteps.slice(0, 4).map((step, idx) => {
            const isActive = activeStep === idx + 1;
            const palette = PILLAR_COLORS[idx % PILLAR_COLORS.length];
            return (
              <div key={step.num} style={{ flex: 1, textAlign: "center" }}>
                <div
                  style={{
                    color: isActive ? palette.glow : PALETTE.textWhite,
                    fontSize: 18,
                    fontWeight: 900,
                    letterSpacing: 0.4,
                    lineHeight: 1.18,
                  }}
                >
                  {step.label}
                </div>
                <div
                  style={{
                    color: PALETTE.textMuted,
                    fontSize: 15,
                    fontWeight: 600,
                    marginTop: 4,
                    lineHeight: 1.2,
                  }}
                >
                  {step.desc}
                </div>
              </div>
            );
          })}
        </div>
      </GlassCard>
    </div>
  );
};
