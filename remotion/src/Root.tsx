import React from "react";
import { Composition } from "remotion";
import { DEFAULT_NEWS_DATA } from "./data/defaultNews";
import { MainShort } from "./MainShort";

const FPS = 30;

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="MainShort"
      component={MainShort}
      defaultProps={DEFAULT_NEWS_DATA}
      calculateMetadata={({ props }) => {
        const seconds = props?.video?.durationSeconds || 26;
        return {
          durationInFrames: Math.max(FPS * 10, Math.round(seconds * FPS)),
          fps: FPS,
          width: 1080,
          height: 1920,
        };
      }}
      durationInFrames={FPS * 26}
      fps={FPS}
      width={1080}
      height={1920}
    />
  );
};
