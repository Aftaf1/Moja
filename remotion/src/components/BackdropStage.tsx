import React from "react";
import { AbsoluteFill, interpolate, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, BackdropConcept } from "../types";

interface BackdropStageProps {
  concept: BackdropConcept;
  palette: AccentPalette;
}

export const BackdropStage: React.FC<BackdropStageProps> = ({ concept, palette }) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const drift = interpolate(frame, [0, durationInFrames], [0, 1], {
    extrapolateRight: "clamp",
  });
  const sway = Math.sin(frame * 0.025);

  return (
    <AbsoluteFill style={{ backgroundColor: "#070b14", overflow: "hidden" }}>
      {concept === "spotlight_studio" && (
        <>
          <AbsoluteFill
            style={{
              background: `radial-gradient(ellipse 85% 55% at ${50 + sway * 5}% 18%, ${palette.soft} 0%, rgba(12,18,32,0.88) 52%, #050811 100%)`,
            }}
          />
          <div
            style={{
              position: "absolute",
              bottom: 0,
              left: 0,
              right: 0,
              height: 460,
              background: `radial-gradient(ellipse 70% 45% at 50% 96%, ${palette.soft} 0%, rgba(5,8,17,0) 75%)`,
            }}
          />
        </>
      )}

      {concept === "isometric_grid" && (
        <>
          <AbsoluteFill
            style={{
              background: `linear-gradient(180deg, #070d1c 0%, #0b1428 60%, #070b14 100%)`,
            }}
          />
          {/* Perspective glowing floor grid */}
          <div
            style={{
              position: "absolute",
              left: -260,
              right: -260,
              bottom: -140,
              height: 980,
              backgroundImage: `linear-gradient(${palette.primary}38 1.5px, transparent 1.5px), linear-gradient(90deg, ${palette.primary}38 1.5px, transparent 1.5px)`,
              backgroundSize: "76px 76px",
              transform: `perspective(680px) rotateX(62deg) translateY(${(frame * 1.4) % 76}px)`,
              maskImage: "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0.9) 35%, rgba(0,0,0,1) 100%)",
              WebkitMaskImage: "linear-gradient(180deg, rgba(0,0,0,0) 0%, rgba(0,0,0,0.9) 35%, rgba(0,0,0,1) 100%)",
            }}
          />
          {/* Floating isometric accent squares */}
          {[
            { x: 110, y: 260, s: 52, c: palette.primary },
            { x: 920, y: 310, s: 44, c: palette.secondary },
            { x: 160, y: 1020, s: 64, c: palette.secondary },
            { x: 870, y: 960, s: 56, c: palette.primary },
          ].map((tile, i) => (
            <div
              key={i}
              style={{
                position: "absolute",
                left: tile.x,
                top: tile.y + Math.sin(frame * 0.04 + i * 1.6) * 18,
                width: tile.s,
                height: tile.s,
                borderRadius: 10,
                border: `2px solid ${tile.c}`,
                backgroundColor: `${tile.c}16`,
                transform: `rotate(${45 + sway * 6}deg)`,
                boxShadow: `0 0 24px ${tile.c}44`,
              }}
            />
          ))}
        </>
      )}

      {concept === "glossy_reflection" && (
        <>
          <AbsoluteFill
            style={{
              background: `linear-gradient(180deg, #060a14 0%, #0d1629 58%, #04070e 100%)`,
            }}
          />
          {/* Horizon glow bar */}
          <div
            style={{
              position: "absolute",
              top: 1160,
              left: 0,
              right: 0,
              height: 4,
              background: `linear-gradient(90deg, transparent 0%, ${palette.primary} 35%, ${palette.secondary} 65%, transparent 100%)`,
              boxShadow: `0 0 38px ${palette.glow}`,
            }}
          />
          {/* Tilted glossy reflection floor */}
          <div
            style={{
              position: "absolute",
              top: 1164,
              left: -160,
              right: -160,
              bottom: -60,
              background: `linear-gradient(180deg, ${palette.soft} 0%, rgba(7,12,23,0.92) 72%)`,
              transform: "perspective(520px) rotateX(24deg)",
              transformOrigin: "center top",
            }}
          />
          {/* Soft vertical architectural light pillars */}
          {[140, 940].map((px, i) => (
            <div
              key={i}
              style={{
                position: "absolute",
                left: px,
                top: 220,
                width: 6,
                height: 920,
                borderRadius: 999,
                background: i === 0 ? palette.primary : palette.secondary,
                opacity: 0.42 + 0.1 * Math.sin(frame * 0.04 + i),
                boxShadow: `0 0 28px ${i === 0 ? palette.primary : palette.secondary}`,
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
              backgroundImage: `linear-gradient(${palette.primary}22 1px, transparent 1px), linear-gradient(90deg, ${palette.primary}22 1px, transparent 1px)`,
              backgroundSize: "54px 54px",
            }}
          />
          {/* Subtle scanning highlight line */}
          <div
            style={{
              position: "absolute",
              left: 0,
              right: 0,
              top: interpolate(drift, [0, 1], [120, 1780]),
              height: 3,
              background: `linear-gradient(90deg, transparent, ${palette.primary}88, transparent)`,
              boxShadow: `0 0 22px ${palette.glow}`,
            }}
          />
          {/* Corner blueprint crosshairs */}
          <div
            style={{
              position: "absolute",
              top: 34,
              left: 34,
              color: `${palette.primary}99`,
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
              fontSize: 16,
              fontWeight: 700,
              letterSpacing: 1.5,
            }}
          >
            SYS // 1080×1920
          </div>
          <div
            style={{
              position: "absolute",
              top: 34,
              right: 34,
              color: `${palette.secondary}aa`,
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
              fontSize: 16,
              fontWeight: 700,
              letterSpacing: 1.5,
            }}
          >
            LIVE FEED
          </div>
        </>
      )}

      {concept === "gradient_mesh" && (
        <>
          <AbsoluteFill style={{ backgroundColor: "#080d1a" }} />
          <div
            style={{
              position: "absolute",
              top: -120 + sway * 40,
              left: -140 + Math.cos(frame * 0.02) * 50,
              width: 780,
              height: 780,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.primary}38 0%, transparent 70%)`,
              filter: "blur(60px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              top: 420 - sway * 35,
              right: -180 + Math.sin(frame * 0.018) * 40,
              width: 760,
              height: 760,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.secondary}30 0%, transparent 70%)`,
              filter: "blur(70px)",
            }}
          />
          <div
            style={{
              position: "absolute",
              bottom: -140,
              left: 160,
              width: 760,
              height: 620,
              borderRadius: "50%",
              background: `radial-gradient(circle, ${palette.positive}24 0%, transparent 70%)`,
              filter: "blur(68px)",
            }}
          />
        </>
      )}

      {/* Universal soft vignette for crisp foreground contrast */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(ellipse 95% 85% at 50% 45%, rgba(0,0,0,0) 45%, rgba(2,5,14,0.68) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};
