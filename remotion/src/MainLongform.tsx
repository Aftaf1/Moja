import React from "react";
import { AbsoluteFill, Audio, interpolate, spring, staticFile, useCurrentFrame, useVideoConfig } from "remotion";
import { BackdropStage } from "./components/BackdropStage";
import { Presenter } from "./components/Presenter";
import { SelectionCaption } from "./components/SelectionCaption";
import {
  AccentPalette,
  BackdropConcept,
  BackgroundPreset,
  BadgeStyle,
  CaptionAnimationStyle,
  CaptionBeat,
  CardEntranceStyle,
  CutRhythm,
  FontStyle,
  HookIntensity,
  HostPosition,
  LayoutTemplate,
  PanDirection,
  PresenterPose,
  SfxDensity,
  SfxPack,
  TransitionStyle,
  WordTiming,
  ZoomIntensity,
} from "./types";
import { getSpringForEntrance, pulsingAlpha, SPRING_BOUNCY } from "./utils/animation";
import { getBadgeStyle, getFontFamily, getImpactShake, getPanOffset } from "./utils/editingSpec";

export interface LongformChapter {
  index: number;
  id: string;
  label: string;
  title: string;
  startSec: number;
  endSec: number;
  timestamp: string;
  concept: BackdropConcept;
  palette: AccentPalette;
  narration: string;
  statValue?: string;
  statLabel?: string;
  domain?: string;
  points: string[];
  whatHappenedNext?: string;
  takeaway?: string;
  pose?: PresenterPose;
}

export interface LongformProps {
  title?: string;
  themeTitle?: string;
  weekLabel?: string;
  durationSeconds?: number;
  audioFile?: string;
  // Full agent-controlled editing spec
  layoutTemplate?: LayoutTemplate;
  splitRatio?: number;
  hostPosition?: HostPosition;
  backgroundPreset?: BackgroundPreset;
  dominantBg?: string;
  accentPrimary?: string;
  accentSecondary?: string;
  glowIntensity?: number;
  vignetteOpacity?: number;
  cutRhythm?: CutRhythm;
  panDirection?: PanDirection;
  cameraShakeOnImpact?: boolean;
  svgStrokeDraw?: boolean;
  particleBurstOnTransition?: boolean;
  fontStyle?: FontStyle;
  captionAnimation?: CaptionAnimationStyle;
  highlightColor?: string;
  badgeStyle?: BadgeStyle;
  textWordCountMax?: number;
  keywordPopScale?: number;
  cardEntranceStyle?: CardEntranceStyle;
  transitionStyle?: TransitionStyle;
  zoomIntensity?: ZoomIntensity;
  sfxDensity?: SfxDensity;
  sfxPack?: SfxPack;
  hookIntensity?: HookIntensity;
  endingStyle?: string;
  visualChangeSec?: number;
  chapters?: LongformChapter[];
  captions?: CaptionBeat[];
  wordTimings?: WordTiming[];
}

export const DEFAULT_LONGFORM_PROPS: LongformProps = {
  title: "This Week in AI: 6 Big Shifts Explained",
  themeTitle: "THE AI CODING & MODEL SHIFT",
  weekLabel: "WEEKLY ROUNDUP",
  durationSeconds: 30,
  audioFile: "",
  layoutTemplate: "bento_stat_grid",
  splitRatio: 0.62,
  hostPosition: "right",
  backgroundPreset: "cyber_energy_rings",
  glowIntensity: 1.0,
  vignetteOpacity: 0.54,
  cutRhythm: "steady",
  panDirection: "alternating",
  cameraShakeOnImpact: false,
  svgStrokeDraw: true,
  particleBurstOnTransition: false,
  fontStyle: "inter_bold",
  badgeStyle: "pill",
  textWordCountMax: 4,
  keywordPopScale: 1.06,
  captionAnimation: "selection_snap",
  cardEntranceStyle: "spring_punch",
  transitionStyle: "whip_slide",
  zoomIntensity: "subtle",
  sfxDensity: "medium",
  hookIntensity: "high",
  endingStyle: "next_video_bridge_plus_question",
  visualChangeSec: 6.0,
  chapters: [
    {
      index: 0,
      id: "intro",
      label: "INTRO",
      title: "6 AI Shifts You Need to Know",
      startSec: 0,
      endSec: 15,
      timestamp: "00:00",
      concept: "indigo_nebula",
      palette: {
        name: "violet_cyan",
        primary: "#c084fc",
        soft: "rgba(192,132,252,0.24)",
        border: "rgba(216,180,254,0.85)",
        secondary: "#38bdf8",
        secondarySoft: "rgba(56,189,248,0.22)",
        positive: "#34d399",
        glow: "rgba(192,132,252,0.52)",
      },
      narration: "Six big AI stories dropped this week — here is what actually matters for you.",
      statValue: "6 SHIFTS",
      statLabel: "WEEKLY DEEP DIVE",
      domain: "mojawire.com",
      points: ["Plain English breakdowns", "What happened next", "Tools worth trying"],
      takeaway: "Stay ahead without reading 50 headlines.",
      pose: "pointing_up",
    },
    {
      index: 1,
      id: "story_1",
      label: "CHAPTER 1",
      title: "Open Models Close the Gap",
      startSec: 15,
      endSec: 30,
      timestamp: "00:15",
      concept: "cobalt_cyber",
      palette: {
        name: "cobalt_cyan",
        primary: "#22d3ee",
        soft: "rgba(34,211,238,0.22)",
        border: "rgba(103,232,249,0.86)",
        secondary: "#60a5fa",
        secondarySoft: "rgba(96,165,250,0.22)",
        positive: "#34d399",
        glow: "rgba(34,211,238,0.52)",
      },
      narration: "Free-to-download models matched top paid tools while costing far less to run.",
      statValue: "3X CHEAPER",
      statLabel: "RUNNING COST",
      domain: "venturebeat.com",
      points: ["Matched top math scores", "Lower bills for small teams", "Builders testing locally"],
      whatHappenedNext: "Cloud hosts added one-click templates within 48 hours.",
      takeaway: "Test open options before locking into yearly plans.",
      pose: "explaining",
    },
  ],
  captions: [
    { start: 0, end: 5, text: "Six big AI stories dropped", highlight: "Six" },
  ],
  wordTimings: [],
};

/**
 * 1920x1080 (16:9) Weekly Deep-Dive Roundup Composition.
 * Hard-locked: 2D MojaWire Presenter + Original TTS Voice.
 * Fully agent-controlled: layoutTemplate, hostPosition, splitRatio, backgroundPreset, colors,
 * typography, transitions, camera motion, SFX/BGM mix, and chapter rhythm.
 */
export const MainLongform: React.FC<LongformProps> = (incoming) => {
  const props = incoming?.chapters?.length ? incoming : DEFAULT_LONGFORM_PROPS;
  const chapters = props.chapters || DEFAULT_LONGFORM_PROPS.chapters!;
  const frame = useCurrentFrame();
  const { fps, durationInFrames } = useVideoConfig();
  const time = frame / Math.max(1, fps);
  const overall = Math.max(0, Math.min(1, frame / Math.max(1, durationInFrames - 1)));

  const cardEntranceStyle = props.cardEntranceStyle || "spring_punch";
  const transitionStyle = props.transitionStyle || "whip_slide";
  const zoomIntensity = props.zoomIntensity || "subtle";
  const visualChangeSec = Math.max(3.0, Math.min(12.0, props.visualChangeSec || 6.0));
  const hookIntensity = props.hookIntensity || "high";
  const fontStyle = props.fontStyle || "inter_bold";
  const badgeStyle = props.badgeStyle || "pill";
  const hostPosition = props.hostPosition || "right";
  const splitRatio = Math.max(0.50, Math.min(0.72, props.splitRatio || 0.62));
  const panDirection = props.panDirection || "alternating";
  const cameraShakeOnImpact = Boolean(props.cameraShakeOnImpact);
  const svgStrokeDraw = props.svgStrokeDraw !== false;
  const particleBurstOnTransition = Boolean(props.particleBurstOnTransition);
  const hostOnLeft = hostPosition === "left";
  const stageWidth = Math.round(1920 * splitRatio) - 40;
  const stageLeft = hostOnLeft ? 1920 - stageWidth - 68 : 68;

  const entranceSpringCfg = getSpringForEntrance(cardEntranceStyle);
  const zoomAmp = zoomIntensity === "high" ? 0.048 : zoomIntensity === "medium" ? 0.028 : 0.014;

  let activeIdx = 0;
  for (let i = 0; i < chapters.length; i += 1) {
    if (time >= chapters[i].startSec) activeIdx = i;
  }
  const ch = chapters[activeIdx];
  const chDur = Math.max(1, ch.endSec - ch.startSec);
  const localSec = Math.max(0, time - ch.startSec);
  const localFrame = localSec * fps;
  const enter = spring({ frame: localFrame, fps, config: entranceSpringCfg });
  const statPop = spring({
    frame: Math.max(0, localFrame - (activeIdx === 0 && hookIntensity === "ultra" ? 1 : 4)),
    fps,
    config: SPRING_BOUNCY,
  });
  const live = pulsingAlpha(frame, fps, 2.8);
  const driftZoom = 1 + zoomAmp * Math.min(1, localSec / chDur);
  const pan = getPanOffset(panDirection, localSec / chDur, activeIdx, zoomIntensity === "high" ? 26 : 14);
  const shake = getImpactShake(cameraShakeOnImpact, localFrame, 10, hookIntensity === "ultra" ? 8 : 5);
  const activeBulletIdx = Math.floor(localSec / visualChangeSec) % Math.max(1, Math.min(3, (ch.points || []).length || 1));
  const strokeDrawPct = svgStrokeDraw ? Math.min(1, localFrame / 22) : 1;
  const burstProgress = particleBurstOnTransition && activeIdx > 0 && localFrame < 16 ? localFrame / 16 : -1;

  // Transition choreography driven by config/longform_rules.json
  const stageTransform =
    transitionStyle === "whip_slide"
      ? `translate3d(${(interpolate(enter, [0, 1], [hostOnLeft ? -68 : 68, 0]) + pan.x + shake.x).toFixed(1)}px, ${(pan.y + shake.y).toFixed(1)}px, 0) scale(${driftZoom.toFixed(4)})`
      : transitionStyle === "scale_through"
      ? `translate3d(${(pan.x + shake.x).toFixed(1)}px, ${(pan.y + shake.y).toFixed(1)}px, 0) scale(${(interpolate(enter, [0, 1], [0.92, 1]) * driftZoom).toFixed(4)})`
      : `translate3d(${(pan.x + shake.x).toFixed(1)}px, ${(interpolate(enter, [0, 1], [28, 0]) + pan.y + shake.y).toFixed(1)}px, 0) scale(${driftZoom.toFixed(4)})`;
  const stageFilter =
    transitionStyle === "blur_swap"
      ? `blur(${interpolate(enter, [0, 0.7, 1], [10, 1, 0]).toFixed(1)}px)`
      : transitionStyle === "flash_cut" && localFrame < 6
      ? `brightness(${interpolate(localFrame, [0, 6], [1.4, 1]).toFixed(2)})`
      : "none";

  const pal = ch.palette;
  const isBumper = localFrame < fps * 1.4 && activeIdx > 0;
  const bumperAlpha = isBumper
    ? interpolate(localFrame, [0, 8, fps * 1.1, fps * 1.4], [0, 1, 1, 0], {
        extrapolateLeft: "clamp",
        extrapolateRight: "clamp",
      })
    : 0;

  return (
    <AbsoluteFill style={{ backgroundColor: props.dominantBg || "#050811", overflow: "hidden", fontFamily: getFontFamily(fontStyle) }}>
      {/* Rotating distinct full-bleed background world + agent preset overlay */}
      <BackdropStage
        concept={ch.concept}
        palette={pal}
        backgroundPreset={props.backgroundPreset}
        dominantBg={props.dominantBg}
        accentPrimary={props.accentPrimary}
        accentSecondary={props.accentSecondary}
        glowIntensity={props.glowIntensity}
        vignetteOpacity={props.vignetteOpacity}
      />

      {/* Master locked-voice long-form audio */}
      {props.audioFile ? <Audio src={staticFile(props.audioFile)} /> : null}

      {/* Top progress bar across full 8-10 min video */}
      <div style={{ position: "absolute", top: 0, left: 0, right: 0, height: 6, backgroundColor: "rgba(255,255,255,0.1)", zIndex: 40 }}>
        <div
          style={{
            width: `${(overall * 100).toFixed(2)}%`,
            height: "100%",
            background: `linear-gradient(90deg, ${pal.primary}, ${pal.secondary})`,
            boxShadow: `0 0 18px ${pal.glow}`,
          }}
        />
      </div>

      {/* Top broadcast header bar */}
      <div
        style={{
          position: "absolute",
          top: 34,
          left: 60,
          right: 60,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          zIndex: 30,
        }}
      >
        <div style={{ display: "inline-flex", alignItems: "center", gap: 12, padding: "10px 22px", ...getBadgeStyle(badgeStyle, pal.primary, pal.secondary) }}>
          <span style={{ width: 10, height: 10, borderRadius: 99, backgroundColor: pal.primary, opacity: live, boxShadow: `0 0 12px ${pal.primary}` }} />
          <span style={{ color: "#ffffff", fontSize: 18, fontWeight: 900, letterSpacing: 2.0 }}>
            {props.weekLabel || "MOJAWIRE WEEKLY"} • {ch.label}
          </span>
        </div>

        <span style={{ color: pal.primary, fontSize: 18, fontWeight: 900, letterSpacing: 1.8 }}>
          {props.themeTitle || "AI & TECH DEEP DIVE"}
        </span>
      </div>

      {svgStrokeDraw && (
        <svg width={stageWidth} height="6" viewBox={`0 0 ${stageWidth} 6`} style={{ position: "absolute", top: 106, left: stageLeft, zIndex: 20, pointerEvents: "none" }}>
          <line x1="0" y1="3" x2={Math.round(stageWidth * strokeDrawPct)} y2="3" stroke={pal.primary} strokeWidth="2.5" strokeLinecap="round" opacity="0.7" />
        </svg>
      )}

      {burstProgress >= 0 && (
        <AbsoluteFill style={{ pointerEvents: "none", zIndex: 18 }}>
          {Array.from({ length: 14 }).map((_, pi) => {
            const ang = (pi / 14) * Math.PI * 2;
            const r = burstProgress * 360;
            return (
              <div
                key={pi}
                style={{
                  position: "absolute",
                  left: stageLeft + stageWidth * 0.45 + Math.cos(ang) * r,
                  top: 460 + Math.sin(ang) * r * 0.65,
                  width: 10,
                  height: 10,
                  borderRadius: 99,
                  backgroundColor: pi % 2 === 0 ? pal.primary : pal.secondary,
                  opacity: Math.max(0, 1 - burstProgress),
                  boxShadow: `0 0 14px ${pal.primary}`,
                }}
              />
            );
          })}
        </AbsoluteFill>
      )}

      {/* Main widescreen editorial stage sized & positioned by splitRatio + hostPosition */}
      <div
        style={{
          position: "absolute",
          top: 120,
          left: stageLeft,
          width: stageWidth,
          bottom: 210,
          display: "flex",
          flexDirection: "column",
          justifyContent: "center",
          opacity: interpolate(enter, [0, 0.35, 1], [0.25, 1, 1]),
          transform: stageTransform,
          filter: stageFilter,
          transformOrigin: hostOnLeft ? "100% 50%" : "0% 50%",
          zIndex: 15,
        }}
      >
        {/* Hero stat badge + domain */}
        <div style={{ display: "flex", alignItems: "center", gap: 20, marginBottom: 22 }}>
          {ch.statValue ? (
            <span
              style={{
                background: `linear-gradient(95deg, ${pal.primary}, ${pal.secondary})`,
                color: "#050811",
                fontSize: 28,
                fontWeight: 900,
                letterSpacing: 1.2,
                padding: "10px 26px",
                borderRadius: 999,
                boxShadow: `0 10px 32px ${pal.glow}`,
                transform: `scale(${interpolate(statPop, [0, 1], [0.85, 1])})`,
              }}
            >
              {ch.statValue}
            </span>
          ) : null}
          {ch.statLabel ? (
            <span style={{ color: "rgba(255,255,255,0.82)", fontSize: 20, fontWeight: 800, letterSpacing: 2.0 }}>
              {ch.statLabel}
            </span>
          ) : null}
          {ch.domain ? (
            <span style={{ color: pal.primary, fontSize: 19, fontWeight: 700, fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace", marginLeft: "auto" }}>
              {ch.domain}
            </span>
          ) : null}
        </div>

        {/* Chapter main headline */}
        <div
          style={{
            color: "#ffffff",
            fontSize: ch.title.length > 36 ? 56 : 66,
            fontWeight: 900,
            lineHeight: 1.08,
            letterSpacing: -1.8,
            marginBottom: 34,
            textShadow: "0 14px 36px rgba(0,0,0,0.8)",
          }}
        >
          {ch.title}
        </div>

        {/* Progressive plain-English bullet cards paced by visualChangeSec */}
        <div style={{ display: "flex", flexDirection: "column", gap: 18, marginBottom: 26 }}>
          {(ch.points || []).slice(0, 3).map((pt, idx) => {
            const pPop = spring({ frame: Math.max(0, localFrame - (idx * 8 + 4)), fps, config: entranceSpringCfg });
            const isActivePt = idx === activeBulletIdx;
            return (
              <div
                key={idx}
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 20,
                  padding: "20px 28px",
                  borderRadius: 20,
                  backgroundColor: isActivePt ? "rgba(15, 23, 42, 0.78)" : "rgba(0, 0, 0, 0.48)",
                  borderLeft: `6px solid ${idx % 2 === 0 ? pal.primary : pal.secondary}`,
                  boxShadow: isActivePt ? `0 0 28px ${pal.soft}` : "none",
                  backdropFilter: "blur(18px)",
                  opacity: pPop,
                  transform: `translateX(${interpolate(pPop, [0, 1], [-20, 0])}px) scale(${isActivePt ? 1.015 : 1})`,
                }}
              >
                <span style={{ color: idx % 2 === 0 ? pal.primary : pal.secondary, fontSize: 22, fontWeight: 900 }}>
                  0{idx + 1}
                </span>
                <span style={{ color: "#f8fafc", fontSize: 28, fontWeight: 700, lineHeight: 1.25 }}>
                  {pt}
                </span>
              </div>
            );
          })}
        </div>

        {/* "What happened next" & takeaway strip */}
        {ch.whatHappenedNext ? (
          <div
            style={{
              padding: "18px 26px",
              borderRadius: 18,
              background: `linear-gradient(95deg, ${pal.soft} 0%, rgba(0,0,0,0.58) 100%)`,
              border: `1.5px solid ${pal.border}`,
              color: "#ffffff",
              fontSize: 23,
              fontWeight: 800,
              marginBottom: 14,
            }}
          >
            <span style={{ color: pal.primary, marginRight: 10, letterSpacing: 1.5, fontSize: 18 }}>
              WHAT HAPPENED NEXT →
            </span>
            {ch.whatHappenedNext}
          </div>
        ) : null}

        {ch.takeaway ? (
          <div style={{ color: "rgba(255,255,255,0.86)", fontSize: 23, fontWeight: 700 }}>
            <span style={{ color: pal.secondary, fontWeight: 900 }}>TAKEAWAY: </span>
            {ch.takeaway}
          </div>
        ) : null}
      </div>

      {/* Chapter transition bumper overlay */}
      {bumperAlpha > 0.02 && (
        <AbsoluteFill
          style={{
            backgroundColor: `rgba(5, 8, 17, ${(bumperAlpha * 0.72).toFixed(2)})`,
            display: "flex",
            flexDirection: "column",
            alignItems: "center",
            justifyContent: "center",
            zIndex: 35,
            opacity: bumperAlpha,
            pointerEvents: "none",
          }}
        >
          <div style={{ color: pal.primary, fontSize: 26, fontWeight: 900, letterSpacing: 4.5, marginBottom: 16 }}>
            {ch.label} • {ch.timestamp}
          </div>
          <div style={{ color: "#ffffff", fontSize: 64, fontWeight: 900, textAlign: "center", maxWidth: 1200, padding: "0 60px" }}>
            {ch.title}
          </div>
        </AbsoluteFill>
      )}

      {/* Adaptive lower-third captions styled by full editing spec */}
      <SelectionCaption
        captions={props.captions || []}
        palette={pal}
        animationStyle={props.captionAnimation || "selection_snap"}
        fontStyle={fontStyle}
        highlightColor={props.highlightColor}
        keywordPopScale={props.keywordPopScale}
        textWordCountMax={props.textWordCountMax}
        top={892}
        left={hostOnLeft ? 640 : 60}
        right={hostOnLeft ? 60 : 640}
        fontSize={40}
        maxWidth={1120}
      />

      {/* Locked 2D MojaWire host artwork (only wrapper position/scale adapts via hostPosition) */}
      <div
        style={{
          position: "absolute",
          [hostOnLeft ? "left" : "right"]: hostPosition === "pip" ? -40 : hostPosition === "corner" ? -80 : -120,
          bottom: hostPosition === "pip" ? -10 : -24,
          width: 780,
          height: 760,
          pointerEvents: "none",
          zIndex: 25,
          transform:
            hostPosition === "pip"
              ? `${hostOnLeft ? "scaleX(-1) " : ""}scale(0.68)`
              : hostPosition === "corner"
              ? `${hostOnLeft ? "scaleX(-1) " : ""}scale(0.84)`
              : hostOnLeft
              ? "scaleX(-1) scale(0.96)"
              : "scale(0.96)",
          transformOrigin: "50% 100%",
        }}
      >
        <Presenter
          pose={ch.pose || "explaining"}
          poseStartSec={ch.startSec}
          palette={pal}
          wordTimings={props.wordTimings}
        />
      </div>

      {/* Bottom chapter pill timeline */}
      <div
        style={{
          position: "absolute",
          bottom: 24,
          left: 60,
          right: 60,
          display: "flex",
          gap: 10,
          zIndex: 32,
        }}
      >
        {chapters.map((c, idx) => {
          const isCur = idx === activeIdx;
          const isPast = idx < activeIdx;
          return (
            <div
              key={c.id}
              style={{
                flex: Math.max(0.6, (c.endSec - c.startSec) / 60),
                height: 8,
                borderRadius: 99,
                backgroundColor: isCur ? pal.primary : isPast ? "rgba(255,255,255,0.48)" : "rgba(255,255,255,0.16)",
                boxShadow: isCur ? `0 0 14px ${pal.glow}` : "none",
              }}
            />
          );
        })}
      </div>
    </AbsoluteFill>
  );
};
