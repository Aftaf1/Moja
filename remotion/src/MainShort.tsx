import React from "react";
import {
  AbsoluteFill,
  Loop,
  OffthreadVideo,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { ComparisonStatCard } from "./components/ComparisonStatCard";
import { PhonePreviewCard } from "./components/PhonePreviewCard";
import { PillarChartCard } from "./components/PillarChartCard";
import { SelectionCaption } from "./components/SelectionCaption";
import { DEFAULT_NEWS_DATA } from "./data/defaultNews";
import { NewsData, PALETTE } from "./types";

export const MainShort: React.FC<NewsData> = (incomingProps) => {
  const data: NewsData = incomingProps?.lead ? incomingProps : DEFAULT_NEWS_DATA;
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const totalSec = durationInFrames / fps;
  const time = frame / fps;

  const loopSeconds = data.video.stageLoopSeconds || 12;
  const stageLoopFrames = Math.max(1, Math.round(loopSeconds * fps));

  // Subtle slow zoom drift across the full Short
  const bgScale = interpolate(frame, [0, durationInFrames], [1.0, 1.05], {
    extrapolateRight: "clamp",
  });

  // Relaxed card windows scaled cleanly to total composition length
  const phoneStart = 0.4;
  const phoneEnd = Math.min(totalSec * 0.34, 8.9);

  const compStart = phoneEnd + 0.45;
  const compEnd = Math.min(totalSec * 0.56, 14.2);

  const pillarStart = compEnd + 0.45;
  const pillarEnd = Math.min(totalSec * 0.87, totalSec - 3.0);

  const outroStart = pillarEnd + 0.35;
  const outroEnter = spring({
    frame: Math.max(0, frame - outroStart * fps),
    fps,
    config: { damping: 14, stiffness: 115 },
  });

  return (
    <AbsoluteFill style={{ backgroundColor: "#070c17", overflow: "hidden" }}>
      {/* Seamlessly looped 12s Blender 3D cityscape stage */}
      <AbsoluteFill style={{ transform: `scale(${bgScale})` }}>
        <Loop durationInFrames={stageLoopFrames}>
          <OffthreadVideo
            src={staticFile("stage_output.mp4")}
            style={{ width: "100%", height: "100%", objectFit: "cover" }}
            muted
          />
        </Loop>
      </AbsoluteFill>

      {/* Atmospheric blue-slate gradient for top caption & card contrast */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(180deg, rgba(7, 12, 23, 0.78) 0%, rgba(12, 22, 42, 0.38) 38%, rgba(7, 12, 23, 0.08) 65%, rgba(7, 12, 23, 0.55) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* Top Kinetic Captions with Blue Selection-Box Highlight */}
      <SelectionCaption captions={data.lead.captions} />

      {/* Card (c): Phone Mockup / Article Preview + Tilted Side Cards + Pills */}
      <PhonePreviewCard
        lead={data.lead}
        relatedStories={data.relatedStories}
        startSec={phoneStart}
        endSec={phoneEnd}
      />

      {/* Card (a): Comparison / Stat Glassmorphism Card with Floor Reflection */}
      <ComparisonStatCard
        comparison={data.lead.comparison}
        metrics={data.lead.metrics}
        startSec={compStart}
        endSec={compEnd}
      />

      {/* Card (b): Animated 4-Step Pillar Chart (1, 2, 3, 4) */}
      <PillarChartCard
        steps={data.lead.steps}
        startSec={pillarStart}
        endSec={pillarEnd}
      />

      {/* Clean outro source attribution pill above the presenter */}
      {time >= outroStart && (
        <div
          style={{
            position: "absolute",
            top: 390,
            left: 80,
            right: 80,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            gap: 16,
            opacity: outroEnter,
            transform: `translateY(${interpolate(outroEnter, [0, 1], [28, 0])}px)`,
            fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
          }}
        >
          <span
            style={{
              backgroundColor: PALETTE.blueSoft,
              border: `2px solid ${PALETTE.blueBorder}`,
              color: "#bfdbfe",
              fontSize: 24,
              fontWeight: 900,
              letterSpacing: 1.5,
              padding: "10px 26px",
              borderRadius: 999,
              boxShadow: "0 0 30px rgba(59,130,246,0.45)",
            }}
          >
            {data.lead.sourceName.toUpperCase()}
          </span>
          <span
            style={{
              color: PALETTE.textWhite,
              fontSize: 36,
              fontWeight: 900,
              textAlign: "center",
              lineHeight: 1.25,
              textShadow: "0 8px 26px rgba(4,9,20,0.92)",
            }}
          >
            {data.lead.sourceDomain}
          </span>
        </div>
      )}
    </AbsoluteFill>
  );
};
