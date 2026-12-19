import React from "react";
import { Composition } from "remotion";
import { MainShort } from "./MainShort";

export const RemotionRoot: React.FC = () => {
  return (
    <Composition
      id="MainShort"
      component={MainShort}
      durationInFrames={30 * 15} // 15 seconds at 30fps (adjust as needed)
      fps={30}
      width={1080}
      height={1920}
    />
  );
};
