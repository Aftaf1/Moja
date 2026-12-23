import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, ComparisonData, MetricItem, PALETTE, RelatedStory } from "../types";
import {
  formatCountUp,
  formatStatDisplay,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";
import { GlassCard } from "./GlassCard";

export interface SideEvidenceCard {
  sourceName?: string;
  headline?: string;
  metric?: string;
}

export interface PhonePreviewLead {
  headline?: string;
  summary?: string;
  sourceName?: string;
  sourceDomain?: string;
  badges?: string[];
  comparison?: Partial<ComparisonData>;
  metrics?: MetricItem[];
  comparisonBadge?: string;
  primaryMetric?: string;
  sideCards?: SideEvidenceCard[];
}

interface PhonePreviewCardProps {
  lead?: PhonePreviewLead;
  relatedStories?: RelatedStory[];
  palette?: AccentPalette;
  startSec: number;
  endSec: number;
}

const Pill: React.FC<{
  text: string;
  bg: string;
  color: string;
  pop: number;
}> = ({ text, bg, color, pop }) => (
  <span
    style={{
      display: "inline-flex",
      alignItems: "center",
      backgroundColor: bg,
      color,
      fontSize: 17,
      fontWeight: 900,
      letterSpacing: 0.8,
      padding: "6px 16px",
      borderRadius: 999,
      boxShadow: "0 10px 26px rgba(2, 6, 20, 0.42)",
      whiteSpace: "nowrap",
      opacity: pop,
      transform: `translateY(${interpolate(pop, [0, 1], [-14, 0])}px) scale(${interpolate(
        pop,
        [0, 1],
        [0.86, 1]
      )})`,
    }}
  >
    {text}
  </span>
);

export const PhonePreviewCard: React.FC<PhonePreviewCardProps> = ({
  lead,
  relatedStories,
  palette,
  startSec,
  endSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  if (time < startSec || time > endSec) return null;

  const localFrame = Math.max(0, frame - startSec * fps);
  const primary = palette?.primary ?? PALETTE.blue;
  const secondary = palette?.secondary ?? PALETTE.yellow;
  const soft = palette?.soft ?? "rgba(59, 130, 246, 0.24)";
  const secondarySoft = palette?.secondarySoft ?? "rgba(250, 204, 21, 0.18)";
  const positive = palette?.positive ?? PALETTE.emerald;
  const glow = palette?.glow ?? "rgba(59, 130, 246, 0.35)";

  const enter = spring({
    frame: localFrame,
    fps,
    config: SPRING_SNAPPY,
  });
  const sideEnter = spring({
    frame: Math.max(0, localFrame - 6),
    fps,
    config: SPRING_BOUNCY,
  });
  const pill0 = spring({ frame: Math.max(0, localFrame - 2), fps, config: SPRING_BOUNCY });
  const pill1 = spring({ frame: Math.max(0, localFrame - 6), fps, config: SPRING_BOUNCY });
  const pill2 = spring({ frame: Math.max(0, localFrame - 10), fps, config: SPRING_BOUNCY });
  const metricCount = interpolate(localFrame, [8, 36], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const liveDot = pulsingAlpha(frame, fps, 3.0);

  const safeSide = Array.isArray(lead?.sideCards) && lead.sideCards.length > 0
    ? lead.sideCards
    : Array.isArray(relatedStories)
    ? relatedStories
    : [];
  const safeBadges = Array.isArray(lead?.badges) ? lead.badges : [];

  const leftSide = safeSide[0] || {
    headline: lead?.headline ?? "Primary story signal",
    sourceName: "KEY DETAIL",
    metric: lead?.primaryMetric ?? "LIVE",
  };
  const rightSide = safeSide[1] || {
    headline: lead?.summary ?? "Core article breakdown",
    sourceName: lead?.sourceName ?? "SOURCE",
    metric: lead?.sourceDomain ?? "REPORTED",
  };

  const badgePrimary = formatStatDisplay(
    safeBadges[0] || lead?.comparison?.badge || lead?.comparisonBadge || "DAILY BRIEF"
  );
  const badgeStep = safeBadges[1] || (lead?.sourceDomain ? lead.sourceDomain.toUpperCase() : "REPORT");
  const badgeSource = safeBadges[2] || (lead?.sourceName ? lead.sourceName.toUpperCase() : "AI NEWS");
  const bottomBadge = formatStatDisplay(
    lead?.comparison?.badge ?? lead?.comparisonBadge ?? badgePrimary
  );
  const bottomMetric = formatStatDisplay(
    lead?.metrics?.[0]?.value ?? lead?.primaryMetric ?? "LIVE"
  );

  return (
    <div
      style={{
        position: "absolute",
        top: 175,
        left: 38,
        right: 38,
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard
        palette={palette}
        accentColor={glow}
        style={{ padding: "26px 22px 28px 22px" }}
      >
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center" }}>
          {/* Story-locked pill badges row */}
          <div style={{ display: "flex", gap: 10, marginBottom: 16 }}>
            <Pill text={badgePrimary} bg={soft} color={primary} pop={pill0} />
            <Pill text={badgeStep} bg={secondarySoft} color={secondary} pop={pill1} />
            <Pill text={badgeSource} bg="rgba(59, 130, 246, 0.22)" color="#bfdbfe" pop={pill2} />
          </div>

          {/* Tilted story-evidence side cards + frosted phone preview */}
          <div
            style={{
              position: "relative",
              width: "100%",
              height: 416,
              display: "flex",
              justifyContent: "center",
              alignItems: "center",
            }}
          >
            {/* Left evidence card (same story!) */}
            <div
              style={{
                position: "absolute",
                left: 0,
                top: 64,
                width: 248,
                background: "rgba(12, 18, 34, 0.86)",
                backdropFilter: "blur(18px)",
                border: `1px solid ${primary}44`,
                borderRadius: 22,
                padding: "18px 16px",
                boxShadow: "0 24px 52px rgba(0,0,0,0.52)",
                transform: `translateX(${interpolate(sideEnter, [0, 1], [60, 0])}px) rotate(${interpolate(
                  sideEnter,
                  [0, 1],
                  [-2, -6]
                )}deg) scale(${interpolate(sideEnter, [0, 1], [0.85, 1])})`,
                opacity: sideEnter * 0.94,
              }}
            >
              <div
                style={{
                  color: primary,
                  fontSize: 13,
                  fontWeight: 900,
                  letterSpacing: 1.2,
                }}
              >
                {(leftSide?.sourceName ?? "FACT").toUpperCase()}
              </div>
              <div
                style={{
                  color: PALETTE.textWhite,
                  fontSize: 19,
                  fontWeight: 800,
                  lineHeight: 1.24,
                  marginTop: 7,
                }}
              >
                {leftSide?.headline ?? ""}
              </div>
              <div
                style={{
                  marginTop: 10,
                  display: "inline-block",
                  backgroundColor: soft,
                  color: primary,
                  fontSize: 13,
                  fontWeight: 800,
                  padding: "4px 10px",
                  borderRadius: 8,
                }}
              >
                {leftSide?.metric ?? "LIVE"}
              </div>
            </div>

            {/* Right evidence card (same story!) */}
            <div
              style={{
                position: "absolute",
                right: 0,
                top: 76,
                width: 248,
                background: "rgba(12, 18, 34, 0.86)",
                backdropFilter: "blur(18px)",
                border: `1px solid ${secondary}44`,
                borderRadius: 22,
                padding: "18px 16px",
                boxShadow: "0 24px 52px rgba(0,0,0,0.52)",
                transform: `translateX(${interpolate(sideEnter, [0, 1], [-60, 0])}px) rotate(${interpolate(
                  sideEnter,
                  [0, 1],
                  [2, 6]
                )}deg) scale(${interpolate(sideEnter, [0, 1], [0.85, 1])})`,
                opacity: sideEnter * 0.94,
              }}
            >
              <div
                style={{
                  color: secondary,
                  fontSize: 13,
                  fontWeight: 900,
                  letterSpacing: 1.2,
                }}
              >
                {(rightSide?.sourceName ?? "IMPACT").toUpperCase()}
              </div>
              <div
                style={{
                  color: PALETTE.textWhite,
                  fontSize: 19,
                  fontWeight: 800,
                  lineHeight: 1.24,
                  marginTop: 7,
                }}
              >
                {rightSide?.headline ?? ""}
              </div>
              <div
                style={{
                  marginTop: 10,
                  display: "inline-block",
                  backgroundColor: secondarySoft,
                  color: secondary,
                  fontSize: 13,
                  fontWeight: 800,
                  padding: "4px 10px",
                  borderRadius: 8,
                }}
              >
                {rightSide?.metric ?? "VERIFIED"}
              </div>
            </div>

            {/* Center Phone Mockup */}
            <div
              style={{
                position: "relative",
                zIndex: 3,
                width: 440,
                background:
                  "linear-gradient(170deg, rgba(19, 28, 48, 0.95) 0%, rgba(8, 12, 24, 0.95) 100%)",
                backdropFilter: "blur(24px)",
                border: `1.5px solid ${palette?.border ?? "rgba(255, 255, 255, 0.20)"}`,
                borderRadius: 38,
                padding: "16px 24px 22px 24px",
                boxShadow: `0 30px 72px rgba(2, 6, 20, 0.85), 0 0 42px ${glow}, inset 0 1px 0 rgba(255, 255, 255, 0.22)`,
                transform: `translateY(${interpolate(enter, [0, 1], [32, 0])}px) scale(${interpolate(
                  enter,
                  [0, 1],
                  [0.92, 1]
                )})`,
              }}
            >
              <div
                style={{
                  width: 84,
                  height: 7,
                  borderRadius: 999,
                  backgroundColor: "rgba(255, 255, 255, 0.18)",
                  margin: "0 auto 14px auto",
                }}
              />

              <div
                style={{
                  backgroundColor: "rgba(30, 41, 59, 0.65)",
                  borderRadius: 999,
                  padding: "7px 14px",
                  color: primary,
                  fontSize: 16,
                  fontWeight: 700,
                  display: "flex",
                  alignItems: "center",
                  gap: 8,
                  marginBottom: 14,
                }}
              >
                <span
                  style={{
                    width: 8,
                    height: 8,
                    borderRadius: 999,
                    backgroundColor: positive,
                    boxShadow: `0 0 10px ${positive}`,
                    opacity: liveDot,
                  }}
                />
                {(lead?.sourceDomain ?? "news")
                  .replace(/^https?:\/\//i, "")
                  .replace(/^www\./i, "")
                  .split("/")[0]}
              </div>

              <div
                style={{
                  color: "#ffffff",
                  fontSize: 27,
                  fontWeight: 900,
                  lineHeight: 1.2,
                  marginBottom: 12,
                }}
              >
                {lead?.headline ?? ""}
              </div>

              <div
                style={{
                  color: "#cbd5e1",
                  fontSize: 19,
                  fontWeight: 500,
                  lineHeight: 1.38,
                  marginBottom: 16,
                  display: "-webkit-box",
                  WebkitLineClamp: 3,
                  WebkitBoxOrient: "vertical",
                  overflow: "hidden",
                }}
              >
                {lead?.summary ?? ""}
              </div>

              <div
                style={{
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  backgroundColor: soft,
                  borderRadius: 14,
                  padding: "11px 16px",
                }}
              >
                <span
                  style={{
                    color: primary,
                    fontSize: 16,
                    fontWeight: 800,
                    letterSpacing: 1,
                  }}
                >
                  {bottomBadge}
                </span>
                <span
                  style={{
                    color: "#ffffff",
                    fontSize: 20,
                    fontWeight: 900,
                  }}
                >
                  {formatCountUp(bottomMetric, metricCount)}
                </span>
              </div>
            </div>
          </div>
        </div>
      </GlassCard>
    </div>
  );
};
