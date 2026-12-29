import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, BackdropConcept, BackgroundPreset } from "../types";
import { isValidHex } from "../utils/editingSpec";
import { NeuralGraph3D } from "./three/NeuralGraph3D";

interface BackdropStageProps {
  concept: BackdropConcept;
  palette: AccentPalette;
  loopBridge?: number;
  backgroundPreset?: BackgroundPreset;
  dominantBg?: string;
  accentPrimary?: string;
  accentSecondary?: string;
  glowIntensity?: number;
  vignetteOpacity?: number;
  sceneVariant?: number;
  cutFlash?: number;
  driveHexCodes?: string[];
}

export type CanonicalBgId =
  | "indigo_nebula"
  | "crimson_alert"
  | "cobalt_cyber"
  | "emerald_markets"
  | "slate_architect"
  | "amber_hardware";

const resolveBgId = (concept: BackdropConcept): CanonicalBgId => {
  if (
    concept === "indigo_nebula" ||
    concept === "ai_research_3d" ||
    concept === "neural_blueprint" ||
    concept === "mobile_apps" ||
    concept === "gradient_mesh"
  ) {
    return "indigo_nebula";
  }
  if (concept === "crimson_alert" || concept === "spotlight_amber") {
    return "crimson_alert";
  }
  if (
    concept === "cobalt_cyber" ||
    concept === "coding_dev" ||
    concept === "isometric_terminal" ||
    concept === "isometric_grid" ||
    concept === "charcoal_blueprint" ||
    concept === "blueprint_terminal"
  ) {
    return "cobalt_cyber";
  }
  if (
    concept === "emerald_markets" ||
    concept === "funding_markets" ||
    concept === "glossy_floor" ||
    concept === "glossy_reflection"
  ) {
    return "emerald_markets";
  }
  if (
    concept === "slate_architect" ||
    concept === "safety_policy" ||
    concept === "editorial_slate" ||
    concept === "studio_spotlight" ||
    concept === "spotlight_studio"
  ) {
    return "slate_architect";
  }
  if (concept === "amber_hardware" || concept === "hardware_infra") {
    return "amber_hardware";
  }
  return "indigo_nebula";
};

const BG_WORLDS: Record<
  CanonicalBgId,
  { top: string; mid: string; bot: string; orbA: string; orbB: string; vignette: string }
> = {
  indigo_nebula: {
    top: "#1b0b44",
    mid: "#311273",
    bot: "#0c0424",
    orbA: "#c084fc",
    orbB: "#38bdf8",
    vignette: "rgba(9, 3, 28, 0.56)",
  },
  crimson_alert: {
    top: "#3a070e",
    mid: "#6e111d",
    bot: "#1a0306",
    orbA: "#fb7185",
    orbB: "#f59e0b",
    vignette: "rgba(22, 2, 6, 0.58)",
  },
  cobalt_cyber: {
    top: "#08255c",
    mid: "#0e4d9e",
    bot: "#041538",
    orbA: "#38bdf8",
    orbB: "#22d3ee",
    vignette: "rgba(3, 12, 34, 0.50)",
  },
  emerald_markets: {
    top: "#043326",
    mid: "#0b5e46",
    bot: "#031b14",
    orbA: "#34d399",
    orbB: "#fbbf24",
    vignette: "rgba(2, 18, 13, 0.54)",
  },
  slate_architect: {
    top: "#1c2d42",
    mid: "#344f6e",
    bot: "#0f1a26",
    orbA: "#e2e8f0",
    orbB: "#93c5fd",
    vignette: "rgba(10, 18, 28, 0.50)",
  },
  amber_hardware: {
    top: "#361606",
    mid: "#6b2f0b",
    bot: "#190902",
    orbA: "#fbbf24",
    orbB: "#fb923c",
    vignette: "rgba(18, 7, 2, 0.56)",
  },
};

const PCB_PATHS: Array<{ d: string; pts: Array<[number, number]>; warm: boolean }> = [
  {
    d: "M 85 90 L 85 380 L 215 510 L 215 910 L 130 995 L 130 1680",
    pts: [[85, 90], [85, 380], [215, 510], [215, 910], [130, 995], [130, 1680]],
    warm: true,
  },
  {
    d: "M 995 140 L 995 490 L 855 630 L 855 1120 L 950 1215 L 950 1760",
    pts: [[995, 140], [995, 490], [855, 630], [855, 1120], [950, 1215], [950, 1760]],
    warm: false,
  },
  {
    d: "M 290 60 L 290 245 L 405 360 L 675 360 L 790 245 L 790 60",
    pts: [[290, 60], [290, 245], [405, 360], [675, 360], [790, 245], [790, 60]],
    warm: true,
  },
  {
    d: "M 170 1860 L 170 1440 L 285 1325 L 460 1325",
    pts: [[170, 1860], [170, 1440], [285, 1325], [460, 1325]],
    warm: false,
  },
  {
    d: "M 910 1860 L 910 1435 L 795 1320 L 620 1320",
    pts: [[910, 1860], [910, 1435], [795, 1320], [620, 1320]],
    warm: true,
  },
  {
    d: "M 540 50 L 540 210 L 650 320 L 940 320",
    pts: [[540, 50], [540, 210], [650, 320], [940, 320]],
    warm: false,
  },
];

const pointAlongPolyline = (pts: Array<[number, number]>, u: number): [number, number] => {
  if (pts.length < 2) return pts[0] || [0, 0];
  let total = 0;
  const lens: number[] = [];
  for (let i = 0; i < pts.length - 1; i += 1) {
    const l = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
    lens.push(l);
    total += l;
  }
  let target = Math.max(0, Math.min(1, u)) * Math.max(1, total);
  for (let i = 0; i < lens.length; i += 1) {
    if (target <= lens[i] || i === lens.length - 1) {
      const f = lens[i] > 0 ? target / lens[i] : 0;
      return [
        pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f,
        pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f,
      ];
    }
    target -= lens[i];
  }
  return pts[pts.length - 1];
};

const CODE_BARS = [
  { x: 4, w: 28, h: 14, tint: "#38bdf8" },
  { x: 8, w: 42, h: 12, tint: "#93c5fd" },
  { x: 14, w: 22, h: 12, tint: "#22d3ee" },
  { x: 6, w: 36, h: 14, tint: "#e0f2fe" },
  { x: 58, w: 30, h: 12, tint: "#22d3ee" },
  { x: 64, w: 26, h: 14, tint: "#38bdf8" },
  { x: 54, w: 38, h: 12, tint: "#7dd3fc" },
  { x: 70, w: 20, h: 12, tint: "#e0f2fe" },
  { x: 24, w: 34, h: 12, tint: "#38bdf8" },
  { x: 32, w: 24, h: 14, tint: "#22d3ee" },
  { x: 18, w: 44, h: 12, tint: "#bae6fd" },
  { x: 46, w: 32, h: 14, tint: "#38bdf8" },
];

/**
 * 6 Unmistakably Distinct Background Worlds (color family + geometry + motion):
 * 1. indigo_nebula   — Violet/indigo nebula, aurora waves & 3D neural graph (AI Models / Research)
 * 2. crimson_alert   — Crimson/amber alert room, warning scanlines & heat shimmer (Outages / Drama)
 * 3. cobalt_cyber    — Bright cobalt/cyan dev stage, scrolling blurred code & git DAG (Dev / Open Source)
 * 4. emerald_markets — Emerald/gold studio, ticker ribbons & glass bar waves (Funding / Markets)
 * 5. slate_architect — Silver/slate-blue architectural stage, spotlights & rotating rings (Safety / Policy)
 * 6. amber_hardware  — Warm copper/amber circuit world, PCB light packets & LED bokeh (Chips / Infra)
 */
export const BackdropStage: React.FC<BackdropStageProps> = ({
  concept,
  palette,
  loopBridge = 0,
  backgroundPreset,
  dominantBg,
  accentPrimary,
  accentSecondary,
  glowIntensity = 1.0,
  vignetteOpacity,
  sceneVariant = 0,
  cutFlash = 0,
  driveHexCodes,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / Math.max(1, fps);
  const bgId = resolveBgId(concept);
  const world = BG_WORLDS[bgId];
  const loopGlow = Math.max(0, Math.min(1, loopBridge));
  const glowGain = Math.max(0.3, Math.min(1.6, glowIntensity));
  const validDriveHex = (driveHexCodes || []).filter((hx) => isValidHex(hx)).map((hx) => hx.trim());
  const variant = Math.abs(Math.floor(sceneVariant)) % 4;
  const variantBgHex =
    variant % 2 === 1 && validDriveHex.length > 0
      ? validDriveHex[variant % validDriveHex.length]
      : undefined;
  const orbA =
    validDriveHex.length > 0 && variant >= 2
      ? validDriveHex[variant % validDriveHex.length]
      : isValidHex(accentPrimary)
      ? accentPrimary!.trim()
      : world.orbA;
  const orbB = isValidHex(accentSecondary) ? accentSecondary!.trim() : world.orbB;
  const bgTop = isValidHex(dominantBg) ? dominantBg!.trim() : world.top;
  const vigOp = typeof vignetteOpacity === "number" ? Math.max(0.2, Math.min(0.85, vignetteOpacity)) : null;

  const sway = Math.sin(t * 0.85);
  const pulse = 0.5 + 0.5 * Math.sin(t * 2.4);
  const flash = Math.max(0, Math.min(1, cutFlash));

  // Distinct full-screen camera/gradient geometry per hard-cut variant so real scene cuts pop visually & measurably.
  const variantOrigins = [
    `${50 + sway * 8}% 22%`,
    `${18 + sway * 6}% 30%`,
    `${82 - sway * 6}% 64%`,
    `${48 + sway * 5}% 12%`,
  ];
  const variantAngles = [145, 315, 210, 28];
  const variantBgTops = [bgTop, world.bot, world.mid, bgTop];
  const variantBgMids = [world.mid, orbA, orbB, variantBgHex || world.mid];
  const variantMirror = variant % 2 === 1 ? -1 : 1;
  const variantScale = variant === 0 ? 1.0 : variant === 1 ? 1.08 : variant === 2 ? 1.14 : 1.04;

  return (
    <AbsoluteFill style={{ backgroundColor: bgTop, overflow: "hidden" }}>
      {/* Base multi-stop color world — flips orientation, luminance focus & hue wash on every hard cut */}
      <AbsoluteFill
        style={{
          background:
            variant === 0
              ? `radial-gradient(ellipse 115% 75% at ${variantOrigins[0]}, ${variantBgMids[0]} 0%, ${variantBgTops[0]} 52%, ${world.bot} 100%)`
              : `linear-gradient(${variantAngles[variant]}deg, ${variantBgTops[variant]} 0%, ${variantBgMids[variant]}${variant === 1 ? "b8" : "cc"} 46%, ${world.bot} 100%)`,
          transform: `scaleX(${variantMirror}) scale(${variantScale})`,
          transformOrigin: "50% 45%",
        }}
      />

      {/* Secondary atmospheric horizon glow scaled by glowIntensity */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: variant === 2 ? "44%" : bgId === "emerald_markets" ? "35%" : "-10%",
          left: variant === 1 ? "-8%" : variant === 3 ? "28%" : `${12 + sway * 6}%`,
          width: variant % 2 === 0 ? "76%" : "88%",
          height: 820,
          borderRadius: "50%",
          background: `radial-gradient(ellipse at center, ${orbA}${
            loopGlow > 0.1 || flash > 0.1 ? "78" : "42"
          } 0%, ${orbB}30 46%, transparent 74%)`,
          opacity: Math.min(1, 0.72 * glowGain),
          filter: "blur(68px)",
          pointerEvents: "none",
        }}
      />

      {/* Snappy 2-frame hard-cut luminance hit */}
      {flash > 0.02 && (
        <AbsoluteFill
          aria-hidden="true"
          style={{
            background: `linear-gradient(180deg, ${orbA} 0%, #ffffff 42%, ${orbB} 100%)`,
            opacity: flash * 0.42,
            pointerEvents: "none",
            zIndex: 5,
          }}
        />
      )}

      {/* 1. INDIGO NEBULA — Violet/indigo cosmos + aurora light waves + 3D Neural Graph */}
      {bgId === "indigo_nebula" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* Drifting nebula clouds */}
          <div
            style={{
              position: "absolute",
              width: 760,
              height: 760,
              borderRadius: "50%",
              top: 220 + Math.sin(t * 0.6) * 40,
              left: -180 + Math.cos(t * 0.5) * 35,
              background: "radial-gradient(circle, rgba(168,85,247,0.42) 0%, transparent 68%)",
              filter: "blur(68px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              width: 700,
              height: 700,
              borderRadius: "50%",
              top: 780 + Math.cos(t * 0.55) * 45,
              right: -160 + Math.sin(t * 0.45) * 40,
              background: "radial-gradient(circle, rgba(56,189,248,0.34) 0%, transparent 68%)",
              filter: "blur(72px)",
            }}
          />
          {/* Drifting aurora light waves */}
          <svg viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: 0.42 }}>
            {[0, 1, 2].map((wi) => {
              const baseY = 380 + wi * 380;
              const phase = t * (0.7 + wi * 0.2) + wi * 2.1;
              const d = `M -40 ${baseY + Math.sin(phase) * 70} C 280 ${baseY - 110 + Math.cos(phase) * 80}, 780 ${baseY + 130 + Math.sin(phase + 1) * 70}, 1120 ${baseY - 50 + Math.cos(phase) * 65}`;
              return (
                <path
                  key={wi}
                  d={d}
                  fill="none"
                  stroke={wi === 1 ? "#38bdf8" : "#c084fc"}
                  strokeWidth={18 - wi * 3}
                  strokeLinecap="round"
                  opacity={0.34 - wi * 0.06}
                  style={{ filter: "blur(10px)" }}
                />
              );
            })}
          </svg>
          {/* Real 3D neural network pulsing nodes via @remotion/three */}
          <NeuralGraph3D primaryColor={palette.primary || "#c084fc"} secondaryColor={palette.secondary || "#38bdf8"} />
          {/* Soft violet star specks */}
          {Array.from({ length: 18 }).map((_, i) => (
            <div
              key={i}
              style={{
                position: "absolute",
                left: `${(i * 59 + 11) % 96}%`,
                top: `${(i * 83 + 7 + (t * (8 + (i % 4) * 3))) % 96}%`,
                width: i % 3 === 0 ? 6 : 3.5,
                height: i % 3 === 0 ? 6 : 3.5,
                borderRadius: 99,
                backgroundColor: i % 2 === 0 ? "#e9d5ff" : "#bae6fd",
                opacity: 0.28 + 0.45 * Math.abs(Math.sin(t * 2 + i)),
                boxShadow: "0 0 12px rgba(192,132,252,0.8)",
              }}
            />
          ))}
        </div>
      )}

      {/* 2. CRIMSON ALERT — High-contrast crimson/amber alert room + warning scanlines & heat shimmer */}
      {bgId === "crimson_alert" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* Pulsing hazard amber/crimson side wall beacons */}
          <div
            style={{
              position: "absolute",
              top: 120,
              left: -140,
              width: 520,
              height: 980,
              background: `radial-gradient(ellipse, rgba(244,63,94,${(0.32 + pulse * 0.16).toFixed(2)}) 0%, transparent 70%)`,
              filter: "blur(64px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 320,
              right: -140,
              width: 520,
              height: 980,
              background: `radial-gradient(ellipse, rgba(245,158,11,${(0.28 + (1 - pulse) * 0.16).toFixed(2)}) 0%, transparent 70%)`,
              filter: "blur(64px)",
            }}
          />
          {/* Blurred diagonal warning chevron stripes */}
          <div
            style={{
              position: "absolute",
              inset: -240,
              backgroundImage:
                "repeating-linear-gradient(-45deg, rgba(251,113,133,0.10) 0px, rgba(251,113,133,0.10) 34px, transparent 34px, transparent 86px)",
              transform: `translateY(${((frame * 2.2) % 122) - 61}px)`,
              filter: "blur(5px)",
              opacity: 0.72,
            }}
          />
          {/* Heat shimmer wave bands */}
          {[0, 1, 2, 3].map((hi) => {
            const topY = ((hi * 480 + frame * 3.1) % 2100) - 120;
            return (
              <div
                key={hi}
                style={{
                  position: "absolute",
                  left: 0,
                  right: 0,
                  top: topY,
                  height: 76,
                  background: `linear-gradient(180deg, transparent 0%, rgba(251,146,60,${hi % 2 === 0 ? "0.14" : "0.09"}) 50%, transparent 100%)`,
                  filter: "blur(10px)",
                  transform: `skewY(${Math.sin(t * 1.9 + hi) * 2.2}deg)`,
                }}
              />
            );
          })}
          {/* Sharp sweeping amber warning scanline */}
          <div
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              top: interpolate((t * 0.24) % 1, [0, 1], [-80, 1960]),
              height: 120,
              background:
                "linear-gradient(180deg, transparent 0%, rgba(245,158,11,0.28) 52%, rgba(244,63,94,0.42) 64%, transparent 100%)",
              filter: "blur(8px)",
            }}
          />
          {/* Subtle CRT alert scanlines */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              backgroundImage: "repeating-linear-gradient(0deg, rgba(0,0,0,0.18) 0px, rgba(0,0,0,0.18) 2px, transparent 2px, transparent 8px)",
              opacity: 0.42,
            }}
          />
        </div>
      )}

      {/* 3. COBALT CYBER — Bright cobalt/cyan developer stage + scrolling blurred code & git constellations */}
      {bgId === "cobalt_cyber" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* Diagonal cobalt light shafts */}
          <div
            style={{
              position: "absolute",
              top: -200,
              left: `${18 + sway * 5}%`,
              width: 340,
              height: 2200,
              background: "linear-gradient(180deg, rgba(56,189,248,0.24) 0%, transparent 72%)",
              transform: "rotate(-18deg)",
              filter: "blur(36px)",
            }}
          />
          {/* Scrolling depth-blurred syntax/code lines */}
          <div style={{ position: "absolute", inset: 0, filter: "blur(3px)", opacity: 0.52 }}>
            {CODE_BARS.map((bar, i) => {
              const speed = 1.6 + (i % 4) * 0.65;
              const y = ((i * 190 - frame * speed) % 2100 + 2100) % 2100 - 120;
              return (
                <div
                  key={i}
                  style={{
                    position: "absolute",
                    left: `${bar.x}%`,
                    top: y,
                    width: `${bar.w}%`,
                    height: bar.h,
                    borderRadius: 99,
                    background: `linear-gradient(90deg, ${bar.tint}75 0%, ${bar.tint}18 100%)`,
                    boxShadow: `0 0 18px ${bar.tint}45`,
                  }}
                />
              );
            })}
          </div>
          {/* Animated branching git DAG constellations */}
          <svg viewBox="0 0 1080 1920" style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: 0.65 }}>
            <path d="M 140 0 L 140 1920" stroke="#38bdf8" strokeWidth="4" strokeOpacity="0.48" />
            <path d="M 140 420 C 260 520, 290 650, 290 880 C 290 1090, 220 1200, 140 1320" fill="none" stroke="#22d3ee" strokeWidth="3.5" strokeOpacity="0.52" />
            <path d="M 940 0 L 940 1920" stroke="#60a5fa" strokeWidth="4" strokeOpacity="0.45" />
            <path d="M 940 320 C 820 440, 810 620, 810 860 C 810 1080, 870 1180, 940 1310" fill="none" stroke="#38bdf8" strokeWidth="3.5" strokeOpacity="0.48" />
            {[
              [140, (t * 95) % 1920],
              [290, 620 + Math.sin(t * 1.4) * 140],
              [940, ((t * 78) + 600) % 1920],
              [810, 760 + Math.cos(t * 1.2) * 150],
            ].map(([cx, cy], ni) => (
              <g key={ni}>
                <circle cx={cx} cy={cy} r="22" fill="#22d3ee" opacity="0.22" />
                <circle cx={cx} cy={cy} r="8" fill="#e0f2fe" />
              </g>
            ))}
          </svg>
          {/* Crisp subtle cobalt matrix grid */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              backgroundImage:
                "linear-gradient(rgba(56,189,248,0.09) 1px, transparent 1px), linear-gradient(90deg, rgba(56,189,248,0.09) 1px, transparent 1px)",
              backgroundSize: "64px 64px",
              opacity: 0.55,
            }}
          />
        </div>
      )}

      {/* 4. EMERALD MARKETS — Rich emerald/gold studio + ascending ticker ribbons & glass bar waves */}
      {bgId === "emerald_markets" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* Ascending diagonal gold & emerald ticker ribbon stripes */}
          {[0, 1, 2].map((ri) => {
            const topY = 260 + ri * 420;
            const xOff = -((frame * (2.6 + ri * 0.7)) % 520);
            return (
              <div
                key={ri}
                style={{
                  position: "absolute",
                  top: topY,
                  left: -180,
                  right: -180,
                  height: 54,
                  transform: "rotate(-10deg)",
                  backgroundImage: `repeating-linear-gradient(90deg, ${
                    ri % 2 === 0 ? "rgba(52,211,153,0.18)" : "rgba(251,191,36,0.18)"
                  } 0px, ${
                    ri % 2 === 0 ? "rgba(52,211,153,0.18)" : "rgba(251,191,36,0.18)"
                  } 130px, transparent 130px, transparent 180px)`,
                  backgroundPositionX: `${xOff}px`,
                  filter: "blur(3px)",
                  borderTop: `1px solid ${ri % 2 === 0 ? "rgba(110,231,183,0.28)" : "rgba(252,211,77,0.28)"}`,
                }}
              />
            );
          })}
          {/* Rising glass candlestick/bar depth waves */}
          <div
            style={{
              position: "absolute",
              bottom: -20,
              left: 0,
              right: 0,
              height: 760,
              display: "flex",
              alignItems: "flex-end",
              justifyContent: "space-around",
              padding: "0 24px",
              filter: "blur(3.5px)",
              opacity: 0.46,
            }}
          >
            {Array.from({ length: 14 }).map((_, bi) => {
              const wave = 0.5 + 0.5 * Math.sin(t * 1.4 + bi * 0.55);
              const h = 140 + wave * 420 + (bi * 18);
              const isGold = bi % 3 === 1;
              return (
                <div
                  key={bi}
                  style={{
                    width: 44,
                    height: Math.min(680, h),
                    borderRadius: "12px 12px 0 0",
                    background: isGold
                      ? "linear-gradient(180deg, rgba(251,191,36,0.52) 0%, rgba(16,185,129,0.08) 100%)"
                      : "linear-gradient(180deg, rgba(52,211,153,0.48) 0%, rgba(6,78,59,0.10) 100%)",
                    borderTop: `2px solid ${isGold ? "#fcd34d" : "#6ee7b7"}`,
                  }}
                />
              );
            })}
          </div>
          {/* Rising warm gold specular particles */}
          {Array.from({ length: 14 }).map((_, gi) => {
            const y = 1920 - (((t * (55 + (gi % 4) * 18)) + gi * 170) % 2040);
            return (
              <div
                key={gi}
                style={{
                  position: "absolute",
                  left: `${(gi * 71 + 9) % 94}%`,
                  top: y,
                  width: gi % 2 === 0 ? 7 : 4,
                  height: gi % 2 === 0 ? 7 : 4,
                  borderRadius: 99,
                  backgroundColor: gi % 3 === 0 ? "#fde68a" : "#6ee7b7",
                  opacity: 0.45,
                  boxShadow: "0 0 14px rgba(251,191,36,0.7)",
                }}
              />
            );
          })}
        </div>
      )}

      {/* 5. SLATE ARCHITECT — Clean slate-blue/silver architectural stage + sweeping spotlights & geometric rings */}
      {bgId === "slate_architect" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* Sweeping diagonal museum spotlight beams */}
          <div
            style={{
              position: "absolute",
              top: -220,
              left: `${8 + sway * 10}%`,
              width: 300,
              height: 2200,
              background: "linear-gradient(180deg, rgba(226,232,240,0.22) 0%, rgba(147,197,253,0.10) 55%, transparent 88%)",
              transform: `rotate(${-14 + sway * 5}deg)`,
              filter: "blur(28px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: -220,
              right: `${6 - sway * 8}%`,
              width: 260,
              height: 2100,
              background: "linear-gradient(180deg, rgba(191,219,254,0.20) 0%, rgba(226,232,240,0.08) 55%, transparent 88%)",
              transform: `rotate(${16 - sway * 4}deg)`,
              filter: "blur(32px)",
            }}
          />
          {/* Fine architectural blueprint elevation grid */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              backgroundImage:
                "linear-gradient(rgba(226,232,240,0.08) 1px, transparent 1px), linear-gradient(90deg, rgba(226,232,240,0.08) 1px, transparent 1px)",
              backgroundSize: "92px 92px",
              opacity: 0.65,
            }}
          />
          {/* Counter-rotating concentric silver/slate geometric lock rings */}
          <svg
            viewBox="0 0 1080 1920"
            style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: 0.42 }}
          >
            {[290, 420, 560, 710].map((r, ri) => (
              <circle
                key={ri}
                cx="540"
                cy="640"
                r={r}
                fill="none"
                stroke={ri % 2 === 0 ? "#e2e8f0" : "#93c5fd"}
                strokeWidth={ri === 1 ? 3 : 1.8}
                strokeDasharray={ri % 2 === 0 ? "32 22" : "10 18"}
                transform={`rotate(${t * (ri % 2 === 0 ? 11 : -8)} 540 640)`}
              />
            ))}
            <line x1="540" y1="0" x2="540" y2="1920" stroke="#cbd5e1" strokeWidth="1" strokeOpacity="0.22" />
            <line x1="0" y1="640" x2="1080" y2="640" stroke="#cbd5e1" strokeWidth="1" strokeOpacity="0.22" />
          </svg>
        </div>
      )}

      {/* 6. AMBER HARDWARE — Warm copper/amber circuit world + racing PCB light packets & LED bokeh */}
      {bgId === "amber_hardware" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* Warm copper circuit die glow */}
          <div
            style={{
              position: "absolute",
              top: 240,
              left: "18%",
              width: "64%",
              height: 620,
              borderRadius: "50%",
              background: "radial-gradient(circle, rgba(251,146,60,0.28) 0%, transparent 72%)",
              filter: "blur(68px)",
            }}
          />
          {/* 45-degree PCB copper trace highways with racing bright light packets */}
          <svg
            viewBox="0 0 1080 1920"
            style={{ position: "absolute", inset: 0, width: "100%", height: "100%", opacity: 0.72 }}
          >
            {PCB_PATHS.map((p, idx) => {
              const strokeCol = p.warm ? "#fbbf24" : "#fb923c";
              const u = (t * (0.28 + (idx % 3) * 0.08) + idx * 0.19) % 1;
              const [px, py] = pointAlongPolyline(p.pts, u);
              return (
                <g key={idx}>
                  <path d={p.d} fill="none" stroke={strokeCol} strokeWidth="3.5" strokeOpacity="0.34" strokeLinejoin="round" />
                  <circle cx={p.pts[0][0]} cy={p.pts[0][1]} r="8" fill={strokeCol} opacity="0.55" />
                  <circle cx={px} cy={py} r="20" fill={strokeCol} opacity="0.25" />
                  <circle cx={px} cy={py} r="6.5" fill="#fff7ed" />
                </g>
              );
            })}
          </svg>
          {/* Warm defocused server-rack LED bokeh array */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              display: "grid",
              gridTemplateColumns: "repeat(8, 1fr)",
              gap: 34,
              padding: "120px 60px",
              filter: "blur(6px)",
              opacity: 0.34,
            }}
          >
            {Array.from({ length: 40 }).map((_, li) => {
              const lit = 0.25 + 0.75 * Math.abs(Math.sin(t * (1.8 + (li % 5) * 0.45) + li));
              return (
                <div
                  key={li}
                  style={{
                    width: 18,
                    height: 18,
                    borderRadius: 99,
                    backgroundColor: li % 3 === 0 ? "#fde68a" : "#fb923c",
                    opacity: lit,
                    margin: "auto",
                  }}
                />
              );
            })}
          </div>
        </div>
      )}

      {/* Agent-controlled backgroundPreset texture overlay (applies across all rotating worlds) */}
      {backgroundPreset === "moving_dot_grid" && (
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            inset: -40,
            backgroundImage: `radial-gradient(${orbA}55 2px, transparent 2.5px)`,
            backgroundSize: "48px 48px",
            transform: `translate3d(${((t * 14) % 48).toFixed(1)}px, ${((t * 10) % 48).toFixed(1)}px, 0)`,
            opacity: Math.min(0.55, 0.28 * glowGain),
            pointerEvents: "none",
          }}
        />
      )}
      {backgroundPreset === "cyber_energy_rings" && (
        <svg
          viewBox="0 0 1080 1080"
          aria-hidden="true"
          style={{ position: "absolute", left: "50%", top: "38%", width: 1080, height: 1080, transform: `translate(-50%, -50%) rotate(${(t * 9).toFixed(1)}deg)`, opacity: Math.min(0.5, 0.26 * glowGain), pointerEvents: "none" }}
        >
          {[220, 340, 460].map((r, ri) => (
            <circle key={ri} cx="540" cy="540" r={r} fill="none" stroke={ri % 2 === 0 ? orbA : orbB} strokeWidth={ri === 1 ? 2.5 : 1.5} strokeDasharray={ri === 1 ? "22 18" : "10 26"} />
          ))}
        </svg>
      )}
      {backgroundPreset === "gradient_aurora" && (
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            inset: -120,
            background: `linear-gradient(${(125 + Math.sin(t * 0.45) * 28).toFixed(1)}deg, ${orbA}36 0%, transparent 45%, ${orbB}34 100%)`,
            filter: "blur(64px)",
            opacity: Math.min(0.75, 0.48 * glowGain),
            pointerEvents: "none",
          }}
        />
      )}
      {backgroundPreset === "subtle_particles" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {Array.from({ length: 22 }).map((_, pi) => (
            <div
              key={pi}
              style={{
                position: "absolute",
                left: `${(pi * 43 + 9) % 94}%`,
                top: `${(100 - ((pi * 17 + t * (4 + (pi % 4) * 2)) % 100)).toFixed(1)}%`,
                width: pi % 3 === 0 ? 7 : 4,
                height: pi % 3 === 0 ? 7 : 4,
                borderRadius: 99,
                backgroundColor: pi % 2 === 0 ? orbA : orbB,
                opacity: Math.min(0.7, (0.22 + 0.25 * Math.sin(t * 2 + pi)) * glowGain),
                boxShadow: `0 0 10px ${orbA}`,
              }}
            />
          ))}
        </div>
      )}
      {backgroundPreset === "ambient_glow_mesh" && (
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            inset: 0,
            background: `radial-gradient(circle at ${22 + Math.cos(t * 0.5) * 8}% 68%, ${orbB}30 0%, transparent 48%), radial-gradient(circle at ${82 + Math.sin(t * 0.4) * 8}% 24%, ${orbA}2e 0%, transparent 44%)`,
            opacity: Math.min(0.8, 0.5 * glowGain),
            filter: "blur(40px)",
            pointerEvents: "none",
          }}
        />
      )}

      {/* Soft cinematic vignette controlled by vignetteOpacity */}
      <AbsoluteFill
        style={{
          background:
            vigOp !== null
              ? `radial-gradient(ellipse 92% 72% at 50% 38%, transparent 28%, rgba(3, 6, 14, ${vigOp.toFixed(2)}) 100%)`
              : `radial-gradient(ellipse 92% 72% at 50% 38%, transparent 28%, ${world.vignette} 100%)`,
          pointerEvents: "none",
        }}
      />
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          bottom: 0,
          left: 0,
          right: 0,
          height: "36%",
          background: `linear-gradient(180deg, transparent 0%, ${world.bot}d8 64%, ${world.bot}f5 100%)`,
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
