import React from "react";
import { PALETTE } from "../types";

interface GlassCardProps {
  children: React.ReactNode;
  style?: React.CSSProperties;
  accentColor?: string;
  showReflection?: boolean;
  reflectionHeight?: number;
}

export const GlassCard: React.FC<GlassCardProps> = ({
  children,
  style,
  accentColor = PALETTE.blueBorder,
  showReflection = true,
  reflectionHeight = 84,
}) => {
  return (
    <div style={{ position: "relative", width: "100%" }}>
      {/* Main dark glassmorphism card */}
      <div
        style={{
          position: "relative",
          zIndex: 2,
          background:
            "linear-gradient(155deg, rgba(16, 24, 42, 0.84) 0%, rgba(9, 14, 26, 0.82) 100%)",
          backdropFilter: "blur(22px)",
          WebkitBackdropFilter: "blur(22px)",
          border: `2px solid ${accentColor}`,
          borderRadius: 30,
          padding: "30px 34px",
          boxShadow:
            "0 24px 60px rgba(2, 6, 20, 0.65), inset 0 1px 0 rgba(255,255,255,0.14)",
          overflow: "hidden",
          ...style,
        }}
      >
        {/* Subtle top glossy sheen */}
        <div
          style={{
            position: "absolute",
            top: 0,
            left: 0,
            right: 0,
            height: 2,
            background:
              "linear-gradient(90deg, rgba(255,255,255,0) 0%, rgba(148,163,184,0.55) 50%, rgba(255,255,255,0) 100%)",
            pointerEvents: "none",
          }}
        />
        {children}
      </div>

      {/* Glossy vertical floor-reflection feel underneath the card */}
      {showReflection && (
        <div
          aria-hidden="true"
          style={{
            position: "relative",
            height: reflectionHeight,
            marginTop: 6,
            overflow: "hidden",
            pointerEvents: "none",
            opacity: 0.24,
            filter: "blur(1.5px)",
            maskImage:
              "linear-gradient(180deg, rgba(0,0,0,0.85) 0%, rgba(0,0,0,0) 100%)",
            WebkitMaskImage:
              "linear-gradient(180deg, rgba(0,0,0,0.85) 0%, rgba(0,0,0,0) 100%)",
          }}
        >
          <div
            style={{
              position: "absolute",
              top: 0,
              left: 0,
              right: 0,
              borderRadius: "30px 30px 0 0",
              borderTop: `2px solid ${accentColor}`,
              borderLeft: `2px solid ${accentColor}`,
              borderRight: `2px solid ${accentColor}`,
              background:
                "linear-gradient(180deg, rgba(59, 130, 246, 0.30) 0%, rgba(15, 23, 42, 0.14) 55%, rgba(7, 12, 23, 0) 100%)",
              height: reflectionHeight,
              boxShadow: "inset 0 6px 26px rgba(59, 130, 246, 0.25)",
            }}
          />
        </div>
      )}
    </div>
  );
};
