import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette, PresenterPose, WordTiming } from "../types";

interface PresenterProps {
  pose: PresenterPose;
  poseStartSec: number;
  palette: AccentPalette;
  wordTimings: WordTiming[];
}

type MouthState = "closed" | "half" | "open" | "round_o";

const getMouthState = (
  time: number,
  wordTimings: WordTiming[],
  frame: number
): MouthState => {
  const active = wordTimings.find((w) => time >= w.start && time <= w.end);
  if (!active) return "closed";

  const word = active.word.toLowerCase();
  const dur = Math.max(0.08, active.end - active.start);
  const progress = (time - active.start) / dur;

  // Syllabic open/close envelope inside longer words
  const pulse = Math.sin(progress * Math.PI * (word.length >= 6 ? 2 : 1));
  if (pulse < 0.22) return "closed";
  if (/[ou]/.test(word) && progress > 0.25 && progress < 0.72 && word.length <= 6) {
    return "round_o";
  }
  if (pulse > 0.65) return frame % 2 === 0 ? "open" : "open";
  return "half";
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

  // Smooth breathing & pose transition spring
  const breathe = Math.sin(time * 2.3);
  const headSway = Math.sin(time * 1.4) * 1.6;
  const bodyY = breathe * 4;

  const poseEnter = spring({
    frame: Math.max(0, frame - poseStartSec * fps),
    fps,
    config: { damping: 14, stiffness: 120 },
  });
  const poseLift = interpolate(poseEnter, [0, 1], [14, 0]);

  // Natural eye blink roughly every 3.4s
  const blinkCycle = time % 3.4;
  const isBlinking = blinkCycle > 3.24 && blinkCycle < 3.38;
  const eyeScaleY = isBlinking ? 0.12 : 1.0;

  const mouth = getMouthState(time, wordTimings, frame);
  const browLift = pose === "thinking_chin" ? -3 : pose === "pointing_up" ? -2 : 0;
  const headTilt =
    pose === "thinking_chin"
      ? -4 + headSway
      : pose === "pointing_up"
      ? 2.2 + headSway * 0.6
      : headSway;

  const isSpeaking = mouth !== "closed";

  return (
    <div
      style={{
        position: "absolute",
        bottom: -8,
        left: 0,
        right: 0,
        height: 670,
        display: "flex",
        justifyContent: "center",
        alignItems: "flex-end",
        pointerEvents: "none",
      }}
    >
      {/* Subtle accent backlight halo grounding the 2D host */}
      <div
        style={{
          position: "absolute",
          bottom: 40,
          width: 620,
          height: 520,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${palette.glow} 0%, rgba(15,23,42,0) 68%)`,
          opacity: isSpeaking ? 0.42 : 0.28,
          filter: "blur(36px)",
          transform: `translateY(${bodyY * 0.4}px)`,
        }}
      />

      <svg
        width="640"
        height="640"
        viewBox="0 0 520 520"
        style={{
          overflow: "visible",
          transform: `translateY(${bodyY + poseLift * 0.4}px)`,
          filter: "drop-shadow(0 22px 36px rgba(2, 6, 18, 0.72))",
        }}
      >
        <defs>
          <linearGradient id="hoodieGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#263147" />
            <stop offset="55%" stopColor="#182032" />
            <stop offset="100%" stopColor="#0f1522" />
          </linearGradient>
          <linearGradient id="skinGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#f6cca6" />
            <stop offset="100%" stopColor="#e2aa80" />
          </linearGradient>
          <linearGradient id="hairGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#252c3d" />
            <stop offset="100%" stopColor="#111622" />
          </linearGradient>
        </defs>

        {/* --- Torso / Modern Creator Hoodie (contentlab.cc flat editorial style) --- */}
        <g>
          {/* Left arm (behind/side based on pose) */}
          {pose === "explaining" ? (
            <g transform={`translate(0, ${Math.sin(time * 3.1) * 3})`}>
              <path
                d="M148 332 C120 356, 112 398, 118 426"
                fill="none"
                stroke="#1c2538"
                strokeWidth="42"
                strokeLinecap="round"
              />
              {/* Open left palm */}
              <g transform="translate(116, 412) rotate(-14)">
                <ellipse cx="0" cy="0" rx="21" ry="23" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="3" />
                <rect x="-17" y="-34" width="8.5" height="21" rx="4.2" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="2" />
                <rect x="-6" y="-40" width="8.5" height="25" rx="4.2" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="2" />
                <rect x="5" y="-36" width="8.5" height="22" rx="4.2" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="2" />
              </g>
            </g>
          ) : (
            <path
              d="M156 322 C122 346, 108 410, 114 522 L176 522 C176 456, 178 408, 186 356 Z"
              fill="#192234"
              stroke="#0c1220"
              strokeWidth="4"
            />
          )}

          {/* Main torso block */}
          <path
            d="M148 318 C178 292, 342 292, 372 318 L404 524 L116 524 Z"
            fill="url(#hoodieGrad)"
            stroke={palette.primary}
            strokeOpacity="0.42"
            strokeWidth="3.5"
          />

          {/* Clean white crew-neck collar tee peeking underneath */}
          <path
            d="M216 296 C238 330, 282 330, 304 296 L292 284 C274 306, 246 306, 228 284 Z"
            fill="#f1f5f9"
          />

          {/* Minimal lapel/drawstring accents in story palette */}
          <path
            d="M238 312 L235 376"
            stroke={palette.primary}
            strokeWidth="4.5"
            strokeLinecap="round"
            strokeOpacity="0.88"
          />
          <path
            d="M282 312 L285 366"
            stroke="#94a3b8"
            strokeWidth="4"
            strokeLinecap="round"
            strokeOpacity="0.6"
          />
          <circle cx="235" cy="380" r="5" fill={palette.primary} />

          {/* Subtle shoulder rim highlights */}
          <path
            d="M148 320 C172 300, 198 296, 220 296"
            fill="none"
            stroke={palette.primary}
            strokeWidth="4"
            strokeLinecap="round"
            opacity="0.7"
          />
          <path
            d="M372 320 C348 300, 322 296, 300 296"
            fill="none"
            stroke={palette.secondary}
            strokeWidth="3.5"
            strokeLinecap="round"
            opacity="0.55"
          />
        </g>

        {/* --- Head & Expressive Face --- */}
        <g transform={`translate(260, 260) rotate(${headTilt}) translate(-260, -260)`}>
          {/* Neck */}
          <rect
            x="234"
            y="246"
            width="52"
            height="62"
            rx="22"
            fill="#d99f76"
            stroke="#0d1320"
            strokeWidth="3.5"
          />
          {/* Subtle neck shadow */}
          <ellipse cx="260" cy="258" rx="28" ry="12" fill="rgba(15,23,42,0.22)" />

          {/* Ears */}
          <ellipse cx="186" cy="184" rx="14" ry="22" fill="#e5af86" stroke="#0d1320" strokeWidth="3.5" />
          <ellipse cx="334" cy="184" rx="14" ry="22" fill="#e5af86" stroke="#0d1320" strokeWidth="3.5" />

          {/* Face oval */}
          <path
            d="M188 158 C188 104, 332 104, 332 158 C332 222, 308 264, 260 264 C212 264, 188 222, 188 158 Z"
            fill="url(#skinGrad)"
            stroke="#0d1320"
            strokeWidth="4"
          />

          {/* Soft cheek blush */}
          <ellipse cx="218" cy="204" rx="15" ry="8" fill="rgba(244, 114, 182, 0.16)" />
          <ellipse cx="302" cy="204" rx="15" ry="8" fill="rgba(244, 114, 182, 0.16)" />

          {/* Stylish modern short hair */}
          <path
            d="M182 162 C176 96, 214 68, 266 72 C314 76, 344 108, 338 164 C330 132, 308 118, 286 116 C258 114, 240 128, 212 126 C196 125, 188 140, 182 162 Z"
            fill="url(#hairGrad)"
            stroke="#0b0f1a"
            strokeWidth="4"
            strokeLinejoin="round"
          />
          {/* Crisp hair rim highlight */}
          <path
            d="M212 92 C236 82, 274 82, 298 92"
            fill="none"
            stroke={palette.primary}
            strokeOpacity="0.4"
            strokeWidth="3.5"
            strokeLinecap="round"
          />

          {/* Eyebrows */}
          <path
            d={`M212 ${154 + browLift} Q228 ${146 + browLift} 244 ${153 + browLift}`}
            fill="none"
            stroke="#1e2433"
            strokeWidth="6"
            strokeLinecap="round"
          />
          <path
            d={`M276 ${153 + (pose === "thinking_chin" ? 1 : browLift)} Q292 ${145 + browLift} 308 ${154 + browLift}`}
            fill="none"
            stroke="#1e2433"
            strokeWidth="6"
            strokeLinecap="round"
          />

          {/* Eyes (animated blink) */}
          <g transform={`translate(228, 178) scale(1, ${eyeScaleY})`}>
            <ellipse cx="0" cy="0" rx="8.5" ry="10.5" fill="#0f172a" />
            <circle cx="-2.5" cy="-3.5" r="2.8" fill="#ffffff" />
          </g>
          <g transform={`translate(292, 178) scale(1, ${eyeScaleY})`}>
            <ellipse cx="0" cy="0" rx="8.5" ry="10.5" fill="#0f172a" />
            <circle cx="-2.5" cy="-3.5" r="2.8" fill="#ffffff" />
          </g>

          {/* Subtle clean nose */}
          <path
            d="M259 182 Q253 198 263 203"
            fill="none"
            stroke="#c78a62"
            strokeWidth="3.5"
            strokeLinecap="round"
          />

          {/* Lip-sync mouth synced to voiceover.mp3 WordBoundary timings */}
          {mouth === "closed" && (
            <path
              d="M238 224 Q260 236 282 224"
              fill="none"
              stroke="#7c2d12"
              strokeWidth="4.8"
              strokeLinecap="round"
            />
          )}
          {mouth === "half" && (
            <path
              d="M238 222 Q260 242 282 222 Z"
              fill="#6d2220"
              stroke="#451a03"
              strokeWidth="3"
            />
          )}
          {mouth === "open" && (
            <g>
              <path
                d="M236 220 Q260 250 284 220 Z"
                fill="#5c1b1d"
                stroke="#3b1214"
                strokeWidth="3"
              />
              <path d="M242 221 Q260 225 278 221 L276 226 Q260 229 244 226 Z" fill="#f8fafc" />
              <ellipse cx="260" cy="236" rx="11" ry="5" fill="#fb7185" opacity="0.8" />
            </g>
          )}
          {mouth === "round_o" && (
            <ellipse
              cx="260"
              cy="228"
              rx="11"
              ry="13"
              fill="#5c1b1d"
              stroke="#3b1214"
              strokeWidth="3"
            />
          )}
        </g>

        {/* --- Right Arm / Expressive Pose Layer --- */}
        {pose === "pointing_up" && (
          <g transform={`translate(0, ${Math.sin(time * 3.8) * 3.5})`}>
            <path
              d="M366 328 C416 326, 434 276, 424 228"
              fill="none"
              stroke="#1e293b"
              strokeWidth="48"
              strokeLinecap="round"
            />
            <path
              d="M366 328 C416 326, 434 276, 424 228"
              fill="none"
              stroke={palette.primary}
              strokeOpacity="0.35"
              strokeWidth="4"
              strokeLinecap="round"
            />
            {/* Hand pointing upward toward UI cards */}
            <g transform="translate(420, 214) rotate(-8)">
              <rect x="-18" y="-14" width="38" height="42" rx="16" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="3.5" />
              <rect x="-9" y="-58" width="14" height="50" rx="7" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="3.5" />
              {/* Accent spark ring around pointer tip */}
              <circle cx="-2" cy="-64" r="7" fill={palette.primary} opacity="0.85" />
            </g>
          </g>
        )}

        {pose === "thinking_chin" && (
          <g transform={`translate(0, ${poseLift * 0.2})`}>
            <path
              d="M362 332 C398 360, 384 316, 304 268"
              fill="none"
              stroke="#1c2538"
              strokeWidth="44"
              strokeLinecap="round"
            />
            <g transform="translate(292, 260) rotate(24)">
              <ellipse cx="0" cy="0" rx="22" ry="18" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="3.5" />
              <rect x="-24" y="-12" width="22" height="10" rx="5" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="2.5" />
            </g>
          </g>
        )}

        {pose === "explaining" && (
          <g transform={`translate(0, ${Math.cos(time * 3.1) * 3})`}>
            <path
              d="M372 332 C400 356, 408 398, 402 426"
              fill="none"
              stroke="#1c2538"
              strokeWidth="42"
              strokeLinecap="round"
            />
            <g transform="translate(404, 412) rotate(14)">
              <ellipse cx="0" cy="0" rx="21" ry="23" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="3" />
              <rect x="-14" y="-34" width="8.5" height="21" rx="4.2" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="2" />
              <rect x="-3" y="-40" width="8.5" height="25" rx="4.2" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="2" />
              <rect x="8" y="-36" width="8.5" height="22" rx="4.2" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="2" />
            </g>
          </g>
        )}

        {pose === "thumbs_up" && (
          <g transform={`translate(0, ${Math.sin(time * 3.5) * 3})`}>
            <path
              d="M370 336 C404 352, 418 338, 414 298"
              fill="none"
              stroke="#1e293b"
              strokeWidth="42"
              strokeLinecap="round"
            />
            <g transform="translate(414, 286) rotate(-6)">
              {/* Curled fist with subtle finger creases */}
              <rect x="-18" y="-10" width="44" height="38" rx="14" fill="url(#skinGrad)" stroke="#0d1320" strokeWidth="3.5" />
              <line x1="2" y1="-2" x2="24" y2="-2" stroke="#c78a62" strokeWidth="2.5" strokeLinecap="round" />
              <line x1="2" y1="9" x2="24" y2="9" stroke="#c78a62" strokeWidth="2.5" strokeLinecap="round" />
              <line x1="2" y1="19" x2="22" y2="19" stroke="#c78a62" strokeWidth="2.5" strokeLinecap="round" />
              {/* Prominent thumbs-up thumb rising from left edge of fist */}
              <path
                d="M-14 -4 C-16 -24, -14 -44, -2 -44 C9 -44, 10 -24, 6 -4 Z"
                fill="url(#skinGrad)"
                stroke="#0d1320"
                strokeWidth="3.5"
                strokeLinejoin="round"
              />
              <circle cx="-2" cy="-54" r="7.5" fill={palette.positive} opacity="0.9" />
            </g>
          </g>
        )}
      </svg>
    </div>
  );
};
