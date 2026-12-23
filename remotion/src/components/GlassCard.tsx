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
 * Story-tinted Glass Container used selectively by browser/editor windows
 * (no hardcoded green or uniform HUD rectangle on every beat!).
 */
export const GlassCard: React.FC<GlassCardProps> = ({
  children,
  style,
  accentColor = "rgba(96, 165, 250, 0.45)",
  palette,
  flash = 0,
  tiltStrength = 0.85,
  showReflection = false,
  reflectionHeight = 48,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / Math.max(1, fps);

  const primary = palette?.primary ?? "#60a5fa";
  const borderCol = palette?.border ?? "rgba(147, 197, 253, 0.65)";
  const glowCol = palette?.glow ?? accentColor;
  const bgMid = palette?.bgMid ?? "rgba(15, 23, 42, 0.82)";
  const bgBot = palette?.bgBot ?? "rgba(6, 10, 22, 0.88)";
  const flashClamped = Math.max(0, Math.min(1, flash));

  const rotY = Math.sin(t * 0.9) * 1.8 * tiltStrength;
  const rotX = Math.cos(t * 0.72) * 1.1 * tiltStrength;
  const sheenX = ((t * 42) % 160) - 30;

  return (
    <div
      style={{
        position: "relative",
        width: "100%",
        transform: `perspective(1400px) rotateX(${rotX.toFixed(2)}deg) rotateY(${rotY.toFixed(2)}deg)`,
        transformStyle: "preserve-3d",
      }}
    >
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          inset: "10% 5% -6% 5%",
          borderRadius: 42,
          background: glowCol,
          opacity: 0.22 + flashClamped * 0.26,
          filter: "blur(52px)",
          pointerEvents: "none",
          zIndex: 0,
        }}
      />

      <div
        style={{
          position: "relative",
          zIndex: 2,
          background: `linear-gradient(155deg, ${bgMid}e0 0%, ${bgBot}eb 100%)`,
          backdropFilter: "blur(24px)",
          WebkitBackdropFilter: "blur(24px)",
          border: `1.5px solid ${borderCol}`,
          borderRadius: 30,
          padding: "34px 36px",
          boxShadow: `0 32px 76px rgba(0, 0, 0, 0.62), 0 0 ${Math.round(
            24 + flashClamped * 28
          )}px ${glowCol}, inset 0 1px 0 rgba(255, 255, 255, 0.22)`,
          overflow: "hidden",
          ...style,
        }}
      >
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            top: -120,
            bottom: -120,
            left: `${sheenX}%`,
            width: 130,
            background:
              "linear-gradient(105deg, rgba(255,255,255,0) 0%, rgba(255,255,255,0.06) 50%, rgba(255,255,255,0) 100%)",
            transform: "skewX(-18deg)",
            pointerEvents: "none",
            zIndex: 0,
          }}
        />
        <div
          aria-hidden="true"
          style={{
            position: "absolute",
            top: 0,
            left: "8%",
            right: "8%",
            height: 2.5,
            background: `linear-gradient(90deg, transparent 0%, ${primary} 50%, transparent 100%)`,
            opacity: 0.78 + flashClamped * 0.22,
            pointerEvents: "none",
            zIndex: 1,
          }}
        />
        {flashClamped > 0.02 && (
          <div
            aria-hidden="true"
            style={{
              position: "absolute",
              inset: 0,
              background: `radial-gradient(circle at 50% 35%, ${primary} 0%, transparent 72%)`,
              opacity: flashClamped * 0.2,
              pointerEvents: "none",
              zIndex: 1,
            }}
          />
        )}
        <div style={{ position: "relative", zIndex: 2 }}>{children}</div>
      </div>

      {showReflection && (
        <div
          aria-hidden="true"
          style={{
            position: "relative",
            height: reflectionHeight,
            marginTop: 6,
            background: `linear-gradient(180deg, ${primary}28 0%, transparent 100%)`,
            filter: "blur(18px)",
            pointerEvents: "none",
          }}
        />
      )}
    </div>
  );
};
