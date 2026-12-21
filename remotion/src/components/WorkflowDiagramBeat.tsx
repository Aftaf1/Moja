import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PALETTE } from "../types";
import {
  formatCountUp,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";
import { GlassCard } from "./GlassCard";

interface WorkflowNode {
  num: number;
  label: string;
  sub: string;
}

interface WorkflowDiagramBeatProps {
  data: {
    title?: string;
    nodes?: WorkflowNode[];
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
    config: SPRING_SNAPPY,
  });

  const stepWin = Math.max(0.5, (endSec - startSec) / 4);
  const activeIdx = Math.min(3, Math.max(0, Math.floor((time - startSec) / stepWin)));
  const pulse = pulsingAlpha(frame, fps, 3.0);

  const nodeColors = [palette.primary, palette.secondary, palette.positive, palette.primary];
  const safeNodes = Array.isArray(data?.nodes) ? data.nodes : [];

  return (
    <div
      style={{
        width: "100%",
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        transform: `translateY(${interpolate(enter, [0, 1], [28, 0])}px)`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard accentColor={palette.glow}>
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
              fontSize: 23,
              fontWeight: 900,
              letterSpacing: 1.8,
            }}
          >
            {data?.title ?? "HOW IT FLOWS"}
          </span>
          <span
            style={{
              backgroundColor: palette.soft,
              color: palette.primary,
              fontSize: 17,
              fontWeight: 900,
              letterSpacing: 1,
              padding: "6px 16px",
              borderRadius: 999,
            }}
          >
            NODE {activeIdx + 1}/4
          </span>
        </div>

        {/* 2x2 borderless elevated workflow tiles with staggered pops */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 24,
            position: "relative",
          }}
        >
          {safeNodes.slice(0, 4).map((node, idx) => {
            const pop = spring({
              frame: Math.max(0, localFrame - idx * 5),
              fps,
              config: SPRING_BOUNCY,
            });
            const countProg = interpolate(localFrame, [idx * 5, idx * 5 + 28], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            });
            const isActive = idx === activeIdx;
            const c = nodeColors[idx % nodeColors.length];

            return (
              <div
                key={node.num ?? idx}
                style={{
                  position: "relative",
                  background: isActive
                    ? `linear-gradient(145deg, rgba(30, 41, 66, 0.9) 0%, ${palette.soft} 100%)`
                    : "rgba(15, 23, 42, 0.68)",
                  borderRadius: 24,
                  padding: "24px 22px",
                  boxShadow: isActive
                    ? `0 18px 42px rgba(2, 6, 18, 0.62), 0 0 36px ${c}44, inset 0 1px 0 ${c}88`
                    : "0 14px 30px rgba(2, 6, 18, 0.42)",
                  transform: `scale(${interpolate(pop, [0, 1], [0.84, isActive ? 1.04 : 1.0])})`,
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
                      backgroundColor: isActive ? c : "rgba(30,41,59,0.92)",
                      color: isActive ? "#050810" : PALETTE.textWhite,
                      fontSize: 20,
                      fontWeight: 900,
                      display: "inline-flex",
                      alignItems: "center",
                      justifyContent: "center",
                      boxShadow: isActive ? `0 0 22px ${c}` : "none",
                      opacity: isActive ? 0.8 + pulse * 0.2 : 1,
                    }}
                  >
                    {node.num ?? idx + 1}
                  </span>
                  <span
                    style={{
                      color: isActive ? c : PALETTE.textWhite,
                      fontSize: 23,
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
                    letterSpacing: 0.7,
                    paddingLeft: 52,
                  }}
                >
                  {formatCountUp(node.sub ?? "", countProg)}
                </div>
              </div>
            );
          })}
        </div>
      </GlassCard>
    </div>
  );
};
