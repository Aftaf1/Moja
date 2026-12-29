import "@react-three/fiber";
import { ThreeCanvas } from "@remotion/three";
import React, { useEffect, useMemo, useState } from "react";
import {
  AbsoluteFill,
  continueRender,
  delayRender,
  interpolate,
  Loop,
  OffthreadVideo,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import {
  AccentPalette,
  BlenderStageAsset,
  ReferenceBlueprint,
  SceneBlockEvent,
} from "../types";
import { isValidHex } from "../utils/editingSpec";

interface CommonBlockProps {
  block: SceneBlockEvent;
  palette: AccentPalette;
  driveBlueprint?: ReferenceBlueprint | null;
  viralBlueprint?: ReferenceBlueprint | null;
  framesSinceCut: number;
  cutFlash: number;
  blenderAssets?: BlenderStageAsset[];
}

const pickHex = (cands: Array<string | undefined>, fallback: string): string => {
  for (const c of cands) {
    if (isValidHex(c)) return c!.trim();
  }
  return fallback;
};

/**
 * 1. KineticHookSlam — high-energy opening slam frame with diagonal kinetic bars,
 *    radial impact burst, and blueprint-matched accent sweep.
 */
export const KineticHookSlam: React.FC<CommonBlockProps> = ({
  block,
  palette,
  driveBlueprint,
  framesSinceCut,
  cutFlash,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / Math.max(1, fps);
  const dp = driveBlueprint?.dominant_palette;
  const primary = pickHex([block.accentHex, dp?.primary_hex, palette.primary], "#38bdf8");
  const secondary = pickHex([dp?.secondary_hex, palette.secondary], "#facc15");
  const bg = pickHex([dp?.background_hex, palette.bgBot], "#070b18");
  const slam = spring({ frame: Math.max(0, framesSinceCut), fps, durationInFrames: 7, config: { damping: 18, stiffness: 360, mass: 0.48 } });
  const scale = interpolate(slam, [0, 1], [1.14, 1.0]);
  const slashShift = interpolate(slam, [0, 1], [-180, 0]);

  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(circle at 50% 34%, ${primary}cc 0%, ${bg} 56%, #02040a 100%)`,
        overflow: "hidden",
        transform: `scale(${scale.toFixed(4)})`,
      }}
    >
      {/* Diagonal kinetic impact bands */}
      {[0, 1, 2, 3].map((i) => (
        <div
          key={i}
          aria-hidden="true"
          style={{
            position: "absolute",
            top: -120 + i * 380,
            left: -260 + slashShift * (i % 2 === 0 ? 1 : -1),
            width: 1620,
            height: i % 2 === 0 ? 110 : 62,
            transform: `rotate(${i % 2 === 0 ? -14 : 11}deg)`,
            background:
              i % 2 === 0
                ? `linear-gradient(90deg, transparent 0%, ${primary}55 48%, ${secondary}38 100%)`
                : `linear-gradient(90deg, ${secondary}44 0%, transparent 72%)`,
            opacity: 0.72,
          }}
        />
      ))}
      {/* Expanding shockwave ring on frame 0 of slam */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          left: "50%",
          top: "33%",
          width: 240 + Math.min(18, framesSinceCut) * 56,
          height: 240 + Math.min(18, framesSinceCut) * 56,
          borderRadius: "50%",
          transform: "translate(-50%, -50%)",
          border: `5px solid ${secondary}`,
          opacity: Math.max(0, 0.85 - framesSinceCut / 18),
        }}
      />
      {/* Corner reticle lines for punchy editorial framing */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          inset: 34,
          border: `2px solid ${primary}44`,
          borderRadius: 28,
          boxShadow: `inset 0 0 ${60 + Math.sin(t * 6) * 18}px ${primary}33`,
        }}
      />
      {cutFlash > 0.02 && (
        <AbsoluteFill
          style={{
            background: `linear-gradient(135deg, ${primary}, #ffffff 48%, ${secondary})`,
            opacity: cutFlash * 0.45,
          }}
        />
      )}
    </AbsoluteFill>
  );
};

/**
 * Helper: Loads an optional Blender-exported `.glb` inside ThreeCanvas.
 * Handles delayRender/continueRender safely and falls back cleanly on error.
 */
const GlbAssetMesh: React.FC<{ publicPath: string; timeSec: number }> = ({ publicPath, timeSec }) => {
  const [sceneObj, setSceneObj] = useState<THREE.Group | null>(null);
  const [handle] = useState(() => delayRender(`load-blender-glb:${publicPath}`));

  useEffect(() => {
    let active = true;
    const loader = new GLTFLoader();
    loader.load(
      staticFile(publicPath),
      (gltf) => {
        if (active) {
          setSceneObj(gltf.scene);
        }
        continueRender(handle);
      },
      undefined,
      () => {
        if (active) setSceneObj(null);
        continueRender(handle);
      }
    );
    return () => {
      active = false;
    };
  }, [publicPath, handle]);

  if (!sceneObj) return null;
  return (
    <primitive
      object={sceneObj}
      position={[0, -0.35, 0]}
      rotation={[0.16, timeSec * 0.38, 0]}
      scale={0.88}
    />
  );
};

const ProceduralIsoTowers: React.FC<{ primary: string; secondary: string; bg: string; timeSec: number }> = ({
  primary,
  secondary,
  bg,
  timeSec,
}) => {
  const towers = useMemo(() => {
    const coords: Array<[number, number, number]> = [
      [-3.2, -2.5, 2.2], [-2.1, -3.1, 3.0], [-0.8, -3.4, 2.5], [0.8, -3.5, 3.2], [2.1, -3.0, 2.4], [3.3, -2.4, 2.8],
      [-3.5, -0.9, 1.9], [3.5, -1.0, 2.1], [-3.8, 0.8, 1.5], [3.8, 0.7, 1.7],
    ];
    return coords.map(([x, z, h], idx) => ({ x, z, h, primary: idx % 2 === 0, idx }));
  }, []);

  return (
    <group rotation={[0.16, Math.sin(timeSec * 0.45) * 0.28 + timeSec * 0.08, 0]}>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -1.9, 0]}>
        <planeGeometry args={[18, 18]} />
        <meshStandardMaterial color={bg} metalness={0.65} roughness={0.22} />
      </mesh>
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -1.86, 0]}>
        <ringGeometry args={[2.1, 2.28, 48]} />
        <meshBasicMaterial color={primary} transparent opacity={0.85} />
      </mesh>
      {towers.map((tw) => {
        const pulseH = tw.h + Math.sin(timeSec * 2.1 + tw.idx * 0.9) * 0.22;
        const capColor = tw.primary ? primary : secondary;
        return (
          <group key={tw.idx} position={[tw.x, -1.9 + pulseH / 2, tw.z]}>
            <mesh>
              <boxGeometry args={[0.78, pulseH, 0.78]} />
              <meshStandardMaterial color="#172033" metalness={0.45} roughness={0.32} />
            </mesh>
            <mesh position={[0, pulseH / 2 + 0.04, 0]}>
              <boxGeometry args={[0.72, 0.08, 0.72]} />
              <meshStandardMaterial color={capColor} emissive={capColor} emissiveIntensity={1.6} />
            </mesh>
          </group>
        );
      })}
    </group>
  );
};

/**
 * 2. Perspective3DStage — loads any `.glb` or looping `.mp4`/`.webm` from `assets/blender_3d/`
 *    directly, rotating cleanly across multiple `.glb` props and falling back to procedural towers.
 */
export const Perspective3DStage: React.FC<CommonBlockProps> = ({
  block,
  palette,
  driveBlueprint,
  framesSinceCut,
  cutFlash,
  blenderAssets,
}) => {
  const frame = useCurrentFrame();
  const { fps, width, height } = useVideoConfig();
  const t = frame / Math.max(1, fps);
  const dp = driveBlueprint?.dominant_palette;
  const primary = pickHex([block.accentHex, dp?.primary_hex, palette.primary], "#22d3ee");
  const secondary = pickHex([dp?.secondary_hex, palette.secondary], "#a855f7");
  const bg = pickHex([dp?.background_hex, palette.bgBot], "#091224");
  const assets = blenderAssets || [];
  const videoAsset = assets.find((a) => a.kind === "mp4" || a.kind === "webm");
  const glbAssets = assets.filter((a) => a.kind === "glb");
  const glbAsset = glbAssets.length > 0 ? glbAssets[Math.abs(block.index) % glbAssets.length] : undefined;
  const punch = spring({ frame: Math.max(0, framesSinceCut), fps, durationInFrames: 7, config: { damping: 18, stiffness: 360, mass: 0.48 } });
  const camZoom = interpolate(punch, [0, 1], [1.08, 1.0]);
  const loopFrames = Math.max(fps * 4, Math.round(fps * 8));

  return (
    <AbsoluteFill
      style={{
        background: `linear-gradient(160deg, ${bg} 0%, #050a18 48%, ${primary}38 100%)`,
        overflow: "hidden",
        transform: `scale(${camZoom.toFixed(4)})`,
      }}
    >
      {videoAsset ? (
        <Loop durationInFrames={loopFrames}>
          <OffthreadVideo
            src={staticFile(videoAsset.publicPath)}
            muted
            style={{ width: "100%", height: "100%", objectFit: "cover", opacity: 0.92 }}
          />
        </Loop>
      ) : (
        <ThreeCanvas
          width={width}
          height={height}
          camera={{ position: [0, 2.2, 8.2], fov: 46 }}
          gl={{ antialias: true, alpha: true, powerPreference: "high-performance" }}
          style={{ width: "100%", height: "100%" }}
        >
          <ambientLight intensity={0.72} />
          <pointLight position={[-4.5, 5, 5]} intensity={36} color={primary} />
          <pointLight position={[4.5, 4, 3]} intensity={28} color={secondary} />
          <directionalLight position={[0, 6, 4]} intensity={1.25} color="#f8fafc" />
          {glbAsset ? (
            <>
              <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -2.05, 0]}>
                <ringGeometry args={[2.3, 2.48, 48]} />
                <meshBasicMaterial color={primary} transparent opacity={0.75} />
              </mesh>
              <GlbAssetMesh key={glbAsset.publicPath} publicPath={glbAsset.publicPath} timeSec={t} />
            </>
          ) : (
            <ProceduralIsoTowers primary={primary} secondary={secondary} bg={bg} timeSec={t} />
          )}
        </ThreeCanvas>
      )}
      {/* Subtle depth vignette + mid-frame scrim preserving foreground caption legibility */}
      <AbsoluteFill
        style={{
          background: `linear-gradient(180deg, transparent 0%, rgba(5, 8, 17, 0.24) 44%, rgba(5, 8, 17, 0.48) 54%, rgba(5, 8, 17, 0.22) 68%, ${bg}cc 100%), radial-gradient(ellipse 88% 72% at 50% 42%, transparent 32%, ${bg}cc 100%)`,
          pointerEvents: "none",
        }}
      />
      {cutFlash > 0.02 && (
        <AbsoluteFill style={{ backgroundColor: primary, opacity: cutFlash * 0.25, pointerEvents: "none" }} />
      )}
    </AbsoluteFill>
  );
};

/**
 * 3. DataSplitScene — asymmetric high-contrast editorial split respecting `typography_zones.text_zone_ratio`.
 */
export const DataSplitScene: React.FC<CommonBlockProps> = ({
  block,
  palette,
  driveBlueprint,
  viralBlueprint,
  framesSinceCut,
  cutFlash,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const dp = driveBlueprint?.dominant_palette;
  const primary = pickHex([block.accentHex, dp?.primary_hex, palette.primary], "#34d399");
  const secondary = pickHex([dp?.secondary_hex, palette.secondary], "#38bdf8");
  const bg = pickHex([dp?.background_hex, palette.bgBot], "#06111c");
  const textRatio = Math.max(0.28, Math.min(0.62, 0.34 + (driveBlueprint?.typography_zones?.text_zone_ratio || 0.12)));
  const slide = spring({ frame: Math.max(0, framesSinceCut), fps, durationInFrames: 8, config: { damping: 18, stiffness: 360, mass: 0.48 } });
  const splitX = Math.round((1 - textRatio) * 100);
  const bars = viralBlueprint?.motion_energy_curve?.slice(0, 8) || [];

  return (
    <AbsoluteFill style={{ backgroundColor: bg, overflow: "hidden" }}>
      {/* Left dynamic field */}
      <div
        style={{
          position: "absolute",
          top: 0,
          bottom: 0,
          left: 0,
          width: `${splitX}%`,
          background: `linear-gradient(180deg, ${primary}78 0%, ${bg} 78%)`,
          transform: `translateX(${interpolate(slide, [0, 1], [-80, 0]).toFixed(1)}px)`,
        }}
      />
      {/* Right contrasting metric panel */}
      <div
        style={{
          position: "absolute",
          top: 0,
          bottom: 0,
          right: 0,
          width: `${100 - splitX}%`,
          background: `linear-gradient(200deg, ${secondary}66 0%, #050a14 82%)`,
          borderLeft: `3px solid ${primary}aa`,
          transform: `translateX(${interpolate(slide, [0, 1], [80, 0]).toFixed(1)}px)`,
        }}
      />
      {/* Motion energy bars pulled directly from blueprint */}
      <div
        style={{
          position: "absolute",
          left: 48,
          right: 48,
          bottom: 80,
          height: 150,
          display: "flex",
          alignItems: "flex-end",
          gap: 14,
          opacity: 0.34,
          pointerEvents: "none",
        }}
      >
        {(bars.length > 0 ? bars : Array.from({ length: 8 }, (_, i) => ({ motion_energy: 30 + ((i * 23) % 60) }))).map(
          (b, i) => (
            <div
              key={i}
              style={{
                flex: 1,
                height: `${Math.max(18, Math.min(100, Number(b.motion_energy) || 32))}%`,
                borderRadius: 10,
                background: i % 2 === 0 ? primary : secondary,
              }}
            />
          )
        )}
      </div>
      {cutFlash > 0.02 && (
        <AbsoluteFill style={{ backgroundColor: secondary, opacity: cutFlash * 0.24, pointerEvents: "none" }} />
      )}
    </AbsoluteFill>
  );
};

/**
 * 4. SpotlightCropScene — dramatic cropped spotlight sweep + rapid zoom parallax frame.
 */
export const SpotlightCropScene: React.FC<CommonBlockProps> = ({
  block,
  palette,
  driveBlueprint,
  framesSinceCut,
  cutFlash,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const t = frame / Math.max(1, fps);
  const dp = driveBlueprint?.dominant_palette;
  const primary = pickHex([block.accentHex, dp?.primary_hex, palette.primary], "#fb7185");
  const secondary = pickHex([dp?.secondary_hex, palette.secondary], "#fbbf24");
  const bg = pickHex([dp?.background_hex, palette.bgBot], "#09060e");
  const punch = spring({ frame: Math.max(0, framesSinceCut), fps, durationInFrames: 7, config: { damping: 18, stiffness: 360, mass: 0.48 } });
  const zoom = interpolate(punch, [0, 1], [1.07, 1.0]) * interpolate(Math.min(45, framesSinceCut), [0, 45], [1.0, 1.06]);
  const spotX = 50 + Math.sin(t * 1.6 + block.index) * 26;
  const spotY = 30 + Math.cos(t * 1.2 + block.index) * 10;

  return (
    <AbsoluteFill
      style={{
        background: `radial-gradient(circle 480px at ${spotX.toFixed(1)}% ${spotY.toFixed(1)}%, ${primary}cc 0%, ${secondary}55 34%, ${bg} 78%)`,
        overflow: "hidden",
        transform: `scale(${zoom.toFixed(4)})`,
      }}
    >
      {/* Cropped architectural frame bars emphasizing high-contrast focal zone */}
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          right: 0,
          height: 112,
          background: "linear-gradient(180deg, rgba(0,0,0,0.82) 0%, transparent 100%)",
        }}
      />
      <div
        aria-hidden="true"
        style={{
          position: "absolute",
          top: "52%",
          left: "50%",
          width: 960,
          height: 960,
          borderRadius: "50%",
          transform: "translate(-50%, -50%)",
          border: `2px dashed ${secondary}44`,
        }}
      />
      {cutFlash > 0.02 && (
        <AbsoluteFill style={{ backgroundColor: "#ffffff", opacity: cutFlash * 0.28, pointerEvents: "none" }} />
      )}
    </AbsoluteFill>
  );
};
