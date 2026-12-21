import React from "react";
import { interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import { AccentPalette } from "../types";
import { GlassCard } from "./GlassCard";

interface DiffLine {
  kind: "cmd" | "del" | "add" | "info";
  text: string;
}

interface TerminalDiffBeatProps {
  data: {
    windowTitle: string;
    lines: DiffLine[];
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
    config: { damping: 14, stiffness: 120 },
  });

  const cursorBlink = Math.floor(frame / 12) % 2 === 0;

  return (
    <div
      style={{
        width: "100%",
        opacity: enter,
        transform: `translateY(${interpolate(enter, [0, 1], [34, 0])}px)`,
      }}
    >
      <GlassCard accentColor={palette.border} style={{ padding: 0 }}>
        {/* Terminal header */}
        <div
          style={{
            display: "flex",
            justifyContent: "space-between",
            alignItems: "center",
            padding: "16px 24px",
            backgroundColor: "rgba(9, 14, 26, 0.96)",
            borderBottom: "1.5px solid rgba(148,163,184,0.22)",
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
            {data.windowTitle}
          </span>
          <span
            style={{
              color: palette.primary,
              fontSize: 16,
              fontWeight: 800,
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
            backgroundColor: "rgba(5, 9, 18, 0.95)",
            fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace",
            display: "flex",
            flexDirection: "column",
            gap: 18,
          }}
        >
          {(data?.lines ?? []).map((line, i) => {
            const lineStart = i * 16;
            const visibleChars = Math.max(
              0,
              Math.floor(
                interpolate(
                  localFrame,
                  [lineStart, lineStart + 22],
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
                }}
              >
                {shown}
                {i === (data?.lines?.length ?? 0) - 1 && cursorBlink && (
                  <span
                    style={{
                      display: "inline-block",
                      width: 12,
                      height: 24,
                      backgroundColor: palette.primary,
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
