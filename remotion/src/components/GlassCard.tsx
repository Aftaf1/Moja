import React from "react";

interface GlassCardProps {
  children: React.ReactNode;
  style?: React.CSSProperties;
  accentColor?: string;
  showReflection?: boolean;
  reflectionHeight?: number;
}

/**
 * Borderless elevated frosted glass surface — removes repeating thin neon
 * box frames so each beat blends naturally into the full-bleed backdrop.
 */
export const GlassCard: React.FC<GlassCardProps> = ({
  children,
  style,
  accentColor = "rgba(96, 165, 250, 0.35)",
  showReflection = true,
  reflectionHeight = 76,
}) => {
  return (
    <div style={{ position: "relative", width: "100%" }}>
      {/* Soft diffused accent backlight behind the floating surface */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          inset: "10% 6% -6% 6%",
          borderRadius: 48,
          background: accentColor,
          opacity: 0.24,
          filter: "blur(58px)",
          pointerEvents: "none",
          zIndex: 0,
        }}
      />

      {/* Borderless elevated frosted dark surface */}
      <div
        style={{
          position: "relative",
          zIndex: 2,
          background:
            "linear-gradient(162deg, rgba(22, 31, 52, 0.82) 0%, rgba(10, 15, 28, 0.74) 100%)",
          backdropFilter: "blur(26px)",
          WebkitBackdropFilter: "blur(26px)",
          border: "1px solid rgba(255, 255, 255, 0.09)",
          borderRadius: 38,
          padding: "44px 44px",
          boxShadow:
            "0 36px 84px rgba(2, 6, 18, 0.72), inset 0 1px 0 rgba(255, 255, 255, 0.14)",
          overflow: "hidden",
          ...style,
        }}
      >
        {/* Subtle top glossy specular line (no full box outline) */}
        <div
          style={{
            position: "absolute",
            top: 0,
            left: "12%",
            right: "12%",
            height: 1.5,
            background:
              "linear-gradient(90deg, rgba(255,255,255,0) 0%, rgba(255,255,255,0.42) 50%, rgba(255,255,255,0) 100%)",
            pointerEvents: "none",
          }}
        />
        {children}
      </div>

      {/* Glossy vertical floor reflection sheen directly beneath */}
      {showReflection && (
        <div
          aria-hidden="true"
          style={{
            position: "relative",
            height: reflectionHeight,
            marginTop: 8,
            overflow: "hidden",
            pointerEvents: "none",
            opacity: 0.28,
            filter: "blur(6px)",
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
              background: `linear-gradient(180deg, ${accentColor} 0%, rgba(15, 23, 42, 0.08) 70%, transparent 100%)`,
            }}
          />
        </div>
      )}
    </div>
  );
};
