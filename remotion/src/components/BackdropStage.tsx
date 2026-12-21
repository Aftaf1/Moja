import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, BackdropConcept } from "../types";

interface BackdropStageProps {
  concept: BackdropConcept;
  palette: AccentPalette;
}

const MOTES = [
  { x: 10, y: 16, r: 3.5, sp: 0.65 },
  { x: 86, y: 20, r: 4.5, sp: 0.48 },
  { x: 24, y: 46, r: 3, sp: 0.82 },
  { x: 76, y: 38, r: 5, sp: 0.44 },
  { x: 48, y: 22, r: 2.8, sp: 0.9 },
  { x: 66, y: 66, r: 4, sp: 0.56 },
  { x: 18, y: 78, r: 4.2, sp: 0.52 },
  { x: 90, y: 72, r: 3.2, sp: 0.72 },
];

const NEURAL_NODES = [
  { x: 140, y: 180 },
  { x: 340, y: 310 },
  { x: 760, y: 240 },
  { x: 940, y: 420 },
  { x: 220, y: 620 },
  { x: 560, y: 540 },
  { x: 860, y: 760 },
  { x: 160, y: 980 },
  { x: 680, y: 1020 },
];

const NEURAL_EDGES: Array<[number, number]> = [
  [0, 1],
  [1, 2],
  [2, 3],
  [1, 5],
  [2, 5],
  [4, 5],
  [5, 6],
  [4, 7],
  [5, 8],
  [6, 8],
];

/**
 * Full-bleed story-themed atmospheric backdrop with gentle parallax, soft focal
 * glow, subtle film grain, and vignette — zero repeating static outer neon rails.
 */
export const BackdropStage: React.FC<BackdropStageProps> = ({ concept, palette }) => {
  const frame = useCurrentFrame();
  const { durationInFrames, fps } = useVideoConfig();
  const t = frame / Math.max(1, fps);
  const drift = interpolate(frame, [0, Math.max(1, durationInFrames)], [0, 1], {
    extrapolateRight: "clamp",
  });
  const sway = Math.sin(t * 0.85);
  const breathe = Math.cos(t * 0.6);

  const bgTop = palette.bgTop || "#050912";
  const bgMid = palette.bgMid || "#0b1426";
  const bgBot = palette.bgBot || "#04070e";

  // Normalize legacy concept names cleanly
  const mode =
    concept === "blueprint_terminal"
      ? "neural_blueprint"
      : concept === "isometric_grid"
      ? "isometric_terminal"
      : concept === "glossy_reflection"
      ? "glossy_floor"
      : concept === "spotlight_studio" || concept === "gradient_mesh"
      ? "studio_spotlight"
      : concept;

  return (
    <AbsoluteFill style={{ backgroundColor: bgTop, overflow: "hidden" }}>
      {/* Base theme gradient */}
      <AbsoluteFill
        style={{
          background: `linear-gradient(178deg, ${bgTop} 0%, ${bgMid} 52%, ${bgBot} 100%)`,
        }}
      />

      {/* Soft focal radial glow behind the main top-55% focal stage */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: 120 + breathe * 18,
          left: "8%",
          width: "84%",
          height: 760,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${palette.primary}22 0%, ${palette.secondary}0d 42%, transparent 72%)`,
          filter: "blur(64px)",
          transform: `translateX(${sway * 28}px)`,
        }}
      />

      {/* 1. AI RESEARCH — Neural network blueprint grid with drifting signal pulses */}
      {mode === "neural_blueprint" && (
        <>
          <div
            style={{
              position: "absolute",
              inset: -40,
              backgroundImage: `linear-gradient(${palette.primary}18 1px, transparent 1px), linear-gradient(90deg, ${palette.primary}18 1px, transparent 1px)`,
              backgroundSize: "56px 56px",
              backgroundPosition: `${Math.round(sway * 14)}px ${Math.round(frame * 0.55)}px`,
              maskImage: "radial-gradient(ellipse 90% 80% at 50% 42%, #000 35%, transparent 100%)",
              WebkitMaskImage: "radial-gradient(ellipse 90% 80% at 50% 42%, #000 35%, transparent 100%)",
            }}
          />
          <svg
            width="1080"
            height="1920"
            viewBox="0 0 1080 1920"
            style={{
              position: "absolute",
              inset: 0,
              transform: `translateY(${interpolate(drift, [0, 1], [16, -24])}px)`,
              opacity: 0.45,
            }}
          >
            {NEURAL_EDGES.map(([a, b], idx) => {
              const p1 = NEURAL_NODES[a];
              const p2 = NEURAL_NODES[b];
              const u = (t * 0.42 + idx * 0.19) % 1;
              const sx = p1.x + (p2.x - p1.x) * u;
              const sy = p1.y + (p2.y - p1.y) * u;
              return (
                <g key={idx}>
                  <line
                    x1={p1.x}
                    y1={p1.y}
                    x2={p2.x}
                    y2={p2.y}
                    stroke={palette.primary}
                    strokeWidth="1.5"
                    strokeOpacity="0.28"
                  />
                  <circle cx={sx} cy={sy} r="4.5" fill={palette.secondary} opacity="0.82" />
                </g>
              );
            })}
            {NEURAL_NODES.map((n, idx) => (
              <circle
                key={idx}
                cx={n.x}
                cy={n.y}
                r={5.5 + Math.sin(t * 2.2 + idx) * 1.8}
                fill={idx % 2 === 0 ? palette.primary : palette.secondary}
                opacity="0.55"
              />
            ))}
          </svg>
        </>
      )}

      {/* 2. DEV TOOLS — Isometric receding terminal grid + soft ambient code tint */}
      {mode === "isometric_terminal" && (
        <>
          <div
            style={{
              position: "absolute",
              left: -300,
              right: -300,
              bottom: -160,
              height: 1120,
              backgroundImage: `linear-gradient(${palette.primary}34 1.25px, transparent 1.25px), linear-gradient(90deg, ${palette.primary}2c 1.25px, transparent 1.25px)`,
              backgroundSize: "76px 76px",
              transform: `perspective(620px) rotateX(61deg) translateY(${(frame * 2.0) % 76}px)`,
              maskImage: "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0.72) 40%, rgba(0,0,0,0.95) 100%)",
              WebkitMaskImage: "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0.72) 40%, rgba(0,0,0,0.95) 100%)",
            }}
          />
          {/* Parallax translucent code-glyph planes */}
          {[
            { x: 68, y: 240, w: 72, h: 12, c: palette.primary },
            { x: 890, y: 310, w: 96, h: 12, c: palette.secondary },
            { x: 96, y: 920, w: 120, h: 10, c: palette.secondary },
            { x: 840, y: 860, w: 84, h: 10, c: palette.primary },
          ].map((bar, i) => (
            <div
              key={i}
              style={{
                position: "absolute",
                left: bar.x + Math.sin(t * 0.7 + i) * 16,
                top: bar.y + Math.cos(t * 0.95 + i) * 14,
                width: bar.w,
                height: bar.h,
                borderRadius: 99,
                backgroundColor: `${bar.c}24`,
                filter: "blur(1.5px)",
              }}
            />
          ))}
          {/* Subtle top-to-bottom scanline sheen */}
          <div
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              top: interpolate((t * 0.22) % 1, [0, 1], [-40, 1940]),
              height: 3,
              background: `linear-gradient(90deg, transparent, ${palette.primary}55, transparent)`,
            }}
          />
        </>
      )}

      {/* 3. BENCHMARKS & FUNDING — Sleek glossy dark horizon floor (emerald/gold accents) */}
      {mode === "glossy_floor" && (
        <>
          <div
            style={{
              position: "absolute",
              top: 1090,
              left: -120,
              right: -120,
              height: 240,
              background: `radial-gradient(ellipse 66% 58% at ${50 + sway * 7}% 50%, ${palette.primary}2c 0%, ${palette.secondary}18 42%, transparent 74%)`,
              filter: "blur(42px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 1228,
              left: 0,
              right: 0,
              height: 2,
              background: `linear-gradient(90deg, transparent 5%, ${palette.primary}aa 38%, ${palette.secondary}aa 65%, transparent 95%)`,
              boxShadow: `0 0 28px ${palette.glow}`,
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 1230,
              left: -240,
              right: -240,
              bottom: -60,
              background: `linear-gradient(180deg, ${palette.primary}26 0%, ${palette.secondary}0d 24%, rgba(4, 7, 11, 0.96) 76%)`,
              transform: "perspective(540px) rotateX(22deg)",
              transformOrigin: "center top",
            }}
          />
          {/* Subtle rising diagonal light sweep */}
          <div
            style={{
              position: "absolute",
              top: -200,
              left: `${24 + sway * 8}%`,
              width: "52%",
              height: 1450,
              background: `linear-gradient(115deg, transparent 36%, ${palette.secondary}12 50%, transparent 64%)`,
              filter: "blur(28px)",
            }}
          />
        </>
      )}

      {/* 4. SAFETY & POLICY — Dramatic amber/crimson overhead spotlight + radial warning ring */}
      {mode === "spotlight_amber" && (
        <>
          <div
            style={{
              position: "absolute",
              top: -180,
              left: `${16 + sway * 4}%`,
              width: "68%",
              height: 1240,
              background: `linear-gradient(180deg, ${palette.primary}2b 0%, ${palette.secondary}10 52%, transparent 100%)`,
              clipPath: "polygon(34% 0%, 66% 0%, 100% 100%, 0% 100%)",
              filter: "blur(40px)",
            }}
          />
          {/* Expanding subtle radar rings behind top stage */}
          {[0, 1].map((idx) => {
            const p = (t * 0.34 + idx * 0.5) % 1;
            const size = interpolate(p, [0, 1], [320, 1080]);
            return (
              <div
                key={idx}
                style={{
                  position: "absolute",
                  left: 540 - size / 2,
                  top: 470 - size / 2,
                  width: size,
                  height: size,
                  borderRadius: "50%",
                  border: `1.5px solid ${idx === 0 ? palette.primary : palette.secondary}`,
                  opacity: (1 - p) * 0.22,
                }}
              />
            );
          })}
          {/* Soft crimson lower floor glow */}
          <div
            style={{
              position: "absolute",
              bottom: -80,
              left: 0,
              right: 0,
              height: 540,
              background: `radial-gradient(ellipse 84% 55% at 50% 96%, ${palette.secondary}24 0%, transparent 74%)`,
            }}
          />
        </>
      )}

      {/* 5. DEBATE & OPINION — Editorial split rose/violet haze with subtle diagonal rule */}
      {mode === "editorial_slate" && (
        <>
          <div
            style={{
              position: "absolute",
              top: 60 + breathe * 24,
              left: -200 + sway * 38,
              width: 780,
              height: 780,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.primary}2c 0%, transparent 70%)`,
              filter: "blur(74px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 380 - breathe * 24,
              right: -200 - sway * 36,
              width: 760,
              height: 760,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.secondary}28 0%, transparent 70%)`,
              filter: "blur(78px)",
            }}
          />
          {/* Subtle tilted editorial divider lines */}
          <div
            style={{
              position: "absolute",
              inset: -120,
              backgroundImage: `repeating-linear-gradient(-24deg, transparent 0px, transparent 86px, ${palette.primary}12 87px, transparent 88px)`,
              opacity: 0.65,
            }}
          />
          {/* Subtle bottom anchor glow */}
          <div
            style={{
              position: "absolute",
              bottom: -60,
              left: "10%",
              right: "10%",
              height: 460,
              background: `radial-gradient(ellipse 80% 55% at 50% 95%, ${palette.soft} 0%, transparent 72%)`,
            }}
          />
        </>
      )}

      {/* 6. OPEN SOURCE — Matte charcoal blueprint grid with subtle crosshair ticks & diff bars */}
      {mode === "charcoal_blueprint" && (
        <>
          <div
            style={{
              position: "absolute",
              inset: -32,
              backgroundImage: `linear-gradient(${palette.primary}1a 1px, transparent 1px), linear-gradient(90deg, ${palette.primary}1a 1px, transparent 1px)`,
              backgroundSize: "48px 48px",
              backgroundPosition: `${Math.round(sway * 10)}px ${Math.round(frame * 0.4)}px`,
              maskImage:
                "radial-gradient(ellipse 92% 84% at 50% 42%, #000 32%, transparent 100%)",
              WebkitMaskImage:
                "radial-gradient(ellipse 92% 84% at 50% 42%, #000 32%, transparent 100%)",
            }}
          />
          <div
            style={{
              position: "absolute",
              inset: -32,
              backgroundImage: `linear-gradient(${palette.secondary}14 1.2px, transparent 1.2px), linear-gradient(90deg, ${palette.secondary}14 1.2px, transparent 1.2px)`,
              backgroundSize: "192px 192px",
              backgroundPosition: `${Math.round(sway * 10)}px ${Math.round(frame * 0.4)}px`,
              opacity: 0.72,
            }}
          />
          {/* Subtle floating diff accent strips */}
          {[
            { x: 52, y: 270, w: 120, c: palette.primary },
            { x: 896, y: 340, w: 132, c: palette.secondary },
            { x: 74, y: 980, w: 96, c: palette.secondary },
            { x: 910, y: 910, w: 112, c: palette.primary },
          ].map((strip, idx) => (
            <div
              key={idx}
              style={{
                position: "absolute",
                left: strip.x + Math.sin(t * 0.8 + idx) * 14,
                top: strip.y + Math.cos(t * 0.65 + idx) * 10,
                width: strip.w,
                height: 6,
                borderRadius: 99,
                backgroundColor: `${strip.c}32`,
                boxShadow: `0 0 18px ${strip.c}24`,
              }}
            />
          ))}
          <div
            style={{
              position: "absolute",
              bottom: -60,
              left: 0,
              right: 0,
              height: 460,
              background: `radial-gradient(ellipse 80% 55% at 50% 95%, ${palette.primary}20 0%, transparent 72%)`,
            }}
          />
        </>
      )}

      {/* 7. PRODUCT LAUNCH — Clean dark studio spotlight with floating bokeh orbs */}
      {mode === "studio_spotlight" && (
        <>
          <div
            style={{
              position: "absolute",
              top: -140,
              left: `${18 + sway * 5}%`,
              width: "64%",
              height: 1120,
              background: `linear-gradient(180deg, ${palette.primary}26 0%, ${palette.secondary}0e 56%, transparent 100%)`,
              clipPath: "polygon(30% 0%, 70% 0%, 100% 100%, 0% 100%)",
              filter: "blur(38px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 260 + breathe * 36,
              left: -180 + sway * 50,
              width: 720,
              height: 720,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.primary}2c 0%, transparent 68%)`,
              filter: "blur(76px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 520 - breathe * 28,
              right: -200 - sway * 42,
              width: 700,
              height: 700,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.secondary}28 0%, transparent 68%)`,
              filter: "blur(78px)",
            }}
          />
        </>
      )}

      {/* Subtle drifting architectural dot grid bridging cards and middle captions */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: `radial-gradient(${palette.primary}38 1.5px, transparent 1.5px)`,
          backgroundSize: "44px 44px",
          backgroundPosition: `${Math.round(sway * 10)}px ${Math.round(frame * 0.45)}px`,
          maskImage:
            "radial-gradient(ellipse 88% 58% at 50% 48%, rgba(0,0,0,0.52) 0%, rgba(0,0,0,0.08) 78%, transparent 100%)",
          WebkitMaskImage:
            "radial-gradient(ellipse 88% 58% at 50% 48%, rgba(0,0,0,0.52) 0%, rgba(0,0,0,0.08) 78%, transparent 100%)",
          opacity: 0.46,
          pointerEvents: "none",
        }}
      />

      {/* Mid-zone soft ambient halo right behind kinetic captions */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: 760 + breathe * 14,
          left: "14%",
          width: "72%",
          height: 360,
          borderRadius: "50%",
          background: `radial-gradient(ellipse, ${palette.primary}18 0%, ${palette.secondary}0a 50%, transparent 76%)`,
          filter: "blur(52px)",
          pointerEvents: "none",
        }}
      />

      {/* Floating ambient bokeh motes */}
      {MOTES.map((m, i) => {
        const yOff = (m.y - t * m.sp * 1.9) % 100;
        const yPct = yOff < 0 ? yOff + 100 : yOff;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: `${m.x + Math.sin(t * m.sp + i) * 1.6}%`,
              top: `${yPct}%`,
              width: m.r * 2,
              height: m.r * 2,
              borderRadius: "50%",
              backgroundColor: i % 2 === 0 ? palette.primary : "#ffffff",
              opacity: 0.11 + 0.09 * Math.sin(t * 1.7 + i * 2),
              filter: "blur(1.2px)",
              pointerEvents: "none",
            }}
          />
        );
      })}

      {/* Subtle procedural film grain overlay */}
      <svg
        width="1080"
        height="1920"
        style={{
          position: "absolute",
          inset: 0,
          opacity: 0.045,
          pointerEvents: "none",
        }}
      >
        <filter id="mojaGrain">
          <feTurbulence type="fractalNoise" baseFrequency="0.82" numOctaves="2" stitchTiles="stitch" />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="1080" height="1920" filter="url(#mojaGrain)" />
      </svg>

      {/* Soft cinematic vignette */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 96% 88% at 50% 42%, rgba(0,0,0,0) 40%, rgba(2,4,10,0.72) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
