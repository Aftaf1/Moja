import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette } from "../types";
import { SPRING_SNAPPY } from "../utils/animation";
import { GlassCard } from "./GlassCard";

interface DiffLine {
  kind: "cmd" | "del" | "add" | "info";
  text: string;
}

interface TerminalDiffBeatProps {
  data: {
    windowTitle?: string;
    lines?: DiffLine[];
  };
  palette: AccentPalette;
  startSec: number;
}

export const TerminalDiffBeat: React.FC<TerminalDiffBeatProps> = ({
  data,
  palette,
  startSec,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const localFrame = Math.max(0, frame - startSec * fps);

  const enter = spring({
    frame: localFrame,
    fps,
    config: SPRING_SNAPPY,
  });

  const cursorBlink = Math.floor(frame / 10) % 2 === 0;
  const safeLines = Array.isArray(data?.lines) ? data.lines : [];

  return (
    <div
      style={{
        width: "100%",
        opacity: interpolate(enter, [0, 0.35, 1], [0, 1, 1]),
        transform: `translateY(${interpolate(enter, [0, 1], [28, 0])}px)`,
      }}
    >
      <GlassCard palette={palette} accentColor={palette.glow} style={{ padding: 0 }}>
        {/* Sleek borderless terminal header */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            padding: "16px 24px",
            backgroundColor: "rgba(9, 14, 26, 0.85)",
            borderBottom: "1px solid rgba(255, 255, 255, 0.07)",
          }}
        >
          <div style={{ display: "flex", gap: 9 }}>
            <span style={{ width: 13, height: 13, borderRadius: 99, backgroundColor: "#fb7185" }} />
            <span style={{ width: 13, height: 13, borderRadius: 99, backgroundColor: "#facc15" }} />
            <span style={{ width: 13, height: 13, borderRadius: 99, backgroundColor: "#4ade80" }} />
          </div>
          <span
            style={{
              color: "#94a3b8",
              fontSize: 18,
              fontWeight: 700,
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
            }}
          >
            {data?.windowTitle ?? "terminal — diff"}
          </span>
          <span
            style={{
              color: palette.primary,
              fontSize: 15,
              fontWeight: 900,
              letterSpacing: 1.4,
              fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
            }}
          >
            DIFF
          </span>
        </div>

        {/* Typed monospace diff lines */}
        <div
          style={{
            padding: "28px 26px 34px 26px",
            backgroundColor: "rgba(5, 9, 18, 0.86)",
            fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
            display: "flex",
            flexDirection: "column",
            gap: 16,
          }}
        >
          {safeLines.map((line, i) => {
            const lineStart = i * 4;
            const rowEnter = spring({
              frame: Math.max(0, localFrame - lineStart),
              fps,
              config: SPRING_SNAPPY,
            });
            const visibleChars = Math.max(
              0,
              Math.floor(
                interpolate(
                  localFrame,
                  [lineStart, lineStart + 9],
                  [0, line.text.length],
                  { extrapolateLeft: "clamp", extrapolateRight: "clamp" }
                )
              )
            );
            const shown = line.text.slice(0, visibleChars);
            if (visibleChars === 0) return null;

            const isDel = line.kind === "del";
            const isAdd = line.kind === "add";
            const isCmd = line.kind === "cmd";

            const bg = isDel
              ? "rgba(251, 113, 133, 0.16)"
              : isAdd
              ? "rgba(34, 197, 94, 0.18)"
              : "transparent";
            const borderLeft = isDel
              ? "4px solid #fb7185"
              : isAdd
              ? "4px solid #22c55e"
              : isCmd
              ? `4px solid ${palette.primary}`
              : "4px solid rgba(148,163,184,0.35)";
            const color = isDel
              ? "#fda4af"
              : isAdd
              ? "#86efac"
              : isCmd
              ? "#f8fafc"
              : "#94a3b8";

            return (
              <div
                key={i}
                style={{
                  backgroundColor: bg,
                  borderLeft,
                  borderRadius: "0 12px 12px 0",
                  padding: "14px 18px",
                  color,
                  fontSize: 24,
                  fontWeight: isAdd || isCmd ? 700 : 600,
                  lineHeight: 1.35,
                  wordBreak: "break-word",
                  transform: `translateX(${interpolate(rowEnter, [0, 1], [-12, 0])}px)`,
                  opacity: interpolate(rowEnter, [0, 0.35, 1], [0, 1, 1]),
                }}
              >
                {shown}
                {i === safeLines.length - 1 && cursorBlink && (
                  <span
                    style={{
                      display: "inline-block",
                      width: 12,
                      height: 24,
                      backgroundColor: palette.primary,
                      boxShadow: `0 0 10px ${palette.primary}`,
                      marginLeft: 6,
                      verticalAlign: "middle",
                    }}
                  />
                )}
              </div>
            );
          })}
        </div>
      </GlassCard>
    </div>
  );
};
