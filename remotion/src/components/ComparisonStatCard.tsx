import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ComparisonData, MetricItem, PALETTE } from "../types";
import { GlassCard } from "./GlassCard";

interface ComparisonStatCardProps {
  comparison?: Partial<ComparisonData>;
  metrics?: MetricItem[];
  startSec: number;
  endSec: number;
}

const toneColor = (tone?: string) => {
  if (tone === "emerald") return PALETTE.emerald;
  if (tone === "yellow") return PALETTE.yellow;
  return PALETTE.blue;
};

export const ComparisonStatCard: React.FC<ComparisonStatCardProps> = ({
  comparison,
  metrics,
  startSec,
  endSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  if (time < startSec || time > endSec) return null;

  const localFrame = frame - startSec * fps;
  const totalFrames = (endSec - startSec) * fps;

  const safeTitle = comparison?.title ?? "SIGNAL SNAPSHOT";
  const safeBadge = comparison?.badge ?? "DAILY BRIEF";
  const safeLeftLabel = comparison?.leftLabel ?? "BEFORE";
  const safeLeftValue = comparison?.leftValue ?? "—";
  const safeRightLabel = comparison?.rightLabel ?? "NOW";
  const safeRightValue = comparison?.rightValue ?? "LIVE";
  const safeFootnote = comparison?.footnote ?? "";
  const safeMetrics = Array.isArray(metrics) ? metrics : [];
  const isPriceLeft =
    safeLeftValue.includes("$") || safeLeftValue.toLowerCase().includes("/mo");

  const enter = spring({
    frame: localFrame,
    fps,
    config: { damping: 15, stiffness: 115 },
  });
  const rightPop = spring({
    frame: Math.max(0, localFrame - 18),
    fps,
    config: { damping: 11, stiffness: 160 },
  });
  const fadeOut = interpolate(
    localFrame,
    [Math.max(0, totalFrames - 14), totalFrames],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <div
      style={{
        position: "absolute",
        top: 325,
        left: 62,
        right: 62,
        opacity: enter * fadeOut,
        transform: `translateY(${interpolate(enter, [0, 1], [48, 0])}px) scale(${interpolate(
          enter,
          [0, 1],
          [0.94, 1]
        )})`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard accentColor={PALETTE.emeraldBorder}>
        {/* Header row + colored pill badge */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 24,
          }}
        >
          <span
            style={{
              color: PALETTE.textMuted,
              fontSize: 22,
              fontWeight: 800,
              letterSpacing: 2.2,
            }}
          >
            {safeTitle}
          </span>
          <span
            style={{
              backgroundColor: PALETTE.emeraldSoft,
              border: `1.5px solid ${PALETTE.emerald}`,
              color: "#86efac",
              fontSize: 20,
              fontWeight: 900,
              letterSpacing: 1,
              padding: "6px 16px",
              borderRadius: 999,
            }}
          >
            {safeBadge}
          </span>
        </div>

        {/* Comparison split boxes ($20/mo vs FREE) */}
        <div
          style={{
            display: "flex",
            alignItems: "center",
            gap: 20,
            marginBottom: 24,
          }}
        >
          {/* Left muted comparison */}
          <div
            style={{
              flex: 1,
              backgroundColor: "rgba(30, 41, 59, 0.55)",
              border: "1.5px solid rgba(148, 163, 184, 0.25)",
              borderRadius: 20,
              padding: "22px 20px",
              textAlign: "center",
            }}
          >
            <div
              style={{
                color: PALETTE.textMuted,
                fontSize: 18,
                fontWeight: 700,
                letterSpacing: 1.5,
              }}
            >
              {safeLeftLabel}
            </div>
            <div
              style={{
                color: "#cbd5e1",
                fontSize: 48,
                fontWeight: 900,
                marginTop: 8,
                textDecoration: isPriceLeft ? "line-through" : "none",
                textDecorationColor: "rgba(248, 113, 113, 0.85)",
                textDecorationThickness: 4,
              }}
            >
              {safeLeftValue}
            </div>
          </div>

          <div
            style={{
              color: PALETTE.yellow,
              fontSize: 34,
              fontWeight: 900,
            }}
          >
            VS
          </div>

          {/* Right hero positive/free box */}
          <div
            style={{
              flex: 1.15,
              background:
                "linear-gradient(145deg, rgba(34, 197, 94, 0.22) 0%, rgba(16, 185, 129, 0.1) 100%)",
              border: `2px solid ${PALETTE.emerald}`,
              borderRadius: 20,
              padding: "22px 20px",
              textAlign: "center",
              boxShadow: "0 0 34px rgba(34, 197, 94, 0.28)",
              transform: `scale(${interpolate(rightPop, [0, 1], [0.85, 1.0])})`,
            }}
          >
            <div
              style={{
                color: "#86efac",
                fontSize: 18,
                fontWeight: 800,
                letterSpacing: 1.5,
              }}
            >
              {safeRightLabel}
            </div>
            <div
              style={{
                color: "#ffffff",
                fontSize: 54,
                fontWeight: 900,
                marginTop: 6,
                textShadow: "0 0 18px rgba(34, 197, 94, 0.65)",
              }}
            >
              {safeRightValue}
            </div>
          </div>
        </div>

        {/* Supporting metrics row (GitHub stars, HN points, etc.) */}
        <div style={{ display: "flex", gap: 14 }}>
          {safeMetrics.slice(0, 3).map((m, idx) => (
            <div
              key={idx}
              style={{
                flex: 1,
                backgroundColor: "rgba(15, 23, 42, 0.72)",
                border: `1.5px solid ${toneColor(m.tone)}55`,
                borderRadius: 16,
                padding: "14px 16px",
                textAlign: "center",
              }}
            >
              <div
                style={{
                  color: PALETTE.textMuted,
                  fontSize: 15,
                  fontWeight: 700,
                  letterSpacing: 1.2,
                }}
              >
                {m.label}
              </div>
              <div
                style={{
                  color: toneColor(m.tone),
                  fontSize: 32,
                  fontWeight: 900,
                  marginTop: 4,
                }}
              >
                {m.value}
              </div>
            </div>
          ))}
        </div>

        {safeFootnote ? (
          <div
            style={{
              marginTop: 18,
              color: PALETTE.textMuted,
              fontSize: 19,
              fontWeight: 600,
              textAlign: "center",
            }}
          >
            {safeFootnote}
          </div>
        ) : null}
      </GlassCard>
    </div>
  );
};
