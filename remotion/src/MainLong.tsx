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
import { Presenter } from "./components/Presenter";
import {
  DataSplitScene,
  KineticHookSlam,
  Perspective3DStage,
  SpotlightCropScene,
} from "./components/SceneBlocks";
import { SelectionCaption } from "./components/SelectionCaption";
import {
  AccentPalette,
  BlenderStageAsset,
  CaptionBeat,
  OptimizationRules,
  PresenterPose,
  ReferenceBlueprint,
  SceneBlockEvent,
  SfxCue,
  WordTiming,
} from "./types";
import { TRANSITION_SPRING_FRAMES } from "./utils/animation";
import { getFontFamily } from "./utils/editingSpec";

export interface MainLongChapter {
  index: number;
  id: string;
  label?: string;
  title: string;
  startSec: number;
  endSec: number;
  timestamp?: string;
  narration?: string;
  statValue?: string;
  statLabel?: string;
  domain?: string;
  points?: string[];
  whatHappenedNext?: string;
  takeaway?: string;
  pose?: PresenterPose;
  palette?: AccentPalette;
}

export interface MainLongProps {
  format?: "long" | string;
  title?: string;
  themeTitle?: string;
  weekLabel?: string;
  durationSeconds?: number;
  audioFile?: string;
  palette?: AccentPalette;
  optimizationRules?: OptimizationRules;
  driveBlueprint?: ReferenceBlueprint | null;
  viralLongBlueprint?: ReferenceBlueprint | null;
  hybridBlueprint?: ReferenceBlueprint | null;
  cutTimestamps?: number[];
  sceneBlocks?: SceneBlockEvent[];
  sfxCues?: SfxCue[];
  blenderAssets?: BlenderStageAsset[];
  chapters?: MainLongChapter[];
  captions?: CaptionBeat[];
  wordTimings?: WordTiming[];
  chunkStartSec?: number;
  chunkEndSec?: number;
}

const DEFAULT_PALETTE: AccentPalette = {
  name: "cobalt_gold",
  primary: "#38bdf8",
  soft: "rgba(56, 189, 248, 0.22)",
  border: "rgba(125, 211, 252, 0.85)",
  secondary: "#facc15",
  secondarySoft: "rgba(250, 204, 21, 0.2)",
  positive: "#34d399",
  glow: "rgba(56, 189, 248, 0.45)",
  bgTop: "#081226",
  bgMid: "#0f2144",
  bgBot: "#040812",
};

export const DEFAULT_MAIN_LONG_PROPS: MainLongProps = {
  format: "long",
  title: "Weekly AI Briefing — Hybrid 16:9 Stage",
  themeTitle: "TOP AI & TECH SHIFTS",
  weekLabel: "MOJAWIRE WEEKLY",
  durationSeconds: 30,
  audioFile: "",
  palette: DEFAULT_PALETTE,
  optimizationRules: {
    fontStyle: "inter_bold",
    captionAnimation: "selection_snap",
    badgeStyle: "pill",
    highlightColor: "#38bdf8",
  },
  chapters: [
    {
      index: 0,
      id: "ch_intro",
      label: "CHAPTER 01",
      title: "Why This Week Shifted AI Engineering",
      startSec: 0,
      endSec: 15,
      timestamp: "0:00",
      narration: "Here are the biggest tech shifts worth your time this week.",
      statValue: "16:9",
      statLabel: "HYBRID STAGE",
      points: ["Drive palette + 16:9 projection", "Live long-form cut pacing", "Reusable 3D .glb props"],
      pose: "explaining",
    },
    {
      index: 1,
      id: "ch_takeaway",
      label: "CHAPTER 02",
      title: "Practical Takeaways for Builders",
      startSec: 15,
      endSec: 30,
      timestamp: "0:15",
      narration: "Focus on real user impact, clean opt-outs, and measurable speed gains.",
      statValue: "8f",
      statLabel: "SPRING CUTS",
      points: ["Ducked onset-synced SFX", "Unaltered Presenter2D host", "Chunked ffmpeg rendering"],
      pose: "pointing_up",
    },
  ],
  wordTimings: [],
  sceneBlocks: [],
  sfxCues: [],
  blenderAssets: [],
};

/**
 * MainLong — Unified 1920x1080 (format: "long") composition reusing the exact same:
 *  - SceneBlocks.tsx (KineticHookSlam / Perspective3DStage / DataSplitScene / SpotlightCropScene)
 *  - assets/blender_3d/*.glb props
 *  - assets/sfx/ onset-synced ducked <Audio> triggers (0.28-0.35 range)
 *  - TRANSITION_SPRING_FRAMES = 8 spring physics
 *  - Unaltered Presenter2D in an unobstructed right-hand lane derived from landscape_16x9_projection
 */
export const MainLong: React.FC<MainLongProps> = (incoming) => {
  const props: MainLongProps = incoming?.chapters?.length ? incoming : DEFAULT_MAIN_LONG_PROPS;
  const frame = useCurrentFrame();
  const { fps, durationInFrames, width, height } = useVideoConfig();
  const time = frame / Math.max(1, fps);
  const durSec = Math.max(1, props.durationSeconds || durationInFrames / Math.max(1, fps));

  const hybridBp = props.hybridBlueprint || props.driveBlueprint || props.viralLongBlueprint || null;
  const proj = (hybridBp as { landscape_16x9_projection?: Record<string, any> } | null)?.landscape_16x9_projection;
  const safeZones = proj?.safe_zones_16x9 || {
    title_band: [0.06, 0.21],
    content_left: [0.05, 0.64],
    host_right: [0.67, 0.96],
    caption_bottom: [0.78, 0.94],
  };

  const chapters = props.chapters || DEFAULT_MAIN_LONG_PROPS.chapters!;
  let activeChIdx = 0;
  for (let i = 0; i < chapters.length; i += 1) {
    if (time >= chapters[i].startSec - 0.04) activeChIdx = i;
  }
  const activeCh = chapters[activeChIdx];
  const palette: AccentPalette = activeCh?.palette || props.palette || DEFAULT_PALETTE;
  const optRules = props.optimizationRules || {};
  const fontFamily = getFontFamily(optRules.fontStyle || "inter_bold");

  const fallbackBlocks: SceneBlockEvent[] = (() => {
    const cuts =
      props.cutTimestamps && props.cutTimestamps.length > 0
        ? props.cutTimestamps
        : chapters.slice(1).map((c) => c.startSec);
    const bounds = [0, ...cuts.filter((t) => t > 0.3 && t < durSec - 0.3)].sort((a, b) => a - b);
    const order: Array<"KineticHookSlam" | "Perspective3DStage" | "DataSplitScene" | "SpotlightCropScene"> = [
      "KineticHookSlam",
      "Perspective3DStage",
      "DataSplitScene",
      "SpotlightCropScene",
    ];
    return bounds.map((start, idx) => ({
      index: idx,
      blockType: idx === 0 ? "KineticHookSlam" : order[idx % order.length],
      startSec: start,
      endSec: idx + 1 < bounds.length ? bounds[idx + 1] : durSec,
      transition: idx === 0 ? "hard_cut" : "whip_slide",
      accentHex: idx % 2 === 0 ? palette.primary : palette.secondary,
    }));
  })();

  const activeBlocks = props.sceneBlocks && props.sceneBlocks.length > 0 ? props.sceneBlocks : fallbackBlocks;
  let activeBlock = activeBlocks[0];
  for (let i = 0; i < activeBlocks.length; i += 1) {
    if (time >= activeBlocks[i].startSec) activeBlock = activeBlocks[i];
  }
  const blockLocalFrames = Math.max(0, (time - (activeBlock?.startSec ?? 0)) * fps);
  const blockFlash = activeBlock && activeBlock.index > 0 && blockLocalFrames < 3 ? Math.max(0, 1 - blockLocalFrames / 3) : 0;

  // Snappy 8-frame transition spring shared with MainShort.tsx
  const chLocalFrame = Math.max(0, (time - (activeCh?.startSec ?? 0)) * fps);
  const enterSpring = spring({
    frame: chLocalFrame,
    fps,
    durationInFrames: TRANSITION_SPRING_FRAMES,
    config: { damping: 18, stiffness: 360, mass: 0.48 },
  });
  const cardShiftY = interpolate(enterSpring, [0, 1], [28, 0]);
  const cardOpacity = interpolate(enterSpring, [0, 1], [0.65, 1]);

  const resolvedSfxCues: SfxCue[] =
    props.sfxCues && props.sfxCues.length > 0
      ? props.sfxCues
      : [
          { type: "impact_hit", file: "sfx/impact_hit.wav", timeSec: 0.0, volume: 0.34 },
          ...chapters.slice(1).map((c, idx) => ({
            type: idx % 2 === 0 ? "whoosh" : "ui_pop",
            file: idx % 2 === 0 ? "sfx/whoosh.wav" : "sfx/ui_pop.wav",
            timeSec: Math.max(0.05, c.startSec - 0.06),
            volume: idx % 2 === 0 ? 0.32 : 0.3,
          })),
        ];

  const isHostSpeakingAt = (sec: number): boolean => {
    const wts = props.wordTimings || [];
    for (let i = 0; i < wts.length; i += 1) {
      if (sec >= wts[i].start - 0.05 && sec <= wts[i].end + 0.05) return true;
    }
    return false;
  };

  const renderSceneBlock = () => {
    const common = {
      block: activeBlock,
      palette,
      driveBlueprint: props.driveBlueprint || props.hybridBlueprint,
      viralBlueprint: props.viralLongBlueprint || props.hybridBlueprint,
      framesSinceCut: blockLocalFrames,
      cutFlash: blockFlash,
      blenderAssets: props.blenderAssets || [],
    };
    if (activeBlock?.blockType === "KineticHookSlam") return <KineticHookSlam {...common} />;
    if (activeBlock?.blockType === "Perspective3DStage") return <Perspective3DStage {...common} />;
    if (activeBlock?.blockType === "DataSplitScene") return <DataSplitScene {...common} />;
    return <SpotlightCropScene {...common} />;
  };

  // Safe layout pixel rects derived directly from landscape_16x9_projection
  const contentLeftPx = Math.round((safeZones.content_left?.[0] ?? 0.05) * width);
  const contentWidthPx = Math.round(((safeZones.content_left?.[1] ?? 0.64) - (safeZones.content_left?.[0] ?? 0.05)) * width);
  const hostLeftPx = Math.round((safeZones.host_right?.[0] ?? 0.67) * width);
  const hostWidthPx = Math.round(((safeZones.host_right?.[1] ?? 0.96) - (safeZones.host_right?.[0] ?? 0.67)) * width);
  const captionTopPx = Math.round((safeZones.caption_bottom?.[0] ?? 0.78) * height);

  const overallProgress = Math.max(0, Math.min(1, frame / Math.max(1, durationInFrames - 1)));
  const wordTimings = props.wordTimings || [];

  return (
    <AbsoluteFill style={{ backgroundColor: palette.bgBot || "#040812", overflow: "hidden", fontFamily }}>
      {/* Reused blueprint-driven scene block layer (including .glb 3D props!) */}
      {renderSceneBlock()}

      {/* Readability gradient protecting left editorial card and bottom captions */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(90deg, rgba(4,8,18,0.82) 0%, rgba(4,8,18,0.62) 60%, rgba(4,8,18,0.28) 100%)",
          pointerEvents: "none",
        }}
      />

      {/* Master voiceover audio track */}
      {props.audioFile ? <Audio src={staticFile(props.audioFile)} /> : null}

      {/* Reused onset-synced SFX cues ducked cleanly in 0.28-0.35 range beneath speech */}
      {resolvedSfxCues.map((cue, idx) => {
        const startFrame = Math.max(0, Math.round(cue.timeSec * fps));
        if (startFrame >= durationInFrames) return null;
        const baseVol = Math.max(0.28, Math.min(0.35, cue.volume ?? 0.32));
        const duckedVol = isHostSpeakingAt(cue.timeSec)
          ? Math.max(0.28, Math.min(0.32, baseVol * 0.9))
          : baseVol;
        return (
          <Sequence
            key={`lf-sfx-${idx}-${startFrame}`}
            from={startFrame}
            durationInFrames={Math.max(15, Math.round(fps * 1.25))}
          >
            <Audio src={staticFile(cue.file)} volume={duckedVol} />
          </Sequence>
        );
      })}

      {/* Top progress bar */}
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 6, background: "rgba(255,255,255,0.1)", zIndex: 30 }}>
        <div
          style={{
            width: `${(overallProgress * 100).toFixed(2)}%`,
            height: "100%",
            background: `linear-gradient(90deg, ${palette.primary} 0%, ${palette.secondary} 100%)`,
          }}
        />
      </div>

      {/* Top header pill bar */}
      <div
        style={{
          position: "absolute",
          top: 38,
          left: contentLeftPx,
          right: 68,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          zIndex: 24,
        }}
      >
        <div
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 12,
            padding: "8px 20px",
            borderRadius: 999,
            border: `1.5px solid ${palette.border}`,
            background: "rgba(7, 13, 27, 0.72)",
            color: "#f8fafc",
            fontSize: 20,
            fontWeight: 800,
            letterSpacing: "0.08em",
          }}
        >
          <span style={{ width: 10, height: 10, borderRadius: "50%", backgroundColor: palette.primary }} />
          {props.weekLabel || "MOJAWIRE WEEKLY"}
        </div>
        <div style={{ color: palette.secondary, fontSize: 19, fontWeight: 700, letterSpacing: "0.06em" }}>
          {activeCh?.timestamp || "0:00"} • {activeCh?.label || `CHAPTER ${activeChIdx + 1}`}
        </div>
      </div>

      {/* Left 16:9 content stage — stays strictly inside content_left safe zone, never overlaps Presenter2D */}
      <div
        style={{
          position: "absolute",
          top: 138,
          left: contentLeftPx,
          width: contentWidthPx,
          transform: `translateY(${cardShiftY.toFixed(1)}px)`,
          opacity: cardOpacity,
          zIndex: 20,
        }}
      >
        <div
          style={{
            padding: "40px 46px",
            borderRadius: 28,
            background: "rgba(8, 15, 30, 0.80)",
            border: `2px solid ${palette.border}`,
            boxShadow: `0 24px 64px rgba(0,0,0,0.48), 0 0 36px ${palette.glow}`,
            backdropFilter: "blur(12px)",
          }}
        >
          <div style={{ color: palette.secondary, fontSize: 22, fontWeight: 800, letterSpacing: "0.1em", marginBottom: 14 }}>
            {activeCh?.label || `CHAPTER ${activeChIdx + 1}`} {activeCh?.statValue ? `• ${activeCh.statValue} ${activeCh.statLabel || ""}` : ""}
          </div>
          <h1
            style={{
              margin: "0 0 26px 0",
              color: "#f8fafc",
              fontSize: 56,
              fontWeight: 900,
              lineHeight: 1.12,
              letterSpacing: "-0.02em",
            }}
          >
            {activeCh?.title || props.title}
          </h1>
          <div style={{ display: "grid", gap: 16 }}>
            {(activeCh?.points || []).slice(0, 4).map((pt, i) => (
              <div
                key={i}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 16,
                  padding: "16px 22px",
                  borderRadius: 16,
                  background: "rgba(255,255,255,0.06)",
                  borderLeft: `5px solid ${i % 2 === 0 ? palette.primary : palette.secondary}`,
                  color: "#e2e8f0",
                  fontSize: 30,
                  fontWeight: 600,
                  lineHeight: 1.25,
                }}
              >
                <span>{pt}</span>
              </div>
            ))}
          </div>
          {activeCh?.takeaway ? (
            <div style={{ marginTop: 24, color: palette.primary, fontSize: 26, fontWeight: 700 }}>
              {activeCh.takeaway}
            </div>
          ) : null}
        </div>
      </div>

      {/* Bottom-left caption safe zone — kept strictly left of Presenter2D host lane */}
      <SelectionCaption
        captions={
          props.captions && props.captions.length > 0
            ? props.captions
            : chapters
                .filter((c) => c.narration)
                .map((c) => {
                  const words = (c.narration || "").split(" ");
                  const hl = words.find((w) => w.length >= 6) || words[0] || "";
                  return {
                    start: c.startSec,
                    end: c.endSec,
                    text: c.narration || "",
                    highlight: hl.replace(/[.,!?]/g, ""),
                    beatIndex: c.index,
                  };
                })
        }
        palette={palette}
        animationStyle={optRules.captionAnimation || "selection_snap"}
        highlightColor={optRules.highlightColor || palette.primary}
        textWordCountMax={optRules.textWordCountMax || 6}
        fontStyle={optRules.fontStyle || "inter_bold"}
        top={captionTopPx}
        left={contentLeftPx}
        right={Math.max(60, width - contentLeftPx - contentWidthPx)}
        fontSize={38}
        maxWidth={contentWidthPx}
      />

      {/* LOCKED HOST LANE — Presenter2D rendered COMPLETELY UNALTERED (no recolor, distort, crop, or overlap) */}
      <div
        style={{
          position: "absolute",
          right: Math.max(0, width - hostLeftPx - hostWidthPx - 60),
          bottom: 0,
          width: Math.max(580, hostWidthPx + 140),
          height: 760,
          pointerEvents: "none",
          zIndex: 22,
        }}
      >
        <Presenter
          pose={activeCh?.pose || "explaining"}
          poseStartSec={activeCh?.startSec ?? 0}
          palette={palette}
          wordTimings={wordTimings}
        />
      </div>
    </AbsoluteFill>
  );
};
