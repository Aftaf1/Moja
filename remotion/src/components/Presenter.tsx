import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PresenterPose, WordTiming } from "../types";
import { SPRING_BOUNCY } from "../utils/animation";

interface PresenterProps {
  pose: PresenterPose;
  poseStartSec: number;
  cueStartSec?: number;
  palette: AccentPalette;
  wordTimings?: WordTiming[];
}

type MouthShape = "closed" | "half" | "open" | "wide_e" | "round_o";

const pickMouthShape = (
  wordTimings: WordTiming[] | undefined,
  time: number
): { shape: MouthShape; energy: number; stressed: boolean } => {
  if (!wordTimings || wordTimings.length === 0) {
    const wave = Math.sin(time * 9.0);
    return {
      shape: wave > 0.35 ? "open" : wave > -0.2 ? "half" : "closed",
      energy: wave > 0 ? 0.55 : 0.12,
      stressed: false,
    };
  }
  const active = wordTimings.find((w) => time >= w.start && time <= w.end);
  if (!active) {
    return { shape: "closed", energy: 0, stressed: false };
  }
  const w = active.word.toLowerCase().replace(/[^a-z0-9$%]/g, "");
  const dur = Math.max(0.06, active.end - active.start);
  const u = (time - active.start) / dur;
  const stressed = w.length >= 6 || /\d|\$|%/.test(w);

  if (u < 0.1 || u > 0.9) return { shape: "half", energy: 0.45, stressed };
  if (/[ou]/.test(w) && (u > 0.3 && u < 0.72)) {
    return { shape: "round_o", energy: 0.85, stressed };
  }
  if (/[ei]/.test(w) && w.length >= 3 && u > 0.25 && u < 0.68) {
    return { shape: "wide_e", energy: 0.78, stressed };
  }
  return {
    shape: u > 0.2 && u < 0.78 ? "open" : "half",
    energy: stressed ? 1.0 : 0.82,
    stressed,
  };
};

/**
 * Overlaid 2D MojaWire host (clean-shaven, dark bomber jacket with signature
 * cyan/amber trim, matching @mojawire) — zero split-screen box dividers,
 * dynamic theme-matched holographic rim lighting from the screen above,
 * grounded foreground drop shadow, and gestures synced to sub-frames & speech.
 */
export const Presenter: React.FC<PresenterProps> = ({
  pose,
  poseStartSec,
  cueStartSec,
  palette,
  wordTimings,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / Math.max(1, fps);

  const activeCueSec = Math.max(0, cueStartSec ?? poseStartSec);
  const poseFrame = Math.max(0, (time - activeCueSec) * fps);
  const poseSpring = spring({
    frame: poseFrame,
    fps,
    config: SPRING_BOUNCY,
  });

  const { shape: mouth, energy, stressed } = pickMouthShape(wordTimings, time);

  // Subtle natural idle breathing + slight voiceover-synced torso lean
  const breatheY = Math.sin(time * 2.1) * 4.2 - energy * (stressed ? 3.5 : 1.5);
  const leanTarget =
    pose === "thinking_chin" ? -1.8 : pose === "pointing_up" ? 1.6 : pose === "thumbs_up" ? 1.1 : 0;
  const torsoLean = leanTarget + Math.sin(time * 1.4) * 0.7 + (stressed ? 1.1 * Math.sin(time * 6) : 0);

  // Natural blinking rhythm (varies slightly every ~3.4s)
  const blinkCycle = time % 3.4;
  const eyeOpen =
    blinkCycle > 3.22 && blinkCycle < 3.36
      ? interpolate(blinkCycle, [3.22, 3.29, 3.36], [1, 0.08, 1])
      : 1;

  // Expressive head tilt + speech emphasis nod
  const baseTilt = pose === "thinking_chin" ? -4.8 : pose === "pointing_up" ? 3.4 : pose === "thumbs_up" ? -2.0 : 0.8;
  const headTilt = baseTilt + Math.sin(time * 1.65) * 1.3;
  const headY = Math.sin(time * 2.1 + 0.5) * 2.2 - energy * (stressed ? 4.4 : 2.2);

  // Eyebrow micro-expressions
  const browLift = energy * 2.8 + (stressed ? 2.5 : 0);
  const leftBrowY =
    pose === "thinking_chin" ? 1.5 : pose === "pointing_up" ? -6 - browLift : -2.5 - browLift;
  const rightBrowY =
    pose === "thinking_chin" ? -7.5 : pose === "pointing_up" ? -6 - browLift : -2.5 - browLift;
  const leftBrowRot = pose === "thinking_chin" ? 5 : 0;
  const rightBrowRot = pose === "thinking_chin" ? -6 : 0;

  // Dynamic theme-matched overhead holographic rim lighting
  const auraColor = palette.primary || "#22d3ee";
  const rimSecondary = palette.secondary || "#f59e0b";
  const rimBoost = 0.74 + energy * 0.2 + (poseFrame < 10 ? 0.14 : 0);

  return (
    <div
      style={{
        position: "absolute",
        bottom: -18,
        left: 0,
        right: 0,
        height: 748,
        display: "flex",
        justifyContent: "center",
        alignItems: "flex-end",
        pointerEvents: "none",
        zIndex: 15,
      }}
    >
      {/* Overhead holographic studio rim glow + grounded shadow behind host */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          bottom: 42,
          width: 680,
          height: 570,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${auraColor}34 0%, ${rimSecondary}18 46%, transparent 72%)`,
          filter: "blur(50px)",
        }}
      />

      <svg
        width="712"
        height="712"
        viewBox="0 0 600 600"
        style={{
          overflow: "visible",
          transform: `translateY(${breatheY}px) rotate(${torsoLean}deg)`,
          transformOrigin: "300px 580px",
          filter: `drop-shadow(0 28px 56px rgba(1, 3, 10, 0.88)) drop-shadow(0 -6px 26px ${auraColor}28)`,
        }}
      >
        <defs>
          <linearGradient id="pSkinMain" x1="0" y1="0" x2="0.8" y2="1">
            <stop offset="0%" stopColor="#fde0c3" />
            <stop offset="68%" stopColor="#f3bd91" />
            <stop offset="100%" stopColor="#e39d70" />
          </linearGradient>
          <linearGradient id="pSkinCel" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#dca076" />
            <stop offset="100%" stopColor="#c78358" />
          </linearGradient>
          <linearGradient id="pHairBase" x1="0.15" y1="0" x2="0.85" y2="1">
            <stop offset="0%" stopColor="#262f42" />
            <stop offset="55%" stopColor="#161c28" />
            <stop offset="100%" stopColor="#0d111a" />
          </linearGradient>
          <linearGradient id="pHairShine" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="rgba(255,255,255,0)" />
            <stop offset="45%" stopColor={auraColor} stopOpacity="0.52" />
            <stop offset="65%" stopColor="#ffffff" stopOpacity="0.28" />
            <stop offset="100%" stopColor="rgba(255,255,255,0)" />
          </linearGradient>
          <linearGradient id="pJacketFront" x1="0" y1="0" x2="0.6" y2="1">
            <stop offset="0%" stopColor="#293548" />
            <stop offset="55%" stopColor="#182132" />
            <stop offset="100%" stopColor="#0f1624" />
          </linearGradient>
          <linearGradient id="pJacketShade" x1="0" y1="0" x2="1" y2="0.8">
            <stop offset="0%" stopColor="#121a28" />
            <stop offset="100%" stopColor="#0c121e" />
          </linearGradient>
          <linearGradient id="pTeeGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#f8fafc" />
            <stop offset="65%" stopColor="#e2e8f0" />
            <stop offset="100%" stopColor="#cbd5e1" />
          </linearGradient>
          <radialGradient id="pFingerAura" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor={auraColor} stopOpacity="0.28" />
            <stop offset="60%" stopColor={auraColor} stopOpacity="0.09" />
            <stop offset="100%" stopColor={auraColor} stopOpacity="0" />
          </radialGradient>
        </defs>

        {/* --- Back Collar Hood Silhouette --- */}
        <path
          d="M214 358 C240 326, 360 326, 386 358 C402 380, 376 406, 300 406 C224 406, 198 380, 214 358 Z"
          fill="#101724"
          stroke="#070b13"
          strokeWidth="3"
        />

        {/* --- Left Tapered Sleeve (Natural Cloth Polygon) --- */}
        {pose === "explaining" ? (
          <g
            transform={`translate(${interpolate(poseSpring, [0, 1], [12, 0])}, ${
              Math.sin(time * 3.6) * (3 + energy * 3)
            })`}
          >
            {/* Tapered forearm sleeve emerging smoothly from outer shoulder */}
            <path
              d="M174 378 L122 480 L162 498 L196 420 Z"
              fill="url(#pJacketShade)"
              stroke="#070b13"
              strokeWidth="3"
              strokeLinejoin="round"
            />
            {/* Soft sleeve fold cel highlight */}
            <path d="M174 388 L132 474 L144 480 L184 402 Z" fill="rgba(255,255,255,0.06)" />
            {/* Ribbed knit cuff */}
            <path
              d="M118 474 L164 494 L156 512 L110 492 Z"
              fill="#1f293b"
              stroke="#070b13"
              strokeWidth="2.8"
              strokeLinejoin="round"
            />
            {/* Refined open explaining left hand */}
            <g transform="translate(124, 466) rotate(-18)">
              <path
                d="M-19 20 C-22 2, -16 -14, 0 -14 C15 -14, 21 -1, 19 20 C17 31, -15 32, -19 20 Z"
                fill="url(#pSkinMain)"
                stroke="#111621"
                strokeWidth="2.8"
              />
              {/* Thumb angled gently */}
              <path
                d="M15 4 C26 0, 32 -12, 26 -19 C21 -23, 14 -13, 12 -2 Z"
                fill="url(#pSkinMain)"
                stroke="#111621"
                strokeWidth="2.5"
              />
              {/* Tapered natural fingers */}
              <path d="M-17 -10 L-19 -36 C-19 -41 -11 -41 -10 -36 L-9 -10 Z" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.3" />
              <path d="M-8 -13 L-9 -44 C-9 -49 -1 -49 0 -44 L1 -13 Z" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.3" />
              <path d="M2 -12 L2 -41 C2 -46 10 -46 10 -41 L10 -12 Z" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.3" />
              <path d="M11 -9 L13 -31 C13 -36 20 -35 19 -30 L17 -7 Z" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.3" />
              <path d="M-9 10 Q0 4 9 11" fill="none" stroke="#c98d66" strokeWidth="2" strokeLinecap="round" />
            </g>
          </g>
        ) : (
          <path
            d="M180 374 C146 404, 130 482, 126 614 L204 614 C208 524, 214 452, 218 400 Z"
            fill="url(#pJacketShade)"
            stroke="#070b13"
            strokeWidth="3"
          />
        )}

        {/* --- Right Relaxed Sleeve when arm isn't actively posed --- */}
        {pose === "explaining" ? null : (
          <path
            d="M420 374 C454 404, 470 482, 474 614 L396 614 C392 524, 386 452, 382 400 Z"
            fill="url(#pJacketShade)"
            stroke="#070b13"
            strokeWidth="3"
            opacity="0.32"
          />
        )}

        {/* --- Torso: Open Layered Zip-Jacket + Crewneck Tee (Cel-Shaded) --- */}
        <g>
          <path
            d="M174 378 C202 348, 238 340, 300 340 C362 340, 398 348, 426 378 L462 614 L138 614 Z"
            fill="url(#pJacketFront)"
            stroke="#070b13"
            strokeWidth="3.2"
          />
          {/* White crewneck tee */}
          <path
            d="M242 338 C264 384, 336 384, 358 338 L374 614 L226 614 Z"
            fill="url(#pTeeGrad)"
          />
          {/* Subtle tee shadow directly beneath collar */}
          <path
            d="M244 342 C266 386, 334 386, 356 342 L358 358 C334 398, 266 398, 242 358 Z"
            fill="rgba(15, 23, 42, 0.12)"
          />
          {/* Left jacket lapel panel */}
          <path
            d="M174 378 C202 348, 234 340, 250 340 L264 614 L138 614 Z"
            fill="url(#pJacketFront)"
            stroke="#070b13"
            strokeWidth="2.8"
          />
          {/* Right jacket lapel panel */}
          <path
            d="M426 378 C398 348, 366 340, 350 340 L336 614 L462 614 Z"
            fill="url(#pJacketFront)"
            stroke="#070b13"
            strokeWidth="2.8"
          />
          {/* Cel-shaded inner lapel crease shadows */}
          <path d="M236 348 L252 612 L264 612 L250 340 Z" fill="rgba(5, 8, 16, 0.28)" />
          <path d="M364 348 L348 612 L336 612 L350 340 Z" fill="rgba(5, 8, 16, 0.28)" />
          {/* Crisp zipper edge highlights */}
          <line x1="252" y1="364" x2="265" y2="610" stroke="rgba(148,163,184,0.38)" strokeWidth="2.8" />
          <line x1="348" y1="364" x2="335" y2="610" stroke="rgba(148,163,184,0.38)" strokeWidth="2.8" />
          {/* Signature @mojawire bomber cyan/amber lapel piping */}
          <line x1="246" y1="358" x2="259" y2="608" stroke="#22d3ee" strokeWidth="2.4" strokeOpacity="0.62" />
          <line x1="354" y1="358" x2="341" y2="608" stroke="#f59e0b" strokeWidth="2.4" strokeOpacity="0.58" />
          {/* Subtle fabric fold highlights */}
          <path d="M196 452 Q216 492 210 558" fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="3.5" strokeLinecap="round" />
          <path d="M404 452 Q384 492 390 558" fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="3.5" strokeLinecap="round" />
          {/* Dynamic theme-matched overhead holographic rim light along shoulders */}
          <path
            d="M174 382 C198 351, 228 342, 250 342"
            fill="none"
            stroke={auraColor}
            strokeWidth="4.6"
            strokeLinecap="round"
            opacity={rimBoost}
          />
          <path
            d="M426 382 C402 351, 372 342, 350 342"
            fill="none"
            stroke={rimSecondary}
            strokeWidth="4.4"
            strokeLinecap="round"
            opacity={rimBoost * 0.9}
          />
          {/* Subtle signature cyan/amber inner collar accent */}
          <path
            d="M214 358 C236 336, 260 331, 282 332"
            fill="none"
            stroke="#22d3ee"
            strokeWidth="2.6"
            strokeLinecap="round"
            opacity="0.72"
          />
          <path
            d="M386 358 C364 336, 340 331, 318 332"
            fill="none"
            stroke="#f59e0b"
            strokeWidth="2.6"
            strokeLinecap="round"
            opacity="0.68"
          />
        </g>

        {/* --- Neck & Head (Cel-Shaded Proportions & Layered Hair) --- */}
        <g transform={`translate(300, 326) rotate(${headTilt}) translate(-300, -326) translate(0, ${headY})`}>
          {/* Neck */}
          <path
            d="M272 288 L328 288 L334 362 C314 375, 286 375, 266 362 Z"
            fill="url(#pSkinCel)"
            stroke="#0d121d"
            strokeWidth="3"
          />
          {/* Chin cast shadow on neck */}
          <path
            d="M270 296 Q300 328 330 296 L332 316 Q300 336 268 316 Z"
            fill="rgba(15, 23, 42, 0.24)"
          />

          {/* Hair back silhouette */}
          <path
            d="M214 206 C204 128, 240 82, 304 82 C368 82, 400 128, 388 208 C372 170, 228 170, 214 206 Z"
            fill="#101521"
            stroke="#070a12"
            strokeWidth="3.2"
          />

          {/* Ears with soft inner fold + subtle holo rim catch */}
          <g>
            <ellipse cx="218" cy="216" rx="14" ry="23" fill="url(#pSkinMain)" stroke="#0d121d" strokeWidth="3" />
            <path d="M215 206 C221 209, 222 223, 216 226" fill="none" stroke="#c38760" strokeWidth="2.4" strokeLinecap="round" />
            <path d="M206 205 C204 214, 205 224, 208 230" fill="none" stroke={auraColor} strokeWidth="2.2" strokeLinecap="round" opacity={rimBoost * 0.72} />
            <ellipse cx="382" cy="216" rx="14" ry="23" fill="url(#pSkinMain)" stroke="#0d121d" strokeWidth="3" />
            <path d="M385 206 C379 209, 378 223, 384 226" fill="none" stroke="#c38760" strokeWidth="2.4" strokeLinecap="round" />
            <path d="M394 205 C396 214, 395 224, 392 230" fill="none" stroke={rimSecondary} strokeWidth="2.2" strokeLinecap="round" opacity={rimBoost * 0.65} />
          </g>

          {/* Sculpted face shape */}
          <path
            d="M222 186 C222 122, 378 122, 378 186 C378 246, 358 284, 330 300 C312 310, 288 310, 270 300 C242 284, 222 246, 222 186 Z"
            fill="url(#pSkinMain)"
            stroke="#0d121d"
            strokeWidth="3.2"
          />
          {/* Subtle cel-shade right cheek plane */}
          <path
            d="M342 152 C368 170, 374 220, 354 268 C344 288, 326 300, 306 306 C334 294, 358 258, 360 202 C362 178, 354 162, 342 152 Z"
            fill="rgba(180, 108, 72, 0.14)"
          />
          {/* Warm soft blush */}
          <ellipse cx="254" cy="242" rx="16" ry="8" fill="rgba(244, 114, 182, 0.13)" />
          <ellipse cx="346" cy="242" rx="16" ry="8" fill="rgba(244, 114, 182, 0.13)" />

          {/* Sideburns + layered modern hair crown */}
          <path
            d="M216 202 C212 142, 234 96, 288 90 C334 85, 378 108, 386 168 C389 182, 388 198, 382 206 L376 196 C373 170, 362 154, 340 146 C314 136, 288 154, 256 152 C236 150, 226 166, 222 198 Z"
            fill="url(#pHairBase)"
            stroke="#070a12"
            strokeWidth="3.2"
            strokeLinejoin="round"
          />
          {/* Textured hair lock layering */}
          <path d="M254 126 C284 148, 322 146, 350 132 C334 156, 298 164, 260 150 Z" fill="#101521" />
          <path d="M236 138 C254 154, 274 156, 290 148" fill="none" stroke="rgba(255,255,255,0.08)" strokeWidth="3" strokeLinecap="round" />
          {/* Glossy holographic top-down crown rim highlight */}
          <path d="M240 112 C276 92, 326 93, 356 115" fill="none" stroke={auraColor} strokeWidth="3.8" strokeLinecap="round" opacity={rimBoost * 0.85} />
          <path d="M244 114 C276 96, 322 97, 352 117" fill="none" stroke="url(#pHairShine)" strokeWidth="6.5" strokeLinecap="round" />

          {/* Expressive sculpted eyebrows */}
          <path
            d="M245 186 Q262 176 279 184"
            fill="none"
            stroke="#161b26"
            strokeWidth="6.5"
            strokeLinecap="round"
            transform={`translate(0, ${leftBrowY}) rotate(${leftBrowRot} 262 182)`}
          />
          <path
            d="M321 184 Q338 176 355 186"
            fill="none"
            stroke="#161b26"
            strokeWidth="6.5"
            strokeLinecap="round"
            transform={`translate(0, ${rightBrowY}) rotate(${rightBrowRot} 338 182)`}
          />

          {/* Detailed blinking eyes */}
          {[262, 338].map((ex, i) => (
            <g key={i} transform={`translate(${ex}, 212) scale(1, ${eyeOpen})`}>
              <ellipse cx="0" cy="0" rx="13.5" ry="11.5" fill="#ffffff" stroke="#0d121d" strokeWidth="2.3" />
              <circle cx="0.5" cy="0.5" r="7.0" fill="#1e293b" />
              <circle cx="0.5" cy="0.5" r="3.8" fill="#050810" />
              <circle cx="-2.6" cy="-3.0" r="2.5" fill="#ffffff" />
              <circle cx="3.0" cy="2.5" r="1.2" fill="rgba(255,255,255,0.62)" />
              <path d="M-14.5 -3 Q0 -13.5 14.5 -3" fill="none" stroke="#0d121d" strokeWidth="4" strokeLinecap="round" />
            </g>
          ))}

          {/* Refined nose bridge & tip shadow */}
          <path
            d="M300 208 C298 223, 295 236, 298 242 C302 246, 309 245, 311 240"
            fill="none"
            stroke="#c1855e"
            strokeWidth="3.2"
            strokeLinecap="round"
          />

          {/* 5-state lip-sync mouth synced to edge-tts WordBoundary */}
          {mouth === "closed" && (
            <path d="M275 268 Q300 282 325 268" fill="none" stroke="#7c2d12" strokeWidth="4.5" strokeLinecap="round" />
          )}
          {mouth === "half" && (
            <g>
              <path d="M275 266 Q300 287 325 266 Z" fill="#651e1e" stroke="#3b1212" strokeWidth="2.6" />
              <path d="M281 267 Q300 271 319 267 L317 272 Q300 274 283 272 Z" fill="#f8fafc" />
            </g>
          )}
          {mouth === "open" && (
            <g>
              <path d="M273 263 Q300 296 327 263 Z" fill="#59181c" stroke="#381013" strokeWidth="2.8" />
              <path d="M280 265 Q300 269 320 265 L318 271 Q300 274 282 271 Z" fill="#f8fafc" />
              <ellipse cx="300" cy="281" rx="12.5" ry="5.5" fill="#fb7185" opacity="0.82" />
            </g>
          )}
          {mouth === "wide_e" && (
            <g>
              <rect x="272" y="264" width="56" height="17" rx="8.5" fill="#5c1b1d" stroke="#381013" strokeWidth="2.6" />
              <rect x="278" y="266" width="44" height="5.5" rx="2.7" fill="#f8fafc" />
            </g>
          )}
          {mouth === "round_o" && (
            <ellipse cx="300" cy="273" rx="12" ry="14" fill="#59181c" stroke="#381013" strokeWidth="2.8" />
          )}
        </g>

        {/* --- Foreground Tapered Right Sleeve & Hand Poses --- */}
        {pose === "pointing_up" && (
          <g
            transform={`translate(${interpolate(poseSpring, [0, 1], [16, 0])}, ${
              Math.sin(time * 4.0) * (3 + energy * 3)
            })`}
          >
            {/* Clean upper arm + forearm with rounded elbow joint */}
            <path
              d="M422 378 Q466 392 488 426 L496 286 L450 284 L444 374 L424 378 Z"
              fill="url(#pJacketShade)"
              stroke="#070b13"
              strokeWidth="3"
              strokeLinejoin="round"
            />
            <path
              d="M418 378 Q436 426 456 446 Q482 464 496 426 L492 396 L448 394 Z"
              fill="url(#pJacketShade)"
            />
            <path d="M476 410 L488 292 L478 290 L466 404 Z" fill="rgba(255,255,255,0.06)" />
            <path
              d="M448 278 L498 282 L496 300 L446 296 Z"
              fill="#1f293b"
              stroke="#070b13"
              strokeWidth="2.8"
              strokeLinejoin="round"
            />
            <g transform="translate(472, 244) rotate(-6)">
              <rect x="-18" y="-8" width="42" height="40" rx="15" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.8" />
              <path d="M-12 -6 L-12 -60 C-12 -67 1 -67 1 -60 L1 -6 Z" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.8" />
              <rect x="4" y="-5" width="18" height="10.5" rx="5.2" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.2" />
              <rect x="4" y="6" width="17" height="10.5" rx="5.2" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.2" />
              <rect x="3" y="17" width="15" height="9.5" rx="4.7" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.2" />
              <circle cx="-5.5" cy="-70" r={12 + Math.sin(time * 4) * 1.4} fill="url(#pFingerAura)" opacity="0.58" />
            </g>
          </g>
        )}

        {pose === "thinking_chin" && (
          <g transform={`translate(0, ${interpolate(poseSpring, [0, 1], [18, 0])})`}>
            <path
              d="M418 380 Q462 414 452 456 Q436 488 408 468 L342 332 L366 318 L422 418 Z"
              fill="url(#pJacketShade)"
              stroke="#070b13"
              strokeWidth="3"
              strokeLinejoin="round"
            />
            <g transform="translate(334, 304) rotate(22)">
              <ellipse cx="0" cy="4" rx="24" ry="18" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.8" />
              <rect x="-28" y="-11" width="26" height="10" rx="5" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.4" />
              <rect x="-22" y="-1" width="22" height="9.5" rx="4.7" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.2" />
            </g>
          </g>
        )}

        {pose === "explaining" && (
          <g
            transform={`translate(${interpolate(poseSpring, [0, 1], [-12, 0])}, ${
              Math.cos(time * 3.6) * (3 + energy * 3)
            })`}
          >
            <path
              d="M426 378 L478 480 L438 498 L404 420 Z"
              fill="url(#pJacketShade)"
              stroke="#070b13"
              strokeWidth="3"
              strokeLinejoin="round"
            />
            <path d="M426 388 L468 474 L456 480 L416 402 Z" fill="rgba(255,255,255,0.06)" />
            <path
              d="M482 474 L436 494 L444 512 L490 492 Z"
              fill="#1f293b"
              stroke="#070b13"
              strokeWidth="2.8"
              strokeLinejoin="round"
            />
            <g transform="translate(476, 466) rotate(18)">
              <path
                d="M-19 20 C-21 -1, -15 -14, 0 -14 C16 -14, 22 2, 19 20 C15 32, -17 31, -19 20 Z"
                fill="url(#pSkinMain)"
                stroke="#111621"
                strokeWidth="2.8"
              />
              <path
                d="M-15 4 C-26 0, -32 -12, -26 -19 C-21 -23, -14 -13, -12 -2 Z"
                fill="url(#pSkinMain)"
                stroke="#111621"
                strokeWidth="2.5"
              />
              <path d="M-17 -9 L-19 -30 C-20 -35 -13 -36 -13 -31 L-11 -7 Z" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.3" />
              <path d="M-10 -12 L-10 -41 C-10 -46 -2 -46 -2 -41 L-2 -12 Z" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.3" />
              <path d="M-1 -13 L0 -44 C1 -49 9 -49 9 -44 L8 -13 Z" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.3" />
              <path d="M9 -10 L10 -36 C11 -41 19 -41 19 -36 L17 -10 Z" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.3" />
              <path d="M-9 11 Q0 4 9 10" fill="none" stroke="#c98d66" strokeWidth="2" strokeLinecap="round" />
            </g>
          </g>
        )}

        {pose === "thumbs_up" && (
          <g
            transform={`translate(${interpolate(poseSpring, [0, 1], [14, 0])}, ${
              Math.sin(time * 3.8) * 3.2
            })`}
          >
            <path
              d="M422 378 Q468 398 486 436 L496 356 L450 352 L444 402 L424 378 Z"
              fill="url(#pJacketShade)"
              stroke="#070b13"
              strokeWidth="3"
              strokeLinejoin="round"
            />
            <path
              d="M418 378 Q438 430 458 450 Q482 466 494 432 L490 402 L448 398 Z"
              fill="url(#pJacketShade)"
            />
            <path
              d="M448 348 L498 352 L496 370 L446 366 Z"
              fill="#1f293b"
              stroke="#070b13"
              strokeWidth="2.8"
              strokeLinejoin="round"
            />
            <g transform="translate(474, 326) rotate(-6)">
              <rect x="-17" y="-8" width="44" height="40" rx="15" fill="url(#pSkinMain)" stroke="#111621" strokeWidth="2.8" />
              <line x1="2" y1="2" x2="25" y2="2" stroke="#c28660" strokeWidth="2.3" strokeLinecap="round" />
              <line x1="2" y1="12" x2="25" y2="12" stroke="#c28660" strokeWidth="2.3" strokeLinecap="round" />
              <line x1="2" y1="22" x2="23" y2="22" stroke="#c28660" strokeWidth="2.3" strokeLinecap="round" />
              <path
                d="M-15 -1 C-19 -24, -15 -49, -2 -49 C10 -49, 11 -24, 7 -1 Z"
                fill="url(#pSkinMain)"
                stroke="#111621"
                strokeWidth="2.8"
                strokeLinejoin="round"
              />
              <circle cx="-2" cy="-58" r={12 + Math.sin(time * 4) * 1.4} fill="url(#pFingerAura)" opacity="0.56" />
            </g>
          </g>
        )}
      </svg>
    </div>
  );
};
