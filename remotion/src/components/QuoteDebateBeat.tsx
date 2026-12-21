import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PALETTE, WordTiming } from "../types";
import {
  getWordEmphasisPulse,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";
import { GlassCard } from "./GlassCard";

interface QuoteDebateBeatProps {
  data: {
    title?: string;
    badge?: string;
    quote?: string;
    highlightWord?: string;
    attribution?: string;
    sideA?: string;
    sideB?: string;
  };
  palette: AccentPalette;
  startSec: number;
  wordTimings?: WordTiming[];
}

const cleanW = (w: string) => w.toLowerCase().replace(/[^a-z0-9%$]/g, "");

export const QuoteDebateBeat: React.FC<QuoteDebateBeatProps> = ({
  data,
  palette,
  startSec,
  wordTimings,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / Math.max(1, fps);
  const localFrame = Math.max(0, frame - startSec * fps);

  const enter = spring({
    frame: localFrame,
    fps,
    config: SPRING_SNAPPY,
  });
  const sweep = spring({
    frame: Math.max(0, localFrame - 6),
    fps,
    config: SPRING_BOUNCY,
  });
  const pillA = spring({ frame: Math.max(0, localFrame - 10), fps, config: SPRING_BOUNCY });
  const pillB = spring({ frame: Math.max(0, localFrame - 14), fps, config: SPRING_BOUNCY });
  const live = pulsingAlpha(frame, fps, 2.8);
  const emphasis = getWordEmphasisPulse(
    wordTimings,
    time,
    data?.highlightWord ? [data.highlightWord] : undefined
  );

  const hlNorm = cleanW(data?.highlightWord ?? "");
  const words = (data?.quote ?? "").split(/\s+/).filter(Boolean);

  return (
    <div
      style={{
        width: "100%",
        opacity: interpolate(enter, [0, 0.3, 1], [0, 1, 1]),
        transform: `translateY(${interpolate(enter, [0, 1], [28, 0])}px) scale(${1 + emphasis * 0.02})`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard accentColor={palette.glow}>
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            marginBottom: 26,
          }}
        >
          <span
            style={{
              color: PALETTE.textMuted,
              fontSize: 20,
              fontWeight: 800,
              letterSpacing: 2.0,
            }}
          >
            {data?.title ?? "THE CORE TENSION"}
          </span>
          <span
            style={{
              display: "inline-flex",
              alignItems: "center",
              gap: 8,
              backgroundColor: palette.secondarySoft,
              color: palette.secondary,
              fontSize: 17,
              fontWeight: 900,
              letterSpacing: 1.4,
              padding: "6px 16px",
              borderRadius: 999,
            }}
          >
            <span
              style={{
                width: 8,
                height: 8,
                borderRadius: 99,
                backgroundColor: palette.secondary,
                opacity: live,
              }}
            />
            {data?.badge ?? "DEBATE"}
          </span>
        </div>

        {/* Callout quote block with left accent rail */}
        <div
          style={{
            borderLeft: `5px solid ${palette.primary}`,
            paddingLeft: 26,
            marginBottom: 28,
          }}
        >
          <div
            style={{
              display: "flex",
              flexWrap: "wrap",
              columnGap: 11,
              rowGap: 8,
              fontSize: 36,
              fontWeight: 800,
              lineHeight: 1.24,
              color: PALETTE.textWhite,
            }}
          >
            {words.map((w, i) => {
              const isMatch = hlNorm.length >= 2 && cleanW(w) === hlNorm;
              if (!isMatch) return <span key={i}>{w}</span>;
              const pct = Math.max(0, Math.min(1, sweep)) * 100;
              return (
                <span
                  key={i}
                  style={{
                    position: "relative",
                    display: "inline-block",
                    padding: "0 10px 3px 10px",
                    color: pct > 45 ? "#050810" : "#ffffff",
                  }}
                >
                  <span
                    style={{
                      position: "absolute",
                      inset: 0,
                      borderRadius: 10,
                      background: palette.primary,
                      clipPath: `inset(0 ${100 - pct}% 0 0 round 10px)`,
                      boxShadow: `0 0 24px ${palette.glow}`,
                      zIndex: 0,
                    }}
                  />
                  <span style={{ position: "relative", zIndex: 1 }}>{w}</span>
                </span>
              );
            })}
          </div>
          {data?.attribution ? (
            <div
              style={{
                marginTop: 14,
                color: PALETTE.textMuted,
                fontSize: 18,
                fontWeight: 700,
                letterSpacing: 1.1,
              }}
            >
              — {data.attribution}
            </div>
          ) : null}
        </div>

        {/* Two opposing tension chips */}
        <div style={{ display: "flex", gap: 16 }}>
          <div
            style={{
              flex: 1,
              backgroundColor: "rgba(34, 197, 94, 0.14)",
              borderRadius: 18,
              padding: "16px 20px",
              textAlign: "center",
              color: "#86efac",
              fontSize: 19,
              fontWeight: 900,
              letterSpacing: 1.2,
              opacity: pillA,
              transform: `scale(${interpolate(pillA, [0, 1], [0.88, 1])})`,
            }}
          >
            ▲ {data?.sideA ?? "OPPORTUNITY"}
          </div>
          <div
            style={{
              flex: 1,
              backgroundColor: palette.secondarySoft,
              borderRadius: 18,
              padding: "16px 20px",
              textAlign: "center",
              color: palette.secondary,
              fontSize: 19,
              fontWeight: 900,
              letterSpacing: 1.2,
              opacity: pillB,
              transform: `scale(${interpolate(pillB, [0, 1], [0.88, 1])})`,
            }}
          >
            ▼ {data?.sideB ?? "RISK / HYPE"}
          </div>
        </div>
      </GlassCard>
    </div>
  );
};
