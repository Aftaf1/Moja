import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, CaptionBeat, PALETTE } from "../types";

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
      borderRadius: 2,
      backgroundColor: "#f8fafc",
      border: `2.5px solid ${borderColor}`,
      boxShadow: `0 0 8px ${borderColor}`,
      ...style,
    }}
  />
);

const cleanWord = (w: string) => w.toLowerCase().replace(/[^a-z0-9$%./]/g, "");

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
    config: { damping: 16, stiffness: 135 },
  });

  const fadeOut = interpolate(
    localFrame,
    [Math.max(0, endFrame - 8), endFrame],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  const boxSnap = spring({
    frame: Math.max(0, localFrame - 3),
    fps,
    config: { damping: 13, stiffness: 220 },
  });

  const targetNorm = cleanWord(beat.highlight);
  const words = beat.text.split(" ").filter(Boolean);

  return (
    <div
      style={{
        position: "absolute",
        top: 94,
        left: 52,
        right: 52,
        display: "flex",
        justifyContent: "center",
        pointerEvents: "none",
        opacity: enter * fadeOut,
        transform: `translateY(${interpolate(enter, [0, 1], [-18, 0])}px)`,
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
          fontSize: 58,
          fontWeight: 900,
          lineHeight: 1.18,
          letterSpacing: -0.8,
          color: PALETTE.textWhite,
          textShadow: "0 8px 28px rgba(4, 9, 20, 0.92)",
        }}
      >
        {words.map((word, idx) => {
          const isMatch =
            targetNorm.length > 0 && cleanWord(word) === targetNorm;

          if (!isMatch) {
            return (
              <span key={idx} style={{ display: "inline-block" }}>
                {word}
              </span>
            );
          }

          const boxScale = interpolate(boxSnap, [0, 1], [0.85, 1.0]);
          const boxOpacity = interpolate(boxSnap, [0, 0.25, 1], [0, 1, 1]);

          return (
            <span
              key={idx}
              style={{
                position: "relative",
                display: "inline-block",
                padding: "4px 16px 8px 16px",
                color: "#ffffff",
                transform: `scale(${boxScale})`,
              }}
            >
              <span
                style={{
                  position: "absolute",
                  inset: 0,
                  borderRadius: 10,
                  backgroundColor: soft,
                  border: `3px solid ${primary}`,
                  boxShadow: `0 0 26px ${glow}, inset 0 0 14px ${soft}`,
                  opacity: boxOpacity,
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
