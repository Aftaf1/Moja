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
  focusItemIdx?: number;
  subFrameMode?: string;
}

export const WorkflowDiagramBeat: React.FC<WorkflowDiagramBeatProps> = ({
  data,
  palette,
  startSec,
  endSec,
  focusItemIdx,
  subFrameMode,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / Math.max(1, fps);
  const localFrame = Math.max(0, frame - startSec * fps);

  const enter = spring({
    frame: localFrame,
    fps,
    config: SPRING_SNAPPY,
  });

  const stepWin = Math.max(0.45, (endSec - startSec) / 4);
  const timeIdx = Math.min(3, Math.max(0, Math.floor((time - startSec) / stepWin)));
  const activeIdx =
    subFrameMode === "stage_focus" && typeof focusItemIdx === "number"
      ? Math.min(3, Math.max(timeIdx, focusItemIdx))
      : timeIdx;
  const pulse = pulsingAlpha(frame, fps, 3.0);

  const nodeColors = [palette.primary, palette.secondary, palette.positive, palette.primary];
  const safeNodes = Array.isArray(data?.nodes) ? data.nodes.slice(0, 4) : [];

  // Smooth traveling signal dots along 1->2->4->3 circuit path
  const seg = (tVal: number) => tVal % 1;
  const d1 = seg(time * 0.9);
  const d2 = seg(time * 0.9 + 0.33);
  const d3 = seg(time * 0.9 + 0.66);

  return (
    <div
      style={{
        width: "100%",
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        transform: `translateY(${interpolate(enter, [0, 1], [28, 0])}px)`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard palette={palette} accentColor={palette.glow}>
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

        {/* 2x2 workflow tiles with SVG connector rails & traveling signal dots */}
        <div style={{ position: "relative" }}>
          <svg
            viewBox="0 0 860 280"
            preserveAspectRatio="none"
            style={{
              position: "absolute",
              inset: 0,
              width: "100%",
              height: "100%",
              pointerEvents: "none",
              zIndex: 0,
            }}
          >
            {/* Horizontal top connector 1 -> 2 */}
            <line x1="250" y1="68" x2="610" y2="68" stroke={palette.primary} strokeOpacity="0.35" strokeWidth="3" strokeDasharray="8 8" />
            {/* Vertical right connector 2 -> 4 */}
            <line x1="650" y1="90" x2="650" y2="195" stroke={palette.secondary} strokeOpacity="0.35" strokeWidth="3" strokeDasharray="8 8" />
            {/* Horizontal bottom connector 3 -> 4 */}
            <line x1="250" y1="212" x2="610" y2="212" stroke={palette.positive} strokeOpacity="0.35" strokeWidth="3" strokeDasharray="8 8" />
            {/* Vertical left connector 1 -> 3 */}
            <line x1="210" y1="90" x2="210" y2="195" stroke={palette.primary} strokeOpacity="0.3" strokeWidth="3" strokeDasharray="8 8" />

            {/* Traveling glowing signal dots */}
            <circle cx={250 + (610 - 250) * d1} cy="68" r="7" fill={palette.primary} opacity="0.95" />
            <circle cx="650" cy={90 + (195 - 90) * d2} r="7" fill={palette.secondary} opacity="0.95" />
            <circle cx={250 + (610 - 250) * d3} cy="212" r="7" fill={palette.positive} opacity="0.95" />
          </svg>

          <div
            style={{
              position: "relative",
              zIndex: 1,
              display: "grid",
              gridTemplateColumns: "1fr 1fr",
              gap: 32,
            }}
          >
            {safeNodes.map((node, idx) => {
              const pop = spring({
                frame: Math.max(0, localFrame - idx * 5),
                fps,
                config: SPRING_BOUNCY,
              });
              const countProg = interpolate(localFrame, [idx * 5, idx * 5 + 26], [0, 1], {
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
                      ? `linear-gradient(145deg, rgba(26, 38, 62, 0.95) 0%, ${palette.soft} 100%)`
                      : "rgba(12, 19, 34, 0.90)",
                    borderRadius: 26,
                    padding: "36px 28px",
                    boxShadow: isActive
                      ? `0 20px 46px rgba(2, 6, 18, 0.66), 0 0 38px ${c}44, inset 0 1px 0 ${c}88`
                      : "0 14px 32px rgba(2, 6, 18, 0.48)",
                    transform: `scale(${interpolate(pop, [0, 1], [0.84, isActive ? 1.04 : 1.0])})`,
                    opacity: pop,
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 16,
                      marginBottom: node.label ? 12 : 0,
                    }}
                  >
                    <span
                      style={{
                        width: 42,
                        height: 42,
                        flexShrink: 0,
                        borderRadius: 999,
                        backgroundColor: isActive ? c : "rgba(30,41,59,0.92)",
                        color: isActive ? "#050810" : PALETTE.textWhite,
                        fontSize: 21,
                        fontWeight: 900,
                        display: "inline-flex",
                        alignItems: "center",
                        justifyContent: "center",
                        boxShadow: isActive ? `0 0 24px ${c}` : "none",
                        opacity: isActive ? 0.8 + pulse * 0.2 : 1,
                      }}
                    >
                      {node.num ?? idx + 1}
                    </span>
                    {node.label ? (
                      <span
                        style={{
                          color: isActive ? c : PALETTE.textWhite,
                          fontSize: 25,
                          fontWeight: 900,
                          letterSpacing: 0.6,
                        }}
                      >
                        {node.label}
                      </span>
                    ) : (
                      <span
                        style={{
                          color: PALETTE.textWhite,
                          fontSize: 24,
                          fontWeight: 800,
                          lineHeight: 1.24,
                        }}
                      >
                        {formatCountUp(node.sub ?? "", countProg)}
                      </span>
                    )}
                  </div>
                  {node.label && node.sub ? (
                    <div
                      style={{
                        color: "#e2e8f0",
                        fontSize: 22,
                        fontWeight: 700,
                        lineHeight: 1.25,
                        paddingLeft: 58,
                      }}
                    >
                      {formatCountUp(node.sub ?? "", countProg)}
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>
        </div>
      </GlassCard>
    </div>
  );
};
