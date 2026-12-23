import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, BackdropConcept } from "../types";

interface BackdropStageProps {
  concept: BackdropConcept;
  palette: AccentPalette;
  loopBridge?: number;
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
 * Full-bleed 1080x1920 softly blurred futuristic AI newsroom studio:
 * - Out-of-focus studio architectural glass bays & vertical ambient columns
 * - Soft blurred background newsroom monitors & pulsing telemetry bars
 * - Dynamic theme-tinted lighting & backdrop geometry per sub-palette
 * - Zero split-screen horizontal box dividers behind the overlaid host
 */
export const BackdropStage: React.FC<BackdropStageProps> = ({
  concept,
  palette,
  loopBridge = 0,
}) => {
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

  // Gentle parallax camera drift across the blurred newsroom depth planes
  const parallaxFarX = sway * 16;
  const parallaxMidX = sway * 28;
  const loopGlow = Math.max(0, Math.min(1, loopBridge));

  return (
    <AbsoluteFill style={{ backgroundColor: bgTop, overflow: "hidden" }}>
      {/* Deep base studio gradient */}
      <AbsoluteFill
        style={{
          background: `linear-gradient(176deg, ${bgTop} 0%, ${bgMid} 48%, ${bgBot} 100%)`,
        }}
      />

      {/* Full-bleed blurred futuristic AI newsroom studio architecture */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          inset: -40,
          transform: `translateX(${parallaxFarX}px)`,
          pointerEvents: "none",
        }}
      >
        {/* Left & right angled frosted glass studio wall panels */}
        <div
          style={{
            position: "absolute",
            left: -40,
            top: 80,
            width: 310,
            height: 1760,
            background: `linear-gradient(95deg, ${palette.primary}18 0%, rgba(15, 23, 42, 0.34) 48%, transparent 100%)`,
            borderRight: `1px solid ${palette.primary}20`,
            transform: "perspective(900px) rotateY(14deg)",
            filter: "blur(6px)",
          }}
        />
        <div
          style={{
            position: "absolute",
            right: -40,
            top: 80,
            width: 310,
            height: 1760,
            background: `linear-gradient(265deg, ${palette.secondary}18 0%, rgba(15, 23, 42, 0.34) 48%, transparent 100%)`,
            borderLeft: `1px solid ${palette.secondary}20`,
            transform: "perspective(900px) rotateY(-14deg)",
            filter: "blur(6px)",
          }}
        />

        {/* Vertical architectural studio light columns (full-height continuity behind host) */}
        {[120, 956].map((xPos, idx) => (
          <div
            key={idx}
            style={{
              position: "absolute",
              left: xPos,
              top: 60,
              width: 8,
              height: 1800,
              borderRadius: 99,
              background: `linear-gradient(180deg, transparent 0%, ${
                idx === 0 ? palette.primary : palette.secondary
              }55 24%, ${idx === 0 ? palette.primary : palette.secondary}24 78%, transparent 100%)`,
              filter: "blur(5px)",
              opacity: 0.62,
            }}
          />
        ))}

        {/* Softly out-of-focus background AI newsroom telemetry monitors (left & right depth) */}
        {[
          { left: -24, top: 340, rot: 12, color: palette.primary, h: 310 },
          { right: -24, top: 410, rot: -12, color: palette.secondary, h: 290 },
          { left: 26, top: 1180, rot: 9, color: palette.secondary, h: 280 },
          { right: 26, top: 1210, rot: -9, color: palette.primary, h: 280 },
        ].map((mon, mIdx) => (
          <div
            key={mIdx}
            style={{
              position: "absolute",
              left: mon.left,
              right: mon.right,
              top: mon.top + Math.sin(t * 0.7 + mIdx) * 10,
              width: 245,
              height: mon.h,
              borderRadius: 24,
              background: `linear-gradient(155deg, ${mon.color}20 0%, rgba(8, 14, 28, 0.45) 100%)`,
              border: `1px solid ${mon.color}36`,
              boxShadow: `0 0 42px ${mon.color}22`,
              transform: `perspective(720px) rotateY(${mon.rot}deg)`,
              filter: "blur(7px)",
              padding: 22,
              display: "flex",
              flexDirection: "column",
              justifyContent: "space-between",
              opacity: 0.58,
            }}
          >
            {/* Blurred ambient waveform / telemetry lines */}
            <div style={{ display: "flex", gap: 10, alignItems: "flex-end", height: 92 }}>
              {[0.45, 0.8, 0.6, 0.95, 0.5, 0.72].map((bH, bI) => {
                const dyn = bH * (0.75 + 0.25 * Math.sin(t * 2.1 + bI + mIdx));
                return (
                  <div
                    key={bI}
                    style={{
                      flex: 1,
                      height: `${Math.round(dyn * 100)}%`,
                      borderRadius: 6,
                      backgroundColor: bI % 2 === 0 ? palette.primary : palette.secondary,
                      opacity: 0.42,
                    }}
                  />
                );
              })}
            </div>
            <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
              <div style={{ width: "86%", height: 8, borderRadius: 4, backgroundColor: `${mon.color}40` }} />
              <div style={{ width: "62%", height: 8, borderRadius: 4, backgroundColor: "rgba(255,255,255,0.18)" }} />
              <div style={{ width: "74%", height: 8, borderRadius: 4, backgroundColor: `${mon.color}30` }} />
            </div>
          </div>
        ))}
      </div>

      {/* Overhead studio ceiling truss glow casting light onto upper holo panel & host */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: -120,
          left: `${14 + sway * 3}%`,
          width: "72%",
          height: 980,
          background: `linear-gradient(180deg, ${palette.primary}${
            loopGlow > 0.1 ? "42" : "28"
          } 0%, ${palette.secondary}12 45%, transparent 100%)`,
          clipPath: "polygon(28% 0%, 72% 0%, 100% 100%, 0% 100%)",
          filter: "blur(46px)",
          pointerEvents: "none",
        }}
      />

      {/* Soft focal radial glow behind holographic glass frame & center stage */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: 130 + breathe * 16,
          left: "8%",
          width: "84%",
          height: 760,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${palette.primary}${
            loopGlow > 0.1 ? "38" : "24"
          } 0%, ${palette.secondary}12 44%, transparent 72%)`,
          filter: "blur(64px)",
          transform: `translateX(${parallaxMidX}px)`,
        }}
      />

      {/* Theme-specific backdrop geometry layers */}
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
              opacity: 0.42,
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
                    strokeOpacity="0.26"
                  />
                  <circle cx={sx} cy={sy} r="4.5" fill={palette.secondary} opacity="0.8" />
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
                opacity="0.5"
              />
            ))}
          </svg>
        </>
      )}

      {mode === "isometric_terminal" && (
        <>
          <div
            style={{
              position: "absolute",
              left: -300,
              right: -300,
              bottom: -160,
              height: 1120,
              backgroundImage: `linear-gradient(${palette.primary}2e 1.25px, transparent 1.25px), linear-gradient(90deg, ${palette.primary}26 1.25px, transparent 1.25px)`,
              backgroundSize: "76px 76px",
              transform: `perspective(620px) rotateX(61deg) translateY(${(frame * 2.0) % 76}px)`,
              maskImage: "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0) 24%, rgba(0,0,0,0.55) 58%, rgba(0,0,0,0.90) 100%)",
              WebkitMaskImage: "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0) 24%, rgba(0,0,0,0.55) 58%, rgba(0,0,0,0.90) 100%)",
            }}
          />
          <div
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              top: interpolate((t * 0.22) % 1, [0, 1], [-40, 1940]),
              height: 3,
              background: `linear-gradient(90deg, transparent, ${palette.primary}45, transparent)`,
            }}
          />
        </>
      )}

      {/* Glossy studio floor sheen (smooth radial studio reflection — NO hard horizontal divider line) */}
      {mode === "glossy_floor" && (
        <>
          <div
            style={{
              position: "absolute",
              top: 1080,
              left: -140,
              right: -140,
              bottom: -80,
              background: `radial-gradient(ellipse 84% 62% at ${50 + sway * 6}% 28%, ${palette.primary}22 0%, ${palette.secondary}12 36%, rgba(4, 7, 11, 0.9) 82%)`,
              filter: "blur(36px)",
            }}
          />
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

      {mode === "spotlight_amber" && (
        <>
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
                  opacity: (1 - p) * 0.2,
                }}
              />
            );
          })}
        </>
      )}

      {mode === "editorial_slate" && (
        <div
          style={{
            position: "absolute",
            inset: -120,
            backgroundImage: `repeating-linear-gradient(-24deg, transparent 0px, transparent 86px, ${palette.primary}12 87px, transparent 88px)`,
            opacity: 0.62,
          }}
        />
      )}

      {mode === "charcoal_blueprint" && (
        <>
          <div
            style={{
              position: "absolute",
              inset: -32,
              backgroundImage: `linear-gradient(${palette.primary}1a 1px, transparent 1px), linear-gradient(90deg, ${palette.primary}1a 1px, transparent 1px)`,
              backgroundSize: "48px 48px",
              backgroundPosition: `${Math.round(sway * 10)}px ${Math.round(frame * 0.4)}px`,
              maskImage: "radial-gradient(ellipse 92% 84% at 50% 42%, #000 32%, transparent 100%)",
              WebkitMaskImage: "radial-gradient(ellipse 92% 84% at 50% 42%, #000 32%, transparent 100%)",
            }}
          />
          <div
            style={{
              position: "absolute",
              inset: -32,
              backgroundImage: `linear-gradient(${palette.secondary}12 1.2px, transparent 1.2px), linear-gradient(90deg, ${palette.secondary}12 1.2px, transparent 1.2px)`,
              backgroundSize: "192px 192px",
              backgroundPosition: `${Math.round(sway * 10)}px ${Math.round(frame * 0.4)}px`,
              opacity: 0.68,
            }}
          />
        </>
      )}

      {mode === "studio_spotlight" && (
        <>
          <div
            style={{
              position: "absolute",
              top: 260 + breathe * 36,
              left: -180 + sway * 48,
              width: 720,
              height: 720,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.primary}2a 0%, transparent 68%)`,
              filter: "blur(76px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 520 - breathe * 28,
              right: -200 - sway * 40,
              width: 700,
              height: 700,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.secondary}26 0%, transparent 68%)`,
              filter: "blur(78px)",
            }}
          />
        </>
      )}

      {/* Subtle architectural dot matrix bridging upper holo frame and studio foreground */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage: `radial-gradient(${palette.primary}34 1.5px, transparent 1.5px)`,
          backgroundSize: "44px 44px",
          backgroundPosition: `${Math.round(sway * 10)}px ${Math.round(frame * 0.45)}px`,
          maskImage:
            "radial-gradient(ellipse 92% 72% at 50% 48%, rgba(0,0,0,0.48) 0%, rgba(0,0,0,0.12) 78%, transparent 100%)",
          WebkitMaskImage:
            "radial-gradient(ellipse 92% 72% at 50% 48%, rgba(0,0,0,0.48) 0%, rgba(0,0,0,0.12) 78%, transparent 100%)",
          opacity: 0.42,
          pointerEvents: "none",
        }}
      />

      {/* Mid-zone soft ambient studio floor & caption backlight (replaces empty bottom dark void) */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          bottom: -90,
          left: "-8%",
          right: "-8%",
          height: 760,
          background: `radial-gradient(ellipse 86% 68% at ${50 - sway * 5}% 88%, ${palette.primary}22 0%, ${palette.secondary}14 42%, transparent 78%)`,
          filter: "blur(56px)",
          pointerEvents: "none",
        }}
      />

      {/* Floating ambient newsroom bokeh particles */}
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

      {/* Procedural subtle film grain */}
      <svg
        width="1080"
        height="1920"
        style={{
          position: "absolute",
          inset: 0,
          opacity: 0.04,
          pointerEvents: "none",
        }}
      >
        <filter id="mojaGrain">
          <feTurbulence type="fractalNoise" baseFrequency="0.82" numOctaves="2" stitchTiles="stitch" />
          <feColorMatrix type="saturate" values="0" />
        </filter>
        <rect width="1080" height="1920" filter="url(#mojaGrain)" />
      </svg>

      {/* Soft cinematic vignette preserving full-bleed studio light */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 98% 92% at 50% 45%, rgba(0,0,0,0) 44%, rgba(2,4,10,0.68) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
