import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";

export interface EvolvedTemplateProps {
  accentPrimary?: string;
  accentSecondary?: string;
  title?: string;
  items?: string[];
  metrics?: Array<{ label: string; value: string }>;
  glowIntensity?: number;
}

export const EvolvedBlueprintWorkflowCard: React.FC<EvolvedTemplateProps> = ({
  accentPrimary = "#FF3B30",
  accentSecondary = "#00F2FE",
  title = "7-Step AI Video Blueprint",
  items = [
    "Prompt Engineering & Intent Parsing",
    "Cinematic Scene Composition",
    "Multi-Modal Asset Generation",
    "High-Speed Neural Upscaling"
  ],
  metrics = [
    { label: "Render Speed", value: "10x" },
    { label: "Time to Master", value: "<60s" }
  ],
  glowIntensity = 1
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const cardSpring = spring({
    frame,
    fps,
    config: { damping: 14, stiffness: 100 }
  });

  const cardScale = interpolate(cardSpring, [0, 1], [0.92, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp"
  });

  const cardOpacity = interpolate(cardSpring, [0, 1], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp"
  });

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#08080A",
        fontFamily: "system-ui, -apple-system, sans-serif",
        display: "flex",
        alignItems: "center",
        justifyContent: "center",
        padding: "60px"
      }}
    >
      {/* Blueprint Grid Background Pattern */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          backgroundImage:
            "linear-gradient(to right, #ffffff08 1px, transparent 1px), linear-gradient(to bottom, #ffffff08 1px, transparent 1px)",
          backgroundSize: "40px 40px",
          opacity: 0.6
        }}
      />

      {/* Main Editorial Card Container */}
      <div
        style={{
          width: "100%",
          maxWidth: "960px",
          backgroundColor: "#121216",
          borderRadius: "24px",
          border: `1px solid ${accentPrimary}40`,
          boxShadow: `0 20px 50px rgba(0,0,0,0.8), 0 0 ${40 * glowIntensity}px ${accentPrimary}15`,
          padding: "48px",
          transform: `scale(${cardScale})`,
          opacity: cardOpacity,
          display: "flex",
          flexDirection: "column",
          gap: "36px",
          position: "relative",
          overflow: "hidden"
        }}
      >
        {/* Top Header & Metrics Banner */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "flex-start",
            borderBottom: "1px solid #ffffff15",
            paddingBottom: "24px"
          }}
        >
          <div style={{ display: "flex", flexDirection: "column", gap: "8px" }}>
            <div
              style={{
                fontSize: "14px",
                textTransform: "uppercase",
                letterSpacing: "2px",
                color: accentSecondary,
                fontWeight: 700
              }}
            >
              Workflow Pipeline 2026.12
            </div>
            <h1
              style={{
                fontSize: "42px",
                fontWeight: 900,
                color: "#FFFFFF",
                margin: 0,
                letterSpacing: "-1px"
              }}
            >
              {title}
            </h1>
          </div>

          {/* Metrics Pills */}
          <div style={{ display: "flex", gap: "16px" }}>
            {metrics.map((metric, idx) => {
              const metricDelay = 10 + idx * 5;
              const mSpring = spring({
                frame: frame - metricDelay,
                fps,
                config: { damping: 12 }
              });
              const mTranslate = interpolate(mSpring, [0, 1], [20, 0], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp"
              });
              const mOpacity = interpolate(mSpring, [0, 1], [0, 1], {
                extrapolateLeft: "clamp",
                extrapolateRight: "clamp"
              });

              return (
                <div
                  key={idx}
                  style={{
                    backgroundColor: "#1a1a22",
                    borderRadius: "16px",
                    padding: "14px 20px",
                    border: "1px solid #ffffff10",
                    display: "flex",
                    flexDirection: "column",
                    alignItems: "flex-end",
                    transform: `translateY(${mTranslate}px)`,
                    opacity: mOpacity
                  }}
                >
                  <span style={{ fontSize: "12px", color: "#8e8e99", fontWeight: 600 }}>
                    {metric.label}
                  </span>
                  <span
                    style={{
                      fontSize: "24px",
                      fontWeight: 800,
                      color: accentPrimary,
                      letterSpacing: "-0.5px"
                    }}
                  >
                    {metric.value}
                  </span>
                </div>
              );
            })}
          </div>
        </div>

        {/* Step-by-Step Node Expansion Grid */}
        <div
          style={{
            display: "grid",
            gridTemplateColumns: "repeat(2, 1fr)",
            gap: "20px"
          }}
        >
          {items.map((item, idx) => {
            const itemDelay = 15 + idx * 6;
            const itemSpring = spring({
              frame: frame - itemDelay,
              fps,
              config: { damping: 15, stiffness: 120 }
            });

            const itemScale = interpolate(itemSpring, [0, 1], [0.9, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp"
            });
            const itemOpacity = interpolate(itemSpring, [0, 1], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp"
            });

            return (
              <div
                key={idx}
                style={{
                  backgroundColor: "#181820",
                  borderRadius: "16px",
                  padding: "24px",
                  border: "1px solid #ffffff0a",
                  display: "flex",
                  alignItems: "center",
                  gap: "20px",
                  transform: `scale(${itemScale})`,
                  opacity: itemOpacity,
                  position: "relative",
                  overflow: "hidden"
                }}
              >
                {/* Step Number Badge */}
                <div
                  style={{
                    width: "44px",
                    height: "44px",
                    borderRadius: "12px",
                    backgroundColor: idx === 0 ? accentPrimary : "#22222c",
                    color: idx === 0 ? "#FFFFFF" : accentSecondary,
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "center",
                    fontWeight: 800,
                    fontSize: "18px",
                    flexShrink: 0,
                    boxShadow: idx === 0 ? `0 0 20px ${accentPrimary}60` : "none"
                  }}
                >
                  0{idx + 1}
                </div>

                {/* Step Description */}
                <div
                  style={{
                    fontSize: "18px",
                    fontWeight: 600,
                    color: "#E0E0E6",
                    lineHeight: 1.4
                  }}
                >
                  {item}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export default EvolvedBlueprintWorkflowCard;
