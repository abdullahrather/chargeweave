// Draws every icon and the picture for shared links from brand/logo.svg: `npm run brand`.
import { readFile, writeFile } from "node:fs/promises";
import { chromium } from "@playwright/test";

const file = (path) => new URL(`../../${path}`, import.meta.url);
const logo = await readFile(file("brand/logo.svg"), "utf8");
const onDark = await readFile(file("brand/logo-on-dark.svg"), "utf8");

const browser = await chromium.launch();

async function draw(width, height, body, fonts = 0) {
  const page = await browser.newPage({ viewport: { width, height } });
  await page.setContent(`<style>*{margin:0;box-sizing:border-box}body{display:grid;place-items:center;height:100vh}</style>${body}`, { waitUntil: "networkidle" });
  const loaded = await page.evaluate(async () => [...(await document.fonts.ready)].filter((font) => font.status === "loaded").length);
  if (loaded < fonts) throw new Error("The font didn't load");
  const image = await page.screenshot({ omitBackground: true });
  await page.close();
  return image;
}

const sized = (svg, size) => svg.replace("<svg ", `<svg width="${size}" height="${size}" `);

// An .ico is a list of PNG files with a small table in front.
const sizes = [16, 32, 48];
const images = await Promise.all(sizes.map((size) => draw(size, size, sized(logo, size))));
const table = Buffer.alloc(6 + 16 * sizes.length);
table.writeUInt16LE(1, 2);
table.writeUInt16LE(sizes.length, 4);
let offset = table.length;
images.forEach((image, i) => {
  const entry = 6 + 16 * i;
  table.writeUInt8(sizes[i], entry);
  table.writeUInt8(sizes[i], entry + 1);
  table.writeUInt16LE(1, entry + 4);
  table.writeUInt16LE(32, entry + 6);
  table.writeUInt32LE(image.length, entry + 8);
  table.writeUInt32LE(offset, entry + 12);
  offset += image.length;
});
await writeFile(file("web/src/app/favicon.ico"), Buffer.concat([table, ...images]));

const dark = "<style>@media (prefers-color-scheme: dark) { .cable { fill: #FFFFFF } .charge { fill: #C8F31D } }</style>";
await writeFile(
  file("web/src/app/icon.svg"),
  logo.replace(">\n", `>\n  ${dark}\n`).replace('<path fill="#2350F0"', '<path class="cable" fill="#2350F0"').replace('<path fill="#0B1020"', '<path class="charge" fill="#0B1020"'),
);

await writeFile(file("web/src/app/apple-icon.png"), await draw(180, 180, `<style>body{background:#0B1020}</style>${sized(onDark, 124)}`));

// Mail programs can't show SVG. Larger than it is shown, for sharp screens.
await writeFile(file("server/src/chargeweave/email-logo.png"), await draw(108, 108, `<style>body{background:#0B1020}</style>${sized(onDark, 108)}`));

await writeFile(
  file("web/src/app/[lang]/opengraph-image.png"),
  await draw(
    1200,
    630,
    `<link href="https://fonts.googleapis.com/css2?family=Geist:wght@600&display=block" rel="stylesheet">
    <style>body{background:#0B1020;color:#fff;font:600 116px Geist;letter-spacing:-.045em}div{display:flex;align-items:center;gap:40px}</style>
    <div>${sized(onDark, 190)}Chargeweave</div>`,
    1,
  ),
);
await writeFile(file("web/src/app/[lang]/opengraph-image.alt.txt"), "Chargeweave");

// The driver app. Phones cut their icons to different shapes, so the logo keeps away from the edges.
const app = (name) => file(`app/assets/images/${name}.png`);
await writeFile(app("icon"), await draw(1024, 1024, `<style>body{background:#0B1020}</style>${sized(onDark, 640)}`));
await writeFile(app("android-icon-foreground"), await draw(1024, 1024, sized(onDark, 440)));
const oneColour = await draw(1024, 1024, sized(onDark.replaceAll("#C8F31D", "#FFFFFF"), 440));
await writeFile(app("android-icon-monochrome"), oneColour);
await writeFile(app("splash-icon"), await draw(512, 512, sized(onDark, 512)));
await writeFile(file("app/assets/expo.icon/Assets/chargeweave.svg"), sized(onDark, 640));

// The app for technicians, with the colours the other way round, because both can be on one phone.
const field = (name) => file(`technician/assets/images/${name}.png`);
const onLime = onDark.replaceAll("#C8F31D", "#2350F0").replaceAll("#FFFFFF", "#0B1020");
await writeFile(field("icon"), await draw(1024, 1024, `<style>body{background:#C8F31D}</style>${sized(onLime, 640)}`));
await writeFile(field("android-icon-foreground"), await draw(1024, 1024, sized(onLime, 440)));
await writeFile(field("android-icon-monochrome"), oneColour);
await writeFile(field("splash-icon"), await draw(512, 512, sized(onLime, 512)));
await browser.close();
