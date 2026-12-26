import React from "react";
import { AbsoluteFill } from "remotion";
import { Presenter } from "./components/Presenter";
import { AccentPalette } from "./types";

export interface ThumbnailProps {
  headline?: string;
  badgeText?: string;
  statText?: string;
  dominantBg?: string;
  accentPrimary?: string;
  accentSecondary?: string;
}

export const DEFAULT_THUMBNAIL_PROPS: ThumbnailProps = {
  headline: "6 AI SHIFTS",
  badgeText: "WEEKLY BRIEF",
  statText: "3X CHEAPER",
  dominantBg: "#0f172a",
  accentPrimary: "#38bdf8",
  accentSecondary: "#facc15",
};

/**
 * 1280x720 High-CTR Long-Form Thumbnail styled dynamically from config/longform_rules.json
 * while featuring our exact locked 2D MojaWire host character.
 */
export const LongformThumbnail: React.FC<ThumbnailProps> = (incoming) => {
  const headline = (incoming.headline || DEFAULT_THUMBNAIL_PROPS.headline!).toUpperCase();
  const badge = (incoming.badgeText || DEFAULT_THUMBNAIL_PROPS.badgeText!).toUpperCase();
  const stat = (incoming.statText || DEFAULT_THUMBNAIL_PROPS.statText!).toUpperCase();
  const bg = incoming.dominantBg || "#0f172a";
  const primary = incoming.accentPrimary || "#38bdf8";
  const secondary = incoming.accentSecondary || "#facc15";

  const pal: AccentPalette = {
    name: "thumb",
    primary,
    soft: `${primary}38`,
    border: primary,
    secondary,
    secondarySoft: `${secondary}33`,
    positive: "#34d399",
    glow: `${primary}88`,
    bgTop: bg,
    bgMid: bg,
    bgBot: "#04070d",
  };

  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(ellipse 95% 95% at 72% 42%, ${primary}55 0%, ${bg} 55%, #050811 100%)`,
        overflow: "hidden",
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      {/* Subtle diagonal graphic beam */}
      <div
        style={{
          position: "absolute",
          top: -120,
          right: 260,
          width: 240,
          height: 1100,
          background: `linear-gradient(180deg, ${secondary}44 0%, transparent 80%)`,
          transform: "rotate(-18deg)",
          filter: "blur(24px)",
        }}
      />

      {/* Left high-contrast focal text stack (<=4 words per blueprint!) */}
      <div
        style={{
          position: "absolute",
          left: 64,
          top: 0,
          bottom: 0,
          width: 720,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          zIndex: 10,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignSelf: "flex-start",
            backgroundColor: secondary,
            color: "#050811",
            fontSize: 30,
            fontWeight: 900,
            letterSpacing: 2.2,
            padding: "12px 28px",
            borderRadius: 14,
            marginBottom: 28,
            boxShadow: `0 12px 38px ${secondary}66`,
          }}
        >
          {badge}
        </div>

        <div
          style={{
            color: "#ffffff",
            fontSize: headline.length > 14 ? 92 : 112,
            fontWeight: 900,
            lineHeight: 0.96,
            letterSpacing: -3.5,
            textShadow: "0 18px 46px rgba(0,0,0,0.85)",
          }}
        >
          {headline}
        </div>

        <div
          style={{
            marginTop: 34,
            display: "inline-flex",
            alignSelf: "flex-start",
            backgroundColor: primary,
            color: "#050811",
            fontSize: 42,
            fontWeight: 900,
            padding: "14px 34px",
            borderRadius: 999,
            boxShadow: `0 14px 44px ${primary}88`,
          }}
        >
          {stat}
        </div>
      </div>

      {/* Right focal locked 2D MojaWire host */}
      <div
        style={{
          position: "absolute",
          right: -60,
          bottom: -55,
          width: 680,
          height: 740,
          transform: "scale(1.06)",
          transformOrigin: "50% 100%",
          zIndex: 12,
        }}
      >
        <Presenter pose="pointing_up" poseStartSec={0} palette={pal} />
      </div>
    </AbsoluteFill>
  );
};
