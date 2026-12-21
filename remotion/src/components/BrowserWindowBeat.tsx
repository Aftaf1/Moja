import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PALETTE } from "../types";
import { GlassCard } from "./GlassCard";

interface BrowserWindowBeatProps {
  data: {
    url: string;
    title: string;
    snippet: string;
    sourceName: string;
    ctaLabel: string;
    statusPill: string;
  };
  palette: AccentPalette;
  startSec: number;
  endSec: number;
}

export const BrowserWindowBeat: React.FC<BrowserWindowBeatProps> = ({
  data,
  palette,
  startSec,
  endSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const localFrame = Math.max(0, frame - startSec * fps);
  const durFrames = Math.max(1, (endSec - startSec) * fps);

  const enter = spring({
    frame: localFrame,
    fps,
    config: { damping: 14, stiffness: 120 },
  });

  // Animated cursor glides to the CTA button around 45% of beat and clicks
  const clickFrame = Math.round(Math.min(1.85 * fps, durFrames * 0.55));
  const cursorMove = spring({
    frame: Math.max(0, localFrame - 12),
    fps,
    config: { damping: 16, stiffness: 90 },
  });

  const cx = interpolate(cursorMove, [0, 1], [680, 185]);
  const cy = interpolate(cursorMove, [0, 1], [340, 298]);

  const isAfterClick = localFrame >= clickFrame;
  const rippleProgress = interpolate(
    localFrame,
    [clickFrame, clickFrame + 22],
    [0, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );
  const btnPress = interpolate(
    localFrame,
    [clickFrame - 2, clickFrame + 3, clickFrame + 10],
    [1, 0.94, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        opacity: enter,
        transform: `translateY(${interpolate(enter, [0, 1], [36, 0])}px) scale(${interpolate(
          enter,
          [0, 1],
          [0.95, 1]
        )})`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard accentColor={palette.border} style={{ padding: 0 }}>
        {/* macOS browser window chrome */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            padding: "18px 24px",
            backgroundColor: "rgba(15, 23, 42, 0.92)",
            borderBottom: "1.5px solid rgba(148,163,184,0.22)",
          }}
        >
          <div style={{ display: "flex", gap: 9 }}>
            <span style={{ width: 14, height: 14, borderRadius: 99, backgroundColor: "#fb7185" }} />
            <span style={{ width: 14, height: 14, borderRadius: 99, backgroundColor: "#facc15" }} />
            <span style={{ width: 14, height: 14, borderRadius: 99, backgroundColor: "#4ade80" }} />
          </div>
          <div
            style={{
              flex: 1,
              backgroundColor: "rgba(30, 41, 59, 0.85)",
              borderRadius: 999,
              padding: "8px 18px",
              color: "#cbd5e1",
              fontSize: 18,
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
              overflow: "hidden",
              whiteSpace: "nowrap",
              textOverflow: "ellipsis",
            }}
          >
            {data.url}
          </div>
        </div>

        {/* Browser page body */}
        <div style={{ position: "relative", padding: "34px 36px 40px 36px" }}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              marginBottom: 20,
            }}
          >
            <span
              style={{
                color: palette.primary,
                fontSize: 20,
                fontWeight: 900,
                letterSpacing: 1.5,
              }}
            >
              {(data?.sourceName ?? "AI NEWS").toUpperCase()}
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
              {data.statusPill}
            </span>
          </div>

          <div
            style={{
              color: PALETTE.textWhite,
              fontSize: 40,
              fontWeight: 900,
              lineHeight: 1.18,
              marginBottom: 18,
            }}
          >
            {data.title}
          </div>

          <div
            style={{
              color: "#cbd5e1",
              fontSize: 23,
              fontWeight: 500,
              lineHeight: 1.4,
              marginBottom: 30,
              minHeight: 66,
            }}
          >
            {data.snippet}
          </div>

          {/* Interactive CTA button with click ripple */}
          <div style={{ position: "relative", display: "inline-block" }}>
            <div
              style={{
                transform: `scale(${btnPress})`,
                backgroundColor: isAfterClick ? palette.positive : palette.primary,
                color: "#050810",
                fontSize: 24,
                fontWeight: 900,
                padding: "16px 34px",
                borderRadius: 16,
                boxShadow: `0 0 32px ${isAfterClick ? "rgba(34,197,94,0.65)" : palette.glow}`,
              }}
            >
              {isAfterClick ? "✓ Opened!" : `${data.ctaLabel} →`}
            </div>
            {rippleProgress > 0 && rippleProgress < 1 && (
              <span
                style={{
                  position: "absolute",
                  left: "50%",
                  top: "50%",
                  width: 140,
                  height: 140,
                  marginLeft: -70,
                  marginTop: -70,
                  borderRadius: "50%",
                  border: `3px solid ${palette.primary}`,
                  transform: `scale(${interpolate(rippleProgress, [0, 1], [0.25, 1.5])})`,
                  opacity: interpolate(rippleProgress, [0, 1], [0.85, 0]),
                  pointerEvents: "none",
                }}
              />
            )}
          </div>

          {/* Animated cursor vector */}
          <svg
            width="42"
            height="42"
            viewBox="0 0 32 32"
            style={{
              position: "absolute",
              left: cx,
              top: cy,
              filter: "drop-shadow(0 6px 12px rgba(0,0,0,0.65))",
              pointerEvents: "none",
              zIndex: 10,
            }}
          >
            <path
              d="M6 4 L25 14 L16 17 L13 26 Z"
              fill="#ffffff"
              stroke="#0f172a"
              strokeWidth="2.5"
              strokeLinejoin="round"
            />
          </svg>
        </div>
      </GlassCard>
    </div>
  );
};
