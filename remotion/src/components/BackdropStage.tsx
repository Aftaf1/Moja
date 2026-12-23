import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, BackdropConcept } from "../types";
import { NeuralGraph3D } from "./three/NeuralGraph3D";

interface BackdropStageProps {
  concept: BackdropConcept;
  palette: AccentPalette;
  loopBridge?: number;
}

type CanonicalEnv =
  | "mobile_apps"
  | "coding_dev"
  | "funding_markets"
  | "ai_research_3d"
  | "safety_policy"
  | "hardware_infra";

const resolveEnvironment = (concept: BackdropConcept): CanonicalEnv => {
  if (
    concept === "mobile_apps" ||
    concept === "studio_spotlight" ||
    concept === "spotlight_studio" ||
    concept === "gradient_mesh"
  ) {
    return "mobile_apps";
  }
  if (
    concept === "coding_dev" ||
    concept === "isometric_terminal" ||
    concept === "isometric_grid" ||
    concept === "charcoal_blueprint" ||
    concept === "blueprint_terminal"
  ) {
    return "coding_dev";
  }
  if (
    concept === "funding_markets" ||
    concept === "glossy_floor" ||
    concept === "glossy_reflection"
  ) {
    return "funding_markets";
  }
  if (concept === "ai_research_3d" || concept === "neural_blueprint") {
    return "ai_research_3d";
  }
  if (
    concept === "safety_policy" ||
    concept === "spotlight_amber" ||
    concept === "editorial_slate"
  ) {
    return "safety_policy";
  }
  if (concept === "hardware_infra") {
    return "hardware_infra";
  }
  return "ai_research_3d";
};

const PCB_PATHS: Array<{ d: string; pts: Array<[number, number]>; primary: boolean }> = [
  {
    d: "M 90 120 L 90 420 L 210 540 L 210 920 L 140 990 L 140 1620",
    pts: [[90, 120], [90, 420], [210, 540], [210, 920], [140, 990], [140, 1620]],
    primary: true,
  },
  {
    d: "M 990 180 L 990 520 L 860 650 L 860 1120 L 940 1200 L 940 1760",
    pts: [[990, 180], [990, 520], [860, 650], [860, 1120], [940, 1200], [940, 1760]],
    primary: false,
  },
  {
    d: "M 320 60 L 320 260 L 420 360 L 660 360 L 760 260 L 760 70",
    pts: [[320, 60], [320, 260], [420, 360], [660, 360], [760, 260], [760, 70]],
    primary: true,
  },
  {
    d: "M 180 1860 L 180 1420 L 290 1310 L 460 1310",
    pts: [[180, 1860], [180, 1420], [290, 1310], [460, 1310]],
    primary: false,
  },
  {
    d: "M 900 1860 L 900 1440 L 790 1330 L 620 1330",
    pts: [[900, 1860], [900, 1440], [790, 1330], [620, 1330]],
    primary: true,
  },
];

const pointAlongPolyline = (pts: Array<[number, number]>, u: number): [number, number] => {
  if (pts.length < 2) return pts[0] || [0, 0];
  let totalLen = 0;
  const segLens: number[] = [];
  for (let i = 0; i < pts.length - 1; i += 1) {
    const l = Math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]);
    segLens.push(l);
    totalLen += l;
  }
  let target = Math.max(0, Math.min(1, u)) * Math.max(1, totalLen);
  for (let i = 0; i < segLens.length; i += 1) {
    if (target <= segLens[i] || i === segLens.length - 1) {
      const f = segLens[i] > 0 ? target / segLens[i] : 0;
      return [
        pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f,
        pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f,
      ];
    }
    target -= segLens[i];
  }
  return pts[pts.length - 1];
};

const MOTES = [
  { x: 11, y: 18, r: 3.4, sp: 0.62 },
  { x: 87, y: 24, r: 4.2, sp: 0.48 },
  { x: 24, y: 48, r: 2.8, sp: 0.78 },
  { x: 78, y: 41, r: 4.6, sp: 0.44 },
  { x: 64, y: 72, r: 3.6, sp: 0.54 },
  { x: 17, y: 80, r: 4.0, sp: 0.5 },
];

/**
 * 6 Story-Matched Full-Bleed Animated Environments:
 * 1. mobile_apps: perspective drifting device-frame grid, soft signal pulses, blurred app tiles
 * 2. coding_dev: scrolling depth-blurred syntax/diff bars, branching git DAG, cursor pulses
 * 3. funding_markets: ascending ticker ribbons, geometric bar/candlestick depth waves, parallax grid
 * 4. ai_research_3d: real @remotion/three 3D neural-node graph firing light pulses + matrix sweeps
 * 5. safety_policy: architectural blueprint columns, slow scanner beams, concentric lock rings
 * 6. hardware_infra: 45-deg PCB circuit-trace pathways with light packets + bokeh rack-server LEDs
 *
 * All layers stay softly blurred and low-contrast so cards, captions, and host stay razor-sharp.
 */
export const BackdropStage: React.FC<BackdropStageProps> = ({
  concept,
  palette,
  loopBridge = 0,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / Math.max(1, fps);
  const env = resolveEnvironment(concept);

  const sway = Math.sin(t * 0.82);
  const breathe = Math.cos(t * 0.58);
  const loopGlow = Math.max(0, Math.min(1, loopBridge));

  const bgTop = palette.bgTop || "#050912";
  const bgMid = palette.bgMid || "#0b1426";
  const bgBot = palette.bgBot || "#04070e";

  return (
    <AbsoluteFill style={{ backgroundColor: bgTop, overflow: "hidden" }}>
      {/* Deep tinted atmospheric gradient */}
      <AbsoluteFill
        style={{
          background: `linear-gradient(176deg, ${bgTop} 0%, ${bgMid} 50%, ${bgBot} 100%)`,
        }}
      />

      {/* Ambient overhead stage wash */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: -120,
          left: `${16 + sway * 3}%`,
          width: "68%",
          height: 820,
          background: `radial-gradient(ellipse at 50% 25%, ${palette.primary}${
            loopGlow > 0.1 ? "36" : "22"
          } 0%, ${palette.secondary}10 48%, transparent 76%)`,
          filter: "blur(56px)",
          pointerEvents: "none",
        }}
      />

      {/* 1. MOBILE / CONSUMER APPS */}
      {env === "mobile_apps" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* Softly blurred perspective drifting device-frame grid */}
          <div
            style={{
              position: "absolute",
              inset: -120,
              display: "grid",
              gridTemplateColumns: "repeat(4, 240px)",
              gap: 36,
              justifyContent: "center",
              alignContent: "center",
              transform: `perspective(880px) rotateX(22deg) rotateZ(-8deg) translateY(${
                ((frame * 1.4) % 440) - 220
              }px)`,
              filter: "blur(5.5px)",
              opacity: 0.44,
            }}
          >
            {Array.from({ length: 16 }).map((_, idx) => {
              const colAccent = idx % 2 === 0 ? palette.primary : palette.secondary;
              const pulse = 0.45 + 0.55 * Math.sin(t * 1.8 + idx * 0.7);
              return (
                <div
                  key={idx}
                  style={{
                    height: 390,
                    borderRadius: 42,
                    background: `linear-gradient(160deg, ${colAccent}1e 0%, rgba(10,16,32,0.52) 100%)`,
                    border: `1.5px solid ${colAccent}38`,
                    padding: 20,
                    display: "flex",
                    flexDirection: "column",
                    justifyContent: "space-between",
                  }}
                >
                  {/* Dynamic Island notch bar */}
                  <div
                    style={{
                      width: 68,
                      height: 12,
                      borderRadius: 99,
                      backgroundColor: `${colAccent}42`,
                      margin: "0 auto",
                    }}
                  />
                  {/* App-tile grid inside device */}
                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 14 }}>
                    {[0, 1, 2, 3].map((tile) => (
                      <div
                        key={tile}
                        style={{
                          height: 64,
                          borderRadius: 16,
                          backgroundColor:
                            tile % 3 === 0 ? `${palette.primary}34` : `${palette.secondary}26`,
                          opacity: pulse,
                        }}
                      />
                    ))}
                  </div>
                  <div style={{ height: 10, width: "60%", borderRadius: 99, backgroundColor: "rgba(255,255,255,0.14)", margin: "0 auto" }} />
                </div>
              );
            })}
          </div>

          {/* Soft signal pulse rings around stage focal center */}
          {[0, 1, 2].map((ri) => {
            const p = (t * 0.28 + ri * 0.33) % 1;
            const size = interpolate(p, [0, 1], [280, 1180]);
            return (
              <div
                key={ri}
                style={{
                  position: "absolute",
                  left: 540 - size / 2,
                  top: 520 - size / 2,
                  width: size,
                  height: size,
                  borderRadius: "50%",
                  border: `2px solid ${ri % 2 === 0 ? palette.primary : palette.secondary}`,
                  opacity: (1 - p) * 0.22,
                  filter: "blur(2px)",
                }}
              />
            );
          })}
        </div>
      )}

      {/* 2. CODING / DEV TOOLS / OPEN SOURCE */}
      {env === "coding_dev" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* Scrolling depth-blurred syntax/diff bars */}
          <div
            style={{
              position: "absolute",
              inset: -60,
              filter: "blur(4.5px)",
              opacity: 0.42,
            }}
          >
            {Array.from({ length: 18 }).map((_, idx) => {
              const rowY = ((idx * 124 - frame * 1.35) % 2180 + 2180) % 2180 - 120;
              const isAdd = idx % 4 === 1;
              const isDel = idx % 4 === 2;
              const indent = 60 + ((idx * 47) % 180);
              const barW = 240 + ((idx * 89) % 420);
              const barColor = isAdd
                ? palette.positive
                : isDel
                ? "#fb7185"
                : idx % 2 === 0
                ? palette.primary
                : palette.secondary;
              return (
                <div
                  key={idx}
                  style={{
                    position: "absolute",
                    top: rowY,
                    left: indent,
                    display: "flex",
                    alignItems: "center",
                    gap: 16,
                  }}
                >
                  <div
                    style={{
                      width: 24,
                      height: 16,
                      borderRadius: 4,
                      backgroundColor: barColor,
                      opacity: 0.45,
                    }}
                  />
                  <div
                    style={{
                      width: barW,
                      height: 16,
                      borderRadius: 8,
                      background: `linear-gradient(90deg, ${barColor}52 0%, ${barColor}14 100%)`,
                    }}
                  />
                </div>
              );
            })}
          </div>

          {/* Branching git-node DAG constellations + cursor pulses */}
          <svg
            width="1080"
            height="1920"
            viewBox="0 0 1080 1920"
            style={{
              position: "absolute",
              inset: 0,
              opacity: 0.46,
              filter: "blur(1.8px)",
            }}
          >
            {/* Left main + feature branch */}
            <path
              d="M 110 80 L 110 1840 M 110 340 C 210 390, 220 490, 220 620 L 220 980 C 220 1110, 140 1180, 110 1240"
              fill="none"
              stroke={palette.primary}
              strokeWidth="3"
              strokeOpacity="0.45"
            />
            {/* Right feature branch */}
            <path
              d="M 960 120 L 960 1820 M 960 440 C 860 500, 850 610, 850 760 L 850 1160 C 850 1290, 930 1350, 960 1420"
              fill="none"
              stroke={palette.secondary}
              strokeWidth="3"
              strokeOpacity="0.42"
            />
            {[
              [110, 340], [220, 620], [220, 980], [110, 1240],
              [960, 440], [850, 760], [850, 1160], [960, 1420],
            ].map(([nx, ny], idx) => {
              const pulse = 0.45 + 0.55 * Math.sin(t * 2.5 + idx);
              return (
                <g key={idx}>
                  <circle cx={nx} cy={ny} r={14 * (0.85 + pulse * 0.25)} fill={palette.primary} opacity="0.22" />
                  <circle cx={nx} cy={ny} r="6.5" fill={idx % 2 === 0 ? palette.primary : palette.secondary} opacity="0.78" />
                </g>
              );
            })}
          </svg>

          {/* Subtle cursor pulses in side margins */}
          {[
            { left: 76, top: 680 },
            { right: 86, top: 1090 },
          ].map((c, idx) => (
            <div
              key={idx}
              style={{
                position: "absolute",
                ...c,
                width: 18,
                height: 36,
                borderRadius: 4,
                backgroundColor: palette.primary,
                opacity: Math.floor(frame / 12 + idx) % 2 === 0 ? 0.35 : 0.08,
                filter: "blur(2px)",
              }}
            />
          ))}
        </div>
      )}

      {/* 3. FUNDING / VALUATION / MARKETS */}
      {env === "funding_markets" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* Parallax tilted floor grid */}
          <div
            style={{
              position: "absolute",
              left: -260,
              right: -260,
              bottom: -140,
              height: 980,
              backgroundImage: `linear-gradient(${palette.primary}2c 1.2px, transparent 1.2px), linear-gradient(90deg, ${palette.primary}24 1.2px, transparent 1.2px)`,
              backgroundSize: "74px 74px",
              transform: `perspective(640px) rotateX(62deg) translateY(${(frame * 2.2) % 74}px)`,
              maskImage:
                "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0) 26%, rgba(0,0,0,0.52) 62%, rgba(0,0,0,0.88) 100%)",
              WebkitMaskImage:
                "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0) 26%, rgba(0,0,0,0.52) 62%, rgba(0,0,0,0.88) 100%)",
            }}
          />

          {/* Ascending blurred ticker ribbons */}
          {[
            { top: 260, rot: -11, speed: 54, col: palette.primary },
            { top: 680, rot: -9, speed: 38, col: palette.secondary },
            { top: 1340, rot: -10, speed: 46, col: palette.positive },
          ].map((rib, idx) => (
            <div
              key={idx}
              style={{
                position: "absolute",
                left: -200,
                right: -200,
                top: rib.top,
                height: 36,
                transform: `rotate(${rib.rot}deg)`,
                background: `linear-gradient(90deg, transparent, ${rib.col}1c, transparent)`,
                borderTop: `1px solid ${rib.col}36`,
                borderBottom: `1px solid ${rib.col}24`,
                filter: "blur(3.5px)",
                display: "flex",
                alignItems: "center",
                gap: 64,
                overflow: "hidden",
                opacity: 0.55,
              }}
            >
              <div
                style={{
                  display: "flex",
                  gap: 64,
                  transform: `translateX(${-((t * rib.speed) % 420)}px)`,
                }}
              >
                {Array.from({ length: 12 }).map((_, bi) => (
                  <span
                    key={bi}
                    style={{
                      width: 110,
                      height: 10,
                      borderRadius: 99,
                      backgroundColor: bi % 2 === 0 ? `${rib.col}58` : "rgba(255,255,255,0.20)",
                    }}
                  />
                ))}
              </div>
            </div>
          ))}

          {/* Geometric candlestick / bar depth wave across mid & lower wings */}
          <div
            style={{
              position: "absolute",
              left: 30,
              right: 30,
              top: 780,
              height: 460,
              display: "flex",
              alignItems: "flex-end",
              justifyContent: "space-between",
              gap: 18,
              opacity: 0.36,
              filter: "blur(6px)",
            }}
          >
            {Array.from({ length: 18 }).map((_, idx) => {
              const hPct = 28 + 56 * (0.5 + 0.5 * Math.sin(t * 1.4 + idx * 0.55));
              const isPos = idx % 3 !== 0;
              return (
                <div
                  key={idx}
                  style={{
                    flex: 1,
                    height: `${Math.round(hPct)}%`,
                    borderRadius: "10px 10px 2px 2px",
                    background: `linear-gradient(180deg, ${
                      isPos ? palette.primary : palette.secondary
                    }68 0%, transparent 100%)`,
                  }}
                />
              );
            })}
          </div>
        </div>
      )}

      {/* 4. AI MODELS / RESEARCH / BENCHMARKS — 3D Neural-Node Graph */}
      {env === "ai_research_3d" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          <NeuralGraph3D
            primaryColor={palette.primary}
            secondaryColor={palette.secondary}
          />
          {/* Subtle matrix sweep lines over low-contrast backdrop */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              backgroundImage: `linear-gradient(${palette.primary}12 1px, transparent 1px), linear-gradient(90deg, ${palette.primary}12 1px, transparent 1px)`,
              backgroundSize: "52px 52px",
              backgroundPosition: `${Math.round(sway * 12)}px ${Math.round(frame * 0.5)}px`,
              opacity: 0.45,
            }}
          />
          {[0, 1].map((si) => {
            const sweepY = ((t * 190 + si * 960) % 2100) - 90;
            return (
              <div
                key={si}
                style={{
                  position: "absolute",
                  left: 0,
                  right: 0,
                  top: sweepY,
                  height: 3,
                  background: `linear-gradient(90deg, transparent, ${
                    si === 0 ? palette.primary : palette.secondary
                  }55, transparent)`,
                  filter: "blur(2px)",
                }}
              />
            );
          })}
        </div>
      )}

      {/* 5. SAFETY / POLICY / REGULATION */}
      {env === "safety_policy" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* Architectural blueprint grid columns */}
          <div
            style={{
              position: "absolute",
              inset: 0,
              backgroundImage: `linear-gradient(90deg, ${palette.primary}16 1px, transparent 1px), linear-gradient(${palette.primary}10 1px, transparent 1px)`,
              backgroundSize: "135px 72px",
              opacity: 0.58,
            }}
          />
          {[135, 270, 810, 945].map((x, idx) => (
            <div
              key={idx}
              style={{
                position: "absolute",
                left: x,
                top: 0,
                bottom: 0,
                width: 2,
                background: `linear-gradient(180deg, transparent, ${palette.secondary}38, transparent)`,
                filter: "blur(2px)",
              }}
            />
          ))}

          {/* Slow architectural scanner beams */}
          <div
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              top: ((t * 160) % 2080) - 80,
              height: 110,
              background: `linear-gradient(180deg, transparent 0%, ${palette.primary}22 50%, transparent 100%)`,
              filter: "blur(10px)",
            }}
          />

          {/* Rotating geometric lock rings behind upper stage */}
          <svg
            width="920"
            height="920"
            viewBox="0 0 920 920"
            style={{
              position: "absolute",
              left: 80,
              top: 60,
              opacity: 0.36,
              filter: "blur(2.5px)",
            }}
          >
            <g transform={`rotate(${frame * 0.25} 460 460)`}>
              <circle
                cx="460"
                cy="460"
                r="340"
                fill="none"
                stroke={palette.primary}
                strokeWidth="2.5"
                strokeDasharray="24 18 8 18"
              />
            </g>
            <g transform={`rotate(${-frame * 0.35} 460 460)`}>
              <circle
                cx="460"
                cy="460"
                r="260"
                fill="none"
                stroke={palette.secondary}
                strokeWidth="2"
                strokeDasharray="42 16"
              />
            </g>
            <g transform={`rotate(${frame * 0.18} 460 460)`}>
              <polygon
                points="460,260 633,360 633,560 460,660 287,560 287,360"
                fill="none"
                stroke={palette.primary}
                strokeWidth="2"
                strokeOpacity="0.65"
              />
            </g>
          </svg>
        </div>
      )}

      {/* 6. HARDWARE / CHIPS / INFRASTRUCTURE */}
      {env === "hardware_infra" && (
        <div aria-hidden="true" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {/* PCB 45-degree chamfered circuit-trace pathways + traveling packets */}
          <svg
            width="1080"
            height="1920"
            viewBox="0 0 1080 1920"
            style={{
              position: "absolute",
              inset: 0,
              opacity: 0.56,
              filter: "blur(1.8px)",
            }}
          >
            {PCB_PATHS.map((tr, idx) => {
              const col = tr.primary ? palette.primary : palette.secondary;
              const [px, py] = pointAlongPolyline(tr.pts, (t * (0.28 + idx * 0.06) + idx * 0.21) % 1);
              return (
                <g key={idx}>
                  <path
                    d={tr.d}
                    fill="none"
                    stroke={col}
                    strokeWidth="3"
                    strokeOpacity="0.32"
                    strokeLinejoin="round"
                  />
                  {tr.pts.slice(1, -1).map(([vx, vy], vi) => (
                    <circle
                      key={vi}
                      cx={vx}
                      cy={vy}
                      r="5.5"
                      fill="#07101f"
                      stroke={col}
                      strokeWidth="2.2"
                      strokeOpacity="0.52"
                    />
                  ))}
                  <circle cx={px} cy={py} r="13" fill={col} opacity="0.28" />
                  <circle cx={px} cy={py} r="5.5" fill="#ffffff" opacity="0.88" />
                </g>
              );
            })}
          </svg>

          {/* Bokeh rack-server LED arrays on left & right wings */}
          {[34, 990].map((leftX, sideIdx) => (
            <div
              key={sideIdx}
              style={{
                position: "absolute",
                left: leftX,
                top: 220,
                width: 56,
                height: 1480,
                display: "flex",
                flexDirection: "column",
                justifyContent: "space-between",
                filter: "blur(4px)",
                opacity: 0.44,
              }}
            >
              {Array.from({ length: 22 }).map((_, li) => {
                const blink = Math.sin(t * 4.2 + li * 1.1 + sideIdx * 2.5) > 0.1;
                const ledCol =
                  li % 5 === 0
                    ? palette.secondary
                    : li % 2 === 0
                    ? palette.positive
                    : palette.primary;
                return (
                  <div key={li} style={{ display: "flex", gap: 10 }}>
                    <span
                      style={{
                        width: 12,
                        height: 8,
                        borderRadius: 3,
                        backgroundColor: ledCol,
                        opacity: blink ? 0.85 : 0.18,
                      }}
                    />
                    <span
                      style={{
                        width: 24,
                        height: 8,
                        borderRadius: 3,
                        backgroundColor: "rgba(148,163,184,0.22)",
                      }}
                    />
                  </div>
                );
              })}
            </div>
          ))}
        </div>
      )}

      {/* Soft bokeh particles (subtle depth shared cleanly across environments) */}
      {MOTES.map((m, i) => {
        const yOff = (m.y - t * m.sp * 1.6) % 100;
        const yPct = yOff < 0 ? yOff + 100 : yOff;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: `${m.x + Math.sin(t * m.sp + i) * 1.4}%`,
              top: `${yPct}%`,
              width: m.r * 2,
              height: m.r * 2,
              borderRadius: "50%",
              backgroundColor: i % 2 === 0 ? palette.primary : "#ffffff",
              opacity: 0.08 + 0.06 * Math.sin(t * 1.5 + i * 2),
              filter: "blur(1.5px)",
              pointerEvents: "none",
            }}
          />
        );
      })}

      {/* Center focal soft frost halo so foreground cards, captions & 2D host always stay razor-sharp */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: 150 + breathe * 14,
          left: "6%",
          width: "88%",
          height: 820,
          borderRadius: "50%",
          background: `radial-gradient(circle, rgba(4, 8, 18, 0.56) 0%, rgba(4, 8, 18, 0.18) 54%, transparent 78%)`,
          filter: "blur(42px)",
          pointerEvents: "none",
        }}
      />

      {/* Bottom studio floor gradient behind overlaid host */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          bottom: -60,
          left: "-6%",
          right: "-6%",
          height: 700,
          background: `radial-gradient(ellipse 88% 72% at ${50 - sway * 4}% 90%, ${palette.primary}1e 0%, rgba(4, 8, 18, 0.84) 68%, rgba(2, 4, 10, 0.94) 100%)`,
          filter: "blur(40px)",
          pointerEvents: "none",
        }}
      />

      {/* Soft cinematic vignette */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 98% 92% at 50% 45%, rgba(0,0,0,0) 40%, rgba(2,4,10,0.74) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
