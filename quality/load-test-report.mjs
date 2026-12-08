// Turns the k6 summary (quality-results/load-test-summary.json, written by
// quality/load-test.js) into a Markdown table: printed, and added to the
// GitHub job summary in CI.
import { appendFileSync, readFileSync } from "node:fs";

const { metrics } = JSON.parse(readFileSync("quality-results/load-test-summary.json", "utf8"));
const ms = (value) => `${Math.round(value)} ms`;
const mark = (metric) =>
  Object.values(metric.thresholds ?? {}).every((t) => t.ok) ? "✅" : "❌";

const duration = metrics.http_req_duration;
const failed = metrics.http_req_failed;
const checks = metrics.checks;
const table = [
  "### Load test (k6): 20 users at once for 60 seconds",
  "",
  "| Measure | Result | Target |",
  "|---|---|---|",
  `| Users at once | ${metrics.vus_max.values.max} | 20 |`,
  `| Requests | ${metrics.http_reqs.values.count} (${metrics.http_reqs.values.rate.toFixed(1)} a second) | |`,
  `| Failed requests | ${mark(failed)} ${(failed.values.rate * 100).toFixed(2)}% | under 1% |`,
  `| Checks passed | ${mark(checks)} ${(checks.values.rate * 100).toFixed(2)}% | over 99% |`,
  `| Response time, 95% of requests | ${mark(duration)} ${ms(duration.values["p(95)"])} | under 800 ms |`,
  `| Response time, average / median | ${ms(duration.values.avg)} / ${ms(duration.values.med)} | |`,
  `| Response time, slowest | ${ms(duration.values.max)} | |`,
  "",
].join("\n");

console.log(table);
if (process.env.GITHUB_STEP_SUMMARY) appendFileSync(process.env.GITHUB_STEP_SUMMARY, table);
