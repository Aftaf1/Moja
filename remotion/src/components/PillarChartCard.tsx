import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PALETTE, StepItem } from "../types";
import { SPRING_BOUNCY, SPRING_SNAPPY } from "../utils/animation";
import { GlassCard } from "./GlassCard";

interface PillarChartCardProps {
  title?: string;
  steps?: StepItem[];
  palette?: AccentPalette;
  startSec: number;
  endSec: number;
  focusItemIdx?: number;
  subFrameMode?: string;
}

const PILLAR_COLORS = [
  { fill: "linear-gradient(180deg, #60a5fa 0%, #1d4ed8 100%)", glow: PALETTE.blue },
  { fill: "linear-gradient(180deg, #38bdf8 0%, #0284c7 100%)", glow: "#38bdf8" },
  { fill: "linear-gradient(180deg, #facc15 0%, #ca8a04 100%)", glow: PALETTE.yellow },
  { fill: "linear-gradient(180deg, #4ade80 0%, #15803d 100%)", glow: PALETTE.emerald },
];

export const PillarChartCard: React.FC<PillarChartCardProps> = ({
  title,
  steps,
  palette,
  startSec,
  endSec,
  focusItemIdx,
  subFrameMode,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  if (time < startSec || time > endSec) return null;
  const safeSteps = Array.isArray(steps) ? steps : [];

  const localFrame = Math.max(0, frame - startSec * fps);

  const enter = spring({
    frame: localFrame,
    fps,
    config: SPRING_SNAPPY,
  });

  // Highlight active step pill sequentially across the card window
  const stepWindow = Math.max(0.5, (endSec - startSec) / 4);
  const timeStep = Math.min(
    4,
    Math.max(1, Math.floor((time - startSec) / stepWindow) + 1)
  );
  const activeStep =
    subFrameMode === "stage_focus" && typeof focusItemIdx === "number"
      ? Math.min(4, Math.max(timeStep, focusItemIdx + 1))
      : timeStep;

  return (
    <div
      style={{
        position: "absolute",
        top: 192,
        left: 44,
        right: 44,
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        transform: `translateY(${interpolate(enter, [0, 1], [32, 0])}px)`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard palette={palette} accentColor={palette?.glow ?? "rgba(59, 130, 246, 0.52)"}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 26,
          }}
        >
          <span
            style={{
              color: PALETTE.textWhite,
              fontSize: 25,
              fontWeight: 900,
              letterSpacing: 1.8,
            }}
          >
            {title || "HOW IT WORKS"}
          </span>
          <span
            style={{
              backgroundColor: palette?.soft ?? "rgba(250, 204, 21, 0.18)",
              color: palette?.primary ?? PALETTE.yellow,
              fontSize: 20,
              fontWeight: 900,
              letterSpacing: 1,
              padding: "7px 20px",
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
            gap: 22,
            height: 330,
            padding: "0 6px",
            borderBottom: "1px solid rgba(255, 255, 255, 0.14)",
          }}
        >
          {safeSteps.slice(0, 4).map((step, idx) => {
            const grow = spring({
              frame: Math.max(0, localFrame - idx * 5),
              fps,
              config: SPRING_BOUNCY,
            });
            const barHeight = Math.round(((step.heightPct || 50) / 100) * 240 * grow);
            const palette = PILLAR_COLORS[idx % PILLAR_COLORS.length];
            const isActive = activeStep === idx + 1;

            return (
              <div
                key={step.num ?? idx}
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
                    backgroundColor: isActive ? palette.glow : "rgba(15, 23, 42, 0.85)",
                    color: isActive ? "#050810" : PALETTE.textWhite,
                    fontSize: 23,
                    fontWeight: 900,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    marginBottom: 10,
                    boxShadow: isActive
                      ? `0 0 26px ${palette.glow}`
                      : "0 6px 16px rgba(0,0,0,0.4)",
                    transform: `scale(${isActive ? 1.12 : 1})`,
                  }}
                >
                  {step.num ?? idx + 1}
                </div>

                {/* Rising pillar bar */}
                <div
                  style={{
                    width: "100%",
                    height: Math.max(14, barHeight),
                    borderRadius: "16px 16px 0 0",
                    background: palette.fill,
                    boxShadow: isActive
                      ? `0 0 34px ${palette.glow}88`
                      : `0 0 12px ${palette.glow}30`,
                    position: "relative",
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      position: "absolute",
                      top: 0,
                      left: 0,
                      right: 0,
                      height: 5,
                      backgroundColor: "rgba(255,255,255,0.68)",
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
            const labelPop = spring({
              frame: Math.max(0, localFrame - (6 + idx * 4)),
              fps,
              config: SPRING_SNAPPY,
            });
            const isActive = activeStep === idx + 1;
            const palette = PILLAR_COLORS[idx % PILLAR_COLORS.length];
            return (
              <div
                key={step.num ?? idx}
                style={{
                  flex: 1,
                  textAlign: "center",
                  opacity: labelPop,
                  transform: `translateY(${interpolate(labelPop, [0, 1], [12, 0])}px)`,
                }}
              >
                <div
                  style={{
                    color: isActive ? palette.glow : PALETTE.textWhite,
                    fontSize: 21,
                    fontWeight: 900,
                    letterSpacing: 0.4,
                    lineHeight: 1.18,
                  }}
                >
                  {step.label}
                </div>
                <div
                  style={{
                    color: "#cbd5e1",
                    fontSize: 19,
                    fontWeight: 600,
                    marginTop: 6,
                    lineHeight: 1.24,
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
