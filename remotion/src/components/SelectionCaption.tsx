import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, CaptionBeat, PALETTE } from "../types";
import { SPRING_BOUNCY, SPRING_SNAPPY } from "../utils/animation";

interface SelectionCaptionProps {
  captions: CaptionBeat[];
  palette?: AccentPalette;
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
 * Kinetic selection-box captions positioned in the MIDDLE zone (between the
 * top 55% visual stage and the bottom 30% presenter) so the eye reads:
 * visual -> caption -> host.
 */
export const SelectionCaption: React.FC<SelectionCaptionProps> = ({
  captions,
  palette,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  const beat = captions.find((c) => time >= c.start && time <= c.end);
  if (!beat) return null;

  const primary = palette?.primary || PALETTE.blue;
  const soft = palette?.soft || PALETTE.blueSoft;
  const glow = palette?.glow || "rgba(59,130,246,0.55)";

  const localFrame = frame - beat.start * fps;
  const endFrame = (beat.end - beat.start) * fps;

  const enter = spring({
    frame: localFrame,
    fps,
    config: SPRING_SNAPPY,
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

  const targetNorm = cleanWord(beat.highlight);
  const words = beat.text.split(" ").filter(Boolean);

  return (
    <div
      style={{
        position: "absolute",
        top: 942,
        left: 48,
        right: 48,
        minHeight: 165,
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        pointerEvents: "none",
        zIndex: 20,
        opacity: interpolate(enter, [0, 0.4, 1], [0, 1, 1]) * (1 - exitSpring * 0.9),
        transform: `translateY(${interpolate(enter, [0, 1], [26, 0]) - exitSpring * 18}px) scale(${interpolate(
          enter,
          [0, 1],
          [0.92, 1]
        )})`,
      }}
    >
      <div
        style={{
          display: "inline-flex",
          flexWrap: "wrap",
          justifyContent: "center",
          alignItems: "center",
          columnGap: 18,
          rowGap: 14,
          maxWidth: 960,
          textAlign: "center",
          fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
          fontSize: 60,
          fontWeight: 900,
          lineHeight: 1.18,
          letterSpacing: -1.0,
          color: "#f8fafc",
          textShadow: "0 10px 34px rgba(2, 6, 18, 0.95)",
        }}
      >
        {words.map((word, idx) => {
          const wordPop = spring({
            frame: Math.max(0, localFrame - idx),
            fps,
            config: SPRING_SNAPPY,
          });
          const isMatch =
            targetNorm.length > 0 && cleanWord(word) === targetNorm;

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

          const boxScale = interpolate(boxSnap, [0, 1], [0.84, 1.03]);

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
                  boxShadow: `0 0 30px ${glow}, inset 0 0 18px ${soft}`,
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
