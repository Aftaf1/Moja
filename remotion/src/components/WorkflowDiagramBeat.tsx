import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PALETTE } from "../types";
import { GlassCard } from "./GlassCard";

interface WorkflowNode {
  num: number;
  label: string;
  sub: string;
}

interface WorkflowDiagramBeatProps {
  data: {
    title: string;
    nodes: WorkflowNode[];
  };
  palette: AccentPalette;
  startSec: number;
  endSec: number;
}

export const WorkflowDiagramBeat: React.FC<WorkflowDiagramBeatProps> = ({
  data,
  palette,
  startSec,
  endSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;
  const localFrame = Math.max(0, frame - startSec * fps);

  const enter = spring({
    frame: localFrame,
    fps,
    config: { damping: 14, stiffness: 120 },
  });

  const stepWin = Math.max(0.5, (endSec - startSec) / 4);
  const activeIdx = Math.min(3, Math.max(0, Math.floor((time - startSec) / stepWin)));

  const nodeColors = [palette.primary, palette.secondary, palette.positive, palette.primary];

  return (
    <div
      style={{
        width: "100%",
        opacity: enter,
        transform: `translateY(${interpolate(enter, [0, 1], [32, 0])}px)`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard accentColor={palette.border}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 28,
          }}
        >
          <span
            style={{
              color: PALETTE.textWhite,
              fontSize: 24,
              fontWeight: 900,
              letterSpacing: 1.6,
            }}
          >
            {data.title}
          </span>
          <span
            style={{
              backgroundColor: palette.soft,
              border: `1.5px solid ${palette.primary}`,
              color: palette.primary,
              fontSize: 18,
              fontWeight: 900,
              padding: "6px 14px",
              borderRadius: 999,
            }}
          >
            NODE {activeIdx + 1}/4
          </span>
        </div>

        {/* 2x2 stepped workflow diagram with animated glowing connectors */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 28,
            position: "relative",
          }}
        >
          {(data?.nodes ?? []).slice(0, 4).map((node, idx) => {
            const pop = spring({
              frame: Math.max(0, localFrame - idx * 10),
              fps,
              config: { damping: 13, stiffness: 130 },
            });
            const isActive = idx === activeIdx;
            const c = nodeColors[idx % nodeColors.length];

            return (
              <div
                key={node.num}
                style={{
                  position: "relative",
                  backgroundColor: isActive
                    ? "rgba(30, 41, 66, 0.92)"
                    : "rgba(15, 23, 42, 0.78)",
                  border: `2.5px solid ${isActive ? c : "rgba(148,163,184,0.28)"}`,
                  borderRadius: 22,
                  padding: "24px 22px",
                  boxShadow: isActive ? `0 0 32px ${c}55` : "none",
                  transform: `scale(${interpolate(pop, [0, 1], [0.85, isActive ? 1.04 : 1.0])})`,
                  opacity: pop,
                }}
              >
                <div
                  style={{
                    display: "flex",
                    alignItems: "center",
                    gap: 14,
                    marginBottom: 10,
                  }}
                >
                  <span
                    style={{
                      width: 38,
                      height: 38,
                      borderRadius: 999,
                      backgroundColor: isActive ? c : "rgba(30,41,59,0.9)",
                      border: `2px solid ${c}`,
                      color: isActive ? "#050810" : PALETTE.textWhite,
                      fontSize: 20,
                      fontWeight: 900,
                      display: "inline-flex",
                      alignItems: "center",
                      justifyContent: "center",
                    }}
                  >
                    {node.num}
                  </span>
                  <span
                    style={{
                      color: isActive ? c : PALETTE.textWhite,
                      fontSize: 24,
                      fontWeight: 900,
                    }}
                  >
                    {node.label}
                  </span>
                </div>
                <div
                  style={{
                    color: "#cbd5e1",
                    fontSize: 19,
                    fontWeight: 700,
                    letterSpacing: 0.8,
                    paddingLeft: 52,
                  }}
                >
                  {node.sub}
                </div>
              </div>
            );
          })}
        </div>
      </GlassCard>
    </div>
  );
};
