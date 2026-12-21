import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { ComparisonData, MetricItem, PALETTE, RelatedStory } from "../types";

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
  border: string;
  color: string;
}> = ({ text, bg, border, color }) => (
  <span
    style={{
      display: "inline-flex",
      alignItems: "center",
      backgroundColor: bg,
      border: `1.5px solid ${border}`,
      color,
      fontSize: 19,
      fontWeight: 900,
      letterSpacing: 0.8,
      padding: "7px 16px",
      borderRadius: 999,
      boxShadow: "0 8px 24px rgba(2, 6, 20, 0.45)",
      whiteSpace: "nowrap",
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

  const localFrame = frame - startSec * fps;
  const totalFrames = (endSec - startSec) * fps;

  const enter = spring({
    frame: localFrame,
    fps,
    config: { damping: 14, stiffness: 110 },
  });
  const sideEnter = spring({
    frame: Math.max(0, localFrame - 10),
    fps,
    config: { damping: 15, stiffness: 100 },
  });
  const fadeOut = interpolate(
    localFrame,
    [Math.max(0, totalFrames - 14), totalFrames],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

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
        top: 315,
        left: 36,
        right: 36,
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        opacity: enter * fadeOut,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      {/* Colored pill badges row */}
      <div
        style={{
          display: "flex",
          gap: 12,
          marginBottom: 22,
          transform: `translateY(${interpolate(enter, [0, 1], [-18, 0])}px)`,
        }}
      >
        <Pill
          text={badgePrimary}
          bg={PALETTE.emeraldSoft}
          border={PALETTE.emerald}
          color="#86efac"
        />
        <Pill
          text={badgeStep}
          bg={PALETTE.yellowSoft}
          border={PALETTE.yellow}
          color={PALETTE.yellow}
        />
        <Pill
          text={badgeSource}
          bg={PALETTE.blueSoft}
          border={PALETTE.blueBorder}
          color="#bfdbfe"
        />
      </div>

      {/* Tilted side cards + center phone mockup */}
      <div
        style={{
          position: "relative",
          width: "100%",
          height: 455,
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
            top: 64,
            width: 256,
            background: "rgba(15, 23, 42, 0.84)",
            backdropFilter: "blur(16px)",
            border: `1.5px solid rgba(96, 165, 250, 0.45)`,
            borderRadius: 22,
            padding: "18px 16px",
            boxShadow: "0 20px 44px rgba(0,0,0,0.5)",
            transform: `translateX(${interpolate(sideEnter, [0, 1], [-60, 0])}px) rotate(-7deg)`,
            opacity: sideEnter * 0.94,
          }}
        >
          <div
            style={{
              color: "#93c5fd",
              fontSize: 14,
              fontWeight: 800,
              letterSpacing: 1.1,
            }}
          >
            {leftSide.sourceName.toUpperCase()}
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
            {leftSide.headline}
          </div>
          <div
            style={{
              marginTop: 12,
              display: "inline-block",
              backgroundColor: PALETTE.blueSoft,
              color: "#bfdbfe",
              fontSize: 13,
              fontWeight: 800,
              padding: "4px 10px",
              borderRadius: 8,
            }}
          >
            {leftSide.metric}
          </div>
        </div>

        {/* Right tilted side card */}
        <div
          style={{
            position: "absolute",
            right: 2,
            top: 76,
            width: 256,
            background: "rgba(15, 23, 42, 0.84)",
            backdropFilter: "blur(16px)",
            border: `1.5px solid rgba(250, 204, 21, 0.45)`,
            borderRadius: 22,
            padding: "18px 16px",
            boxShadow: "0 20px 44px rgba(0,0,0,0.5)",
            transform: `translateX(${interpolate(sideEnter, [0, 1], [60, 0])}px) rotate(7deg)`,
            opacity: sideEnter * 0.94,
          }}
        >
          <div
            style={{
              color: PALETTE.yellow,
              fontSize: 14,
              fontWeight: 800,
              letterSpacing: 1.1,
            }}
          >
            {rightSide.sourceName.toUpperCase()}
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
            {rightSide.headline}
          </div>
          <div
            style={{
              marginTop: 12,
              display: "inline-block",
              backgroundColor: PALETTE.yellowSoft,
              color: PALETTE.yellow,
              fontSize: 13,
              fontWeight: 800,
              padding: "4px 10px",
              borderRadius: 8,
            }}
          >
            {rightSide.metric}
          </div>
        </div>

        {/* Center Phone Mockup / Article Preview */}
        <div
          style={{
            position: "relative",
            zIndex: 3,
            width: 446,
            background:
              "linear-gradient(170deg, rgba(16, 24, 42, 0.96) 0%, rgba(8, 12, 24, 0.96) 100%)",
            border: "4px solid rgba(96, 165, 250, 0.72)",
            borderRadius: 42,
            padding: "18px 24px 26px 24px",
            boxShadow:
              "0 28px 70px rgba(2, 6, 20, 0.8), 0 0 38px rgba(59, 130, 246, 0.25)",
            transform: `translateY(${interpolate(enter, [0, 1], [44, 0])}px) scale(${interpolate(
              enter,
              [0, 1],
              [0.92, 1]
            )})`,
          }}
        >
          {/* Phone notch / speaker pill */}
          <div
            style={{
              width: 96,
              height: 10,
              borderRadius: 999,
              backgroundColor: "rgba(148, 163, 184, 0.35)",
              margin: "0 auto 18px auto",
            }}
          />

          {/* Browser URL bar */}
          <div
            style={{
              backgroundColor: "rgba(30, 41, 59, 0.75)",
              border: "1px solid rgba(148, 163, 184, 0.25)",
              borderRadius: 999,
              padding: "8px 14px",
              color: "#93c5fd",
              fontSize: 17,
              fontWeight: 700,
              display: "flex",
              alignItems: "center",
              gap: 8,
              marginBottom: 18,
            }}
          >
            <span
              style={{
                width: 9,
                height: 9,
                borderRadius: 999,
                backgroundColor: PALETTE.emerald,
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

          {/* Bottom phone preview stat strip */}
          <div
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              backgroundColor: "rgba(34, 197, 94, 0.14)",
              border: `1.5px solid ${PALETTE.emerald}`,
              borderRadius: 16,
              padding: "12px 16px",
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
                fontSize: 20,
                fontWeight: 900,
              }}
            >
              {bottomMetric}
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
