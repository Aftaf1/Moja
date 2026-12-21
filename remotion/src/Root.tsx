import React from "react";
import { Composition } from "remotion";
import { DEFAULT_STORYBOARD } from "./data/defaultStoryboard";
import { MainShort } from "./MainShort";

const FPS = 30;

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="MainShort"
      component={MainShort}
      defaultProps={DEFAULT_STORYBOARD}
      calculateMetadata={({ props }) => {
        const seconds = props?.durationSeconds || 22;
        return {
          durationInFrames: Math.max(FPS * 8, Math.round(seconds * FPS)),
          fps: FPS,
          width: 1080,
          height: 1920,
        };
      }}
      durationInFrames={FPS * 22}
      fps={FPS}
      width={1080}
      height={1920}
    />
  );
};
