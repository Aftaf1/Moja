import React from "react";
import {
  AbsoluteFill,
  Audio,
  interpolate,
  Sequence,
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
import {
  DataSplitScene,
  KineticHookSlam,
  Perspective3DStage,
  SpotlightCropScene,
} from "./components/SceneBlocks";
import { SelectionCaption } from "./components/SelectionCaption";
import { TerminalDiffBeat } from "./components/TerminalDiffBeat";
import { TimelineScrubberBeat } from "./components/TimelineScrubberBeat";
import { WorkflowDiagramBeat } from "./components/WorkflowDiagramBeat";
import { DEFAULT_STORYBOARD } from "./data/defaultStoryboard";
import { getBadgeStyle, getFontFamily, getImpactShake, getPanOffset } from "./utils/editingSpec";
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
  TRANSITION_SPRING_FRAMES,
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
  if (style === "hard_cut") {
    return {
      transform: `scale(${interpolate(p, [0, 0.35, 1], [1.06, 1, 1])})`,
      blur: 0,
      opacity: 1,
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
  const fontStyle = optRules.fontStyle ?? "inter_bold";
  const badgeStyle = optRules.badgeStyle ?? "pill";
  const panDirection = optRules.panDirection ?? "alternating";
  const cameraShakeOnImpact = Boolean(optRules.cameraShakeOnImpact);
  const svgStrokeDraw = optRules.svgStrokeDraw !== false;
  const particleBurstOnTransition = Boolean(optRules.particleBurstOnTransition);
  const hostPosition = optRules.hostPosition ?? "center_bottom";
  const splitRatio = Math.max(0.45, Math.min(0.68, optRules.splitRatio ?? 0.56));
  const glowIntensity = Math.max(0.3, Math.min(1.6, optRules.glowIntensity ?? 1.0));
  const vignetteOpacity = Math.max(0.2, Math.min(0.85, optRules.vignetteOpacity ?? 0.52));
  const highlightColor = optRules.highlightColor;
  const keywordPopScale = optRules.keywordPopScale ?? 1.06;
  const textWordCountMax = optRules.textWordCountMax ?? 4;

  const zoomBoost = zoomIntensity === "high" ? 1.45 : zoomIntensity === "subtle" ? 0.65 : 1.0;
  const entranceSpringCfg = getSpringForEntrance(cardEntranceStyle);
  const captionTop = Math.round(942 + (splitRatio - 0.56) * 240);
  const hostWrapStyle: React.CSSProperties =
    hostPosition === "left"
      ? { position: "absolute", inset: 0, transform: "translateX(-110px)", pointerEvents: "none" }
      : hostPosition === "right"
      ? { position: "absolute", inset: 0, transform: "translateX(110px)", pointerEvents: "none" }
      : hostPosition === "corner"
      ? { position: "absolute", inset: 0, transform: "translate(170px, 60px) scale(0.86)", transformOrigin: "50% 100%", pointerEvents: "none" }
      : hostPosition === "pip"
      ? { position: "absolute", inset: 0, transform: "translate(230px, 90px) scale(0.70)", transformOrigin: "50% 100%", pointerEvents: "none" }
      : { position: "absolute", inset: 0, pointerEvents: "none" };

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
      ? spring({ frame: sfLocalFrame, fps, durationInFrames: TRANSITION_SPRING_FRAMES, config: entranceSpringCfg })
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
        durationInFrames: TRANSITION_SPRING_FRAMES,
        config: entranceSpringCfg,
      });

  // Resolve blueprint-driven hard-cut rhythm (prefer viral_blueprint cutTimestamps, else beat + sub-frame starts)
  const effectiveCutTimestamps: number[] =
    sb.cutTimestamps && sb.cutTimestamps.length > 0
      ? sb.cutTimestamps
      : sb.beats.flatMap((b, bi) => {
          const pts: number[] = bi > 0 ? [b.startSec] : [];
          for (const sf of b.subFrames ?? []) {
            if (sf.index > 0) pts.push(sf.startSec);
          }
          return pts;
        }).sort((a, b) => a - b);

  let activeCutIdx = 0;
  let lastCutSec = 0;
  for (let c = 0; c < effectiveCutTimestamps.length; c += 1) {
    if (time >= effectiveCutTimestamps[c]) {
      activeCutIdx = c + 1;
      lastCutSec = effectiveCutTimestamps[c];
    }
  }
  const framesSinceCut = activeCutIdx > 0 ? Math.max(0, (time - lastCutSec) * fps) : 999;
  const cutFlash = activeCutIdx > 0 && framesSinceCut < 3 ? Math.max(0, 1 - framesSinceCut / 3) : 0;
  const driveHexCodes = sb.driveBlueprint?.dominant_palette?.hex_codes;

  const isHardCut =
    transStyle === "hard_cut" ||
    Boolean(sb.viralBlueprint?.available || sb.driveBlueprint?.available || (sb.cutTimestamps && sb.cutTimestamps.length > 0));
  const transitionWindowFrames = isHardCut ? 0 : TRANSITION_SPRING_FRAMES;
  const showPrevBeat =
    !isHardCut &&
    prevBeat !== null &&
    beatEnterFrame < transitionWindowFrames &&
    time >= activeBeat.startSec - 0.06;
  const prevExitSpring = showPrevBeat
    ? spring({ frame: beatEnterFrame, fps, durationInFrames: TRANSITION_SPRING_FRAMES, config: SPRING_SNAPPY })
    : 1;

  const enterFX = isFirstBeat || isHardCut
    ? { transform: "translate3d(0,0,0)", blur: 0, opacity: 1 }
    : getEnterTransform(transStyle, enterSpring);
  const exitFX = getExitTransform(transStyle, prevExitSpring);

  const beatDur = Math.max(0.5, activeBeat.endSec - activeBeat.startSec);
  const beatProgress = Math.max(0, Math.min(1, (time - activeBeat.startSec) / beatDur));
  const cameraTransform = getCameraTransform(activeBeat.camera, beatProgress, time);
  const pan = getPanOffset(panDirection, beatProgress, activeIdx, zoomIntensity === "high" ? 28 : 16);
  const shake = getImpactShake(cameraShakeOnImpact, isFirstBeat ? frame : beatEnterFrame, 9, hookIntensity === "ultra" ? 9 : 6);
  const strokeDrawPct = svgStrokeDraw ? Math.min(1, beatEnterFrame / 18) : 1;
  const burstProgress = particleBurstOnTransition && !isFirstBeat && beatEnterFrame < 14 ? beatEnterFrame / 14 : -1;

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

  // Build or resolve switchable blueprint scene blocks (never fall back to a static gradient slideshow)
  const fallbackBlocks = [
    0,
    ...effectiveCutTimestamps,
  ].map((start, idx, arr) => {
    const order: Array<"KineticHookSlam" | "Perspective3DStage" | "DataSplitScene" | "SpotlightCropScene"> = [
      "KineticHookSlam",
      "Perspective3DStage",
      "DataSplitScene",
      "SpotlightCropScene",
    ];
    return {
      index: idx,
      blockType: idx === 0 ? "KineticHookSlam" : order[idx % order.length],
      startSec: start,
      endSec: idx + 1 < arr.length ? arr[idx + 1] : sb.durationSeconds || 30,
      transition: idx === 0 ? "hard_cut" : "hard_cut",
    };
  });
  const activeBlocks = sb.sceneBlocks && sb.sceneBlocks.length > 0 ? sb.sceneBlocks : fallbackBlocks;
  let activeSceneBlock = activeBlocks[0];
  for (let b = 0; b < activeBlocks.length; b += 1) {
    if (time >= activeBlocks[b].startSec) {
      activeSceneBlock = activeBlocks[b];
    }
  }
  const blockLocalFrames = Math.max(0, (time - (activeSceneBlock?.startSec ?? 0)) * fps);
  const blockFlash = activeSceneBlock && activeSceneBlock.index > 0 && blockLocalFrames < 3 ? Math.max(0, 1 - blockLocalFrames / 3) : cutFlash;

  // Onset-synced SFX cues (uses assets/sfx starter pack staged under remotion/public/sfx/)
  const resolvedSfxCues =
    sb.sfxCues && sb.sfxCues.length > 0
      ? sb.sfxCues
      : [
          { type: "impact_hit", file: "sfx/impact_hit.wav", timeSec: 0.0, volume: 0.34 },
          ...effectiveCutTimestamps.map((ct, idx) => ({
            type: idx % 2 === 0 ? "whoosh" : "ui_pop",
            file: idx % 2 === 0 ? "sfx/whoosh.wav" : "sfx/ui_pop.wav",
            timeSec: Math.max(0.05, ct - (idx % 2 === 0 ? 0.06 : 0)),
            volume: idx % 2 === 0 ? 0.32 : 0.3,
          })),
        ];
  const isHostSpeakingAt = (sec: number): boolean => {
    const wts = sb.wordTimings || [];
    for (let i = 0; i < wts.length; i += 1) {
      if (sec >= wts[i].start - 0.05 && sec <= wts[i].end + 0.05) return true;
    }
    return false;
  };

  const renderSceneBlock = () => {
    const common = {
      block: activeSceneBlock,
      palette: sb.palette,
      driveBlueprint: sb.driveBlueprint,
      viralBlueprint: sb.viralBlueprint,
      framesSinceCut: blockLocalFrames,
      cutFlash: blockFlash,
      blenderAssets: sb.blenderAssets,
    };
    if (activeSceneBlock?.blockType === "KineticHookSlam") {
      return <KineticHookSlam {...common} />;
    }
    if (activeSceneBlock?.blockType === "Perspective3DStage") {
      return <Perspective3DStage {...common} />;
    }
    if (activeSceneBlock?.blockType === "DataSplitScene") {
      return <DataSplitScene {...common} />;
    }
    if (activeSceneBlock?.blockType === "SpotlightCropScene") {
      return <SpotlightCropScene {...common} />;
    }
    return (
      <BackdropStage
        concept={sb.concept}
        palette={sb.palette}
        loopBridge={loopBridge}
        backgroundPreset={optRules.backgroundPreset}
        dominantBg={optRules.dominantBg}
        accentPrimary={optRules.accentPrimary}
        accentSecondary={optRules.accentSecondary}
        glowIntensity={glowIntensity}
        vignetteOpacity={vignetteOpacity}
        sceneVariant={activeCutIdx}
        cutFlash={cutFlash}
        driveHexCodes={driveHexCodes}
      />
    );
  };

  return (
    <AbsoluteFill style={{ backgroundColor: optRules.dominantBg || "#050811", overflow: "hidden", fontFamily: getFontFamily(fontStyle) }}>
      {/* Switchable blueprint-driven scene blocks (KineticHookSlam / Perspective3DStage / DataSplitScene / SpotlightCropScene) */}
      {renderSceneBlock()}

      {/* Master voiceover + ambient bed */}
      {sb.audioFile ? <Audio src={staticFile(sb.audioFile)} /> : null}

      {/* Onset-synced SFX cues from assets/sfx/ ducked cleanly beneath active speech (0.28-0.35 range) */}
      {resolvedSfxCues.map((cue, idx) => {
        const startFrame = Math.max(0, Math.round(cue.timeSec * fps));
        if (startFrame >= durationInFrames) return null;
        const baseVol = Math.max(0.28, Math.min(0.35, cue.volume ?? 0.32));
        const duckedVol = isHostSpeakingAt(cue.timeSec)
          ? Math.max(0.28, Math.min(0.32, baseVol * 0.9))
          : baseVol;
        return (
          <Sequence key={`sfx-${idx}-${startFrame}`} from={startFrame} durationInFrames={Math.max(15, Math.round(fps * 1.25))}>
            <Audio src={staticFile(cue.file)} volume={duckedVol} />
          </Sequence>
        );
      })}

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
          fontFamily: getFontFamily(fontStyle),
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 10,
            padding: "8px 18px",
            ...getBadgeStyle(badgeStyle, sb.palette.primary, sb.palette.secondary),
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

      {/* Optional SVG stroke-draw energy rail above the visual stage */}
      {svgStrokeDraw && (
        <svg
          width="980"
          height="6"
          viewBox="0 0 980 6"
          style={{ position: "absolute", top: 96, left: 50, zIndex: 22, pointerEvents: "none" }}
        >
          <line
            x1="0"
            y1="3"
            x2={Math.round(980 * strokeDrawPct)}
            y2="3"
            stroke={sb.palette.primary}
            strokeWidth="2.5"
            strokeLinecap="round"
            opacity="0.65"
          />
        </svg>
      )}

      {/* Optional particle burst on beat transition */}
      {burstProgress >= 0 && (
        <AbsoluteFill style={{ pointerEvents: "none", zIndex: 18 }}>
          {Array.from({ length: 12 }).map((_, pi) => {
            const ang = (pi / 12) * Math.PI * 2;
            const r = burstProgress * 280;
            return (
              <div
                key={pi}
                style={{
                  position: "absolute",
                  left: 540 + Math.cos(ang) * r,
                  top: 520 + Math.sin(ang) * r * 0.72,
                  width: 9,
                  height: 9,
                  borderRadius: 99,
                  backgroundColor: pi % 2 === 0 ? sb.palette.primary : sb.palette.secondary,
                  opacity: Math.max(0, 1 - burstProgress),
                  boxShadow: `0 0 12px ${sb.palette.primary}`,
                }}
              />
            );
          })}
        </AbsoluteFill>
      )}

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
            transform: `translate3d(${(pan.x + shake.x).toFixed(1)}px, ${(idleFloatY + pan.y + shake.y).toFixed(1)}px, 0) ${enterFX.transform} ${cameraTransform} scale(${(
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

      {/* Middle-zone word-by-word selection-box captions (fully agent-styled) */}
      <SelectionCaption
        captions={sb.captions}
        palette={sb.palette}
        animationStyle={captionAnimation}
        fontStyle={fontStyle}
        highlightColor={highlightColor}
        keywordPopScale={keywordPopScale}
        textWordCountMax={textWordCountMax}
        top={captionTop}
      />

      {/* Locked 2D MojaWire host artwork (only wrapper position adapts via hostPosition) */}
      <div style={hostWrapStyle}>
        <Presenter
          pose={activeSubFrame?.poseCue || activeBeat.pose}
          poseStartSec={activeBeat.startSec}
          cueStartSec={activeSubFrame?.startSec ?? activeBeat.startSec}
          palette={sb.palette}
          wordTimings={sb.wordTimings}
        />
      </div>
    </AbsoluteFill>
  );
};
