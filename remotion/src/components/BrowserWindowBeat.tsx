import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PALETTE } from "../types";
import { pulsingAlpha, SPRING_BOUNCY, SPRING_SNAPPY } from "../utils/animation";
import { GlassCard } from "./GlassCard";

interface BrowserWindowBeatProps {
  data: {
    url?: string;
    title?: string;
    snippet?: string;
    sourceName?: string;
    ctaLabel?: string;
    statusPill?: string;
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
    config: SPRING_SNAPPY,
  });
  const titlePop = spring({
    frame: Math.max(0, localFrame - 3),
    fps,
    config: SPRING_SNAPPY,
  });
  const snippetPop = spring({
    frame: Math.max(0, localFrame - 7),
    fps,
    config: SPRING_SNAPPY,
  });
  const ctaPop = spring({
    frame: Math.max(0, localFrame - 11),
    fps,
    config: SPRING_BOUNCY,
  });

  // Animated cursor glides along a slight arc to the CTA button and clicks
  const clickFrame = Math.round(Math.min(1.55 * fps, durFrames * 0.5));
  const cursorMove = spring({
    frame: Math.max(0, localFrame - 10),
    fps,
    config: SPRING_SNAPPY,
  });
  const clampedMove = Math.max(0, Math.min(1.05, cursorMove));
  const arcOffset = Math.sin(Math.min(1, clampedMove) * Math.PI) * -46;

  const cx = interpolate(clampedMove, [0, 1], [690, 195]);
  const cy = interpolate(clampedMove, [0, 1], [355, 315]) + arcOffset;

  const isAfterClick = localFrame >= clickFrame;
  const rippleProgress = interpolate(
    localFrame,
    [clickFrame, clickFrame + 24],
    [0, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );
  const btnPress = interpolate(
    localFrame,
    [clickFrame - 2, clickFrame + 2, clickFrame + 8, clickFrame + 14],
    [1, 0.91, 1.05, 1],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );
  const liveAlpha = pulsingAlpha(frame, fps, 2.8);

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        transform: `translateY(${interpolate(enter, [0, 1], [28, 0])}px) scale(${interpolate(
          enter,
          [0, 1],
          [0.95, 1]
        )})`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard accentColor={palette.glow} style={{ padding: 0 }}>
        {/* Sleek borderless macOS browser header */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 12,
            padding: "18px 24px",
            backgroundColor: "rgba(15, 23, 42, 0.72)",
            borderBottom: "1px solid rgba(255, 255, 255, 0.07)",
          }}
        >
          <div style={{ display: "flex", gap: 9 }}>
            <span style={{ width: 13, height: 13, borderRadius: 99, backgroundColor: "#fb7185" }} />
            <span style={{ width: 13, height: 13, borderRadius: 99, backgroundColor: "#facc15" }} />
            <span style={{ width: 13, height: 13, borderRadius: 99, backgroundColor: "#4ade80" }} />
          </div>
          <div
            style={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              gap: 10,
              backgroundColor: "rgba(30, 41, 59, 0.65)",
              borderRadius: 999,
              padding: "8px 18px",
              color: "#cbd5e1",
              fontSize: 18,
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
              overflow: "hidden",
              whiteSpace: "nowrap",
            }}
          >
            <span
              style={{
                width: 8,
                height: 8,
                flexShrink: 0,
                borderRadius: 99,
                backgroundColor: palette.positive,
                boxShadow: `0 0 10px ${palette.positive}`,
                opacity: liveAlpha,
              }}
            />
            <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>
              {data?.url ?? "https://news"}
            </span>
          </div>
        </div>

        {/* Browser page body */}
        <div style={{ position: "relative", padding: "32px 36px 38px 36px" }}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              marginBottom: 18,
            }}
          >
            <span
              style={{
                color: palette.primary,
                fontSize: 19,
                fontWeight: 900,
                letterSpacing: 1.6,
              }}
            >
              {(data?.sourceName ?? "AI NEWS").toUpperCase()}
            </span>
            <span
              style={{
                backgroundColor: palette.soft,
                color: palette.primary,
                fontSize: 17,
                fontWeight: 900,
                padding: "7px 16px",
                borderRadius: 999,
                boxShadow: `0 0 22px ${palette.glow}`,
              }}
            >
              {data?.statusPill ?? "LIVE"}
            </span>
          </div>

          <div
            style={{
              color: PALETTE.textWhite,
              fontSize: 40,
              fontWeight: 900,
              lineHeight: 1.18,
              marginBottom: 16,
              opacity: titlePop,
              transform: `translateY(${interpolate(titlePop, [0, 1], [18, 0])}px)`,
            }}
          >
            {data?.title ?? ""}
          </div>

          <div
            style={{
              color: "#cbd5e1",
              fontSize: 23,
              fontWeight: 500,
              lineHeight: 1.4,
              marginBottom: 28,
              minHeight: 66,
              opacity: snippetPop,
              transform: `translateY(${interpolate(snippetPop, [0, 1], [14, 0])}px)`,
            }}
          >
            {data?.snippet ?? ""}
          </div>

          {/* Interactive CTA button with click ripple */}
          <div
            style={{
              position: "relative",
              display: "inline-block",
              opacity: ctaPop,
              transform: `scale(${interpolate(ctaPop, [0, 1], [0.85, 1])})`,
            }}
          >
            <div
              style={{
                transform: `scale(${btnPress})`,
                backgroundColor: isAfterClick ? palette.positive : palette.primary,
                color: "#050810",
                fontSize: 24,
                fontWeight: 900,
                padding: "16px 34px",
                borderRadius: 16,
                boxShadow: `0 12px 38px ${
                  isAfterClick ? "rgba(34,197,94,0.6)" : palette.glow
                }`,
              }}
            >
              {isAfterClick ? "✓ Opened!" : `${data?.ctaLabel ?? "Read More"} →`}
            </div>
            {rippleProgress > 0 && rippleProgress < 1 && (
              <span
                style={{
                  position: "absolute",
                  left: "50%",
                  top: "50%",
                  width: 150,
                  height: 150,
                  marginLeft: -75,
                  marginTop: -75,
                  borderRadius: "50%",
                  border: `3px solid ${palette.positive}`,
                  transform: `scale(${interpolate(rippleProgress, [0, 1], [0.25, 1.6])})`,
                  opacity: interpolate(rippleProgress, [0, 1], [0.9, 0]),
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
              transform: `scale(${isAfterClick && rippleProgress < 0.25 ? 0.88 : 1})`,
              filter: "drop-shadow(0 8px 14px rgba(0,0,0,0.68))",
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
