import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, EndingStyle, PALETTE, WordTiming } from "../types";
import {
  getWordEmphasisPulse,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";
import { GlassCard } from "./GlassCard";

interface ClosingQuestionBeatProps {
  data: {
    badge?: string;
    themeLabel?: string;
    question?: string;
    highlightWord?: string;
    sideALabel?: string;
    sideASub?: string;
    sideBLabel?: string;
    sideBSub?: string;
    prompt?: string;
  };
  palette: AccentPalette;
  startSec: number;
  wordTimings?: WordTiming[];
  loopBridge?: number;
  endingStyle?: EndingStyle;
}

const cleanW = (w: string) => w.toLowerCase().replace(/[^a-z0-9%$]/g, "");

/**
 * Distinct Beat 5 closing question / viewer-take split card highlighting the
 * two sides of the final voiceover question (e.g., TRUST vs HUMAN BRAKES).
 */
export const ClosingQuestionBeat: React.FC<ClosingQuestionBeatProps> = ({
  data,
  palette,
  startSec,
  wordTimings,
  loopBridge = 0,
  endingStyle = "comment_bait_split",
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / Math.max(1, fps);
  const localFrame = Math.max(0, frame - startSec * fps);

  const enter = spring({ frame: localFrame, fps, config: SPRING_SNAPPY });
  const sweep = spring({ frame: Math.max(0, localFrame - 6), fps, config: SPRING_BOUNCY });
  const leftPop = spring({ frame: Math.max(0, localFrame - 9), fps, config: SPRING_BOUNCY });
  const orPop = spring({ frame: Math.max(0, localFrame - 12), fps, config: SPRING_BOUNCY });
  const rightPop = spring({ frame: Math.max(0, localFrame - 15), fps, config: SPRING_BOUNCY });

  const live = pulsingAlpha(frame, fps, 2.8);
  const alt = 0.5 + 0.5 * Math.sin(time * 3.1);
  const emphasis = getWordEmphasisPulse(
    wordTimings,
    time,
    data?.highlightWord ? [data.highlightWord] : undefined
  );

  const hlNorm = cleanW(data?.highlightWord ?? "");
  const words = (data?.question ?? "Which side do you take?").split(/\s+/).filter(Boolean);
  const bridgeWeight =
    endingStyle === "seamless_loop"
      ? 1.0
      : endingStyle === "hybrid_loop_split"
      ? 0.85
      : 0.48;

  return (
    <div
      style={{
        width: "100%",
        opacity: interpolate(enter, [0, 0.3, 1], [0, 1, 1]),
        transform: `translateY(${interpolate(enter, [0, 1], [28, 0])}px) scale(${1 + emphasis * 0.018})`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      <GlassCard palette={palette} flash={loopBridge * bridgeWeight} accentColor={palette.glow}>
        {/* Header row */}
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
              display: "inline-flex",
              alignItems: "center",
              gap: 10,
              color: palette.primary,
              fontSize: 20,
              fontWeight: 900,
              letterSpacing: 2.0,
            }}
          >
            <span
              style={{
                width: 9,
                height: 9,
                borderRadius: 99,
                backgroundColor: palette.primary,
                boxShadow: `0 0 12px ${palette.primary}`,
                opacity: live,
              }}
            />
            {data?.badge ?? "YOUR TAKE"}
          </span>
          <span
            style={{
              backgroundColor: palette.secondarySoft,
              color: palette.secondary,
              fontSize: 16,
              fontWeight: 900,
              letterSpacing: 1.5,
              padding: "6px 16px",
              borderRadius: 999,
            }}
          >
            {data?.themeLabel ?? "PICK A SIDE"}
          </span>
        </div>

        {/* Closing voiceover question */}
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "center",
            columnGap: 12,
            rowGap: 10,
            textAlign: "center",
            fontSize: 44,
            fontWeight: 900,
            lineHeight: 1.24,
            color: PALETTE.textWhite,
            marginBottom: 34,
            padding: "0 8px",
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
                  padding: "2px 14px 4px 14px",
                  color: pct > 45 ? "#050810" : "#ffffff",
                }}
              >
                <span
                  style={{
                    position: "absolute",
                    inset: 0,
                    borderRadius: 12,
                    background: `linear-gradient(90deg, ${palette.primary} 0%, ${palette.secondary} 100%)`,
                    clipPath: `inset(0 ${100 - pct}% 0 0 round 12px)`,
                    boxShadow: `0 0 28px ${palette.glow}`,
                    zIndex: 0,
                  }}
                />
                <span style={{ position: "relative", zIndex: 1 }}>{w}</span>
              </span>
            );
          })}
        </div>

        {/* Split viewer-take choice cards */}
        <div
          style={{
            display: "flex",
            alignItems: "stretch",
            gap: 14,
            position: "relative",
          }}
        >
          {/* Side A */}
          <div
            style={{
              flex: 1,
              background: `linear-gradient(155deg, ${palette.soft} 0%, rgba(15, 23, 42, 0.72) 100%)`,
              borderRadius: 22,
              padding: "26px 20px",
              textAlign: "center",
              border: `1.5px solid ${palette.primary}${alt > 0.5 ? "aa" : "44"}`,
              boxShadow: `0 12px 34px ${palette.primary}${alt > 0.5 ? "36" : "14"}`,
              opacity: leftPop,
              transform: `translateX(${interpolate(leftPop, [0, 1], [-22, 0])}px) scale(${
                1 + alt * 0.022
              })`,
            }}
          >
            <div
              style={{
                color: palette.primary,
                fontSize: 15,
                fontWeight: 900,
                letterSpacing: 1.8,
                marginBottom: 8,
              }}
            >
              SIDE A
            </div>
            <div
              style={{
                color: "#f8fafc",
                fontSize: 30,
                fontWeight: 900,
                lineHeight: 1.15,
                letterSpacing: 0.4,
              }}
            >
              {data?.sideALabel ?? "TRUST IT"}
            </div>
            {data?.sideASub ? (
              <div
                style={{
                  color: "#cbd5e1",
                  fontSize: 18,
                  fontWeight: 600,
                  marginTop: 8,
                }}
              >
                {data.sideASub}
              </div>
            ) : null}
          </div>

          {/* Center OR pill */}
          <div
            style={{
              alignSelf: "center",
              width: 52,
              height: 52,
              flexShrink: 0,
              borderRadius: 999,
              backgroundColor: "rgba(9, 14, 26, 0.92)",
              border: `1.5px solid ${palette.border}`,
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              color: "#f8fafc",
              fontSize: 16,
              fontWeight: 900,
              letterSpacing: 1.2,
              boxShadow: `0 0 22px ${palette.glow}`,
              opacity: orPop,
              transform: `scale(${interpolate(orPop, [0, 1], [0.5, 1])})`,
            }}
          >
            OR
          </div>

          {/* Side B */}
          <div
            style={{
              flex: 1,
              background: `linear-gradient(155deg, ${palette.secondarySoft} 0%, rgba(15, 23, 42, 0.72) 100%)`,
              borderRadius: 22,
              padding: "26px 20px",
              textAlign: "center",
              border: `1.5px solid ${palette.secondary}${alt <= 0.5 ? "aa" : "44"}`,
              boxShadow: `0 12px 34px ${palette.secondary}${alt <= 0.5 ? "36" : "14"}`,
              opacity: rightPop,
              transform: `translateX(${interpolate(rightPop, [0, 1], [22, 0])}px) scale(${
                1 + (1 - alt) * 0.022
              })`,
            }}
          >
            <div
              style={{
                color: palette.secondary,
                fontSize: 15,
                fontWeight: 900,
                letterSpacing: 1.8,
                marginBottom: 8,
              }}
            >
              SIDE B
            </div>
            <div
              style={{
                color: "#f8fafc",
                fontSize: 30,
                fontWeight: 900,
                lineHeight: 1.15,
                letterSpacing: 0.4,
              }}
            >
              {data?.sideBLabel ?? "ADD BRAKES"}
            </div>
            {data?.sideBSub ? (
              <div
                style={{
                  color: "#cbd5e1",
                  fontSize: 18,
                  fontWeight: 600,
                  marginTop: 8,
                }}
              >
                {data.sideBSub}
              </div>
            ) : null}
          </div>
        </div>

        <div
          style={{
            marginTop: 22,
            textAlign: "center",
            color: PALETTE.textMuted,
            fontSize: 19,
            fontWeight: 700,
            letterSpacing: 0.6,
            opacity: interpolate(localFrame, [14, 24], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            }),
          }}
        >
          {data?.prompt ??
            (endingStyle === "seamless_loop"
              ? "Watch how this connects ↻"
              : "Comment A or B ↓")}
        </div>
      </GlassCard>
    </div>
  );
};
