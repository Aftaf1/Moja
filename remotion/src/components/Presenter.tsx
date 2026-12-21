import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PresenterPose, WordTiming } from "../types";
import { SPRING_BOUNCY, SPRING_SMOOTH } from "../utils/animation";

interface PresenterProps {
  pose: PresenterPose;
  poseStartSec: number;
  palette: AccentPalette;
  wordTimings: WordTiming[];
}

type MouthState = "closed" | "half" | "open" | "wide_e" | "round_o";

const getSpeechCue = (time: number, wordTimings: WordTiming[]) => {
  const active = wordTimings.find((w) => time >= w.start && time <= w.end);
  if (!active) {
    return { mouth: "closed" as MouthState, energy: 0 };
  }

  const word = active.word.toLowerCase().replace(/[^a-z0-9]/g, "");
  const dur = Math.max(0.08, active.end - active.start);
  const progress = (time - active.start) / dur;
  const syllables = Math.max(1, Math.min(3, Math.ceil(word.length / 4)));
  const pulse = Math.sin(progress * Math.PI * syllables);

  if (pulse < 0.16) return { mouth: "closed" as MouthState, energy: 0.25 };
  if (/[ou]/.test(word) && progress > 0.2 && progress < 0.72 && word.length <= 7) {
    return { mouth: "round_o" as MouthState, energy: 0.85 };
  }
  if (/[ei]/.test(word) && pulse > 0.55) {
    return { mouth: "wide_e" as MouthState, energy: 0.9 };
  }
  if (pulse > 0.6) return { mouth: "open" as MouthState, energy: 1.0 };
  return { mouth: "half" as MouthState, energy: 0.6 };
};

export const Presenter: React.FC<PresenterProps> = ({
  pose,
  poseStartSec,
  palette,
  wordTimings,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const time = frame / fps;

  const { mouth, energy } = getSpeechCue(time, wordTimings);

  // Smooth spring transitions on pose switches
  const poseSpring = spring({
    frame: Math.max(0, frame - poseStartSec * fps),
    fps,
    config: SPRING_BOUNCY,
  });
  const headSpring = spring({
    frame: Math.max(0, frame - poseStartSec * fps - 2),
    fps,
    config: SPRING_SMOOTH,
  });

  // Living breathing + cadence-driven torso lean & head nods
  const breathe = Math.sin(time * 2.1);
  const bodyY = breathe * 4.2;
  const speechNod = energy * Math.sin(time * 10.5) * 2.4;
  const torsoLean =
    (pose === "pointing_up" ? 1.8 : pose === "thinking_chin" ? -1.4 : pose === "thumbs_up" ? 1.2 : 0) *
      headSpring +
    Math.sin(time * 1.1) * 0.9;

  const headTilt =
    (pose === "thinking_chin"
      ? -5.0
      : pose === "pointing_up"
      ? 2.8
      : pose === "thumbs_up"
      ? 1.8
      : Math.sin(time * 1.4) * 1.5) *
      headSpring +
    speechNod * 0.65;

  const headY = bodyY * 0.4 + Math.abs(speechNod) * 1.1;

  // Natural asymmetric eye blink roughly every 3.5s
  const blinkCycle = time % 3.5;
  const eyeOpen =
    blinkCycle > 3.3 && blinkCycle < 3.44
      ? interpolate(blinkCycle, [3.3, 3.36, 3.44], [1, 0.08, 1])
      : 1;

  // Expressive eyebrow offsets
  const leftBrowY =
    pose === "thinking_chin" ? -3.5 : pose === "pointing_up" ? -3 : -energy * 2.2;
  const rightBrowY =
    pose === "thinking_chin" ? 1.0 : pose === "pointing_up" ? -4.5 : -energy * 2.2;
  const leftBrowRot = pose === "thinking_chin" ? -7 : pose === "pointing_up" ? -3 : 0;
  const rightBrowRot = pose === "thinking_chin" ? 5 : pose === "pointing_up" ? 4 : 0;

  return (
    <div
      style={{
        position: "absolute",
        bottom: -24,
        left: 0,
        right: 0,
        height: 690,
        display: "flex",
        justifyContent: "center",
        alignItems: "flex-end",
        pointerEvents: "none",
        zIndex: 15,
      }}
    >
      {/* Warm diffused rim backlight tying host naturally into the backdrop */}
      <div
        style={{
          position: "absolute",
          bottom: 40,
          width: 720,
          height: 580,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${palette.glow} 0%, rgba(15,23,42,0) 66%)`,
          opacity: 0.24 + energy * 0.16,
          filter: "blur(46px)",
          transform: `translateY(${bodyY * 0.3}px)`,
        }}
      />

      <svg
        width="680"
        height="680"
        viewBox="0 0 600 600"
        style={{
          overflow: "visible",
          transform: `translateY(${bodyY}px) rotate(${torsoLean}deg)`,
          transformOrigin: "50% 95%",
          filter: "drop-shadow(0 28px 46px rgba(2, 6, 18, 0.78))",
        }}
      >
        <defs>
          <linearGradient id="skinMain" x1="0.15" y1="0" x2="0.85" y2="1">
            <stop offset="0%" stopColor="#f8d2b0" />
            <stop offset="65%" stopColor="#ebbc93" />
            <stop offset="100%" stopColor="#d89d72" />
          </linearGradient>
          <linearGradient id="skinShadow" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#d5996e" />
            <stop offset="100%" stopColor="#be7f57" />
          </linearGradient>
          <linearGradient id="hairBase" x1="0.2" y1="0" x2="0.8" y2="1">
            <stop offset="0%" stopColor="#2e3547" />
            <stop offset="55%" stopColor="#1b202e" />
            <stop offset="100%" stopColor="#0f131d" />
          </linearGradient>
          <linearGradient id="jacketMain" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#263147" />
            <stop offset="48%" stopColor="#182133" />
            <stop offset="100%" stopColor="#0f1524" />
          </linearGradient>
          <linearGradient id="jacketSleeve" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#222d42" />
            <stop offset="100%" stopColor="#111928" />
          </linearGradient>
          <linearGradient id="teeGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#f8fafc" />
            <stop offset="100%" stopColor="#cbd5e1" />
          </linearGradient>
          <linearGradient id="hairShine" x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor="rgba(255,255,255,0)" />
            <stop offset="48%" stopColor={palette.primary} stopOpacity="0.45" />
            <stop offset="100%" stopColor="rgba(255,255,255,0)" />
          </linearGradient>
        </defs>

        {/* --- Back Hoodie Collar Volume --- */}
        <path
          d="M210 356 C236 330, 364 330, 390 356 C410 378, 384 402, 300 402 C216 402, 190 378, 210 356 Z"
          fill="#121827"
          stroke="#0a0e18"
          strokeWidth="3.5"
        />

        {/* --- Left Arm (Behind / Explaining) --- */}
        {pose === "explaining" ? (
          <g
            transform={`translate(${interpolate(poseSpring, [0, 1], [14, 0])}, ${
              Math.sin(time * 3.8) * (3 + energy * 3)
            })`}
          >
            {/* Upper & lower sleeve curving out cleanly from shoulder */}
            <path
              d="M172 414 C128 456, 114 486, 128 524"
              fill="none"
              stroke="url(#jacketSleeve)"
              strokeWidth="54"
              strokeLinecap="round"
            />
            {/* Sleeve cuff */}
            <path
              d="M108 518 L150 506"
              stroke="#1f2a3e"
              strokeWidth="16"
              strokeLinecap="round"
            />
            {/* Expressive open left palm with separated fingers */}
            <g transform="translate(122, 488) rotate(-20)">
              <path
                d="M-22 20 C-26 -2, -16 -18, 0 -18 C16 -18, 24 -4, 22 18 C20 34, -16 36, -22 20 Z"
                fill="url(#skinMain)"
                stroke="#0f1522"
                strokeWidth="3"
              />
              <path
                d="M16 4 C28 0, 35 -12, 28 -20 C22 -25, 14 -14, 12 -2 Z"
                fill="url(#skinMain)"
                stroke="#0f1522"
                strokeWidth="2.6"
              />
              <rect x="-20" y="-40" width="9.5" height="27" rx="4.7" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.3" />
              <rect x="-9" y="-48" width="10" height="33" rx="5" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.3" />
              <rect x="2" y="-45" width="9.5" height="31" rx="4.7" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.3" />
              <rect x="12" y="-34" width="8.5" height="23" rx="4.2" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.3" />
              <path d="M-9 8 Q2 4 11 12" fill="none" stroke="#c88d65" strokeWidth="2.2" strokeLinecap="round" />
            </g>
          </g>
        ) : (
          <path
            d="M184 374 C144 402, 128 474, 134 612 L208 612 C208 530, 212 458, 218 404 Z"
            fill="url(#jacketSleeve)"
            stroke="#0a0e18"
            strokeWidth="3.5"
          />
        )}

        {/* --- Right Relaxed Sleeve Base when arm isn't raised forward --- */}
        {pose !== "explaining" && (
          <path
            d="M416 374 C456 402, 472 474, 466 612 L392 612 C392 530, 388 458, 382 404 Z"
            fill="url(#jacketSleeve)"
            stroke="#0a0e18"
            strokeWidth="3.5"
            opacity={pose === "pointing_up" || pose === "thumbs_up" || pose === "thinking_chin" ? 0.35 : 1}
          />
        )}

        {/* --- Casual Layered Zip-Jacket / Torso (natural sloped shoulders) --- */}
        <g>
          <path
            d="M168 386 C198 352, 232 342, 300 342 C368 342, 402 352, 432 386 L468 612 L132 612 Z"
            fill="url(#jacketMain)"
            stroke="#0b101b"
            strokeWidth="3.5"
          />
          {/* Inner off-white crewneck tee */}
          <path
            d="M244 338 C264 388, 336 388, 356 338 L374 612 L226 612 Z"
            fill="url(#teeGrad)"
          />
          {/* Left & right jacket front panels overlapping tee */}
          <path
            d="M168 386 C198 352, 232 342, 250 342 L268 612 L132 612 Z"
            fill="url(#jacketMain)"
            stroke="#0a0e18"
            strokeWidth="3"
          />
          <path
            d="M432 386 C402 352, 368 342, 350 342 L332 612 L468 612 Z"
            fill="url(#jacketMain)"
            stroke="#0a0e18"
            strokeWidth="3"
          />
          {/* Zipper seam highlights */}
          <line x1="252" y1="366" x2="269" y2="608" stroke="rgba(148,163,184,0.34)" strokeWidth="3.5" />
          <line x1="348" y1="366" x2="331" y2="608" stroke="rgba(148,163,184,0.34)" strokeWidth="3.5" />
          {/* Natural shoulder rim lighting matching story palette */}
          <path
            d="M174 382 C202 354, 230 346, 252 346"
            fill="none"
            stroke={palette.primary}
            strokeWidth="4.5"
            strokeLinecap="round"
            opacity="0.72"
          />
          <path
            d="M426 382 C398 354, 370 346, 348 346"
            fill="none"
            stroke={palette.secondary}
            strokeWidth="4"
            strokeLinecap="round"
            opacity="0.6"
          />
          {/* Minimal fabric fold shading lines */}
          <path d="M198 460 Q220 492 214 548" fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="4" strokeLinecap="round" />
          <path d="M402 460 Q380 492 386 548" fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth="4" strokeLinecap="round" />
        </g>

        {/* --- Neck & Head (human proportions + expressive face) --- */}
        <g transform={`translate(300, 326) rotate(${headTilt}) translate(-300, -326) translate(0, ${headY})`}>
          {/* Neck */}
          <path
            d="M270 290 L330 290 L336 364 C314 378, 286 378, 264 364 Z"
            fill="url(#skinShadow)"
            stroke="#0e1420"
            strokeWidth="3.2"
          />
          {/* Soft jawline shadow cast under chin */}
          <ellipse cx="300" cy="316" rx="34" ry="15" fill="rgba(15,23,42,0.22)" />

          {/* Hair back volume */}
          <path
            d="M212 204 C202 126, 240 82, 304 82 C368 82, 402 128, 390 208 C374 170, 226 170, 212 204 Z"
            fill="#121723"
            stroke="#090d16"
            strokeWidth="3.5"
          />

          {/* Ears with inner depth */}
          <g>
            <ellipse cx="215" cy="216" rx="15" ry="25" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="3.2" />
            <path d="M212 206 C219 208, 220 224, 213 227" fill="none" stroke="#c58962" strokeWidth="2.6" strokeLinecap="round" />
            <ellipse cx="385" cy="216" rx="15" ry="25" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="3.2" />
            <path d="M388 206 C381 208, 380 224, 387 227" fill="none" stroke="#c58962" strokeWidth="2.6" strokeLinecap="round" />
          </g>

          {/* Sculpted face & subtle jawline */}
          <path
            d="M220 186 C220 120, 380 120, 380 186 C380 248, 360 286, 330 302 C312 312, 288 312, 270 302 C240 286, 220 248, 220 186 Z"
            fill="url(#skinMain)"
            stroke="#0e1420"
            strokeWidth="3.6"
          />

          {/* Soft cheek warmth */}
          <ellipse cx="252" cy="242" rx="18" ry="9" fill="rgba(244, 114, 182, 0.14)" />
          <ellipse cx="348" cy="242" rx="18" ry="9" fill="rgba(244, 114, 182, 0.14)" />

          {/* Layered modern hair crown & styled swoop bangs */}
          <path
            d="M214 202 C210 144, 232 98, 286 92 C332 86, 378 108, 388 168 C391 182, 390 198, 384 206 C380 176, 366 156, 344 148 C316 138, 290 156, 256 154 C234 152, 224 166, 214 202 Z"
            fill="url(#hairBase)"
            stroke="#0a0e17"
            strokeWidth="3.5"
            strokeLinejoin="round"
          />
          {/* Subtle textured front lock */}
          <path
            d="M262 126 C292 146, 326 144, 348 134 C332 158, 298 164, 266 152 Z"
            fill="#141925"
          />
          {/* Soft crown specular rim shine */}
          <path
            d="M242 114 C274 96, 322 96, 354 118"
            fill="none"
            stroke="url(#hairShine)"
            strokeWidth="7"
            strokeLinecap="round"
          />

          {/* Expressive sculpted eyebrows */}
          <path
            d="M244 186 Q262 176 280 184"
            fill="none"
            stroke="#1a1f2c"
            strokeWidth="7"
            strokeLinecap="round"
            transform={`translate(0, ${leftBrowY}) rotate(${leftBrowRot} 262 182)`}
          />
          <path
            d="M320 184 Q338 176 356 186"
            fill="none"
            stroke="#1a1f2c"
            strokeWidth="7"
            strokeLinecap="round"
            transform={`translate(0, ${rightBrowY}) rotate(${rightBrowRot} 338 182)`}
          />

          {/* Detailed eyes with sclera, iris, catchlights & blink lid */}
          {[262, 338].map((ex, i) => (
            <g key={i} transform={`translate(${ex}, 212) scale(1, ${eyeOpen})`}>
              <ellipse cx="0" cy="0" rx="14" ry="12" fill="#ffffff" stroke="#0f1522" strokeWidth="2.4" />
              <circle cx="0.5" cy="0.5" r="7.2" fill="#1e293b" />
              <circle cx="0.5" cy="0.5" r="4.0" fill="#050810" />
              <circle cx="-2.8" cy="-3.2" r="2.6" fill="#ffffff" />
              <circle cx="3.2" cy="2.6" r="1.2" fill="rgba(255,255,255,0.6)" />
              {/* Crisp upper lash line */}
              <path d="M-15 -3 Q0 -14 15 -3" fill="none" stroke="#111622" strokeWidth="4.2" strokeLinecap="round" />
            </g>
          ))}

          {/* Sculpted nose bridge + tip shadow */}
          <path
            d="M300 206 C298 222, 294 236, 297 242 C301 247, 309 246, 311 241"
            fill="none"
            stroke="#c58962"
            strokeWidth="3.4"
            strokeLinecap="round"
          />

          {/* 5-state lip-sync mouth synced to edge-tts WordBoundary */}
          {mouth === "closed" && (
            <path
              d="M274 268 Q300 282 326 268"
              fill="none"
              stroke="#7c2d12"
              strokeWidth="4.8"
              strokeLinecap="round"
            />
          )}
          {mouth === "half" && (
            <g>
              <path
                d="M274 266 Q300 288 326 266 Z"
                fill="#651e1e"
                stroke="#3b1212"
                strokeWidth="2.8"
              />
              <path d="M280 267 Q300 271 320 267 L318 272 Q300 274 282 272 Z" fill="#f8fafc" />
            </g>
          )}
          {mouth === "open" && (
            <g>
              <path
                d="M272 263 Q300 298 328 263 Z"
                fill="#59181c"
                stroke="#381013"
                strokeWidth="3"
              />
              <path d="M279 265 Q300 269 321 265 L319 271 Q300 274 281 271 Z" fill="#f8fafc" />
              <ellipse cx="300" cy="282" rx="13" ry="6" fill="#fb7185" opacity="0.82" />
            </g>
          )}
          {mouth === "wide_e" && (
            <g>
              <rect
                x="270"
                y="264"
                width="60"
                height="18"
                rx="9"
                fill="#5c1b1d"
                stroke="#381013"
                strokeWidth="2.8"
              />
              <rect x="276" y="266" width="48" height="6" rx="3" fill="#f8fafc" />
            </g>
          )}
          {mouth === "round_o" && (
            <ellipse
              cx="300"
              cy="273"
              rx="13"
              ry="15"
              fill="#59181c"
              stroke="#381013"
              strokeWidth="3"
            />
          )}
        </g>

        {/* --- Foreground Expressive Right Arm / Hand Poses --- */}
        {pose === "pointing_up" && (
          <g
            transform={`translate(${interpolate(poseSpring, [0, 1], [18, 0])}, ${
              Math.sin(time * 4.2) * (3.5 + energy * 3)
            })`}
          >
            <path
              d="M428 424 C478 408, 492 332, 476 266"
              fill="none"
              stroke="url(#jacketSleeve)"
              strokeWidth="52"
              strokeLinecap="round"
            />
            <path
              d="M428 424 C478 408, 492 332, 476 266"
              fill="none"
              stroke={palette.primary}
              strokeOpacity="0.3"
              strokeWidth="3.5"
              strokeLinecap="round"
            />
            {/* Clean pointing hand + curled fingers */}
            <g transform="translate(472, 244) rotate(-8)">
              <rect x="-20" y="-10" width="44" height="44" rx="16" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="3.2" />
              <rect x="-13" y="-66" width="15" height="62" rx="7.5" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="3.2" />
              <rect x="4" y="-6" width="19" height="12" rx="6" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.4" />
              <rect x="4" y="6" width="18" height="12" rx="6" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.4" />
              <rect x="3" y="18" width="16" height="11" rx="5.5" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.4" />
              <circle
                cx="-5"
                cy="-76"
                r={7 + Math.sin(time * 6) * 2}
                fill={palette.primary}
                opacity="0.9"
              />
            </g>
          </g>
        )}

        {pose === "thinking_chin" && (
          <g transform={`translate(0, ${interpolate(poseSpring, [0, 1], [22, 0])})`}>
            <path
              d="M422 418 C464 438, 446 376, 344 318"
              fill="none"
              stroke="url(#jacketSleeve)"
              strokeWidth="50"
              strokeLinecap="round"
            />
            <g transform="translate(334, 304) rotate(22)">
              <ellipse cx="0" cy="4" rx="26" ry="20" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="3.2" />
              <rect x="-30" y="-12" width="28" height="11" rx="5.5" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.6" />
              <rect x="-24" y="-1" width="24" height="10" rx="5" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.4" />
            </g>
          </g>
        )}

        {pose === "explaining" && (
          <g
            transform={`translate(${interpolate(poseSpring, [0, 1], [-14, 0])}, ${
              Math.cos(time * 3.8) * (3 + energy * 3)
            })`}
          >
            <path
              d="M428 414 C472 456, 486 486, 472 524"
              fill="none"
              stroke="url(#jacketSleeve)"
              strokeWidth="54"
              strokeLinecap="round"
            />
            <path
              d="M492 518 L450 506"
              stroke="#1f2a3e"
              strokeWidth="16"
              strokeLinecap="round"
            />
            <g transform="translate(478, 488) rotate(20)">
              <path
                d="M-22 20 C-26 -2, -16 -18, 0 -18 C16 -18, 24 -4, 22 18 C20 34, -16 36, -22 20 Z"
                fill="url(#skinMain)"
                stroke="#0f1522"
                strokeWidth="3"
              />
              <path
                d="M-16 4 C-28 0, -35 -12, -28 -20 C-22 -25, -14 -14, -12 -2 Z"
                fill="url(#skinMain)"
                stroke="#0f1522"
                strokeWidth="2.6"
              />
              <rect x="-20" y="-34" width="8.5" height="23" rx="4.2" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.3" />
              <rect x="-11" y="-45" width="9.5" height="31" rx="4.7" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.3" />
              <rect x="0" y="-48" width="10" height="33" rx="5" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.3" />
              <rect x="11" y="-40" width="9.5" height="27" rx="4.7" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="2.3" />
              <path d="M-11 12 Q-2 4 9 8" fill="none" stroke="#c88d65" strokeWidth="2.2" strokeLinecap="round" />
            </g>
          </g>
        )}

        {pose === "thumbs_up" && (
          <g
            transform={`translate(${interpolate(poseSpring, [0, 1], [16, 0])}, ${
              Math.sin(time * 4.0) * 3.5
            })`}
          >
            <path
              d="M428 424 C478 430, 488 398, 476 340"
              fill="none"
              stroke="url(#jacketSleeve)"
              strokeWidth="52"
              strokeLinecap="round"
            />
            <g transform="translate(474, 326) rotate(-6)">
              <rect x="-18" y="-10" width="48" height="44" rx="16" fill="url(#skinMain)" stroke="#0f1522" strokeWidth="3.2" />
              <line x1="2" y1="0" x2="28" y2="0" stroke="#c48861" strokeWidth="2.6" strokeLinecap="round" />
              <line x1="2" y1="11" x2="28" y2="11" stroke="#c48861" strokeWidth="2.6" strokeLinecap="round" />
              <line x1="2" y1="22" x2="26" y2="22" stroke="#c48861" strokeWidth="2.6" strokeLinecap="round" />
              <path
                d="M-16 -2 C-20 -26, -16 -52, -2 -52 C11 -52, 12 -26, 8 -2 Z"
                fill="url(#skinMain)"
                stroke="#0f1522"
                strokeWidth="3.2"
                strokeLinejoin="round"
              />
              <circle
                cx="-2"
                cy="-64"
                r={8 + Math.sin(time * 6) * 2}
                fill={palette.positive}
                opacity="0.92"
              />
            </g>
          </g>
        )}
      </svg>
    </div>
  );
};
