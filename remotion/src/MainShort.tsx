import React from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { BackdropStage } from "./components/BackdropStage";
import { BrowserWindowBeat } from "./components/BrowserWindowBeat";
import { ComparisonStatCard } from "./components/ComparisonStatCard";
import { PhonePreviewCard } from "./components/PhonePreviewCard";
import { PillarChartCard } from "./components/PillarChartCard";
import { Presenter } from "./components/Presenter";
import { SelectionCaption } from "./components/SelectionCaption";
import { TerminalDiffBeat } from "./components/TerminalDiffBeat";
import { WorkflowDiagramBeat } from "./components/WorkflowDiagramBeat";
import { DEFAULT_STORYBOARD } from "./data/defaultStoryboard";
import { CameraMove, Storyboard, StoryboardBeat } from "./types";

const getCameraTransform = (
  camera: CameraMove,
  progress: number
): React.CSSProperties["transform"] => {
  const clamped = Math.max(0, Math.min(1, progress));
  if (camera === "zoom_in") {
    const s = interpolate(clamped, [0, 1], [0.97, 1.03]);
    return `scale(${s})`;
  }
  if (camera === "pull_back") {
    const s = interpolate(clamped, [0, 1], [1.04, 0.98]);
    return `scale(${s})`;
  }
  if (camera === "iso_pan") {
    const tx = interpolate(clamped, [0, 1], [-18, 18]);
    const ty = interpolate(clamped, [0, 1], [8, -8]);
    return `translate(${tx}px, ${ty}px) scale(1.01)`;
  }
  // tilt_parallax
  const rx = interpolate(clamped, [0, 1], [3, -2]);
  const ry = interpolate(clamped, [0, 1], [-3, 3]);
  return `perspective(1200px) rotateX(${rx}deg) rotateY(${ry}deg) scale(1.01)`;
};

export const MainShort: React.FC<Storyboard> = (incomingProps) => {
  const sb: Storyboard =
    incomingProps?.beats && incomingProps.beats.length > 0
      ? incomingProps
      : DEFAULT_STORYBOARD;

  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  // Find active beat (hold previous beat gently during short breathing pauses)
  let activeBeat: StoryboardBeat = sb.beats[0];
  for (const b of sb.beats) {
    if (time >= b.startSec - 0.1) {
      activeBeat = b;
    }
  }

  const beatDur = Math.max(0.5, activeBeat.endSec - activeBeat.startSec);
  const beatProgress = (time - activeBeat.startSec) / beatDur;
  const cameraTransform = getCameraTransform(activeBeat.camera, beatProgress);

  const beatInView =
    time >= activeBeat.startSec - 0.08 && time <= activeBeat.endSec + 0.45;
  const fadeOut = interpolate(
    time,
    [activeBeat.endSec + 0.05, activeBeat.endSec + 0.42],
    [1, 0],
    { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
  );

  return (
    <AbsoluteFill style={{ backgroundColor: "#070b14", overflow: "hidden" }}>
      {/* Story-driven unique visual backdrop concept */}
      <BackdropStage concept={sb.concept} palette={sb.palette} />

      {/* Synced voiceover + subtle UI pop/whoosh/click SFX */}
      {sb.audioFile ? <Audio src={staticFile(sb.audioFile)} /> : null}

      {/* Top Kinetic Captions synced to WordBoundary timestamps */}
      <SelectionCaption captions={sb.captions} palette={sb.palette} />

      {/* Subtle concept/source status pill above presenter safe zone */}
      <div
        style={{
          position: "absolute",
          top: 26,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "center",
          pointerEvents: "none",
        }}
      >
        <span
          style={{
            backgroundColor: "rgba(15, 23, 42, 0.72)",
            border: `1.5px solid ${sb.palette.border}`,
            color: sb.palette.primary,
            fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
            fontSize: 17,
            fontWeight: 800,
            letterSpacing: 1.6,
            padding: "5px 16px",
            borderRadius: 999,
          }}
        >
          {(sb.lead?.sourceName ?? "AI NEWS").toUpperCase()} • {(sb.category ?? "daily").replace("_", " ").toUpperCase()}
        </span>
      </div>

      {/* Directed top-55% scene module with per-beat camera motion */}
      {beatInView && (
        <AbsoluteFill
          style={{
            transform: cameraTransform,
            transformOrigin: "50% 34%",
            opacity: fadeOut,
            pointerEvents: "none",
          }}
        >
          {activeBeat.module === "browser_window" && (
            <div style={{ position: "absolute", top: 340, left: 56, right: 56 }}>
              <BrowserWindowBeat
                data={activeBeat.data as any}
                palette={sb.palette}
                startSec={activeBeat.startSec}
                endSec={activeBeat.endSec}
              />
            </div>
          )}

          {activeBeat.module === "terminal_diff" && (
            <div style={{ position: "absolute", top: 345, left: 56, right: 56 }}>
              <TerminalDiffBeat
                data={activeBeat.data as any}
                palette={sb.palette}
                startSec={activeBeat.startSec}
              />
            </div>
          )}

          {activeBeat.module === "workflow_diagram" && (
            <div style={{ position: "absolute", top: 350, left: 56, right: 56 }}>
              <WorkflowDiagramBeat
                data={activeBeat.data as any}
                palette={sb.palette}
                startSec={activeBeat.startSec}
                endSec={activeBeat.endSec}
              />
            </div>
          )}

          {activeBeat.module === "comparison_cards" && (
            <ComparisonStatCard
              comparison={activeBeat.data.comparison}
              metrics={activeBeat.data.metrics}
              startSec={activeBeat.startSec - 0.08}
              endSec={activeBeat.endSec + 0.45}
            />
          )}

          {activeBeat.module === "pillar_chart" && (
            <PillarChartCard
              steps={activeBeat.data.steps}
              startSec={activeBeat.startSec - 0.08}
              endSec={activeBeat.endSec + 0.45}
            />
          )}

          {activeBeat.module === "phone_mockup" && (
            <PhonePreviewCard
              lead={activeBeat.data.lead}
              relatedStories={activeBeat.data.relatedStories || []}
              startSec={activeBeat.startSec - 0.08}
              endSec={activeBeat.endSec + 0.45}
            />
          )}
        </AbsoluteFill>
      )}

      {/* Consistent waist-up 2D illustrated human presenter with lip-sync & poses */}
      <Presenter
        pose={activeBeat.pose}
        poseStartSec={activeBeat.startSec}
        palette={sb.palette}
        wordTimings={sb.wordTimings}
      />
    </AbsoluteFill>
  );
};
