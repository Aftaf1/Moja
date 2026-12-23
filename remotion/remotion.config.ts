import { Config } from "@remotion/cli/config";

// Force ANGLE OpenGL + software SwiftShader fallback on GPU-less Linux runners
Config.setChromiumOpenGlRenderer("angle");
Config.setChromiumFlags({
  "enable-unsafe-swiftshader": true,
});
