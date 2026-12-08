// npm run test:e2e:evidence
//
// Runs the end-to-end tests with a screenshot and a trace of every test,
// passed or failed, then saves the evidence to evidence/<date_time>/:
//   run-info.txt         when, on which commit, with which versions
//   terminal-output.txt  the whole console output of the run
//   report-summary.png   the HTML report: every test and its status
//   report-details/      each test's page in the report: its steps, each
//                        with the file and line of test code that ran it
//   tests/<test>.png     the app as each test finished
//   report/              the HTML report itself, with every trace:
//                        npx playwright show-report evidence/<date_time>/report
// Extra arguments go to Playwright, e.g. -- e2e/farmer.spec.ts
import { chromium } from "@playwright/test";
import { execSync, spawn } from "node:child_process";
import { appendFileSync, cpSync, existsSync, mkdirSync, readdirSync, writeFileSync } from "node:fs";
import os from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";

const root = resolve(import.meta.dirname, "..");
const results = join(root, "test-results");
const reportDir = join(root, "playwright-report");
const report = join(reportDir, "index.html");

// Local time, e.g. 2026-12-09_00-31, so the folder matches the clock.
const started = new Date();
const pad = (n) => String(n).padStart(2, "0");
const stamp = `${started.getFullYear()}-${pad(started.getMonth() + 1)}-${pad(started.getDate())}_${pad(started.getHours())}-${pad(started.getMinutes())}`;
const out = join(root, "evidence", stamp);
const tests = join(out, "tests");
const details = join(out, "report-details");
mkdirSync(tests, { recursive: true });
mkdirSync(details, { recursive: true });

const command = ["npx", "playwright", "test", ...process.argv.slice(2)].join(" ");

// Run the tests, showing the output and keeping a copy of it.
let log = "";
const status = await new Promise((done) => {
  const child = spawn(command, {
    cwd: root,
    shell: true,
    env: { ...process.env, E2E_EVIDENCE: "1", FORCE_COLOR: "0" },
  });
  for (const stream of [child.stdout, child.stderr]) {
    stream.on("data", (chunk) => {
      process.stdout.write(chunk);
      log += chunk;
    });
  }
  child.on("close", (code) => done(code ?? 1));
});
const finished = new Date();

writeFileSync(
  join(out, "terminal-output.txt"),
  `> ${command}\n# started  ${started.toString()}\n# finished ${finished.toString()}\n# exit code ${status}\n\n${log}`,
);

const run = (cmd) => {
  try {
    return execSync(cmd, { cwd: root }).toString().trim();
  } catch {
    return "(unavailable)";
  }
};
writeFileSync(
  join(out, "run-info.txt"),
  [
    "BulanTanom end-to-end test run",
    `Started:      ${started.toString()}`,
    `Finished:     ${finished.toString()}`,
    `Result:       ${status === 0 ? "ALL PASSED" : `FAILED (exit code ${status})`}`,
    `Command:      ${command}`,
    `Git branch:   ${run("git rev-parse --abbrev-ref HEAD")}`,
    `Git commit:   ${run('git log -1 --format="%H  %s  (%an, %ad)"')}`,
    `Uncommitted:  ${run("git status --porcelain") ? "yes, the run includes local changes" : "none"}`,
    `Playwright:   ${run("npx playwright --version")}`,
    `Node.js:      ${process.version}`,
    `OS:           ${os.type()} ${os.release()} (${os.arch()})`,
    `Machine:      ${os.cpus()[0]?.model ?? "?"}, ${Math.round(os.totalmem() / 2 ** 30)} GB RAM`,
    "",
    "Test code:    e2e/*.spec.ts    Config: playwright.config.ts",
    "Full report:  npx playwright show-report report   (run inside this folder)",
    "",
  ].join("\n"),
);

let copied = 0;
if (existsSync(results)) {
  for (const dir of readdirSync(results, { withFileTypes: true })) {
    if (!dir.isDirectory()) continue;
    const pngs = readdirSync(join(results, dir.name)).filter((f) => f.endsWith(".png"));
    pngs.forEach((png, i) => {
      const suffix = pngs.length > 1 ? `-${i + 1}` : "";
      cpSync(join(results, dir.name, png), join(tests, `${dir.name}${suffix}.png`));
      copied++;
    });
  }
}

let detailed = 0;
if (existsSync(report)) {
  cpSync(reportDir, join(out, "report"), { recursive: true });

  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const home = pathToFileURL(report).href;
  await page.goto(home);
  await page.waitForSelector(".test-file-test", { timeout: 15_000 });
  await page.screenshot({ path: join(out, "report-summary.png"), fullPage: true });

  // Each test's own page in the report.
  const links = await page
    .locator(".test-file-test a[href*='testId=']")
    .evaluateAll((as) => [...new Set(as.map((a) => a.getAttribute("href")))]);
  for (const [i, href] of links.entries()) {
    await page.goto(home + href);
    await page.waitForLoadState("networkidle");
    await page.waitForTimeout(300);
    // Named after the test and its project, e.g. 05-adds-a-plant-...-mobile.
    const lines = (await page.locator("body").innerText())
      .split("\n")
      .map((line) => line.trim())
      .filter(Boolean);
    const at = lines.findIndex((line) => /\.(spec|setup)\.ts:\d+$/.test(line));
    const project = lines.slice(at + 1).find((line) => /^(setup|chromium|mobile)$/.test(line));
    const title = [at > 0 ? lines[at - 1] : `test-${i + 1}`, project].filter(Boolean).join(" ");
    await page.screenshot({
      path: join(details, `${pad(i + 1)}-${title.replace(/[^\w]+/g, "-").slice(0, 90)}.png`),
      fullPage: true,
    });
    detailed++;
  }
  await browser.close();
}

// In GitHub Actions: the result and every test's line on the run's page.
if (process.env.GITHUB_STEP_SUMMARY) {
  const lines = log.split("\n").filter((line) => /^\s+(ok|✓|✘|x|-)\s+\d+ |^\s+\d+ (passed|failed|flaky|skipped)/.test(line));
  appendFileSync(
    process.env.GITHUB_STEP_SUMMARY,
    `### Playwright end-to-end tests: ${status === 0 ? "✅ all passed" : "❌ failures"}\n\n\`\`\`\n${lines.join("\n")}\n\`\`\`\n\nScreenshots, report and traces: the **e2e-evidence** artifact below.\n`,
  );
}

console.log(`\nEvidence saved to ${out}`);
console.log("  run-info.txt, terminal-output.txt, report-summary.png");
console.log(`  ${detailed} test detail pages, ${copied} app screenshots, report/ with traces`);
process.exit(status);
