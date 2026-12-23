import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette } from "../types";
import { pulsingAlpha, SPRING_BOUNCY, SPRING_SNAPPY } from "../utils/animation";

interface TimelineEvent {
  tag: string;
  label: string;
  desc: string;
}

interface TimelineScrubberBeatProps {
  data: {
    title?: string;
    badge?: string;
    events?: TimelineEvent[];
  };
  palette: AccentPalette;
  startSec: number;
  endSec: number;
  focusItemIdx?: number;
  subFrameMode?: string;
}

/**
 * Frameless Vertical Metro-Rail Timeline (NO enclosing rectangle box!):
 * Glowing vertical spine, bright numbered node orbs, and floating event plates.
 */
export const TimelineScrubberBeat: React.FC<TimelineScrubberBeatProps> = ({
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
  const durSec = Math.max(0.8, endSec - startSec);
  const rawProg = Math.max(0, Math.min(1, (time - startSec) / durSec));
  const prog = subFrameMode === "stage_focus" ? Math.max(0.7, rawProg) : rawProg;

  const enter = spring({ frame: localFrame, fps, config: SPRING_SNAPPY });
  const pulse = pulsingAlpha(frame, fps, 3.0);

  const safeEvents = Array.isArray(data?.events) ? data.events.slice(0, 4) : [];
  const timeActiveIdx = Math.min(
    Math.max(0, safeEvents.length - 1),
    Math.floor(prog * safeEvents.length)
  );
  const activeIdx =
    subFrameMode === "stage_focus" && typeof focusItemIdx === "number"
      ? Math.min(Math.max(0, safeEvents.length - 1), Math.max(timeActiveIdx, focusItemIdx))
      : timeActiveIdx;

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        padding: "16px 14px",
        opacity: interpolate(enter, [0, 0.3, 1], [0, 1, 1]),
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 28,
          padding: "0 6px",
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
          {data?.title ?? "WHAT HAPPENED"}
        </span>
        {data?.badge ? (
          <span
            style={{
              backgroundColor: palette.primary,
              color: "#050811",
              fontSize: 17,
              fontWeight: 900,
              letterSpacing: 1.4,
              padding: "7px 20px",
              borderRadius: 999,
              boxShadow: `0 6px 24px ${palette.glow}`,
            }}
          >
            {data.badge}
          </span>
        ) : null}
      </div>

      {/* Vertical glowing metro spine */}
      <div style={{ position: "relative", paddingLeft: 74 }}>
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            left: 26,
            top: 24,
            bottom: 24,
            width: 6,
            borderRadius: 99,
            backgroundColor: "rgba(255,255,255,0.16)",
          }}
        >
          <div
            style={{
              width: "100%",
              height: `${Math.round(prog * 100)}%`,
              borderRadius: 99,
              background: `linear-gradient(180deg, ${palette.primary}, ${palette.secondary})`,
              boxShadow: `0 0 22px ${palette.glow}`,
            }}
          />
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 24 }}>
          {safeEvents.map((ev, idx) => {
            const pop = spring({
              frame: Math.max(0, localFrame - idx * 4),
              fps,
              config: SPRING_BOUNCY,
            });
            const isActive = idx === activeIdx;
            return (
              <div
                key={idx}
                style={{
                  position: "relative",
                  display: "flex",
                  alignItems: "center",
                  padding: "24px 30px",
                  borderRadius: 24,
                  backgroundColor: isActive ? palette.primary : "rgba(0,0,0,0.58)",
                  border: isActive ? "2px solid #ffffff" : `1px solid ${palette.primary}55`,
                  backdropFilter: "blur(18px)",
                  boxShadow: isActive
                    ? `0 20px 48px ${palette.glow}`
                    : "0 14px 32px rgba(0,0,0,0.42)",
                  transform: `translateX(${interpolate(pop, [0, 1], [-22, isActive ? 10 : 0])}px)`,
                  opacity: pop,
                }}
              >
                {/* Metro node circle on vertical spine */}
                <span
                  style={{
                    position: "absolute",
                    left: -62,
                    width: 34,
                    height: 34,
                    borderRadius: "50%",
                    backgroundColor: isActive ? "#ffffff" : "#0b1120",
                    border: `4px solid ${isActive ? palette.primary : "rgba(255,255,255,0.45)"}`,
                    boxShadow: isActive ? `0 0 24px ${palette.glow}` : "none",
                    opacity: isActive ? 0.85 + pulse * 0.15 : 1,
                  }}
                />
                <span
                  style={{
                    color: isActive ? "rgba(5,8,17,0.72)" : palette.primary,
                    fontSize: 19,
                    fontWeight: 900,
                    letterSpacing: 1.6,
                    marginRight: 20,
                    flexShrink: 0,
                  }}
                >
                  {ev.tag}
                </span>
                <div style={{ minWidth: 0 }}>
                  <div
                    style={{
                      color: isActive ? "rgba(5,8,17,0.78)" : "rgba(255,255,255,0.68)",
                      fontSize: 16,
                      fontWeight: 900,
                      letterSpacing: 1.4,
                    }}
                  >
                    {ev.label}
                  </div>
                  <div
                    style={{
                      color: isActive ? "#050811" : "#ffffff",
                      fontSize: 30,
                      fontWeight: 900,
                      lineHeight: 1.18,
                      marginTop: 2,
                    }}
                  >
                    {ev.desc}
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
