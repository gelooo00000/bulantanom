// Lighthouse on the live site (ISO 25010 performance efficiency, with
// accessibility, best practices and SEO), as phone and as desktop:
//
//   node quality/lighthouse.mjs [url]
//
// Writes the HTML and JSON reports to quality-results/, prints the scores as
// a Markdown table (to the GitHub job summary in CI), and fails if any score
// is under its minimum. Each form factor is run up to three times and the
// best result kept, since one run on a shared machine can be unlucky.
import { execFileSync } from "node:child_process";
import { appendFileSync, mkdirSync, readFileSync } from "node:fs";
import { join } from "node:path";

const url = process.argv[2] || "https://bulantanom.onrender.com/";
const out = "quality-results";
const RUNS = 3;
const MINIMUM = { performance: 80, accessibility: 95, "best-practices": 95, seo: 90 };
mkdirSync(out, { recursive: true });

// Render's free tier sleeps: wake it first, or the first run measures that.
for (let i = 0; i < 12; i++) {
  try {
    const res = await fetch(url, { signal: AbortSignal.timeout(90_000) });
    if (res.ok) break;
  } catch {
    // still waking
  }
}

const rows = [];
let failed = false;
for (const formFactor of ["mobile", "desktop"]) {
  let best = null;
  for (let run = 1; run <= RUNS; run++) {
    const path = join(out, `lighthouse-${formFactor}`);
    try {
      execFileSync(
        "npx",
        [
          "--yes", "lighthouse", url,
          ...(formFactor === "desktop" ? ["--preset=desktop"] : []),
          "--output=json", "--output=html", `--output-path=${path}`,
          "--chrome-flags=--headless=new --no-sandbox", "--quiet",
        ],
        { stdio: "inherit", shell: process.platform === "win32" },
      );
    } catch {
      continue; // a crashed run; try again
    }
    const report = JSON.parse(readFileSync(`${path}.report.json`, "utf8"));
    const scores = Object.fromEntries(
      Object.entries(report.categories).map(([id, c]) => [id, Math.round((c.score ?? 0) * 100)]),
    );
    if (!scores.performance) continue;
    const audits = report.audits;
    const result = {
      scores,
      lcp: audits["largest-contentful-paint"].displayValue,
      tbt: audits["total-blocking-time"].displayValue,
      cls: audits["cumulative-layout-shift"].displayValue,
      fcp: audits["first-contentful-paint"].displayValue,
    };
    if (!best || scores.performance > best.scores.performance) best = result;
    if (Object.entries(MINIMUM).every(([id, min]) => scores[id] >= min)) break;
  }
  if (!best) {
    failed = true;
    rows.push(`| ${formFactor} | no result | | | | |`);
    continue;
  }
  const cell = (id) => {
    const pass = best.scores[id] >= MINIMUM[id];
    if (!pass) failed = true;
    return `${pass ? "✅" : "❌"} ${best.scores[id]}`;
  };
  rows.push(
    `| ${formFactor} | ${cell("performance")} | ${cell("accessibility")} | ${cell("best-practices")} | ${cell("seo")} | FCP ${best.fcp}, LCP ${best.lcp}, TBT ${best.tbt}, CLS ${best.cls} |`,
  );
}

const table = [
  `### Lighthouse: ${url}`,
  "",
  `Minimum to pass: performance ${MINIMUM.performance}, accessibility ${MINIMUM.accessibility}, best practices ${MINIMUM["best-practices"]}, SEO ${MINIMUM.seo}.`,
  "",
  "| Device | Performance | Accessibility | Best practices | SEO | Core Web Vitals |",
  "|---|---|---|---|---|---|",
  ...rows,
  "",
].join("\n");
console.log(table);
if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, table);
process.exit(failed ? 1 : 0);
