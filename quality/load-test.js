// Load test (ISO 25010 performance efficiency and reliability), run with k6:
//
//   k6 run quality/load-test.js
//
// Against the E2E stack (e2e/start-backend.mjs and `next start`), never the
// live site: Render's free tier would measure its own limits, not the code.
// 20 users at once for a minute, each opening the public pages and the
// Farmer's and LGU Officer's main data, as the app does. It passes only if
// fewer than 1% of requests fail and 95% are answered within 800 ms.
import { check, group, sleep } from "k6";
import http from "k6/http";
import { textSummary } from "https://jslib.k6.io/k6-summary/0.0.2/index.js";

const FRONTEND = __ENV.FRONTEND_URL || "http://localhost:3100";
const API = __ENV.API_URL || "http://127.0.0.1:8100/api";
// Written by seed_e2e when the E2E backend starts.
const SEED = JSON.parse(open("../.e2e/seed.json"));

export const options = {
  scenarios: {
    users: {
      executor: "ramping-vus",
      startVUs: 0,
      stages: [
        { duration: "20s", target: 20 }, // ramp up
        { duration: "60s", target: 20 }, // hold
        { duration: "10s", target: 0 }, // ramp down
      ],
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.01"],
    http_req_duration: ["p(95)<800"],
    checks: ["rate>0.99"],
  },
};

/** One sign-in per role, shared by every virtual user (5 a minute allowed). */
export function setup() {
  const signIn = (role, email) => {
    const res = http.post(
      `${API}/auth/${role}/login/`,
      JSON.stringify({ email, password: SEED.password }),
      { headers: { "Content-Type": "application/json" } },
    );
    if (res.status !== 200) throw new Error(`${role} sign-in failed: ${res.status} ${res.body}`);
    return res.json("access");
  };
  return {
    farmer: signIn("farmer", "e2e-farmer@example.com"),
    lgu: signIn("lgu", "e2e-lgu@example.com"),
  };
}

const ok = (res, name) => check(res, { [`${name} is 200`]: (r) => r.status === 200 });

export default function userJourney(tokens) {
  const as = (token) => ({ headers: { Authorization: `Bearer ${token}` } });

  group("visitor: public pages", () => {
    ok(http.get(`${FRONTEND}/`), "landing page");
    ok(http.get(`${FRONTEND}/login`), "sign-in page");
  });
  sleep(1);

  group("farmer: dashboard data", () => {
    ok(http.get(`${API}/farmer/dashboard/`, as(tokens.farmer)), "farmer dashboard");
    ok(http.get(`${API}/farmer/risk/`, as(tokens.farmer)), "farmer risk");
    ok(http.get(`${API}/farmer/crops/`, as(tokens.farmer)), "crop list");
  });
  sleep(1);

  group("lgu: analytics", () => {
    ok(http.get(`${API}/analytics/summary/`, as(tokens.lgu)), "lgu analytics summary");
    ok(http.get(`${API}/analytics/overview/`, as(tokens.lgu)), "lgu analytics overview");
  });
  sleep(1);
}

export function handleSummary(data) {
  return {
    stdout: textSummary(data, { indent: " ", enableColors: false }),
    "quality-results/load-test-summary.json": JSON.stringify(data, null, 2),
  };
}
