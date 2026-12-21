import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ComparisonData, MetricItem, PALETTE } from "../types";
import { formatCountUp, SPRING_BOUNCY, SPRING_SNAPPY } from "../utils/animation";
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

  const localFrame = Math.max(0, frame - startSec * fps);

  const safeTitle = comparison?.title ?? "SIGNAL SNAPSHOT";
  const safeBadge = comparison?.badge ?? "DAILY BRIEF";
  const safeLeftLabel = comparison?.leftLabel ?? "BEFORE";
  const safeLeftValue = comparison?.leftValue ?? "—";
  const safeRightLabel = comparison?.rightLabel ?? "NOW";
  const safeRightValue = comparison?.rightValue ?? "LIVE";
  const safeFootnote = comparison?.footnote ?? "";
  const safeMetrics = Array.isArray(metrics) ? metrics : [];
  const leftLow = safeLeftValue.toLowerCase();
  const isPriceLeft =
    leftLow.includes("/mo") ||
    (leftLow.includes("$") && !/(m|b|k|million|billion)\b/.test(leftLow));

  const enter = spring({
    frame: localFrame,
    fps,
    config: SPRING_SNAPPY,
  });
  const leftPop = spring({
    frame: Math.max(0, localFrame - 3),
    fps,
    config: SPRING_SNAPPY,
  });
  const vsPop = spring({
    frame: Math.max(0, localFrame - 6),
    fps,
    config: SPRING_BOUNCY,
  });
  const rightPop = spring({
    frame: Math.max(0, localFrame - 9),
    fps,
    config: SPRING_BOUNCY,
  });
  const countProgress = interpolate(localFrame, [4, 34], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <div
      style={{
        position: "absolute",
        top: 220,
        left: 44,
        right: 44,
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        transform: `translateY(${interpolate(enter, [0, 1], [32, 0])}px) scale(${interpolate(
          enter,
          [0, 1],
          [0.95, 1]
        )})`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard accentColor="rgba(34, 197, 94, 0.52)">
        {/* Header row + borderless colored pill badge */}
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
              fontSize: 21,
              fontWeight: 800,
              letterSpacing: 2.2,
            }}
          >
            {safeTitle}
          </span>
          <span
            style={{
              backgroundColor: "rgba(34, 197, 94, 0.2)",
              color: "#86efac",
              fontSize: 19,
              fontWeight: 900,
              letterSpacing: 1,
              padding: "7px 18px",
              borderRadius: 999,
              boxShadow: "0 0 22px rgba(34, 197, 94, 0.24)",
            }}
          >
            {safeBadge}
          </span>
        </div>

        {/* Comparison split surfaces ($20/mo vs FREE) */}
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
              backgroundColor: "rgba(30, 41, 59, 0.52)",
              borderRadius: 24,
              padding: "26px 20px",
              textAlign: "center",
              opacity: leftPop,
              transform: `translateX(${interpolate(leftPop, [0, 1], [-22, 0])}px)`,
            }}
          >
            <div
              style={{
                color: PALETTE.textMuted,
                fontSize: 17,
                fontWeight: 700,
                letterSpacing: 1.6,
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
              {formatCountUp(safeLeftValue, countProgress)}
            </div>
          </div>

          <div
            style={{
              color: PALETTE.yellow,
              fontSize: 32,
              fontWeight: 900,
              transform: `scale(${interpolate(vsPop, [0, 1], [0.5, 1])})`,
              opacity: vsPop,
            }}
          >
            VS
          </div>

          {/* Right hero positive/free surface */}
          <div
            style={{
              flex: 1.18,
              background:
                "linear-gradient(145deg, rgba(34, 197, 94, 0.28) 0%, rgba(16, 185, 129, 0.12) 100%)",
              borderRadius: 24,
              padding: "26px 20px",
              textAlign: "center",
              boxShadow: "0 18px 46px rgba(34, 197, 94, 0.26), inset 0 1px 0 rgba(134, 239, 172, 0.35)",
              opacity: rightPop,
              transform: `scale(${interpolate(rightPop, [0, 1], [0.82, 1.0])})`,
            }}
          >
            <div
              style={{
                color: "#86efac",
                fontSize: 17,
                fontWeight: 800,
                letterSpacing: 1.6,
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
                textShadow: "0 0 22px rgba(34, 197, 94, 0.65)",
              }}
            >
              {formatCountUp(safeRightValue, countProgress)}
            </div>
          </div>
        </div>

        {/* Supporting metrics row with staggered spring + count-up */}
        <div style={{ display: "flex", gap: 14 }}>
          {safeMetrics.slice(0, 3).map((m, idx) => {
            const mPop = spring({
              frame: Math.max(0, localFrame - (11 + idx * 4)),
              fps,
              config: SPRING_SNAPPY,
            });
            const mCount = interpolate(localFrame, [10 + idx * 4, 38 + idx * 4], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            });
            return (
              <div
                key={idx}
                style={{
                  flex: 1,
                  backgroundColor: "rgba(15, 23, 42, 0.64)",
                  borderRadius: 18,
                  padding: "16px 14px",
                  textAlign: "center",
                  opacity: mPop,
                  transform: `translateY(${interpolate(mPop, [0, 1], [18, 0])}px)`,
                }}
              >
                <div
                  style={{
                    color: PALETTE.textMuted,
                    fontSize: 14,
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
                  {formatCountUp(m.value, mCount)}
                </div>
              </div>
            );
          })}
        </div>

        {safeFootnote ? (
          <div
            style={{
              marginTop: 18,
              color: PALETTE.textMuted,
              fontSize: 19,
              fontWeight: 600,
              textAlign: "center",
              opacity: interpolate(localFrame, [14, 24], [0, 1], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp",
              }),
            }}
          >
            {safeFootnote}
          </div>
        ) : null}
      </GlassCard>
    </div>
  );
};
