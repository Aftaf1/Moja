import React from "react";
import { Composition, Still } from "remotion";
import { DEFAULT_STORYBOARD } from "./data/defaultStoryboard";
import { DEFAULT_MAIN_LONG_PROPS, MainLong } from "./MainLong";
import { DEFAULT_LONGFORM_PROPS, MainLongform } from "./MainLongform";
import { DEFAULT_THUMBNAIL_PROPS, LongformThumbnail } from "./LongformThumbnail";
import { MainShort } from "./MainShort";

const FPS = 30;

export const RemotionRoot: React.FC = () => {
  return (
    <>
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

      <Composition
        id="MainLong"
        component={MainLong}
        defaultProps={DEFAULT_MAIN_LONG_PROPS}
        calculateMetadata={({ props }) => {
          const seconds = props?.durationSeconds || 540;
          return {
            durationInFrames: Math.max(FPS * 10, Math.round(seconds * FPS)),
            fps: FPS,
            width: 1920,
            height: 1080,
          };
        }}
        durationInFrames={FPS * 540}
        fps={FPS}
        width={1920}
        height={1080}
      />

      <Composition
        id="MainLongform"
        component={MainLongform}
        defaultProps={DEFAULT_LONGFORM_PROPS}
        calculateMetadata={({ props }) => {
          const seconds = props?.durationSeconds || 540;
          return {
            durationInFrames: Math.max(FPS * 10, Math.round(seconds * FPS)),
            fps: FPS,
            width: 1920,
            height: 1080,
          };
        }}
        durationInFrames={FPS * 540}
        fps={FPS}
        width={1920}
        height={1080}
      />

      <Still
        id="LongformThumbnail"
        component={LongformThumbnail}
        defaultProps={DEFAULT_THUMBNAIL_PROPS}
        width={1280}
        height={720}
      />
    </>
  );
};
