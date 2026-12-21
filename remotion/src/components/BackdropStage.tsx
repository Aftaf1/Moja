import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, BackdropConcept } from "../types";

interface BackdropStageProps {
  concept: BackdropConcept;
  palette: AccentPalette;
}

const DUST_MOTES = [
  { x: 12, y: 18, r: 4, sp: 0.7 },
  { x: 84, y: 14, r: 5, sp: 0.55 },
  { x: 26, y: 42, r: 3.5, sp: 0.85 },
  { x: 74, y: 38, r: 6, sp: 0.45 },
  { x: 46, y: 24, r: 3, sp: 0.9 },
  { x: 64, y: 62, r: 4.5, sp: 0.6 },
  { x: 18, y: 74, r: 5, sp: 0.5 },
  { x: 88, y: 70, r: 3.5, sp: 0.75 },
];

export const BackdropStage: React.FC<BackdropStageProps> = ({ concept, palette }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const t = frame / fps;
  const drift = interpolate(frame, [0, durationInFrames], [0, 1], {
    extrapolateRight: "clamp",
  });
  const sway = Math.sin(t * 0.9);
  const breathe = Math.cos(t * 0.65);

  return (
    <AbsoluteFill style={{ backgroundColor: "#060912", overflow: "hidden" }}>
      {concept === "spotlight_studio" && (
        <>
          <AbsoluteFill
            style={{
              background: `radial-gradient(ellipse 95% 65% at ${50 + sway * 7}% ${16 + breathe * 3}%, ${palette.soft} 0%, rgba(14,22,40,0.92) 48%, #050811 100%)`,
            }}
          />
          {/* Soft volumetric overhead light cone */}
          <div
            style={{
              position: "absolute",
              top: -160,
              left: `${18 + sway * 4}%`,
              width: "64%",
              height: 1180,
              background: `linear-gradient(180deg, ${palette.primary}22 0%, ${palette.primary}06 55%, transparent 100%)`,
              clipPath: "polygon(32% 0%, 68% 0%, 100% 100%, 0% 100%)",
              filter: "blur(32px)",
              opacity: 0.75,
            }}
          />
          <div
            style={{
              position: "absolute",
              bottom: -40,
              left: 0,
              right: 0,
              height: 520,
              background: `radial-gradient(ellipse 80% 50% at 50% 95%, ${palette.soft} 0%, rgba(5,8,17,0) 74%)`,
            }}
          />
        </>
      )}

      {concept === "isometric_grid" && (
        <>
          <AbsoluteFill
            style={{
              background: "linear-gradient(180deg, #060b18 0%, #0d1830 58%, #060912 100%)",
            }}
          />
          {/* Ambient sky glow behind visual stage */}
          <div
            style={{
              position: "absolute",
              top: 100,
              left: "10%",
              width: "80%",
              height: 620,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.primary}24 0%, transparent 68%)`,
              filter: "blur(56px)",
              transform: `translateX(${sway * 30}px)`,
            }}
          />
          {/* Moving perspective grid floor */}
          <div
            style={{
              position: "absolute",
              left: -280,
              right: -280,
              bottom: -140,
              height: 1080,
              backgroundImage: `linear-gradient(${palette.primary}44 1.5px, transparent 1.5px), linear-gradient(90deg, ${palette.primary}44 1.5px, transparent 1.5px)`,
              backgroundSize: "78px 78px",
              transform: `perspective(640px) rotateX(60deg) translateY(${(frame * 2.1) % 78}px)`,
              maskImage: "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0.88) 38%, rgba(0,0,0,1) 100%)",
              WebkitMaskImage: "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0.88) 38%, rgba(0,0,0,1) 100%)",
            }}
          />
          {/* Floating parallax diamond planes */}
          {[
            { x: 74, y: 200, s: 58, c: palette.primary },
            { x: 938, y: 260, s: 46, c: palette.secondary },
            { x: 112, y: 1090, s: 68, c: palette.secondary },
            { x: 894, y: 1040, s: 54, c: palette.primary },
          ].map((tile, i) => (
            <div
              key={i}
              style={{
                position: "absolute",
                left: tile.x + Math.sin(t * 0.8 + i) * 14,
                top: tile.y + Math.cos(t * 1.1 + i * 1.6) * 24,
                width: tile.s,
                height: tile.s,
                borderRadius: 12,
                backgroundColor: `${tile.c}1a`,
                transform: `rotate(${45 + sway * 10}deg)`,
                boxShadow: `0 0 36px ${tile.c}44`,
              }}
            />
          ))}
        </>
      )}

      {concept === "glossy_reflection" && (
        <>
          <AbsoluteFill
            style={{
              background: "linear-gradient(180deg, #050914 0%, #0e1930 56%, #04060d 100%)",
            }}
          />
          {/* Warm atmospheric horizon glow */}
          <div
            style={{
              position: "absolute",
              top: 1040,
              left: -100,
              right: -100,
              height: 280,
              background: `radial-gradient(ellipse 68% 60% at ${50 + sway * 6}% 50%, ${palette.primary}32 0%, transparent 72%)`,
              filter: "blur(36px)",
            }}
          />
          {/* Crisp horizon line */}
          <div
            style={{
              position: "absolute",
              top: 1185,
              left: 0,
              right: 0,
              height: 3,
              background: `linear-gradient(90deg, transparent 0%, ${palette.primary} 32%, ${palette.secondary} 68%, transparent 100%)`,
              boxShadow: `0 0 38px ${palette.glow}`,
            }}
          />
          {/* Tilted glossy floor reflection plane */}
          <div
            style={{
              position: "absolute",
              top: 1188,
              left: -200,
              right: -200,
              bottom: -60,
              background: `linear-gradient(180deg, ${palette.soft} 0%, rgba(5,9,18,0.96) 76%)`,
              transform: "perspective(520px) rotateX(24deg)",
              transformOrigin: "center top",
            }}
          />
          {/* Architectural vertical accent light shafts */}
          {[96, 980].map((px, i) => (
            <div
              key={i}
              style={{
                position: "absolute",
                left: px,
                top: 180,
                width: 8,
                height: 980,
                borderRadius: 999,
                background: i === 0 ? palette.primary : palette.secondary,
                opacity: 0.34 + 0.14 * Math.sin(t * 1.4 + i),
                filter: "blur(3px)",
                boxShadow: `0 0 36px ${i === 0 ? palette.primary : palette.secondary}`,
              }}
            />
          ))}
        </>
      )}

      {concept === "blueprint_terminal" && (
        <>
          <AbsoluteFill
            style={{
              backgroundColor: "#06101f",
              backgroundImage: `linear-gradient(${palette.primary}20 1px, transparent 1px), linear-gradient(90deg, ${palette.primary}20 1px, transparent 1px)`,
              backgroundSize: "52px 52px",
              backgroundPosition: `0px ${Math.round(frame * 0.6)}px`,
            }}
          />
          {/* Soft ambient glow around center stage */}
          <div
            style={{
              position: "absolute",
              top: 160,
              left: 140,
              right: 140,
              height: 760,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.primary}1e 0%, transparent 70%)`,
              filter: "blur(48px)",
            }}
          />
          {/* Smooth scanning beam */}
          <div
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              top: interpolate(drift, [0, 1], [60, 1840]),
              height: 4,
              background: `linear-gradient(90deg, transparent, ${palette.primary}99, transparent)`,
              boxShadow: `0 0 26px ${palette.glow}`,
            }}
          />
        </>
      )}

      {concept === "gradient_mesh" && (
        <>
          <AbsoluteFill style={{ backgroundColor: "#070c19" }} />
          <div
            style={{
              position: "absolute",
              top: -120 + sway * 55,
              left: -140 + Math.cos(t * 0.7) * 70,
              width: 820,
              height: 820,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.primary}44 0%, transparent 68%)`,
              filter: "blur(68px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 380 - sway * 48,
              right: -180 + Math.sin(t * 0.6) * 55,
              width: 800,
              height: 800,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.secondary}38 0%, transparent 68%)`,
              filter: "blur(74px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              bottom: -140,
              left: 160 + breathe * 40,
              width: 780,
              height: 660,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.positive}2c 0%, transparent 68%)`,
              filter: "blur(72px)",
            }}
          />
        </>
      )}

      {/* Subtle floating bokeh / dust motes for living depth across all concepts */}
      {DUST_MOTES.map((m, i) => {
        const yOff = (m.y - t * m.sp * 2.2) % 100;
        const yPct = yOff < 0 ? yOff + 100 : yOff;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: `${m.x + Math.sin(t * m.sp + i) * 1.8}%`,
              top: `${yPct}%`,
              width: m.r * 2,
              height: m.r * 2,
              borderRadius: "50%",
              backgroundColor: i % 2 === 0 ? palette.primary : "#ffffff",
              opacity: 0.14 + 0.12 * Math.sin(t * 1.8 + i * 2),
              filter: "blur(1px)",
              pointerEvents: "none",
            }}
          />
        );
      })}

      {/* Universal soft cinematic vignette */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 96% 88% at 50% 44%, rgba(0,0,0,0) 42%, rgba(2,5,14,0.68) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
