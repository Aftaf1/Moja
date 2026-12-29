import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { bundle } from "@remotion/bundler";
import { renderMedia, renderStill, selectComposition } from "@remotion/renderer";

const scriptDir = path.dirname(fileURLToPath(import.meta.url));

function parseArgs(argv) {
  const out = {
    entry: "src/index.ts",
    composition: "MainShort",
    props: path.resolve(scriptDir, "../storyboard.json"),
    output: path.resolve(scriptDir, "../video.mp4"),
    gl: "angle",
    mode: "media",
    frame: 0,
    frames: null,
  };
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === "--props" && argv[i + 1]) out.props = argv[++i];
    else if (a.startsWith("--props=")) out.props = a.slice(8);
    else if (a === "--output" && argv[i + 1]) out.output = argv[++i];
    else if (a.startsWith("--output=")) out.output = a.slice(9);
    else if (a === "--composition" && argv[i + 1]) out.composition = argv[++i];
    else if (a.startsWith("--composition=")) out.composition = a.slice(14);
    else if (a === "--gl" && argv[i + 1]) out.gl = argv[++i];
    else if (a.startsWith("--gl=")) out.gl = a.slice(5);
    else if (a === "--mode" && argv[i + 1]) out.mode = argv[++i];
    else if (a.startsWith("--mode=")) out.mode = a.slice(7);
    else if (a === "--frame" && argv[i + 1]) out.frame = Number(argv[++i]) || 0;
    else if (a === "--frames" && argv[i + 1]) out.frames = argv[++i];
    else if (a.startsWith("--frames=")) out.frames = a.slice(9);
  }
  return out;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const propsPath = path.resolve(process.cwd(), args.props);
  const outPath = path.resolve(process.cwd(), args.output);
  const inputProps = fs.existsSync(propsPath)
    ? JSON.parse(fs.readFileSync(propsPath, "utf-8"))
    : {};

  const serveUrl = await bundle({
    entryPoint: path.resolve(scriptDir, args.entry),
    publicDir: path.join(scriptDir, "public"),
    onProgress: (p) => {
      if (p % 25 === 0) console.log(`Bundling ${p}%`);
    },
  });

  const chromiumOptions = {
    gl: args.gl,
    flags: {
      "enable-unsafe-swiftshader": true,
    },
  };

  const composition = await selectComposition({
    serveUrl,
    id: args.composition,
    inputProps,
    chromiumOptions,
  });

  if (args.mode === "still") {
    const ext = path.extname(outPath).toLowerCase();
    await renderStill({
      composition,
      serveUrl,
      output: outPath,
      inputProps,
      frame: args.frame,
      imageFormat: ext === ".png" ? "png" : "jpeg",
      chromiumOptions,
    });
    console.log(`Rendered still ${args.composition} with gl=${args.gl} -> ${outPath}`);
    return;
  }

  let frameRange = undefined;
  if (args.frames && /^\d+-\d+$/.test(args.frames)) {
    const [s, e] = args.frames.split("-").map((n) => Number(n));
    const maxF = Math.max(0, composition.durationInFrames - 1);
    const startF = Math.max(0, Math.min(maxF, s));
    const endF = Math.max(startF, Math.min(maxF, e));
    frameRange = [startF, endF];
    console.log(`Rendering frameRange=${startF}-${endF} of ${composition.durationInFrames}`);
  }

  let lastLogged = -10;
  await renderMedia({
    composition,
    serveUrl,
    codec: "h264",
    pixelFormat: "yuv420p",
    outputLocation: outPath,
    inputProps,
    chromiumOptions,
    ...(frameRange ? { frameRange } : {}),
    onProgress: ({ progress, renderedFrames, encodedFrames }) => {
      const pct = Math.floor(progress * 100);
      if (pct >= lastLogged + 10 || pct === 100) {
        lastLogged = pct;
        console.log(`Rendering ${pct}% (rendered=${renderedFrames}, encoded=${encodedFrames})`);
      }
    },
  });

  console.log(`Rendered ${args.composition} successfully with gl=${args.gl} -> ${outPath}`);
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});
