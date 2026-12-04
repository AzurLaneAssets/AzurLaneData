const fs = require("fs");
const path = require("path");
const { createCanvas, Image, loadImage } = require("canvas");

global.window = global;
global.document = {
  createElement: (tag) => (tag === "canvas" ? createCanvas(1, 1) : {}),
  createElementNS: () => createCanvas(1, 1),
};
global.Image = Image;

require("vm").runInThisContext(
  fs.readFileSync(path.join(__dirname, "..", "vendor", "spine-canvas.js"), "utf8")
);
const spine = global.spine || globalThis.spine;

/** Render one skeleton at its setup pose into a PNG buffer. */
async function renderSetupPose(spineDir, baseName) {
  const atlasPath = path.join(spineDir, baseName + ".atlas");
  const skelPath = path.join(spineDir, baseName + ".skel");
  if (!fs.existsSync(atlasPath) || !fs.existsSync(skelPath)) return null;

  const atlasText = fs.readFileSync(atlasPath, "utf8");
  const skelBytes = new Uint8Array(fs.readFileSync(skelPath));

  const pages = new Map();
  for (const line of atlasText.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed || line.startsWith(" ")) continue;
    if (!/\.(png|jpe?g|webp)$/i.test(trimmed)) continue;
    const file = path.join(spineDir, path.basename(trimmed));
    if (fs.existsSync(file)) {
      pages.set(path.basename(trimmed), await loadImage(file));
    }
  }
  if (pages.size === 0) return null;

  const cache = new Map();
  const loader = (imagePath) => {
    const key = path.basename(imagePath);
    if (!cache.has(key)) {
      const img = pages.get(key) || pages.values().next().value;
      const texture = new spine.canvas.CanvasTexture(img);
      texture.setFilters(spine.TextureFilter.Linear, spine.TextureFilter.Linear);
      cache.set(key, texture);
    }
    return cache.get(key);
  };

  const atlas = new spine.TextureAtlas(atlasText, loader);
  const binary = new spine.SkeletonBinary(new spine.AtlasAttachmentLoader(atlas));
  binary.scale = 1;
  const data = binary.readSkeletonData(skelBytes);

  const skeleton = new spine.Skeleton(data);
  skeleton.setToSetupPose();
  skeleton.updateWorldTransform();

  const offset = new spine.Vector2();
  const size = new spine.Vector2();
  skeleton.getBounds(offset, size, []);
  if (!(size.x > 0) || !(size.y > 0)) return null;

  const pad = 8;
  const width = Math.ceil(size.x) + pad * 2;
  const height = Math.ceil(size.y) + pad * 2;
  if (width > 4096 || height > 4096) return null;

  const canvas = createCanvas(width, height);
  const ctx = canvas.getContext("2d");
  ctx.setTransform(1, 0, 0, -1, pad - offset.x, height - pad + offset.y);

  const renderer = new spine.canvas.SkeletonRenderer(ctx);
  renderer.premultipliedAlpha = false;
  renderer.draw(skeleton);

  return canvas.toBuffer("image/png");
}

function findSpineDirs(root) {
  const found = [];
  const stack = [root];
  while (stack.length) {
    const dir = stack.pop();
    let entries;
    try {
      entries = fs.readdirSync(dir, { withFileTypes: true });
    } catch {
      continue;
    }
    for (const entry of entries) {
      if (!entry.isDirectory()) continue;
      const full = path.join(dir, entry.name);
      if (entry.name === "spine") found.push(full);
      else if (entry.name !== "parts" && entry.name !== "rendered") stack.push(full);
    }
  }
  return found;
}

/** Byte-sized human readable, only used for the summary line. */
const mb = (bytes) => (bytes / 1048576).toFixed(1) + " MB";

function argOf(flag, fallback) {
  const index = process.argv.indexOf(flag);
  return index >= 0 && process.argv[index + 1] ? process.argv[index + 1] : fallback;
}

(async () => {
  const root = process.argv[2];
  if (!root || !fs.existsSync(root)) {
    console.log("no output directory; skipping spine rendering");
    return;
  }

  // Rendering thousands of skeletons in one process exhausts native memory
  // (node-canvas keeps every texture), so the workflow calls this script in
  // batches via --skip / --limit.
  const skip = parseInt(argOf("--skip", "0"), 10) || 0;
  const limit = parseInt(argOf("--limit", "0"), 10) || 0;

  const allDirs = findSpineDirs(root).sort();
  const spineDirs = limit ? allDirs.slice(skip, skip + limit) : allDirs.slice(skip);
  console.log(`total ${allDirs.length} spine dirs, batch skip=${skip} limit=${limit || "all"} handled ${spineDirs.length}`);
  if (!spineDirs.length) return;

  let rendered = 0;
  let failed = 0;
  let bytes = 0;
  let seen = 0;

  for (const dir of spineDirs) {
    let files;
    try {
      files = fs.readdirSync(dir).filter((f) => f.endsWith(".skel"));
    } catch {
      continue;
    }
    if (!files.length) continue;

    const outDir = path.join(dir, "rendered");
    fs.mkdirSync(outDir, { recursive: true });

    for (const file of files) {
      const base = file.replace(/\.skel$/, "");
      seen += 1;
      try {
        const buffer = await renderSetupPose(dir, base);
        if (buffer) {
          fs.writeFileSync(path.join(outDir, base + ".png"), buffer);
          rendered += 1;
          bytes += buffer.length;
        } else {
          failed += 1;
        }
      } catch {
        failed += 1;
      }
    }
    if (seen % 200 === 0) console.log(`  ${seen} skeletons, ${rendered} rendered`);
  }

  console.log(
    `rendered ${rendered}/${seen} skeletons (${failed} failed, ${mb(bytes)})`
  );
})();
