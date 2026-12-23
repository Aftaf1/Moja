import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, WordTiming } from "../types";
import {
  getWordEmphasisPulse,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";

interface QuoteDebateBeatProps {
  data: {
    title?: string;
    badge?: string;
    quote?: string;
    highlightWord?: string;
    attribution?: string;
    sideA?: string;
    sideB?: string;
    activeSide?: "A" | "B";
  };
  palette: AccentPalette;
  startSec: number;
  wordTimings?: WordTiming[];
}

const cleanW = (w: string) => w.toLowerCase().replace(/[^a-z0-9%$]/g, "");

/**
 * Open Magazine Pull-Quote Poster (NO enclosing rectangle box!):
 * Giant translucent quote glyph, thick vertical neon spine, punchy spoken text,
 * and floating verdict pills underneath.
 */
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

  const enter = spring({ frame: localFrame, fps, config: SPRING_SNAPPY });
  const sweep = spring({ frame: Math.max(0, localFrame - 6), fps, config: SPRING_BOUNCY });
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
  const activeSide = data?.activeSide;
  const pulse = 0.5 + 0.5 * Math.sin(time * 3.4);

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        padding: "24px 18px",
        opacity: interpolate(enter, [0, 0.3, 1], [0, 1, 1]),
        transform: `translateY(${interpolate(enter, [0, 1], [28, 0])}px) scale(${1 + emphasis * 0.02})`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      {/* Giant decorative quote glyph */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: -42,
          left: 8,
          fontSize: 220,
          fontWeight: 900,
          lineHeight: 1,
          color: palette.primary,
          opacity: 0.22,
          pointerEvents: "none",
        }}
      >
        “
      </div>

      {/* Top badge */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginBottom: 26,
          paddingLeft: 28,
        }}
      >
        <span
          style={{
            color: palette.primary,
            fontSize: 20,
            fontWeight: 900,
            letterSpacing: 2.4,
            textShadow: "0 4px 14px rgba(0,0,0,0.7)",
          }}
        >
          {data?.title ?? "THE BIG QUOTE"}
        </span>
        <span
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 8,
            backgroundColor: "rgba(0,0,0,0.52)",
            border: `1.5px solid ${palette.secondary}`,
            color: "#ffffff",
            fontSize: 17,
            fontWeight: 900,
            letterSpacing: 1.5,
            padding: "8px 18px",
            borderRadius: 999,
          }}
        >
          <span style={{ width: 8, height: 8, borderRadius: 99, backgroundColor: palette.secondary, opacity: live }} />
          {data?.badge ?? "HOT TAKE"}
        </span>
      </div>

      {/* Open editorial pull-quote with thick vertical spine */}
      <div
        style={{
          position: "relative",
          borderLeft: `8px solid ${palette.primary}`,
          padding: "10px 18px 10px 36px",
          marginBottom: 38,
        }}
      >
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            columnGap: 14,
            rowGap: 14,
            fontSize: 50,
            fontWeight: 900,
            lineHeight: 1.2,
            color: "#ffffff",
            textShadow: "0 10px 32px rgba(0,0,0,0.85)",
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
                  padding: "2px 14px 6px 14px",
                  color: pct > 45 ? "#050811" : "#ffffff",
                  textShadow: pct > 45 ? "none" : "0 8px 24px rgba(0,0,0,0.7)",
                }}
              >
                <span
                  style={{
                    position: "absolute",
                    inset: 0,
                    borderRadius: 14,
                    background: palette.primary,
                    clipPath: `inset(0 ${100 - pct}% 0 0 round 14px)`,
                    boxShadow: `0 0 28px ${palette.glow}`,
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
              marginTop: 24,
              color: palette.secondary,
              fontSize: 22,
              fontWeight: 800,
              letterSpacing: 1.2,
              textShadow: "0 4px 12px rgba(0,0,0,0.75)",
            }}
          >
            — {data.attribution}
          </div>
        ) : null}
      </div>

      {/* Floating verdict pill chips */}
      <div style={{ display: "flex", gap: 20 }}>
        <div
          style={{
            flex: 1,
            backgroundColor: activeSide === "A" ? palette.primary : "rgba(0,0,0,0.52)",
            border: `2px solid ${activeSide === "A" ? "#ffffff" : "rgba(255,255,255,0.22)"}`,
            borderRadius: 999,
            padding: "20px 26px",
            textAlign: "center",
            color: activeSide === "A" ? "#050811" : "#f1f5f9",
            fontSize: 22,
            fontWeight: 900,
            letterSpacing: 1.4,
            boxShadow: activeSide === "A" ? `0 0 34px ${palette.glow}` : "none",
            opacity: pillA * (activeSide === "B" ? 0.72 : 1),
            transform: `scale(${interpolate(pillA, [0, 1], [0.88, 1]) * (activeSide === "A" ? 1 + pulse * 0.03 : 1)})`,
          }}
        >
          ▲ {data?.sideA ?? "BIG WIN"}
        </div>
        <div
          style={{
            flex: 1,
            backgroundColor: activeSide === "B" ? palette.secondary : "rgba(0,0,0,0.52)",
            border: `2px solid ${activeSide === "B" ? "#ffffff" : "rgba(255,255,255,0.22)"}`,
            borderRadius: 999,
            padding: "20px 26px",
            textAlign: "center",
            color: activeSide === "B" ? "#050811" : "#f1f5f9",
            fontSize: 22,
            fontWeight: 900,
            letterSpacing: 1.4,
            boxShadow: activeSide === "B" ? `0 0 34px ${palette.glow}` : "none",
            opacity: pillB * (activeSide === "A" ? 0.72 : 1),
            transform: `scale(${interpolate(pillB, [0, 1], [0.88, 1]) * (activeSide === "B" ? 1 + pulse * 0.03 : 1)})`,
          }}
        >
          ▼ {data?.sideB ?? "BIG RISK"}
        </div>
      </div>
    </div>
  );
};
