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
import { HoloCalloutCard } from "./components/HoloCalloutCard";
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
  BeatSubFrame,
  CameraMove,
  Storyboard,
  StoryboardBeat,
  TransitionStyle,
  WordTiming,
} from "./types";
import {
  getSpringForEntrance,
  getWordEmphasisPulse,
  pulsingAlpha,
  SPRING_BOUNCY,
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
    const s = interpolate(clamped, [0, 1], [0.975, 1.04]);
    return `translate(${driftX}px, ${driftY}px) scale(${s})`;
  }
  if (camera === "pull_back") {
    const s = interpolate(clamped, [0, 1], [1.05, 0.98]);
    return `translate(${driftX}px, ${driftY}px) scale(${s})`;
  }
  if (camera === "iso_pan") {
    const tx = interpolate(clamped, [0, 1], [-16, 16]) + driftX * 0.5;
    const ty = interpolate(clamped, [0, 1], [8, -8]) + driftY * 0.5;
    return `translate(${tx}px, ${ty}px) scale(1.015)`;
  }
  const rx = interpolate(clamped, [0, 1], [2.8, -2.2]);
  const ry = interpolate(clamped, [0, 1], [-2.8, 2.8]);
  return `perspective(1200px) translate(${driftX * 0.5}px, ${driftY * 0.5}px) rotateX(${rx}deg) rotateY(${ry}deg) scale(1.015)`;
};

const getEnterTransform = (
  style: TransitionStyle,
  p: number
): { transform: string; blur: number; opacity: number } => {
  if (style === "scale_through") {
    return {
      transform: `scale(${interpolate(p, [0, 1], [0.86, 1])})`,
      blur: interpolate(p, [0, 0.7, 1], [5, 1, 0]),
      opacity: interpolate(p, [0, 0.3, 1], [0, 1, 1]),
    };
  }
  if (style === "blur_swap") {
    return {
      transform: `translateY(${interpolate(p, [0, 1], [22, 0])}px) scale(${interpolate(p, [0, 1], [0.96, 1])})`,
      blur: interpolate(p, [0, 0.8, 1], [9, 1.5, 0]),
      opacity: interpolate(p, [0, 0.4, 1], [0, 1, 1]),
    };
  }
  if (style === "flash_cut") {
    return {
      transform: `scale(${interpolate(p, [0, 1], [1.08, 1])})`,
      blur: interpolate(p, [0, 0.35, 1], [3, 0, 0]),
      opacity: interpolate(p, [0, 0.12, 1], [0.2, 1, 1]),
    };
  }
  return {
    transform: `translateX(${interpolate(p, [0, 1], [90, 0])}px) scale(${interpolate(p, [0, 1], [0.96, 1])})`,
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
      transform: `scale(${interpolate(p, [0, 1], [1, 1.12])})`,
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
  if (style === "flash_cut") {
    return {
      transform: `scale(${interpolate(p, [0, 1], [1, 1.05])})`,
      blur: 0,
      opacity: interpolate(p, [0, 0.3, 1], [1, 0, 0]),
    };
  }
  return {
    transform: `translateX(${interpolate(p, [0, 1], [0, -104])}px) scale(${interpolate(p, [0, 1], [1, 0.92])})`,
    blur: interpolate(p, [0, 1], [0, 6]),
    opacity: interpolate(p, [0, 0.8, 1], [1, 0.2, 0]),
  };
};

const renderBeatModule = (
  beat: StoryboardBeat,
  palette: AccentPalette,
  wordTimings: WordTiming[] | undefined,
  domain: string,
  subFrame?: BeatSubFrame,
  loopBridge = 0,
  hookIntensity: "normal" | "high" | "ultra" = "high",
  endingStyle: "comment_bait_split" | "seamless_loop" | "hybrid_loop_split" = "comment_bait_split"
): React.ReactNode => {
  // Micro-frame zoom_callout / proof_flash renders crisp zoomed HoloCalloutCard
  if (subFrame && (subFrame.mode === "zoom_callout" || subFrame.mode === "proof_flash")) {
    return (
      <div style={{ position: "absolute", top: 205, left: 44, right: 44 }}>
        <HoloCalloutCard subFrame={subFrame} palette={palette} domain={domain} />
      </div>
    );
  }

  const data = beat.data ?? {};
  const focusIdx = subFrame?.focusItemIdx;
  const sfMode = subFrame?.mode;

  if (beat.module === "kinetic_headline") {
    return (
      <div style={{ position: "absolute", top: 195, left: 44, right: 44 }}>
        <KineticHeadlineBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
          wordTimings={wordTimings}
          hookIntensity={hookIntensity}
        />
      </div>
    );
  }
  if (beat.module === "browser_window") {
    return (
      <div style={{ position: "absolute", top: 196, left: 44, right: 44 }}>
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
      <div style={{ position: "absolute", top: 215, left: 44, right: 44 }}>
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
      <div style={{ position: "absolute", top: 205, left: 44, right: 44 }}>
        <WorkflowDiagramBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
          endSec={beat.endSec}
          focusItemIdx={focusIdx}
          subFrameMode={sfMode}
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
          focusItemIdx={focusIdx}
          subFrameMode={sfMode}
        />
      </div>
    );
  }
  if (beat.module === "quote_debate") {
    return (
      <div style={{ position: "absolute", top: 205, left: 44, right: 44 }}>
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
      <div style={{ position: "absolute", top: 196, left: 44, right: 44 }}>
        <ClosingQuestionBeat
          data={data as any}
          palette={palette}
          startSec={beat.startSec}
          wordTimings={wordTimings}
          loopBridge={loopBridge}
          endingStyle={endingStyle}
        />
      </div>
    );
  }
  if (beat.module === "pillar_chart") {
    return (
      <PillarChartCard
        title={data.title}
        steps={data.steps}
        palette={palette}
        startSec={beat.startSec - 0.06}
        endSec={beat.endSec + 0.45}
        focusItemIdx={focusIdx}
        subFrameMode={sfMode}
      />
    );
  }
  if (beat.module === "phone_mockup") {
    return (
      <PhonePreviewCard
        lead={data.lead}
        relatedStories={data.relatedStories || []}
        palette={palette}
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

  const optRules = sb.optimizationRules ?? {};
  const cardEntranceStyle = optRules.cardEntranceStyle ?? "spring_punch";
  const hookIntensity = optRules.hookIntensity ?? "high";
  const endingStyle = optRules.endingStyle ?? "comment_bait_split";
  const captionAnimation = optRules.captionAnimation ?? "selection_snap";
  const zoomIntensity = optRules.zoomIntensity ?? "medium";
  const zoomBoost = zoomIntensity === "high" ? 1.45 : zoomIntensity === "subtle" ? 0.65 : 1.0;
  const entranceSpringCfg = getSpringForEntrance(cardEntranceStyle);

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
  const transStyle: TransitionStyle =
    optRules.transitionStyle ||
    (cardEntranceStyle === "scale_snap"
      ? "scale_through"
      : cardEntranceStyle === "blur_glide"
      ? "blur_swap"
      : cardEntranceStyle === "slide_whip"
      ? "whip_slide"
      : activeBeat.transition || "whip_slide");

  // Resolve current micro-frame (2-3 sub-frames per beat so no panel holds >2.4s)
  const subFrames = activeBeat.subFrames ?? [];
  let activeSubFrame: BeatSubFrame | undefined;
  for (let j = 0; j < subFrames.length; j++) {
    if (time >= subFrames[j].startSec) {
      activeSubFrame = subFrames[j];
    }
  }

  // Snappy micro-punch when switching sub-frames inside a beat
  const sfLocalFrame = activeSubFrame
    ? Math.max(0, (time - activeSubFrame.startSec) * fps)
    : 999;
  const sfEnter =
    activeSubFrame && activeSubFrame.index > 0
      ? spring({ frame: sfLocalFrame, fps, config: entranceSpringCfg })
      : 1;
  const sfPunchScale =
    activeSubFrame && activeSubFrame.index > 0
      ? interpolate(sfEnter, [0, 1], [0.94, activeSubFrame.cameraZoom ?? 1.015])
      : activeSubFrame?.cameraZoom ?? 1.0;

  // Frame-1 visual hook is ALREADY sharp & visible on frame 0
  const isFirstBeat = activeIdx === 0;
  const beatEnterFrame = Math.max(0, (time - (activeBeat.startSec - 0.06)) * fps);
  const enterSpring = isFirstBeat
    ? 1
    : spring({
        frame: beatEnterFrame,
        fps,
        config: entranceSpringCfg,
      });

  const transitionWindowFrames = 14;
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

  const idleFloatY = Math.sin(time * 2.15) * 6.0;

  const emphasisTargets =
    activeBeat.emphasisWords && activeBeat.emphasisWords.length > 0
      ? activeBeat.emphasisWords
      : [activeBeat.highlight];
  const emphasisPulse = getWordEmphasisPulse(sb.wordTimings, time, emphasisTargets);

  // Seamless Loop Bridge in final 0.38s of Beat 5 -> swells smoothly back to Beat 1's opening energy
  const isLastBeat = activeIdx === sb.beats.length - 1;
  const loopBridge = isLastBeat
    ? interpolate(
        time,
        [Math.max(0, activeBeat.endSec - 0.38), activeBeat.endSec],
        [0, 1],
        { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
      )
    : 0;

  const beatInView = time <= activeBeat.endSec + 0.55;
  const liveAlpha = pulsingAlpha(frame, fps, 2.8);
  const sourceLabel = (sb.lead?.sourceName ?? "AI NEWS").toUpperCase();
  const topicLabel = (sb.themeLabel ?? sb.category ?? "DAILY BRIEF")
    .replace(/_/g, " ")
    .toUpperCase();
  const domain = sb.lead?.sourceDomain ?? "";

  return (
    <AbsoluteFill style={{ backgroundColor: "#050811", overflow: "hidden" }}>
      {/* Full-bleed blurred futuristic AI newsroom studio backdrop */}
      <BackdropStage concept={sb.concept} palette={sb.palette} loopBridge={loopBridge} />

      {/* Master voiceover + sub-frame SFX + auto-ducked ambient music bed */}
      {sb.audioFile ? <Audio src={staticFile(sb.audioFile)} /> : null}

      {/* Subtle top holographic progress bar */}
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

      {/* Top corner newsroom telemetry pills */}
      <div
        style={{
          position: "absolute",
          top: 36,
          left: 50,
          right: 50,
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
            backgroundColor: "rgba(8, 12, 24, 0.62)",
            border: `1px solid ${sb.palette.border}`,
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
              fontSize: 16,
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
            opacity: 0.92,
          }}
        >
          {topicLabel}
        </span>
      </div>

      {/* Outgoing beat transition */}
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
          {renderBeatModule(
            prevBeat,
            sb.palette,
            sb.wordTimings,
            domain,
            prevBeat.subFrames?.[prevBeat.subFrames.length - 1],
            0,
            hookIntensity,
            endingStyle
          )}
        </AbsoluteFill>
      )}

      {/* Active holographic visual stage in upper/mid canvas */}
      {beatInView && (
        <AbsoluteFill
          style={{
            transform: `translateY(${idleFloatY}px) ${enterFX.transform} ${cameraTransform} scale(${(
              (1 + emphasisPulse * 0.02 * zoomBoost + loopBridge * 0.032) * sfPunchScale
            ).toFixed(4)})`,
            transformOrigin: "50% 34%",
            opacity: enterFX.opacity,
            filter: enterFX.blur > 0.2 ? `blur(${enterFX.blur}px)` : "none",
            pointerEvents: "none",
            zIndex: 10,
          }}
        >
          {renderBeatModule(
            activeBeat,
            sb.palette,
            sb.wordTimings,
            domain,
            activeSubFrame,
            loopBridge,
            hookIntensity,
            endingStyle
          )}
        </AbsoluteFill>
      )}

      {/* Middle-zone word-by-word selection-box captions (animationStyle adapts daily) */}
      <SelectionCaption captions={sb.captions} palette={sb.palette} animationStyle={captionAnimation} />

      {/* Overlaid 2D MojaWire host in foreground synced to sub-frame gesture cuts */}
      <Presenter
        pose={activeSubFrame?.poseCue || activeBeat.pose}
        poseStartSec={activeBeat.startSec}
        cueStartSec={activeSubFrame?.startSec ?? activeBeat.startSec}
        palette={sb.palette}
        wordTimings={sb.wordTimings}
      />
    </AbsoluteFill>
  );
};
