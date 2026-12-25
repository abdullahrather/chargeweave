import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { pathToFileURL } from "node:url";
import GithubSlugger from "github-slugger";

/** The pages are the Markdown files of this repository, read from where they are. */

export const repository = "https://github.com/abdullahrather/chargeweave";
// Building moves this file, but always runs in the folder of the site.
export const root = pathToFileURL(`${resolve("..")}/`);

type Page = { slug: string; file: string };

const pages: Page[] = [
  { slug: "features", file: "docs/features.md" },
  { slug: "run-locally", file: "docs/development.md" },
  { slug: "simulator", file: "simulator/README.md" },
  { slug: "server", file: "deploy/README.md" },
  { slug: "kubernetes", file: "deploy/helm/README.md" },
  { slug: "planning", file: "docs/planning.md" },
  { slug: "battery", file: "docs/battery.md" },
  { slug: "building-meter", file: "docs/building-meter.md" },
  { slug: "costs", file: "docs/costs.md" },
  { slug: "assistant", file: "docs/assistant.md" },
  { slug: "personal-data", file: "docs/personal-data.md" },
  { slug: "security", file: "docs/security.md" },
  { slug: "results/load-test", file: "docs/load-test.md" },
  { slug: "results/optimiser", file: "bench/README.md" },
  { slug: "results/interoperability", file: "interop/README.md" },
  { slug: "sdk", file: "sdk/README.md" },
  { slug: "driver-app", file: "app/README.md" },
  { slug: "technician-app", file: "technician/README.md" },
];

export const read = (file: string) => readFileSync(new URL(file, root), "utf8");

/** Text and blocks of code in turns, so that nothing is changed in code. */
const inTurns = (text: string) => text.split(/^(```[^]*?^```)$/m);

/** The title, and the text without it. */
function opened({ file }: Page) {
  const text = read(file);
  const [heading] = text.match(/^# .+\n/)!;
  return { title: heading.slice(2).trim(), body: text.slice(heading.length).trim() };
}

const anchorsOf = (text: string) => {
  const slugger = new GithubSlugger();
  return inTurns(text)
    .filter((part) => !part.startsWith("```"))
    .flatMap((part) => [...part.matchAll(/^#{2,6} (.+)$/gm)].map(([, heading]) => slugger.slug(heading.replaceAll("`", ""))));
};

/** Where a link in one of the files leads to on this site, or else on GitHub. */
function target(link: string, from: Page, base: string): string {
  if (/^[a-z]+:/.test(link)) return link;
  const url = new URL(link, new URL(from.file, "file:///"));
  const file = decodeURIComponent(url.pathname).slice(1);
  const anchor = url.hash.slice(1);
  if (/^docs\/screenshots\//.test(file)) return `${base}/screenshots/${file.split("/").pop()}`;
  const same = pages.filter((page) => page.file === file);
  for (const page of same) {
    const { title, body } = opened(page);
    const top = !anchor || new GithubSlugger().slug(title) === anchor;
    if (top || anchorsOf(body).includes(anchor)) return `${base}/${page.slug}/${top ? "" : `#${anchor}`}`;
  }
  if (same.length) throw new Error(`${from.file}: nothing is called #${anchor} in ${file}`);
  if (!existsSync(new URL(file, root))) throw new Error(`${from.file}: there is no ${file}`);
  return `${repository}/blob/main/${file}${url.hash}`;
}

const plain = (text: string) => text.replace(/!?\[([^\]]*)\]\([^)]*\)/g, "$1").replace(/[*`]/g, "");

export function prepared(base: string) {
  return pages.map((page) => {
    const { title, body } = opened(page);
    const text = inTurns(body)
      .map((part) => (part.startsWith("```") ? part : part.replace(/\]\(([^)\s]+)\)/g, (_, link) => `](${target(link, page, base)})`)))
      .join("");
    const first = plain(body.split("\n\n").find((paragraph) => /^[A-Z]/.test(paragraph)) ?? "").replace(/\s+/g, " ");
    return { id: page.slug, title, text, description: first, editUrl: `${repository}/edit/main/${page.file}` };
  });
}

export const files = () => [...new Set(pages.map(({ file }) => new URL(file, root)))];

/** The rows of the table with this first line. */
export function table(file: string, head: string): string[][] {
  const text = read(file);
  const at = text.indexOf(`${head}\n`);
  if (at < 0) throw new Error(`${file} has no table "${head}"`);
  const rows = text.slice(at).split("\n");
  return rows.slice(2, rows.findIndex((row) => !row.startsWith("|"))).map((row) => row.split("|").slice(1, -1).map((cell) => plain(cell).trim()));
}

/** A figure that is said in one of the files. The site isn't built once it isn't there any more. */
export function said(file: string, figure: string): string {
  if (!plain(read(file)).includes(figure)) throw new Error(`${file} doesn't say "${figure}" any more`);
  return figure;
}
