import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, EndingStyle, WordTiming } from "../types";
import {
  getWordEmphasisPulse,
  pulsingAlpha,
  SPRING_BOUNCY,
  SPRING_SNAPPY,
} from "../utils/animation";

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
 * Bold Two-Sided Beat 5 Ending Showdown (NO generic outer rectangle box!):
 * Full-width floating debate question, two crisp contrasting A / B angled slabs,
 * glowing central OR badge, and punchy comment/loop CTA pill.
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
  const leftPop = spring({ frame: Math.max(0, localFrame - 8), fps, config: SPRING_BOUNCY });
  const orPop = spring({ frame: Math.max(0, localFrame - 11), fps, config: SPRING_BOUNCY });
  const rightPop = spring({ frame: Math.max(0, localFrame - 14), fps, config: SPRING_BOUNCY });

  const live = pulsingAlpha(frame, fps, 3.0);
  const alt = 0.5 + 0.5 * Math.sin(time * 3.1);
  const emphasis = getWordEmphasisPulse(
    wordTimings,
    time,
    data?.highlightWord ? [data.highlightWord] : undefined
  );
  const hlNorm = cleanW(data?.highlightWord ?? "");
  const words = (data?.question ?? "Which side do you pick?").split(/\s+/).filter(Boolean);
  const bridgeBoost = endingStyle === "seamless_loop" ? 1.0 : 0.65;

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        padding: "20px 10px",
        opacity: interpolate(enter, [0, 0.3, 1], [0, 1, 1]),
        transform: `translateY(${interpolate(enter, [0, 1], [24, 0])}px) scale(${
          1 + emphasis * 0.02 + loopBridge * 0.025 * bridgeBoost
        })`,
        fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
      }}
    >
      {/* Floating debate eyebrow pill */}
      <div style={{ display: "flex", justifyContent: "center", marginBottom: 24 }}>
        <span
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 10,
            padding: "9px 24px",
            borderRadius: 999,
            backgroundColor: palette.primary,
            color: "#050811",
            fontSize: 19,
            fontWeight: 900,
            letterSpacing: 2.2,
            boxShadow: `0 8px 30px ${palette.glow}`,
          }}
        >
          <span style={{ width: 9, height: 9, borderRadius: 99, backgroundColor: "#050811", opacity: live }} />
          {data?.badge ?? "PICK A SIDE"}
        </span>
      </div>

      {/* Full-width floating debate question */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          justifyContent: "center",
          columnGap: 14,
          rowGap: 12,
          textAlign: "center",
          fontSize: 54,
          fontWeight: 900,
          lineHeight: 1.14,
          letterSpacing: -1.4,
          color: "#ffffff",
          marginBottom: 38,
          textShadow: "0 12px 34px rgba(0,0,0,0.85)",
        }}
      >
        {words.map((w, i) => {
          const isMatch = hlNorm.length >= 2 && cleanW(w) === hlNorm;
          if (!isMatch) return <span key={i}>{w}</span>;
          const m = w.match(/^([^,.!?;:]+)([,.!?;:]*)$/);
          const core = m ? m[1] : w;
          const trail = m ? m[2] : "";
          const pct = Math.max(0, Math.min(1, sweep)) * 100;
          return (
            <span key={i} style={{ display: "inline-flex", alignItems: "baseline" }}>
              <span
                style={{
                  position: "relative",
                  display: "inline-block",
                  padding: "2px 16px 6px 16px",
                  color: pct > 45 ? "#050811" : "#ffffff",
                  textShadow: pct > 45 ? "none" : "0 8px 24px rgba(0,0,0,0.7)",
                }}
              >
                <span
                  style={{
                    position: "absolute",
                    inset: 0,
                    borderRadius: 14,
                    background: `linear-gradient(90deg, ${palette.primary} 0%, ${palette.secondary} 100%)`,
                    clipPath: `inset(0 ${100 - pct}% 0 0 round 14px)`,
                    boxShadow: `0 0 32px ${palette.glow}`,
                    zIndex: 0,
                  }}
                />
                <span style={{ position: "relative", zIndex: 1 }}>{core}</span>
              </span>
              {trail ? <span style={{ marginLeft: 2 }}>{trail}</span> : null}
            </span>
          );
        })}
      </div>

      {/* Two separate bold angled A / B choice slabs */}
      <div style={{ position: "relative", display: "flex", gap: 26, marginBottom: 30 }}>
        <div
          style={{
            flex: 1,
            background: `linear-gradient(155deg, ${palette.primary} 0%, rgba(12,18,32,0.92) 150%)`,
            borderRadius: 28,
            padding: "36px 26px",
            textAlign: "center",
            boxShadow: `0 22px 54px ${palette.glow}, 0 0 ${Math.round(14 + alt * 22)}px ${palette.glow}`,
            transform: `translateX(${interpolate(leftPop, [0, 1], [-24, 0])}px) rotate(-1.8deg) scale(${interpolate(
              leftPop,
              [0, 1],
              [0.88, 1]
            )})`,
            opacity: leftPop,
          }}
        >
          <div style={{ color: "rgba(5,8,17,0.75)", fontSize: 16, fontWeight: 900, letterSpacing: 2.0 }}>
            OPTION A
          </div>
          <div style={{ color: "#050811", fontSize: 34, fontWeight: 900, marginTop: 8, lineHeight: 1.1 }}>
            {data?.sideALabel ?? "YES"}
          </div>
          {data?.sideASub ? (
            <div style={{ color: "rgba(5,8,17,0.82)", fontSize: 20, fontWeight: 700, marginTop: 10 }}>
              {data.sideASub}
            </div>
          ) : null}
        </div>

        <div
          style={{
            position: "absolute",
            left: "50%",
            top: "50%",
            width: 72,
            height: 72,
            marginLeft: -36,
            marginTop: -36,
            borderRadius: "50%",
            backgroundColor: "#050811",
            border: "3px solid #ffffff",
            color: "#ffffff",
            fontSize: 22,
            fontWeight: 900,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 5,
            boxShadow: "0 10px 30px rgba(0,0,0,0.8)",
            transform: `scale(${interpolate(orPop, [0, 1], [0.4, 1])})`,
          }}
        >
          OR
        </div>

        <div
          style={{
            flex: 1,
            background: "rgba(8, 12, 22, 0.78)",
            border: `2.5px solid ${palette.secondary}`,
            borderRadius: 28,
            padding: "36px 26px",
            textAlign: "center",
            backdropFilter: "blur(20px)",
            boxShadow: `0 22px 54px rgba(0,0,0,0.62), 0 0 ${Math.round(12 + (1 - alt) * 20)}px ${palette.secondarySoft}`,
            transform: `translateX(${interpolate(rightPop, [0, 1], [24, 0])}px) rotate(1.8deg) scale(${interpolate(
              rightPop,
              [0, 1],
              [0.88, 1]
            )})`,
            opacity: rightPop,
          }}
        >
          <div style={{ color: palette.secondary, fontSize: 16, fontWeight: 900, letterSpacing: 2.0 }}>
            OPTION B
          </div>
          <div style={{ color: "#ffffff", fontSize: 34, fontWeight: 900, marginTop: 8, lineHeight: 1.1 }}>
            {data?.sideBLabel ?? "NO"}
          </div>
          {data?.sideBSub ? (
            <div style={{ color: "rgba(255,255,255,0.78)", fontSize: 20, fontWeight: 700, marginTop: 10 }}>
              {data.sideBSub}
            </div>
          ) : null}
        </div>
      </div>

      {/* Crisp bottom CTA pill */}
      <div style={{ display: "flex", justifyContent: "center" }}>
        <span
          style={{
            backgroundColor: "rgba(0,0,0,0.58)",
            border: `1.5px solid rgba(255,255,255,0.28)`,
            color: "#ffffff",
            fontSize: 22,
            fontWeight: 900,
            letterSpacing: 1.2,
            padding: "12px 30px",
            borderRadius: 999,
          }}
        >
          {data?.prompt ?? "Comment A or B ↓"}
        </span>
      </div>
    </div>
  );
};
