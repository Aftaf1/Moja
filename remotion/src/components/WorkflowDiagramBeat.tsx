import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette } from "../types";
import { SPRING_BOUNCY, SPRING_SNAPPY } from "../utils/animation";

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

/**
 * Frameless Floating Connected Step Nodes:
 * Staggered rounded pills linked by glowing animated curved SVG rails
 * and moving energy pulses (NO enclosing rectangle box!).
 */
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

  const enter = spring({ frame: localFrame, fps, config: SPRING_SNAPPY });
  const stepWin = Math.max(0.45, (endSec - startSec) / 4);
  const timeIdx = Math.min(3, Math.max(0, Math.floor((time - startSec) / stepWin)));
  const activeIdx =
    subFrameMode === "stage_focus" && typeof focusItemIdx === "number"
      ? Math.min(3, Math.max(timeIdx, focusItemIdx))
      : timeIdx;

  const safeNodes = Array.isArray(data?.nodes) ? data.nodes.slice(0, 4) : [];
  const d1 = (time * 0.9) % 1;
  const d2 = (time * 0.9 + 0.35) % 1;
  const d3 = (time * 0.9 + 0.7) % 1;

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        padding: "16px 8px",
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 28,
          padding: "0 12px",
        }}
      >
        <span
          style={{
            color: "#ffffff",
            fontSize: 25,
            fontWeight: 900,
            letterSpacing: 2.2,
            textShadow: "0 4px 16px rgba(0,0,0,0.7)",
          }}
        >
          {data?.title ?? "HOW IT FLOWS"}
        </span>
        <span
          style={{
            backgroundColor: palette.primary,
            color: "#050811",
            fontSize: 18,
            fontWeight: 900,
            letterSpacing: 1.2,
            padding: "8px 20px",
            borderRadius: 999,
            boxShadow: `0 6px 24px ${palette.glow}`,
          }}
        >
          {activeIdx + 1} / {Math.max(1, safeNodes.length)}
        </span>
      </div>

      {/* Frameless staggered 2x2 connected flow nodes */}
      <div style={{ position: "relative" }}>
        <svg
          viewBox="0 0 960 440"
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
          <path d="M 240 105 C 460 105, 500 105, 720 105" fill="none" stroke={palette.primary} strokeOpacity="0.55" strokeWidth="4" strokeDasharray="10 10" />
          <path d="M 720 135 C 720 220, 240 210, 240 325" fill="none" stroke={palette.secondary} strokeOpacity="0.55" strokeWidth="4" strokeDasharray="10 10" />
          <path d="M 240 325 C 460 325, 500 325, 720 325" fill="none" stroke={palette.primary} strokeOpacity="0.55" strokeWidth="4" strokeDasharray="10 10" />
          <circle cx={240 + 480 * d1} cy="105" r="9" fill="#ffffff" />
          <circle cx={720 - 480 * d2} cy={135 + 190 * d2} r="9" fill={palette.secondary} />
          <circle cx={240 + 480 * d3} cy="325" r="9" fill={palette.primary} />
        </svg>

        <div
          style={{
            position: "relative",
            zIndex: 1,
            display: "grid",
            gridTemplateColumns: "1fr 1fr",
            gap: 38,
          }}
        >
          {safeNodes.map((node, idx) => {
            const pop = spring({
              frame: Math.max(0, localFrame - idx * 4),
              fps,
              config: SPRING_BOUNCY,
            });
            const isActive = idx === activeIdx;
            const c = idx % 2 === 0 ? palette.primary : palette.secondary;

            return (
              <div
                key={node.num ?? idx}
                style={{
                  background: isActive ? c : "rgba(0, 0, 0, 0.62)",
                  border: `2px solid ${isActive ? "#ffffff" : `${c}88`}`,
                  borderRadius: 999,
                  padding: "36px 34px",
                  backdropFilter: "blur(18px)",
                  display: "flex",
                  alignItems: "center",
                  gap: 20,
                  boxShadow: isActive
                    ? `0 22px 54px ${palette.glow}, 0 0 38px ${c}80`
                    : "0 18px 40px rgba(0,0,0,0.46)",
                  transform: `translateY(${idx % 2 === 1 ? 26 : 0}px) scale(${interpolate(
                    pop,
                    [0, 1],
                    [0.84, isActive ? 1.05 : 1.0]
                  )})`,
                  opacity: pop,
                }}
              >
                <span
                  style={{
                    width: 52,
                    height: 52,
                    flexShrink: 0,
                    borderRadius: "50%",
                    backgroundColor: isActive ? "#050811" : c,
                    color: isActive ? c : "#050811",
                    fontSize: 25,
                    fontWeight: 900,
                    display: "inline-flex",
                    alignItems: "center",
                    justifyContent: "center",
                  }}
                >
                  {node.num ?? idx + 1}
                </span>
                <div style={{ minWidth: 0 }}>
                  {node.label ? (
                    <div
                      style={{
                        color: isActive ? "rgba(5,8,17,0.75)" : c,
                        fontSize: 16,
                        fontWeight: 900,
                        letterSpacing: 1.5,
                        marginBottom: 4,
                      }}
                    >
                      {node.label}
                    </div>
                  ) : null}
                  <div
                    style={{
                      color: isActive ? "#050811" : "#ffffff",
                      fontSize: 28,
                      fontWeight: 900,
                      lineHeight: 1.2,
                    }}
                  >
                    {node.sub}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};
