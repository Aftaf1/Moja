import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PALETTE } from "../types";
import { pulsingAlpha, SPRING_BOUNCY, SPRING_SNAPPY } from "../utils/animation";
import { GlassCard } from "./GlassCard";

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
}

export const TimelineScrubberBeat: React.FC<TimelineScrubberBeatProps> = ({
  data,
  palette,
  startSec,
  endSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / Math.max(1, fps);
  const localFrame = Math.max(0, frame - startSec * fps);
  const durSec = Math.max(0.8, endSec - startSec);
  const prog = Math.max(0, Math.min(1, (time - startSec) / durSec));

  const enter = spring({
    frame: localFrame,
    fps,
    config: SPRING_SNAPPY,
  });
  const pulse = pulsingAlpha(frame, fps, 3.0);

  const safeEvents = Array.isArray(data?.events) ? data.events.slice(0, 4) : [];
  const activeIdx = Math.min(
    Math.max(0, safeEvents.length - 1),
    Math.floor(prog * safeEvents.length)
  );

  return (
    <div
      style={{
        width: "100%",
        opacity: interpolate(enter, [0, 0.3, 1], [0, 1, 1]),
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
            marginBottom: 30,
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
            {data?.title ?? "EVENT TIMELINE"}
          </span>
          <span
            style={{
              backgroundColor: palette.soft,
              color: palette.primary,
              fontSize: 17,
              fontWeight: 900,
              letterSpacing: 1.2,
              padding: "6px 18px",
              borderRadius: 999,
            }}
          >
            {data?.badge ?? `STAGE ${activeIdx + 1}/${Math.max(1, safeEvents.length)}`}
          </span>
        </div>

        {/* Animated horizontal scrubber rail */}
        <div
          style={{
            position: "relative",
            height: 8,
            borderRadius: 99,
            backgroundColor: "rgba(148, 163, 184, 0.22)",
            marginBottom: 28,
            overflow: "visible",
          }}
        >
          <div
            style={{
              width: `${Math.round(prog * 100)}%`,
              height: "100%",
              borderRadius: 99,
              background: `linear-gradient(90deg, ${palette.primary}, ${palette.secondary})`,
              boxShadow: `0 0 22px ${palette.glow}`,
            }}
          />
          <div
            style={{
              position: "absolute",
              left: `${Math.min(98, Math.max(2, prog * 100))}%`,
              top: "50%",
              width: 22,
              height: 22,
              marginLeft: -11,
              marginTop: -11,
              borderRadius: "50%",
              backgroundColor: "#ffffff",
              boxShadow: `0 0 24px ${palette.primary}, 0 0 8px #ffffff`,
              opacity: 0.8 + pulse * 0.2,
            }}
          />
        </div>

        {/* Vertical / 2x2 stepped timeline milestones */}
        <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
          {safeEvents.map((ev, idx) => {
            const pop = spring({
              frame: Math.max(0, localFrame - idx * 5),
              fps,
              config: SPRING_BOUNCY,
            });
            const isActive = idx === activeIdx;
            const isDone = idx < activeIdx;
            const accent = isActive ? palette.primary : isDone ? palette.positive : "rgba(148,163,184,0.45)";

            return (
              <div
                key={idx}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 18,
                  padding: "16px 20px",
                  borderRadius: 20,
                  background: isActive
                    ? `linear-gradient(95deg, ${palette.soft} 0%, rgba(15,23,42,0.75) 100%)`
                    : "rgba(15, 23, 42, 0.56)",
                  boxShadow: isActive
                    ? `0 12px 32px rgba(0,0,0,0.48), inset 0 0 0 1px ${palette.primary}66`
                    : "none",
                  opacity: pop * (isActive ? 1 : isDone ? 0.86 : 0.62),
                  transform: `translateX(${interpolate(pop, [0, 1], [-18, isActive ? 8 : 0])}px)`,
                }}
              >
                <span
                  style={{
                    minWidth: 52,
                    height: 36,
                    borderRadius: 12,
                    backgroundColor: isActive ? accent : "rgba(30,41,59,0.85)",
                    color: isActive ? "#050810" : PALETTE.textWhite,
                    fontSize: 17,
                    fontWeight: 900,
                    display: "inline-flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
                    boxShadow: isActive ? `0 0 20px ${palette.glow}` : "none",
                  }}
                >
                  {ev.tag ?? `0${idx + 1}`}
                </span>
                <div style={{ flex: 1 }}>
                  <div
                    style={{
                      color: isActive ? accent : PALETTE.textWhite,
                      fontSize: 19,
                      fontWeight: 900,
                      letterSpacing: 1.0,
                    }}
                  >
                    {ev.label}
                  </div>
                  <div
                    style={{
                      color: "#cbd5e1",
                      fontSize: 19,
                      fontWeight: 500,
                      lineHeight: 1.25,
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
      </GlassCard>
    </div>
  );
};
