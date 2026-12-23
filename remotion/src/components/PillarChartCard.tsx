import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, StepItem } from "../types";
import { SPRING_BOUNCY, SPRING_SNAPPY } from "../utils/animation";

interface PillarChartCardProps {
  title?: string;
  steps?: StepItem[];
  palette?: AccentPalette;
  startSec: number;
  endSec: number;
  focusItemIdx?: number;
  subFrameMode?: string;
}

/**
 * Frameless Rising 3D-feel Glowing Bars (NO outer container box!):
 * Theme-matched vertical pillars rising off a glowing horizon plane.
 */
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
  const safeSteps = Array.isArray(steps) ? steps.slice(0, 4) : [];
  const localFrame = Math.max(0, frame - startSec * fps);
  const enter = spring({ frame: localFrame, fps, config: SPRING_SNAPPY });

  const primary = palette?.primary ?? "#38bdf8";
  const secondary = palette?.secondary ?? "#fbbf24";
  const glow = palette?.glow ?? "rgba(56,189,248,0.5)";

  const stepWindow = Math.max(0.5, (endSec - startSec) / 4);
  const timeStep = Math.min(4, Math.max(1, Math.floor((time - startSec) / stepWindow) + 1));
  const activeStep =
    subFrameMode === "stage_focus" && typeof focusItemIdx === "number"
      ? Math.min(4, Math.max(timeStep, focusItemIdx + 1))
      : timeStep;

  return (
    <div
      style={{
        position: "absolute",
        top: 196,
        left: 48,
        right: 48,
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 24,
          padding: "0 6px",
        }}
      >
        <span
          style={{
            color: "#ffffff",
            fontSize: 26,
            fontWeight: 900,
            letterSpacing: 2.2,
            textShadow: "0 4px 16px rgba(0,0,0,0.7)",
          }}
        >
          {title || "KEY BREAKDOWN"}
        </span>
        <span
          style={{
            backgroundColor: primary,
            color: "#050811",
            fontSize: 18,
            fontWeight: 900,
            letterSpacing: 1.2,
            padding: "8px 20px",
            borderRadius: 999,
            boxShadow: `0 6px 24px ${glow}`,
          }}
        >
          STEP {activeStep} / {Math.max(1, safeSteps.length)}
        </span>
      </div>

      {/* Bars standing directly over horizon line */}
      <div
        style={{
          display: "flex",
          alignItems: "flex-end",
          justifyContent: "space-between",
          gap: 24,
          height: 360,
          padding: "0 8px",
          borderBottom: `3px solid ${primary}`,
          boxShadow: `0 18px 34px -22px ${glow}`,
        }}
      >
        {safeSteps.map((step, idx) => {
          const grow = spring({
            frame: Math.max(0, localFrame - idx * 4),
            fps,
            config: SPRING_BOUNCY,
          });
          const barHeight = Math.round(((step.heightPct || 50) / 100) * 280 * grow);
          const isActive = activeStep === idx + 1;
          const barCol = idx % 2 === 0 ? primary : secondary;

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
              <div
                style={{
                  width: 52,
                  height: 52,
                  borderRadius: "50%",
                  backgroundColor: isActive ? barCol : "rgba(0,0,0,0.65)",
                  border: `2px solid ${isActive ? "#ffffff" : barCol}`,
                  color: isActive ? "#050811" : "#ffffff",
                  fontSize: 25,
                  fontWeight: 900,
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  marginBottom: 12,
                  boxShadow: isActive ? `0 0 28px ${glow}` : "none",
                  transform: `scale(${isActive ? 1.12 : 1})`,
                }}
              >
                {step.num ?? idx + 1}
              </div>

              <div
                style={{
                  width: "100%",
                  height: Math.max(18, barHeight),
                  borderRadius: "20px 20px 0 0",
                  background: `linear-gradient(180deg, ${barCol} 0%, rgba(5,8,17,0.72) 100%)`,
                  borderTop: "3px solid #ffffff",
                  boxShadow: isActive ? `0 0 38px ${glow}` : "0 8px 24px rgba(0,0,0,0.45)",
                  opacity: isActive ? 1 : 0.72,
                }}
              />
            </div>
          );
        })}
      </div>

      {/* Crisp complete labels floating below horizon */}
      <div style={{ display: "flex", gap: 24, marginTop: 18, padding: "0 8px" }}>
        {safeSteps.map((step, idx) => {
          const isActive = activeStep === idx + 1;
          return (
            <div key={idx} style={{ flex: 1, textAlign: "center" }}>
              <div
                style={{
                  color: isActive ? primary : "rgba(255,255,255,0.72)",
                  fontSize: 16,
                  fontWeight: 900,
                  letterSpacing: 1.4,
                  marginBottom: 4,
                }}
              >
                {step.label}
              </div>
              <div
                style={{
                  color: "#ffffff",
                  fontSize: 21,
                  fontWeight: 800,
                  lineHeight: 1.2,
                  textShadow: "0 4px 12px rgba(0,0,0,0.75)",
                }}
              >
                {step.desc}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};
