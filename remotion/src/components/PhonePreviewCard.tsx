import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ComparisonData, MetricItem, PALETTE, RelatedStory } from "../types";
import {
  formatCountUp,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";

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
}

interface PhonePreviewCardProps {
  lead?: PhonePreviewLead;
  relatedStories?: RelatedStory[];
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
      fontSize: 18,
      fontWeight: 900,
      letterSpacing: 0.8,
      padding: "7px 18px",
      borderRadius: 999,
      boxShadow: "0 10px 26px rgba(2, 6, 20, 0.42)",
      whiteSpace: "nowrap",
      opacity: pop,
      transform: `translateY(${interpolate(pop, [0, 1], [-16, 0])}px) scale(${interpolate(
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
  startSec,
  endSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  if (time < startSec || time > endSec) return null;

  const localFrame = Math.max(0, frame - startSec * fps);

  const enter = spring({
    frame: localFrame,
    fps,
    config: SPRING_SNAPPY,
  });
  const sideEnter = spring({
    frame: Math.max(0, localFrame - 7),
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

  const safeRelated = Array.isArray(relatedStories) ? relatedStories : [];
  const safeBadges = Array.isArray(lead?.badges) ? lead.badges : [];

  const leftSide = safeRelated[0] || {
    headline: "Trending AI Benchmark Update",
    sourceName: "The Verge",
    sourceDomain: "theverge.com",
    metric: "LIVE",
  };
  const rightSide = safeRelated[1] || {
    headline: "Developer Community Buzz",
    sourceName: "Hacker News",
    sourceDomain: "news.ycombinator.com",
    metric: "VIRAL",
  };

  const badgePrimary = safeBadges[0] || lead?.comparison?.badge || lead?.comparisonBadge || "DAILY BRIEF";
  const badgeStep = safeBadges[1] || "STEP 1/4";
  const badgeSource = safeBadges[2] || (lead?.sourceName ? lead.sourceName.toUpperCase() : "AI NEWS");
  const bottomBadge = lead?.comparison?.badge ?? lead?.comparisonBadge ?? badgePrimary;
  const bottomMetric = lead?.metrics?.[0]?.value ?? lead?.primaryMetric ?? "LIVE";

  return (
    <div
      style={{
        position: "absolute",
        top: 210,
        left: 34,
        right: 34,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      {/* Borderless staggered pill badges row */}
      <div
        style={{
          display: "flex",
          gap: 12,
          marginBottom: 20,
        }}
      >
        <Pill
          text={badgePrimary}
          bg="rgba(34, 197, 94, 0.22)"
          color="#86efac"
          pop={pill0}
        />
        <Pill
          text={badgeStep}
          bg="rgba(250, 204, 21, 0.20)"
          color={PALETTE.yellow}
          pop={pill1}
        />
        <Pill
          text={badgeSource}
          bg="rgba(59, 130, 246, 0.24)"
          color="#bfdbfe"
          pop={pill2}
        />
      </div>

      {/* Tilted side cards + borderless frosted phone mockup */}
      <div
        style={{
          position: "relative",
          width: "100%",
          height: 465,
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
        }}
      >
        {/* Left tilted side card */}
        <div
          style={{
            position: "absolute",
            left: 2,
            top: 72,
            width: 260,
            background: "rgba(15, 23, 42, 0.78)",
            backdropFilter: "blur(18px)",
            border: "1px solid rgba(255, 255, 255, 0.1)",
            borderRadius: 24,
            padding: "20px 18px",
            boxShadow: "0 24px 52px rgba(0,0,0,0.52)",
            transform: `translateX(${interpolate(sideEnter, [0, 1], [65, 0])}px) rotate(${interpolate(
              sideEnter,
              [0, 1],
              [-2, -7]
            )}deg) scale(${interpolate(sideEnter, [0, 1], [0.85, 1])})`,
            opacity: sideEnter * 0.94,
          }}
        >
          <div
            style={{
              color: "#93c5fd",
              fontSize: 14,
              fontWeight: 800,
              letterSpacing: 1.2,
            }}
          >
            {(leftSide?.sourceName ?? "NEWS").toUpperCase()}
          </div>
          <div
            style={{
              color: PALETTE.textWhite,
              fontSize: 19,
              fontWeight: 800,
              lineHeight: 1.24,
              marginTop: 8,
            }}
          >
            {leftSide?.headline ?? ""}
          </div>
          <div
            style={{
              marginTop: 12,
              display: "inline-block",
              backgroundColor: "rgba(59, 130, 246, 0.22)",
              color: "#bfdbfe",
              fontSize: 13,
              fontWeight: 800,
              padding: "5px 11px",
              borderRadius: 8,
            }}
          >
            {leftSide?.metric ?? "LIVE"}
          </div>
        </div>

        {/* Right tilted side card */}
        <div
          style={{
            position: "absolute",
            right: 2,
            top: 84,
            width: 260,
            background: "rgba(15, 23, 42, 0.78)",
            backdropFilter: "blur(18px)",
            border: "1px solid rgba(255, 255, 255, 0.1)",
            borderRadius: 24,
            padding: "20px 18px",
            boxShadow: "0 24px 52px rgba(0,0,0,0.52)",
            transform: `translateX(${interpolate(sideEnter, [0, 1], [-65, 0])}px) rotate(${interpolate(
              sideEnter,
              [0, 1],
              [2, 7]
            )}deg) scale(${interpolate(sideEnter, [0, 1], [0.85, 1])})`,
            opacity: sideEnter * 0.94,
          }}
        >
          <div
            style={{
              color: PALETTE.yellow,
              fontSize: 14,
              fontWeight: 800,
              letterSpacing: 1.2,
            }}
          >
            {(rightSide?.sourceName ?? "NEWS").toUpperCase()}
          </div>
          <div
            style={{
              color: PALETTE.textWhite,
              fontSize: 19,
              fontWeight: 800,
              lineHeight: 1.24,
              marginTop: 8,
            }}
          >
            {rightSide?.headline ?? ""}
          </div>
          <div
            style={{
              marginTop: 12,
              display: "inline-block",
              backgroundColor: "rgba(250, 204, 21, 0.18)",
              color: PALETTE.yellow,
              fontSize: 13,
              fontWeight: 800,
              padding: "5px 11px",
              borderRadius: 8,
            }}
          >
            {rightSide?.metric ?? "VIRAL"}
          </div>
        </div>

        {/* Center Phone Mockup — sleek glass edge, soft diffused glow */}
        <div
          style={{
            position: "relative",
            zIndex: 3,
            width: 452,
            background:
              "linear-gradient(170deg, rgba(19, 28, 48, 0.92) 0%, rgba(8, 12, 24, 0.92) 100%)",
            backdropFilter: "blur(24px)",
            border: "1px solid rgba(255, 255, 255, 0.16)",
            borderRadius: 42,
            padding: "18px 26px 26px 26px",
            boxShadow:
              "0 34px 80px rgba(2, 6, 20, 0.82), 0 0 56px rgba(59, 130, 246, 0.22), inset 0 1px 0 rgba(255, 255, 255, 0.22)",
            transform: `translateY(${interpolate(enter, [0, 1], [40, 0])}px) scale(${interpolate(
              enter,
              [0, 1],
              [0.92, 1]
            )})`,
          }}
        >
          {/* Speaker pill */}
          <div
            style={{
              width: 92,
              height: 8,
              borderRadius: 999,
              backgroundColor: "rgba(255, 255, 255, 0.18)",
              margin: "0 auto 18px auto",
            }}
          />

          {/* URL bar with pulsing live dot */}
          <div
            style={{
              backgroundColor: "rgba(30, 41, 59, 0.65)",
              borderRadius: 999,
              padding: "8px 16px",
              color: "#93c5fd",
              fontSize: 17,
              fontWeight: 700,
              display: "flex",
              alignItems: "center",
              gap: 9,
              marginBottom: 18,
            }}
          >
            <span
              style={{
                width: 9,
                height: 9,
                borderRadius: 999,
                backgroundColor: PALETTE.emerald,
                boxShadow: `0 0 10px ${PALETTE.emerald}`,
                opacity: liveDot,
              }}
            />
            {lead?.sourceDomain ?? "news"}
          </div>

          {/* Headline */}
          <div
            style={{
              color: "#ffffff",
              fontSize: 30,
              fontWeight: 900,
              lineHeight: 1.2,
              marginBottom: 14,
            }}
          >
            {lead?.headline ?? ""}
          </div>

          {/* Snippet */}
          <div
            style={{
              color: "#cbd5e1",
              fontSize: 20,
              fontWeight: 500,
              lineHeight: 1.4,
              marginBottom: 18,
              display: "-webkit-box",
              WebkitLineClamp: 3,
              WebkitBoxOrient: "vertical",
              overflow: "hidden",
            }}
          >
            {lead?.summary ?? ""}
          </div>

          {/* Bottom stat strip with numeric count-up */}
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              backgroundColor: "rgba(34, 197, 94, 0.16)",
              borderRadius: 16,
              padding: "13px 18px",
            }}
          >
            <span
              style={{
                color: "#86efac",
                fontSize: 17,
                fontWeight: 800,
                letterSpacing: 1,
              }}
            >
              {bottomBadge}
            </span>
            <span
              style={{
                color: "#ffffff",
                fontSize: 21,
                fontWeight: 900,
              }}
            >
              {formatCountUp(bottomMetric, metricCount)}
            </span>
          </div>
        </div>
      </div>

      {/* Subtle glossy reflection beneath the phone mockup */}
      <div
        aria-hidden="true"
        style={{
          width: 420,
          height: 52,
          marginTop: 6,
          borderRadius: 42,
          background:
            "linear-gradient(180deg, rgba(59, 130, 246, 0.28) 0%, rgba(59, 130, 246, 0) 100%)",
          filter: "blur(8px)",
          pointerEvents: "none",
        }}
      />
    </div>
  );
};
