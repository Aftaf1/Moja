import React from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  spring,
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
import { AccentPalette, CameraMove, Storyboard, StoryboardBeat } from "./types";
import { pulsingAlpha, SPRING_SNAPPY } from "./utils/animation";

const getCameraTransform = (
  camera: CameraMove,
  progress: number,
  timeSec: number
): React.CSSProperties["transform"] => {
  const clamped = Math.max(0, Math.min(1, progress));
  const driftX = Math.sin(timeSec * 1.15) * 6;
  const driftY = Math.cos(timeSec * 0.9) * 5;
  if (camera === "zoom_in") {
    const s = interpolate(clamped, [0, 1], [0.97, 1.045]);
    return `translate(${driftX}px, ${driftY}px) scale(${s})`;
  }
  if (camera === "pull_back") {
    const s = interpolate(clamped, [0, 1], [1.055, 0.975]);
    return `translate(${driftX}px, ${driftY}px) scale(${s})`;
  }
  if (camera === "iso_pan") {
    const tx = interpolate(clamped, [0, 1], [-20, 20]) + driftX * 0.5;
    const ty = interpolate(clamped, [0, 1], [10, -10]) + driftY * 0.5;
    return `translate(${tx}px, ${ty}px) scale(1.02)`;
  }
  // tilt_parallax
  const rx = interpolate(clamped, [0, 1], [3.5, -2.5]);
  const ry = interpolate(clamped, [0, 1], [-3.5, 3.5]);
  return `perspective(1200px) translate(${driftX * 0.5}px, ${driftY * 0.5}px) rotateX(${rx}deg) rotateY(${ry}deg) scale(1.02)`;
};

const renderBeatModule = (
  beat: StoryboardBeat,
  palette: AccentPalette
): React.ReactNode => {
  const data = beat.data ?? {};
  if (beat.module === "browser_window") {
    return (
      <div style={{ position: "absolute", top: 235, left: 54, right: 54 }}>
        <BrowserWindowBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
          endSec={beat.endSec}
        />
      </div>
    );
  }
  if (beat.module === "terminal_diff") {
    return (
      <div style={{ position: "absolute", top: 245, left: 54, right: 54 }}>
        <TerminalDiffBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
        />
      </div>
    );
  }
  if (beat.module === "workflow_diagram") {
    return (
      <div style={{ position: "absolute", top: 250, left: 54, right: 54 }}>
        <WorkflowDiagramBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
          endSec={beat.endSec}
        />
      </div>
    );
  }
  if (beat.module === "comparison_cards") {
    return (
      <ComparisonStatCard
        comparison={data.comparison}
        metrics={data.metrics}
        startSec={beat.startSec - 0.08}
        endSec={beat.endSec + 0.45}
      />
    );
  }
  if (beat.module === "pillar_chart") {
    return (
      <PillarChartCard
        title={data.title}
        steps={data.steps}
        startSec={beat.startSec - 0.08}
        endSec={beat.endSec + 0.45}
      />
    );
  }
  if (beat.module === "phone_mockup") {
    return (
      <PhonePreviewCard
        lead={data.lead}
        relatedStories={data.relatedStories || []}
        startSec={beat.startSec - 0.08}
        endSec={beat.endSec + 0.45}
      />
    );
  }
  return null;
};

export const MainShort: React.FC<Storyboard> = (incomingProps) => {
  const sb: Storyboard =
    incomingProps?.beats && incomingProps.beats.length > 0
      ? incomingProps
      : DEFAULT_STORYBOARD;

  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  // Find active beat index (hold previous beat gently during short pauses)
  let activeIdx = 0;
  for (let i = 0; i < sb.beats.length; i++) {
    if (time >= sb.beats[i].startSec - 0.08) {
      activeIdx = i;
    }
  }
  const activeBeat: StoryboardBeat = sb.beats[activeIdx];
  const prevBeat: StoryboardBeat | null = activeIdx > 0 ? sb.beats[activeIdx - 1] : null;

  const beatEnterFrame = Math.max(0, (time - (activeBeat.startSec - 0.08)) * fps);
  const enterSpring = spring({
    frame: beatEnterFrame,
    fps,
    config: SPRING_SNAPPY,
  });

  // Brief outgoing whip-slide/scale-through overlap during beat transitions
  const transitionWindowFrames = 14;
  const showPrevBeat =
    prevBeat !== null &&
    beatEnterFrame < transitionWindowFrames &&
    time >= activeBeat.startSec - 0.08;
  const prevExitSpring = showPrevBeat
    ? spring({
        frame: beatEnterFrame,
        fps,
        config: SPRING_SNAPPY,
      })
    : 1;

  const beatDur = Math.max(0.5, activeBeat.endSec - activeBeat.startSec);
  const beatProgress = (time - activeBeat.startSec) / beatDur;
  const cameraTransform = getCameraTransform(activeBeat.camera, beatProgress, time);

  const beatInView =
    time >= activeBeat.startSec - 0.08 && time <= activeBeat.endSec + 0.55;
  const finalTailFade =
    activeIdx === sb.beats.length - 1
      ? interpolate(
          time,
          [activeBeat.endSec + 0.12, activeBeat.endSec + 0.5],
          [1, 0],
          { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
        )
      : 1;

  const liveAlpha = pulsingAlpha(frame, fps, 2.8);
  const sourceLabel = (sb.lead?.sourceName ?? "AI NEWS").toUpperCase();
  const categoryLabel = (sb.category ?? "daily").replace(/_/g, " ").toUpperCase();

  return (
    <AbsoluteFill style={{ backgroundColor: "#070b14", overflow: "hidden" }}>
      {/* Full-bleed atmospheric backdrop changing per story concept */}
      <BackdropStage concept={sb.concept} palette={sb.palette} />

      {/* Synced voiceover + subtle UI pop/whoosh/click SFX */}
      {sb.audioFile ? <Audio src={staticFile(sb.audioFile)} /> : null}

      {/* Borderless top-left live source attribution with pulsing dot */}
      <div
        style={{
          position: "absolute",
          top: 44,
          left: 56,
          right: 56,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          pointerEvents: "none",
          zIndex: 25,
          fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif",
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 10,
            padding: "8px 18px",
            borderRadius: 999,
            backgroundColor: "rgba(9, 14, 26, 0.52)",
            backdropFilter: "blur(14px)",
          }}
        >
          <span
            style={{
              width: 10,
              height: 10,
              borderRadius: 999,
              backgroundColor: sb.palette.primary,
              boxShadow: `0 0 14px ${sb.palette.primary}`,
              opacity: liveAlpha,
            }}
          />
          <span
            style={{
              color: "#f8fafc",
              fontSize: 18,
              fontWeight: 800,
              letterSpacing: 1.5,
            }}
          >
            {sourceLabel}
          </span>
        </div>

        <span
          style={{
            color: "rgba(226, 232, 240, 0.72)",
            fontSize: 16,
            fontWeight: 800,
            letterSpacing: 2.0,
          }}
        >
          {categoryLabel}
        </span>
      </div>

      {/* Outgoing beat whip-slide / scale-through exit */}
      {showPrevBeat && prevBeat && (
        <AbsoluteFill
          style={{
            transform: `translateY(${interpolate(prevExitSpring, [0, 1], [0, -110])}px) scale(${interpolate(
              prevExitSpring,
              [0, 1],
              [1, 0.9]
            )})`,
            transformOrigin: "50% 28%",
            opacity: interpolate(prevExitSpring, [0, 0.85, 1], [1, 0.25, 0]),
            filter: `blur(${interpolate(prevExitSpring, [0, 1], [0, 6])}px)`,
            pointerEvents: "none",
            zIndex: 8,
          }}
        >
          {renderBeatModule(prevBeat, sb.palette)}
        </AbsoluteFill>
      )}

      {/* Directed top visual stage with snappy spring entrance + continuous camera drift */}
      {beatInView && (
        <AbsoluteFill
          style={{
            transform: `translateY(${interpolate(enterSpring, [0, 1], [68, 0])}px) scale(${interpolate(
              enterSpring,
              [0, 1],
              [0.94, 1]
            )}) ${cameraTransform}`,
            transformOrigin: "50% 28%",
            opacity:
              interpolate(enterSpring, [0, 0.35, 1], [0, 1, 1]) * finalTailFade,
            pointerEvents: "none",
            zIndex: 10,
          }}
        >
          {renderBeatModule(activeBeat, sb.palette)}
        </AbsoluteFill>
      )}

      {/* Kinetic selection-box captions in the MIDDLE zone (visual -> caption -> host) */}
      <SelectionCaption captions={sb.captions} palette={sb.palette} />

      {/* Consistent expressive waist-up 2D illustrated human presenter */}
      <Presenter
        pose={activeBeat.pose}
        poseStartSec={activeBeat.startSec}
        palette={sb.palette}
        wordTimings={sb.wordTimings}
      />
    </AbsoluteFill>
  );
};
