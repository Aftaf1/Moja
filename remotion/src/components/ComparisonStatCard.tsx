import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, ComparisonData, MetricItem, PALETTE } from "../types";
import {
  formatCountUp,
  formatStatDisplay,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";

interface ComparisonStatCardProps {
  comparison?: Partial<ComparisonData>;
  metrics?: MetricItem[];
  palette?: AccentPalette;
  centerLabel?: string;
  startSec: number;
  endSec: number;
}

const toneColor = (tone?: string) => {
  if (tone === "emerald") return PALETTE.emerald;
  if (tone === "yellow") return PALETTE.yellow;
  if (tone === "cyan") return PALETTE.cyan;
  if (tone === "coral") return PALETTE.coral;
  return PALETTE.blue;
};

/**
 * Dual Floating Tilted Split Cards (NO enclosing rectangle box!):
 * Left matte slab tilted -2.5deg vs right vivid accent hero card tilted +2.5deg,
 * connected by a glowing circular VS / -> orb + floating metric pills below.
 */
export const ComparisonStatCard: React.FC<ComparisonStatCardProps> = ({
  comparison,
  metrics,
  palette,
  centerLabel,
  startSec,
  endSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  if (time < startSec || time > endSec) return null;

  const localFrame = Math.max(0, frame - startSec * fps);

  const safeTitle = comparison?.title ?? "SIDE BY SIDE";
  const safeBadge = formatStatDisplay(comparison?.badge ?? "");
  const safeLeftLabel = comparison?.leftLabel ?? "BEFORE";
  const safeLeftValue = formatStatDisplay(comparison?.leftValue ?? "—");
  const safeRightLabel = comparison?.rightLabel ?? "NOW";
  const safeRightValue = formatStatDisplay(comparison?.rightValue ?? "LIVE");
  const safeFootnote = comparison?.footnote ?? "";
  const safeMetrics = Array.isArray(metrics) ? metrics : [];
  const accentPrimary = palette?.primary ?? PALETTE.cyan;
  const accentSecondary = palette?.secondary ?? PALETTE.blue;
  const accentGlow = palette?.glow ?? "rgba(56, 189, 248, 0.5)";
  const safeCenter = centerLabel ?? "VS";
  const leftLow = safeLeftValue.toLowerCase();
  const isPriceLeft =
    leftLow.includes("/mo") ||
    (leftLow.includes("$") && !/(m|b|k|million|billion)\b/.test(leftLow));

  const enter = spring({ frame: localFrame, fps, config: SPRING_SNAPPY });
  const leftPop = spring({ frame: Math.max(0, localFrame - 2), fps, config: SPRING_SNAPPY });
  const vsPop = spring({ frame: Math.max(0, localFrame - 5), fps, config: SPRING_BOUNCY });
  const rightPop = spring({ frame: Math.max(0, localFrame - 8), fps, config: SPRING_BOUNCY });

  return (
    <div
      style={{
        position: "absolute",
        top: 204,
        left: 48,
        right: 48,
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      {/* Clean floating header bar */}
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
            fontSize: 24,
            fontWeight: 900,
            letterSpacing: 2.2,
            textShadow: "0 4px 16px rgba(0,0,0,0.7)",
          }}
        >
          {safeTitle}
        </span>
        {safeBadge ? (
          <span
            style={{
              backgroundColor: accentPrimary,
              color: "#050811",
              fontSize: 18,
              fontWeight: 900,
              letterSpacing: 1.2,
              padding: "8px 20px",
              borderRadius: 999,
              boxShadow: `0 6px 24px ${accentGlow}`,
            }}
          >
            {safeBadge}
          </span>
        ) : null}
      </div>

      {/* Two separate floating tilted cards + central VS orb */}
      <div
        style={{
          position: "relative",
          display: "flex",
          alignItems: "stretch",
          gap: 26,
          marginBottom: 30,
        }}
      >
        <div
          style={{
            flex: 1,
            background: "rgba(9, 13, 24, 0.74)",
            border: "1.5px solid rgba(255,255,255,0.18)",
            borderRadius: 30,
            padding: "46px 26px",
            textAlign: "center",
            backdropFilter: "blur(20px)",
            boxShadow: "0 28px 60px rgba(0,0,0,0.58)",
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            opacity: leftPop,
            transform: `translateX(${interpolate(leftPop, [0, 1], [-28, 0])}px) rotate(-2.4deg)`,
          }}
        >
          <div
            style={{
              color: "rgba(255,255,255,0.68)",
              fontSize: 19,
              fontWeight: 800,
              letterSpacing: 2.0,
            }}
          >
            {safeLeftLabel}
          </div>
          <div
            style={{
              color: "#f1f5f9",
              fontSize: safeLeftValue.length > 9 ? 40 : 58,
              fontWeight: 900,
              marginTop: 12,
              lineHeight: 1.08,
              textDecoration: isPriceLeft ? "line-through" : "none",
              textDecorationColor: "#fb7185",
              textDecorationThickness: 5,
            }}
          >
            {formatCountUp(safeLeftValue, 1)}
          </div>
        </div>

        {/* Floating glowing center orb */}
        <div
          style={{
            position: "absolute",
            left: "50%",
            top: "50%",
            width: 78,
            height: 78,
            marginLeft: -39,
            marginTop: -39,
            borderRadius: "50%",
            background: "#050811",
            border: `3px solid ${accentPrimary}`,
            color: accentPrimary,
            fontSize: safeCenter === "VS" ? 26 : 36,
            fontWeight: 900,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 4,
            boxShadow: `0 0 36px ${accentGlow}, 0 12px 26px rgba(0,0,0,0.7)`,
            transform: `scale(${interpolate(vsPop, [0, 1], [0.4, 1])})`,
          }}
        >
          {safeCenter}
        </div>

        <div
          style={{
            flex: 1.08,
            background: `linear-gradient(145deg, ${accentPrimary} 0%, ${accentSecondary} 100%)`,
            borderRadius: 30,
            padding: "46px 26px",
            textAlign: "center",
            boxShadow: `0 28px 70px ${accentGlow}, 0 18px 40px rgba(0,0,0,0.52)`,
            display: "flex",
            flexDirection: "column",
            justifyContent: "center",
            opacity: rightPop,
            transform: `translateX(${interpolate(rightPop, [0, 1], [28, 0])}px) rotate(2.4deg) scale(${interpolate(
              rightPop,
              [0, 1],
              [0.86, 1.0]
            )})`,
          }}
        >
          <div
            style={{
              color: "rgba(5, 8, 17, 0.76)",
              fontSize: 19,
              fontWeight: 900,
              letterSpacing: 2.0,
            }}
          >
            {safeRightLabel}
          </div>
          <div
            style={{
              color: "#050811",
              fontSize: safeRightValue.length > 9 ? 42 : 62,
              fontWeight: 900,
              marginTop: 10,
              lineHeight: 1.06,
            }}
          >
            {formatCountUp(safeRightValue, 1)}
          </div>
        </div>
      </div>

      {/* Supporting floating pill badges */}
      <div style={{ display: "flex", gap: 16, justifyContent: "center" }}>
        {safeMetrics.slice(0, 3).map((m, idx) => {
          const mPop = spring({
            frame: Math.max(0, localFrame - (5 + idx * 3)),
            fps,
            config: SPRING_SNAPPY,
          });
          const tc = toneColor(m.tone);
          return (
            <div
              key={idx}
              style={{
                flex: 1,
                backgroundColor: "rgba(0, 0, 0, 0.56)",
                border: `1px solid ${tc}66`,
                backdropFilter: "blur(16px)",
                borderRadius: 20,
                padding: "18px 18px",
                textAlign: "center",
                opacity: mPop,
                transform: `translateY(${interpolate(mPop, [0, 1], [16, 0])}px)`,
              }}
            >
              <div style={{ color: "rgba(255,255,255,0.68)", fontSize: 15, fontWeight: 800, letterSpacing: 1.4 }}>
                {m.label}
              </div>
              <div style={{ color: tc, fontSize: 28, fontWeight: 900, marginTop: 6 }}>
                {formatStatDisplay(m.value)}
              </div>
            </div>
          );
        })}
      </div>

      {safeFootnote ? (
        <div
          style={{
            textAlign: "center",
            marginTop: 18,
            color: "rgba(255,255,255,0.72)",
            fontSize: 19,
            fontWeight: 600,
            textShadow: "0 2px 10px rgba(0,0,0,0.7)",
          }}
        >
          {safeFootnote}
        </div>
      ) : null}
    </div>
  );
};
