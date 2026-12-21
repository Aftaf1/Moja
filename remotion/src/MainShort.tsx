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
import { ClosingQuestionBeat } from "./components/ClosingQuestionBeat";
import { ComparisonStatCard } from "./components/ComparisonStatCard";
import { KineticHeadlineBeat } from "./components/KineticHeadlineBeat";
import { PhonePreviewCard } from "./components/PhonePreviewCard";
import { PillarChartCard } from "./components/PillarChartCard";
import { Presenter } from "./components/Presenter";
import { QuoteDebateBeat } from "./components/QuoteDebateBeat";
import { SelectionCaption } from "./components/SelectionCaption";
import { TerminalDiffBeat } from "./components/TerminalDiffBeat";
import { TimelineScrubberBeat } from "./components/TimelineScrubberBeat";
import { WorkflowDiagramBeat } from "./components/WorkflowDiagramBeat";
import { DEFAULT_STORYBOARD } from "./data/defaultStoryboard";
import {
  AccentPalette,
  CameraMove,
  Storyboard,
  StoryboardBeat,
  TransitionStyle,
  WordTiming,
} from "./types";
import {
  getWordEmphasisPulse,
  pulsingAlpha,
  SPRING_SNAPPY,
} from "./utils/animation";

const getCameraTransform = (
  camera: CameraMove,
  progress: number,
  timeSec: number
): string => {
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
    const tx = interpolate(clamped, [0, 1], [-18, 18]) + driftX * 0.5;
    const ty = interpolate(clamped, [0, 1], [9, -9]) + driftY * 0.5;
    return `translate(${tx}px, ${ty}px) scale(1.02)`;
  }
  const rx = interpolate(clamped, [0, 1], [3.2, -2.4]);
  const ry = interpolate(clamped, [0, 1], [-3.2, 3.2]);
  return `perspective(1200px) translate(${driftX * 0.5}px, ${driftY * 0.5}px) rotateX(${rx}deg) rotateY(${ry}deg) scale(1.02)`;
};

const getEnterTransform = (
  style: TransitionStyle,
  p: number
): { transform: string; blur: number; opacity: number } => {
  if (style === "scale_through") {
    return {
      transform: `scale(${interpolate(p, [0, 1], [0.84, 1])})`,
      blur: interpolate(p, [0, 0.7, 1], [5, 1, 0]),
      opacity: interpolate(p, [0, 0.3, 1], [0, 1, 1]),
    };
  }
  if (style === "blur_swap") {
    return {
      transform: `translateY(${interpolate(p, [0, 1], [24, 0])}px) scale(${interpolate(p, [0, 1], [0.96, 1])})`,
      blur: interpolate(p, [0, 0.8, 1], [10, 1.5, 0]),
      opacity: interpolate(p, [0, 0.4, 1], [0, 1, 1]),
    };
  }
  // whip_slide
  return {
    transform: `translateX(${interpolate(p, [0, 1], [96, 0])}px) scale(${interpolate(p, [0, 1], [0.96, 1])})`,
    blur: interpolate(p, [0, 0.65, 1], [4, 0.5, 0]),
    opacity: interpolate(p, [0, 0.25, 1], [0, 1, 1]),
  };
};

const getExitTransform = (
  style: TransitionStyle,
  p: number
): { transform: string; blur: number; opacity: number } => {
  if (style === "scale_through") {
    return {
      transform: `scale(${interpolate(p, [0, 1], [1, 1.14])})`,
      blur: interpolate(p, [0, 1], [0, 8]),
      opacity: interpolate(p, [0, 0.75, 1], [1, 0.2, 0]),
    };
  }
  if (style === "blur_swap") {
    return {
      transform: `scale(${interpolate(p, [0, 1], [1, 0.94])})`,
      blur: interpolate(p, [0, 1], [0, 12]),
      opacity: interpolate(p, [0, 0.75, 1], [1, 0.15, 0]),
    };
  }
  // whip_slide
  return {
    transform: `translateX(${interpolate(p, [0, 1], [0, -110])}px) scale(${interpolate(p, [0, 1], [1, 0.92])})`,
    blur: interpolate(p, [0, 1], [0, 6]),
    opacity: interpolate(p, [0, 0.8, 1], [1, 0.2, 0]),
  };
};

const renderBeatModule = (
  beat: StoryboardBeat,
  palette: AccentPalette,
  wordTimings: WordTiming[] | undefined
): React.ReactNode => {
  const data = beat.data ?? {};
  if (beat.module === "kinetic_headline") {
    return (
      <div style={{ position: "absolute", top: 270, left: 44, right: 44 }}>
        <KineticHeadlineBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
          wordTimings={wordTimings}
        />
      </div>
    );
  }
  if (beat.module === "browser_window") {
    return (
      <div style={{ position: "absolute", top: 205, left: 44, right: 44 }}>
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
      <div style={{ position: "absolute", top: 225, left: 44, right: 44 }}>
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
      <div style={{ position: "absolute", top: 215, left: 44, right: 44 }}>
        <WorkflowDiagramBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
          endSec={beat.endSec}
        />
      </div>
    );
  }
  if (beat.module === "timeline_scrubber") {
    return (
      <div style={{ position: "absolute", top: 158, left: 44, right: 44 }}>
        <TimelineScrubberBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
          endSec={beat.endSec}
        />
      </div>
    );
  }
  if (beat.module === "quote_debate") {
    return (
      <div style={{ position: "absolute", top: 215, left: 44, right: 44 }}>
        <QuoteDebateBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
          wordTimings={wordTimings}
        />
      </div>
    );
  }
  if (beat.module === "comparison_cards") {
    return (
      <ComparisonStatCard
        comparison={data.comparison}
        metrics={data.metrics}
        palette={palette}
        centerLabel={data.centerLabel}
        startSec={beat.startSec - 0.06}
        endSec={beat.endSec + 0.45}
      />
    );
  }
  if (beat.module === "closing_split") {
    return (
      <div style={{ position: "absolute", top: 205, left: 44, right: 44 }}>
        <ClosingQuestionBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
          wordTimings={wordTimings}
        />
      </div>
    );
  }
  if (beat.module === "pillar_chart") {
    return (
      <PillarChartCard
        title={data.title}
        steps={data.steps}
        startSec={beat.startSec - 0.06}
        endSec={beat.endSec + 0.45}
      />
    );
  }
  if (beat.module === "phone_mockup") {
    return (
      <PhonePreviewCard
        lead={data.lead}
        relatedStories={data.relatedStories || []}
        startSec={beat.startSec - 0.06}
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
  const { fps, durationInFrames } = useVideoConfig();
  const time = frame / Math.max(1, fps);
  const overallProgress = Math.max(0, Math.min(1, frame / Math.max(1, durationInFrames - 1)));

  let activeIdx = 0;
  for (let i = 0; i < sb.beats.length; i++) {
    if (time >= sb.beats[i].startSec - 0.06) {
      activeIdx = i;
    }
  }
  const activeBeat: StoryboardBeat = sb.beats[activeIdx];
  const prevBeat: StoryboardBeat | null = activeIdx > 0 ? sb.beats[activeIdx - 1] : null;
  const transStyle: TransitionStyle = activeBeat.transition || "whip_slide";

  // Frame-1 visual hook is ALREADY visible on frame 0 (no fade-from-black!)
  const isFirstBeat = activeIdx === 0;
  const beatEnterFrame = Math.max(0, (time - (activeBeat.startSec - 0.06)) * fps);
  const enterSpring = isFirstBeat
    ? 1
    : spring({
        frame: beatEnterFrame,
        fps,
        config: SPRING_SNAPPY,
      });

  const transitionWindowFrames = 16;
  const showPrevBeat =
    prevBeat !== null &&
    beatEnterFrame < transitionWindowFrames &&
    time >= activeBeat.startSec - 0.06;
  const prevExitSpring = showPrevBeat
    ? spring({ frame: beatEnterFrame, fps, config: SPRING_SNAPPY })
    : 1;

  const enterFX = isFirstBeat
    ? { transform: "translate3d(0,0,0)", blur: 0, opacity: 1 }
    : getEnterTransform(transStyle, enterSpring);
  const exitFX = getExitTransform(transStyle, prevExitSpring);

  const beatDur = Math.max(0.5, activeBeat.endSec - activeBeat.startSec);
  const beatProgress = (time - activeBeat.startSec) / beatDur;
  const cameraTransform = getCameraTransform(activeBeat.camera, beatProgress, time);

  // Subtle idle micro-float so cards feel alive & weightless throughout every beat
  const idleFloatY = Math.sin(time * 2.15) * 6.5;

  // Word-synced subtle emphasis scale pulse on the active visual focal module
  const emphasisTargets =
    activeBeat.emphasisWords && activeBeat.emphasisWords.length > 0
      ? activeBeat.emphasisWords
      : [activeBeat.highlight];
  const emphasisPulse = getWordEmphasisPulse(sb.wordTimings, time, emphasisTargets);

  const beatInView = time <= activeBeat.endSec + 0.55;
  const finalTailFade =
    activeIdx === sb.beats.length - 1
      ? interpolate(
          time,
          [Math.max(0, activeBeat.endSec - 0.18), activeBeat.endSec],
          [1, 0.92],
          { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
        )
      : 1;

  const liveAlpha = pulsingAlpha(frame, fps, 2.8);
  const sourceLabel = (sb.lead?.sourceName ?? "AI NEWS").toUpperCase();
  const topicLabel = (sb.themeLabel ?? sb.category ?? "DAILY BRIEF")
    .replace(/_/g, " ")
    .toUpperCase();

  return (
    <AbsoluteFill style={{ backgroundColor: "#050811", overflow: "hidden" }}>
      {/* Dynamic full-bleed themed backdrop */}
      <BackdropStage concept={sb.concept} palette={sb.palette} />

      {/* Master voiceover + script-synced SFX + auto-ducked ambient music bed */}
      {sb.audioFile ? <Audio src={staticFile(sb.audioFile)} /> : null}

      {/* Subtle top progress bar */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 5,
          backgroundColor: "rgba(255, 255, 255, 0.08)",
          zIndex: 30,
          pointerEvents: "none",
        }}
      >
        <div
          style={{
            width: `${(overallProgress * 100).toFixed(2)}%`,
            height: "100%",
            background: `linear-gradient(90deg, ${sb.palette.primary} 0%, ${sb.palette.secondary} 100%)`,
            boxShadow: `0 0 14px ${sb.palette.glow}`,
          }}
        />
      </div>

      {/* Clean source/topic pill badge in top corner */}
      <div
        style={{
          position: "absolute",
          top: 38,
          left: 52,
          right: 52,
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
            backgroundColor: "rgba(8, 12, 24, 0.56)",
            backdropFilter: "blur(16px)",
          }}
        >
          <span
            style={{
              width: 9,
              height: 9,
              borderRadius: 999,
              backgroundColor: sb.palette.primary,
              boxShadow: `0 0 12px ${sb.palette.primary}`,
              opacity: liveAlpha,
            }}
          />
          <span
            style={{
              color: "#f8fafc",
              fontSize: 17,
              fontWeight: 800,
              letterSpacing: 1.5,
            }}
          >
            {sourceLabel}
          </span>
        </div>

        <span
          style={{
            color: sb.palette.primary,
            fontSize: 15,
            fontWeight: 900,
            letterSpacing: 2.0,
            opacity: 0.9,
          }}
        >
          {topicLabel}
        </span>
      </div>

      {/* Outgoing beat varied transition (whip_slide / scale_through / blur_swap) */}
      {showPrevBeat && prevBeat && (
        <AbsoluteFill
          style={{
            transform: exitFX.transform,
            transformOrigin: "50% 34%",
            opacity: exitFX.opacity,
            filter: exitFX.blur > 0.2 ? `blur(${exitFX.blur}px)` : "none",
            pointerEvents: "none",
            zIndex: 8,
          }}
        >
          {renderBeatModule(prevBeat, sb.palette, sb.wordTimings)}
        </AbsoluteFill>
      )}

      {/* Active top visual stage with snappy spring transition + idle float + camera drift + word-synced pulse */}
      {beatInView && (
        <AbsoluteFill
          style={{
            transform: `translateY(${idleFloatY}px) ${enterFX.transform} ${cameraTransform} scale(${1 + emphasisPulse * 0.022})`,
            transformOrigin: "50% 34%",
            opacity: enterFX.opacity * finalTailFade,
            filter: enterFX.blur > 0.2 ? `blur(${enterFX.blur}px)` : "none",
            pointerEvents: "none",
            zIndex: 10,
          }}
        >
          {renderBeatModule(activeBeat, sb.palette, sb.wordTimings)}
        </AbsoluteFill>
      )}

      {/* Middle-zone kinetic selection-box captions (visual -> caption -> host) */}
      <SelectionCaption captions={sb.captions} palette={sb.palette} />

      {/* Consistent refined 2D illustrated human presenter */}
      <Presenter
        pose={activeBeat.pose}
        poseStartSec={activeBeat.startSec}
        palette={sb.palette}
        wordTimings={sb.wordTimings}
      />
    </AbsoluteFill>
  );
};
