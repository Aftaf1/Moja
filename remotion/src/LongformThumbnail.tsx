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
  layout?: string;
  textWordCountMax?: number;
  highContrast?: boolean;
  focalPoint?: string;
  emotion?: string;
}

export const DEFAULT_THUMBNAIL_PROPS: ThumbnailProps = {
  headline: "6 AI SHIFTS",
  badgeText: "WEEKLY BRIEF",
  statText: "3X CHEAPER",
  dominantBg: "#0f172a",
  accentPrimary: "#38bdf8",
  accentSecondary: "#facc15",
  layout: "split_left_text_right_host",
  textWordCountMax: 4,
  highContrast: true,
};

/**
 * 1280x720 High-CTR Long-Form Thumbnail styled dynamically from config/longform_rules.json
 * while featuring our exact locked 2D MojaWire host character.
 */
export const LongformThumbnail: React.FC<ThumbnailProps> = (incoming) => {
  const maxWords = Math.max(2, Math.min(5, incoming.textWordCountMax || DEFAULT_THUMBNAIL_PROPS.textWordCountMax!));
  const rawHeadline = (incoming.headline || DEFAULT_THUMBNAIL_PROPS.headline!).trim();
  const headline = rawHeadline.split(/\s+/).slice(0, maxWords).join(" ").toUpperCase();
  const badge = (incoming.badgeText || DEFAULT_THUMBNAIL_PROPS.badgeText!).toUpperCase();
  const stat = (incoming.statText || DEFAULT_THUMBNAIL_PROPS.statText!).toUpperCase();
  const bg = incoming.dominantBg || "#0f172a";
  const primary = incoming.accentPrimary || "#38bdf8";
  const secondary = incoming.accentSecondary || "#facc15";
  const layout = (incoming.layout || "split_left_text_right_host").toLowerCase();
  const hostOnLeft = layout.includes("left_host") || layout.includes("right_text");
  const isCentered = layout.includes("center");
  const highContrast = incoming.highContrast !== false;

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

  const glowX = isCentered ? "50%" : hostOnLeft ? "28%" : "72%";
  const textBoxStyle: React.CSSProperties = isCentered
    ? {
        position: "absolute",
        left: 80,
        right: 260,
        top: 0,
        bottom: 0,
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: "center",
        textAlign: "center",
        zIndex: 10,
      }
    : {
        position: "absolute",
        [hostOnLeft ? "right" : "left"]: 64,
        top: 0,
        bottom: 0,
        width: 720,
        display: "flex",
        flexDirection: "column",
        justifyContent: "center",
        alignItems: hostOnLeft ? "flex-end" : "flex-start",
        textAlign: hostOnLeft ? "right" : "left",
        zIndex: 10,
      };

  const hostBoxStyle: React.CSSProperties = isCentered
    ? {
        position: "absolute",
        right: -120,
        bottom: -70,
        width: 560,
        height: 620,
        transform: "scale(0.96)",
        transformOrigin: "50% 100%",
        zIndex: 12,
      }
    : {
        position: "absolute",
        [hostOnLeft ? "left" : "right"]: -60,
        bottom: -55,
        width: 680,
        height: 740,
        transform: hostOnLeft ? "scaleX(-1) scale(1.06)" : "scale(1.06)",
        transformOrigin: "50% 100%",
        zIndex: 12,
      };

  return (
    <AbsoluteFill
      style={{
        background: highContrast
          ? `radial-gradient(ellipse 95% 95% at ${glowX} 42%, ${primary}66 0%, ${bg} 50%, #03050a 100%)`
          : `radial-gradient(ellipse 95% 95% at ${glowX} 42%, ${primary}44 0%, ${bg} 62%, #050811 100%)`,
        overflow: "hidden",
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      {/* Subtle diagonal graphic beam */}
      <div
        style={{
          position: "absolute",
          top: -120,
          [hostOnLeft ? "left" : "right"]: 260,
          width: 240,
          height: 1100,
          background: `linear-gradient(180deg, ${secondary}44 0%, transparent 80%)`,
          transform: hostOnLeft ? "rotate(18deg)" : "rotate(-18deg)",
          filter: "blur(24px)",
        }}
      />

      {/* High-contrast focal text stack (<= textWordCountMax words per blueprint) */}
      <div style={textBoxStyle}>
        <div
          style={{
            display: "inline-flex",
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

      {/* Hard-locked 2D MojaWire host */}
      <div style={hostBoxStyle}>
        <Presenter pose="pointing_up" poseStartSec={0} palette={pal} />
      </div>
    </AbsoluteFill>
  );
};
