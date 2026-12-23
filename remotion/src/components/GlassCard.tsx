import React from "react";
import { useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette } from "../types";

interface GlassCardProps {
  children: React.ReactNode;
  style?: React.CSSProperties;
  accentColor?: string;
  palette?: AccentPalette;
  flash?: number;
  tiltStrength?: number;
  showReflection?: boolean;
  reflectionHeight?: number;
}

/**
 * Sleek MojaWire Holographic Glass Frame:
 * - Thin accent-colored glowing perimeter border & corner HUD reticle ticks
 * - Subtle inner holographic coordinate grid & glass scan shimmer
 * - Gentle continuous 3D perspective tilt + soft studio drop shadow
 */
export const GlassCard: React.FC<GlassCardProps> = ({
  children,
  style,
  accentColor = "rgba(96, 165, 250, 0.45)",
  palette,
  flash = 0,
  tiltStrength = 1,
  showReflection = true,
  reflectionHeight = 64,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / Math.max(1, fps);

  const primary = palette?.primary ?? "#60a5fa";
  const borderCol = palette?.border ?? "rgba(147, 197, 253, 0.65)";
  const glowCol = palette?.glow ?? accentColor;
  const flashClamped = Math.max(0, Math.min(1, flash));

  // Gentle 3D holographic panel tilt in studio space
  const rotY = Math.sin(t * 0.9) * 2.1 * tiltStrength;
  const rotX = Math.cos(t * 0.72) * 1.3 * tiltStrength;

  // Periodic faint horizontal holo shimmer sweep
  const sheenX = ((t * 44) % 160) - 30;

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        transform: `perspective(1400px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg)`,
        transformStyle: "preserve-3d",
      }}
    >
      {/* Diffused holographic backlight beneath frame */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          inset: "8% 4% -6% 4%",
          borderRadius: 46,
          background: glowCol,
          opacity: 0.26 + flashClamped * 0.28,
          filter: "blur(56px)",
          pointerEvents: "none",
          zIndex: 0,
        }}
      />

      {/* Holographic Glass Panel */}
      <div
        style={{
          position: "relative",
          zIndex: 2,
          background:
            "linear-gradient(158deg, rgba(19, 29, 50, 0.80) 0%, rgba(9, 14, 27, 0.74) 100%)",
          backdropFilter: "blur(24px)",
          WebkitBackdropFilter: "blur(24px)",
          border: `1.5px solid ${borderCol}`,
          borderRadius: 34,
          padding: "38px 40px",
          boxShadow: `0 34px 80px rgba(2, 6, 18, 0.78), 0 0 ${
            Math.round(28 + flashClamped * 34)
          }px ${glowCol}, inset 0 1px 0 rgba(255, 255, 255, 0.22), inset 0 0 28px ${
            palette?.soft ?? "rgba(96, 165, 250, 0.10)"
          }`,
          overflow: "hidden",
          ...style,
        }}
      >
        {/* Subtle inner holographic coordinate grid */}
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            inset: 0,
            backgroundImage: `linear-gradient(${primary}14 1px, transparent 1px), linear-gradient(90deg, ${primary}14 1px, transparent 1px)`,
            backgroundSize: "38px 38px",
            maskImage:
              "radial-gradient(ellipse 90% 90% at 50% 45%, rgba(0,0,0,0.85) 20%, rgba(0,0,0,0.22) 82%, transparent 100%)",
            WebkitMaskImage:
              "radial-gradient(ellipse 90% 90% at 50% 45%, rgba(0,0,0,0.85) 20%, rgba(0,0,0,0.22) 82%, transparent 100%)",
            pointerEvents: "none",
            zIndex: 0,
          }}
        />

        {/* Diagonal holographic glass sheen */}
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            top: -120,
            bottom: -120,
            left: `${sheenX}%`,
            width: 140,
            background:
              "linear-gradient(105deg, rgba(255,255,255,0) 0%, rgba(255,255,255,0.06) 50%, rgba(255,255,255,0) 100%)",
            transform: "skewX(-18deg)",
            pointerEvents: "none",
            zIndex: 0,
          }}
        />

        {/* Top glossy specular bevel */}
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            top: 0,
            left: "10%",
            right: "10%",
            height: 2,
            background: `linear-gradient(90deg, rgba(255,255,255,0) 0%, ${primary} 50%, rgba(255,255,255,0) 100%)`,
            opacity: 0.72 + flashClamped * 0.28,
            pointerEvents: "none",
            zIndex: 1,
          }}
        />

        {/* Four subtle glowing HUD corner bracket ticks inside holo frame */}
        {[
          { top: 14, left: 14, bt: true, bl: true },
          { top: 14, right: 14, bt: true, br: true },
          { bottom: 14, left: 14, bb: true, bl: true },
          { bottom: 14, right: 14, bb: true, br: true },
        ].map((c, ci) => (
          <span
            key={ci}
            aria-hidden="true"
            style={{
              position: "absolute",
              width: 16,
              height: 16,
              top: c.top,
              bottom: c.bottom,
              left: c.left,
              right: c.right,
              borderTop: c.bt ? `2.5px solid ${primary}` : "none",
              borderBottom: c.bb ? `2.5px solid ${primary}` : "none",
              borderLeft: c.bl ? `2.5px solid ${primary}` : "none",
              borderRight: c.br ? `2.5px solid ${primary}` : "none",
              opacity: 0.8 + flashClamped * 0.2,
              borderRadius: 3,
              pointerEvents: "none",
              zIndex: 3,
            }}
          />
        ))}

        {/* Frame flash wash on Frame 1 or micro-frame cuts */}
        {flashClamped > 0.02 && (
          <div
            aria-hidden="true"
            style={{
              position: "absolute",
              inset: 0,
              background: `radial-gradient(circle at 50% 35%, ${primary} 0%, transparent 72%)`,
              opacity: flashClamped * 0.22,
              pointerEvents: "none",
              zIndex: 1,
            }}
          />
        )}

        <div style={{ position: "relative", zIndex: 2 }}>{children}</div>
      </div>

      {/* Glossy vertical floor reflection sheen beneath floating holo panel */}
      {showReflection && (
        <div
          aria-hidden="true"
          style={{
            position: "relative",
            height: reflectionHeight,
            marginTop: 8,
            overflow: "hidden",
            pointerEvents: "none",
            opacity: 0.26,
            filter: "blur(7px)",
            maskImage:
              "linear-gradient(180deg, rgba(0,0,0,0.8) 0%, rgba(0,0,0,0) 100%)",
            WebkitMaskImage:
              "linear-gradient(180deg, rgba(0,0,0,0.8) 0%, rgba(0,0,0,0) 100%)",
          }}
        >
          <div
            style={{
              position: "absolute",
              top: 0,
              left: "6%",
              right: "6%",
              height: reflectionHeight,
              borderRadius: "28px 28px 0 0",
              background: `linear-gradient(180deg, ${glowCol} 0%, rgba(15, 23, 42, 0.08) 70%, transparent 100%)`,
            }}
          />
        </div>
      )}
    </div>
  );
};
