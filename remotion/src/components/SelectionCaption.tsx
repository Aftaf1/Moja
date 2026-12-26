import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, CaptionAnimationStyle, CaptionBeat, FontStyle, PALETTE } from "../types";
import { SPRING_BOUNCY, SPRING_SNAPPY } from "../utils/animation";
import { getFontFamily, getFontLetterSpacing, isValidHex } from "../utils/editingSpec";

interface SelectionCaptionProps {
  captions: CaptionBeat[];
  palette?: AccentPalette;
  animationStyle?: CaptionAnimationStyle;
  fontStyle?: FontStyle;
  highlightColor?: string;
  keywordPopScale?: number;
  textWordCountMax?: number;
  top?: number;
  left?: number;
  right?: number;
  fontSize?: number;
  maxWidth?: number;
}

const CornerHandle: React.FC<{ style: React.CSSProperties; borderColor: string }> = ({
  style,
  borderColor,
}) => (
  <span
    style={{
      position: "absolute",
      width: 11,
      height: 11,
      borderRadius: 2.5,
      backgroundColor: "#ffffff",
      border: `2.5px solid ${borderColor}`,
      boxShadow: `0 0 10px ${borderColor}`,
      ...style,
    }}
  />
);

const cleanWord = (w: string) => w.toLowerCase().replace(/[^a-z0-9$%./+-]/g, "");

/**
 * Adaptive high-contrast captions (free to vary animationStyle, fontStyle, highlightColor,
 * keywordPopScale, and textWordCountMax via optimization_rules.json / longform_rules.json)
 * usable in both 9:16 Shorts and 16:9 Long-Form layouts.
 */
export const SelectionCaption: React.FC<SelectionCaptionProps> = ({
  captions,
  palette,
  animationStyle = "selection_snap",
  fontStyle = "inter_bold",
  highlightColor,
  keywordPopScale = 1.05,
  textWordCountMax = 5,
  top = 942,
  left = 48,
  right = 48,
  fontSize = 60,
  maxWidth = 960,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  const beat = captions.find((c) => time >= c.start && time <= c.end);
  if (!beat) return null;

  const primary = isValidHex(highlightColor) ? highlightColor!.trim() : palette?.primary || PALETTE.blue;
  const soft = isValidHex(highlightColor) ? `${highlightColor!.trim()}38` : palette?.soft || PALETTE.blueSoft;
  const glow = isValidHex(highlightColor) ? `${highlightColor!.trim()}88` : palette?.glow || "rgba(59,130,246,0.55)";
  const popMax = Math.max(1.0, Math.min(1.22, keywordPopScale || 1.05));
  const maxWords = Math.max(2, Math.min(7, textWordCountMax || 5));

  const localFrame = frame - beat.start * fps;
  const endFrame = (beat.end - beat.start) * fps;

  const enter = spring({
    frame: localFrame,
    fps,
    config: animationStyle === "pop_bounce" ? SPRING_BOUNCY : SPRING_SNAPPY,
  });

  const exitSpring = spring({
    frame: Math.max(0, localFrame - Math.max(0, endFrame - 7)),
    fps,
    config: SPRING_SNAPPY,
  });

  const boxSnap = spring({
    frame: Math.max(0, localFrame - 3),
    fps,
    config: SPRING_BOUNCY,
  });

  const pulseGlow = 0.72 + 0.28 * Math.sin(time * 6.0);
  const targetNorm = cleanWord(beat.highlight);
  const words = beat.text.split(" ").filter(Boolean).slice(0, maxWords);

  const startY = animationStyle === "slide_rise" ? 42 : 24;
  const startScale = animationStyle === "pop_bounce" ? 0.84 : 0.92;

  return (
    <div
      style={{
        position: "absolute",
        top,
        left,
        right,
        minHeight: 120,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 20,
        opacity: interpolate(enter, [0, 0.4, 1], [0, 1, 1]) * (1 - exitSpring * 0.9),
        transform: `translateY(${interpolate(enter, [0, 1], [startY, 0]) - exitSpring * 18}px) scale(${interpolate(
          enter,
          [0, 1],
          [startScale, 1]
        )})`,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          columnGap: Math.round(fontSize * 0.28),
          rowGap: Math.round(fontSize * 0.2),
          maxWidth,
          textAlign: "center",
          fontFamily: getFontFamily(fontStyle),
          fontSize,
          fontWeight: fontStyle === "mono_tech" ? 800 : 900,
          lineHeight: 1.18,
          letterSpacing: getFontLetterSpacing(fontStyle, -1.0),
          color: "#f8fafc",
          textShadow: "0 10px 34px rgba(2, 6, 18, 0.95)",
        }}
      >
        {words.map((word, idx) => {
          const wordPop = spring({
            frame: Math.max(0, localFrame - idx),
            fps,
            config: animationStyle === "pop_bounce" ? SPRING_BOUNCY : SPRING_SNAPPY,
          });
          const isMatch = targetNorm.length > 0 && cleanWord(word) === targetNorm;

          if (!isMatch) {
            return (
              <span
                key={idx}
                style={{
                  display: "inline-block",
                  opacity: interpolate(wordPop, [0, 0.45, 1], [0.72, 1, 1]),
                  transform: `translateY(${interpolate(wordPop, [0, 1], [8, 0])}px)`,
                }}
              >
                {word}
              </span>
            );
          }

          const boxScale =
            animationStyle === "pop_bounce"
              ? interpolate(boxSnap, [0, 1], [0.76, Math.max(1.04, popMax)])
              : interpolate(boxSnap, [0, 1], [0.86, popMax]);
          const glowOpacity = animationStyle === "pulse_glow" ? pulseGlow : 1;

          return (
            <span
              key={idx}
              style={{
                position: "relative",
                display: "inline-block",
                padding: "4px 18px 8px 18px",
                color: "#ffffff",
                transform: `scale(${boxScale}) translateY(${interpolate(wordPop, [0, 1], [8, 0])}px)`,
              }}
            >
              <span
                style={{
                  position: "absolute",
                  inset: 0,
                  borderRadius: 12,
                  backgroundColor: soft,
                  border: `3px solid ${primary}`,
                  boxShadow: `0 0 ${Math.round(30 * glowOpacity)}px ${glow}, inset 0 0 18px ${soft}`,
                  opacity: interpolate(boxSnap, [0, 0.2, 1], [0.68, 1, 1]),
                }}
              >
                <CornerHandle borderColor={primary} style={{ top: -7, left: -7 }} />
                <CornerHandle borderColor={primary} style={{ top: -7, right: -7 }} />
                <CornerHandle borderColor={primary} style={{ bottom: -7, left: -7 }} />
                <CornerHandle borderColor={primary} style={{ bottom: -7, right: -7 }} />
              </span>
              <span style={{ position: "relative", zIndex: 1 }}>{word}</span>
            </span>
          );
        })}
      </div>
    </div>
  );
};
