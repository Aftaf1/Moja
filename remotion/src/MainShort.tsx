import React from "react";
import {
  AbsoluteFill,
  OffthreadVideo,
  spring,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";

// Edit these timestamps (in seconds) or drive them from a JSON later
const CARDS = [
  { start: 0.5, end: 4.5, title: "01. THE HOOK", value: "DATA SPEAKS" },
  { start: 4.6, end: 9.5, title: "02. THE PROOF", value: "+84% GROWTH" },
];

const CAPTIONS = [
  { start: 0.0, end: 1.8, text: "A major new study proves", highlight: "proves" },
  { start: 1.8, end: 3.8, text: "that what schools actually", highlight: "actually" },
  { start: 3.8, end: 6.2, text: "do across the board matters", highlight: "matters" },
  { start: 6.2, end: 9.0, text: "the proof is in the data", highlight: "data" },
];

export const MainShort: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  // Subtle Ken Burns zoom on the background host video
  const bgScale = interpolate(frame, [0, 30 * 15], [1, 1.06], {
    extrapolateRight: "clamp",
  });

  // Animated chart line progress (draws from 0 to 1 between 4.6s and 8s)
  const chartProgress = interpolate(time, [4.6, 8.0], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  const activeCaption = CAPTIONS.find((c) => time >= c.start && time < c.end);

  return (
    <AbsoluteFill style={{ backgroundColor: "#000", overflow: "hidden" }}>
      {/* Background Video */}
      <AbsoluteFill style={{ transform: `scale(${bgScale})` }}>
        <OffthreadVideo
          src={staticFile("stage_output.mp4")}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>

      {/* Dark subtle gradient at top & bottom for readability */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(0,0,0,0.65) 0%, rgba(0,0,0,0) 35%, rgba(0,0,0,0.75) 100%)",
        }}
      />

      {/* Spring-Animated Glassmorphism Cards (Top) */}
      <div
        style={{
          position: "absolute",
          top: 110,
          left: 60,
          right: 60,
          display: "flex",
          flexDirection: "column",
          gap: 24,
        }}
      >
        {CARDS.map((card, i) => {
          const isVisible = time >= card.start && time <= card.end + 0.5;
          if (!isVisible) return null;

          const enter = spring({
            frame: frame - card.start * fps,
            fps,
            config: { damping: 14, stiffness: 120 },
          });

          const translateY = interpolate(enter, [0, 1], [-80, 0]);
          const opacity = interpolate(enter, [0, 1], [0, 1]);

          return (
            <div
              key={i}
              style={{
                transform: `translateY(${translateY}px)`,
                opacity,
                background: "rgba(18, 18, 24, 0.72)",
                backdropFilter: "blur(18px)",
                border: "2px solid rgba(250, 204, 21, 0.65)",
                borderRadius: 28,
                padding: "28px 36px",
                boxShadow: "0 20px 50px rgba(0, 0, 0, 0.5)",
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
              }}
            >
              <div>
                <div
                  style={{
                    color: "#facc15",
                    fontSize: 28,
                    fontWeight: 800,
                    letterSpacing: 2,
                    fontFamily: "Inter, sans-serif",
                  }}
                >
                  {card.title}
                </div>
                <div
                  style={{
                    color: "#ffffff",
                    fontSize: 48,
                    fontWeight: 900,
                    marginTop: 6,
                    fontFamily: "Inter, sans-serif",
                  }}
                >
                  {card.value}
                </div>
              </div>

              {/* Animated SVG Line Chart on Card 2 */}
              {i === 1 && (
                <svg width="180" height="80" viewBox="0 0 180 80">
                  <path
                    d="M 5 70 Q 45 60, 75 40 T 135 20 T 175 8"
                    fill="none"
                    stroke="#facc15"
                    strokeWidth="6"
                    strokeLinecap="round"
                    strokeDasharray="240"
                    strokeDashoffset={240 * (1 - chartProgress)}
                    style={{
                      filter: "drop-shadow(0px 0px 8px rgba(250,204,21,0.8))",
                    }}
                  />
                </svg>
              )}
            </div>
          );
        })}
      </div>

      {/* Kinetic Yellow Captions (Bottom) */}
      {activeCaption && (
        <div
          style={{
            position: "absolute",
            bottom: 280,
            left: 60,
            right: 60,
            textAlign: "center",
          }}
        >
          <div
            style={{
              display: "inline-flex",
              flexWrap: "wrap",
              justifyContent: "center",
              gap: "14px",
              fontSize: 64,
              fontWeight: 900,
              textTransform: "uppercase",
              fontFamily: "Inter, sans-serif",
              textShadow: "0 6px 24px rgba(0,0,0,0.9)",
              lineHeight: 1.15,
            }}
          >
            {activeCaption.text.split(" ").map((word, idx) => {
              const isHighlight =
                word.toLowerCase().replace(/[^a-z0-9]/g, "") ===
                activeCaption.highlight.toLowerCase();

              const pop = spring({
                frame: frame - activeCaption.start * fps,
                fps,
                config: { damping: 12, stiffness: 180 },
              });

              return (
                <span
                  key={idx}
                  style={{
                    color: isHighlight ? "#facc15" : "#ffffff",
                    transform: isHighlight
                      ? `scale(${interpolate(pop, [0, 1], [0.85, 1.12])})`
                      : "scale(1)",
                    display: "inline-block",
                  }}
                >
                  {word}
                </span>
              );
            })}
          </div>
        </div>
      )}
    </AbsoluteFill>
  );
};
