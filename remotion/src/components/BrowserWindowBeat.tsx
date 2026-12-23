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

  // Smooth cubic ease-in-out curved cursor travel toward CTA button
  const clickFrame = Math.round(Math.min(1.45 * fps, durFrames * 0.48));
  const rawMove = interpolate(localFrame, [8, clickFrame - 3], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const easedMove =
    rawMove < 0.5
      ? 4 * rawMove * rawMove * rawMove
      : 1 - Math.pow(-2 * rawMove + 2, 3) / 2;
  const arcOffset = Math.sin(easedMove * Math.PI) * -68;

  const cx = interpolate(easedMove, [0, 1], [740, 215]);
  const cy = interpolate(easedMove, [0, 1], [385, 342]) + arcOffset;

  const isAfterClick = localFrame >= clickFrame;
  const ripple1 = interpolate(localFrame, [clickFrame, clickFrame + 24], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const ripple2 = interpolate(localFrame, [clickFrame + 5, clickFrame + 29], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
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
      <GlassCard palette={palette} accentColor={palette.glow} style={{ padding: 0 }}>
        {/* Sleek borderless macOS browser header */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 14,
            padding: "22px 28px",
            backgroundColor: "rgba(15, 23, 42, 0.74)",
            borderBottom: "1px solid rgba(255, 255, 255, 0.08)",
          }}
        >
          <div style={{ display: "flex", gap: 10 }}>
            <span style={{ width: 15, height: 15, borderRadius: 99, backgroundColor: "#fb7185" }} />
            <span style={{ width: 15, height: 15, borderRadius: 99, backgroundColor: "#facc15" }} />
            <span style={{ width: 15, height: 15, borderRadius: 99, backgroundColor: "#4ade80" }} />
          </div>
          <div
            style={{
              flex: 1,
              display: "flex",
              alignItems: "center",
              gap: 10,
              backgroundColor: "rgba(30, 41, 59, 0.68)",
              borderRadius: 999,
              padding: "10px 20px",
              color: "#cbd5e1",
              fontSize: 20,
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
              overflow: "hidden",
              whiteSpace: "nowrap",
            }}
          >
            <span
              style={{
                width: 9,
                height: 9,
                flexShrink: 0,
                borderRadius: 99,
                backgroundColor: palette.positive,
                boxShadow: `0 0 12px ${palette.positive}`,
                opacity: liveAlpha,
              }}
            />
            <span style={{ overflow: "hidden", textOverflow: "ellipsis" }}>
              {(data?.url ?? "news")
                .replace(/^https?:\/\//i, "")
                .replace(/^www\./i, "")
                .split("/")[0] || "news"}
            </span>
          </div>
        </div>

        {/* Browser page body */}
        <div style={{ position: "relative", padding: "42px 42px 48px 42px" }}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              justifyContent: "space-between",
              marginBottom: 24,
            }}
          >
            <span
              style={{
                color: palette.primary,
                fontSize: 21,
                fontWeight: 900,
                letterSpacing: 1.7,
              }}
            >
              {(data?.sourceName ?? "AI NEWS").toUpperCase()}
            </span>
            <span
              style={{
                backgroundColor: palette.soft,
                color: palette.primary,
                fontSize: 18,
                fontWeight: 900,
                padding: "8px 18px",
                borderRadius: 999,
                boxShadow: `0 0 24px ${palette.glow}`,
              }}
            >
              {data?.statusPill ?? "LIVE"}
            </span>
          </div>

          <div
            style={{
              color: PALETTE.textWhite,
              fontSize: 46,
              fontWeight: 900,
              lineHeight: 1.18,
              marginBottom: 22,
              opacity: titlePop,
              transform: `translateY(${interpolate(titlePop, [0, 1], [18, 0])}px)`,
            }}
          >
            {data?.title ?? ""}
          </div>

          <div
            style={{
              color: "#e2e8f0",
              fontSize: 27,
              fontWeight: 500,
              lineHeight: 1.42,
              marginBottom: 34,
              minHeight: 74,
              opacity: snippetPop,
              transform: `translateY(${interpolate(snippetPop, [0, 1], [14, 0])}px)`,
            }}
          >
            {data?.snippet ?? ""}
          </div>

          {/* Interactive CTA button with expanding double click ripple */}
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
                fontSize: 26,
                fontWeight: 900,
                padding: "18px 38px",
                borderRadius: 18,
                boxShadow: `0 14px 42px ${
                  isAfterClick ? "rgba(34,197,94,0.62)" : palette.glow
                }`,
              }}
            >
              {isAfterClick ? "✓ Opened!" : `${data?.ctaLabel ?? "Read More"} →`}
            </div>
            {[ripple1, ripple2].map((rp, ri) =>
              rp > 0 && rp < 1 ? (
                <span
                  key={ri}
                  style={{
                    position: "absolute",
                    left: "50%",
                    top: "50%",
                    width: 160,
                    height: 160,
                    marginLeft: -80,
                    marginTop: -80,
                    borderRadius: "50%",
                    border: `${ri === 0 ? 3 : 2}px solid ${ri === 0 ? palette.positive : palette.primary}`,
                    transform: `scale(${interpolate(rp, [0, 1], [0.25, ri === 0 ? 1.75 : 2.1])})`,
                    opacity: interpolate(rp, [0, 1], [0.9, 0]),
                    pointerEvents: "none",
                  }}
                />
              ) : null
            )}
          </div>

          {/* Animated cursor vector */}
          <svg
            width="46"
            height="46"
            viewBox="0 0 32 32"
            style={{
              position: "absolute",
              left: cx,
              top: cy,
              transform: `scale(${isAfterClick && ripple1 < 0.25 ? 0.86 : 1})`,
              filter: "drop-shadow(0 8px 14px rgba(0,0,0,0.72))",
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
