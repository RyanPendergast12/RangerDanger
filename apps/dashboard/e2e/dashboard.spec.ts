import { mkdirSync } from "node:fs";
import { expect, test, type APIRequestContext, type Page } from "@playwright/test";

const SCREENS: Record<string, string> = {
  "": "Command center", live: "Live telemetry", investigations: "Investigations", detections: "Detections", codes: "Diagnostics",
  ghosts: "Ghost hunter", ai: "AI mechanic", electrical: "Electrical health", engine: "Engine health", transmission: "Transmission",
  emissions: "Emissions", modules: "Vehicle modules", explorer: "Telemetry explorer", replay: "Session replay", trips: "Trip analytics",
  reports: "Reports", maintenance: "Maintenance", hardware: "Hardware manager", simulator: "Vehicle simulator", rules: "Rule studio", settings: "Settings",
  connect: "Connection wizard", vehicle: "Vehicle record", fuel: "Fuel log",
};
// The global banner is the <strong> in app.tsx; table cells (e.g. the Reports logger table) may also say SYNTHETIC.
const banner = (page: Page) => page.locator("strong").filter({ hasText: /^SYNTHETIC$/ });
const vehicle = (page: Page, name: "2004 Ford Ranger Edge 4x4" | "Simulated Ranger") =>
  page.getByRole("group", { name: "Vehicle" }).getByRole("button", { name: new RegExp(name) });
/** Waits for the screen and every request it makes, so errors that arrive late still count. */
const visit = async (page: Page, path: string, title: string) => {
  await page.goto(`/#/${path}`);
  await expect(page.getByRole("heading", { level: 1, name: title, exact: true })).toBeVisible();
  await page.waitForTimeout(150); // a second wave of requests starts once the first has answered
  await expect(page.getByText("Loading", { exact: true })).toHaveCount(0);
  await expect(page.getByRole("alert")).toHaveCount(0);
};
/** SHOTS=1 refreshes the pictures used in the README. */
const shot = async (page: Page, name: string) => {
  if (!process.env.SHOTS) return;
  mkdirSync("../../assets/screenshots", { recursive: true });
  await page.waitForTimeout(700);
  await page.screenshot({ path: `../../assets/screenshots/${name}.png` });
};

let problems: string[];
test.beforeEach(async ({ page }) => {
  problems = [];
  page.on("console", (m) => { if (m.type() === "error") problems.push(`${page.url()}: ${m.text()}`); });
  page.on("pageerror", (e) => problems.push(`${page.url()}: ${e.message}`));
});
/** A fresh browser starts on the real truck; tests about recordings start on the simulated one. */
const startSimulated = (page: Page) => page.addInitScript(() => { localStorage.vehicle ??= "sim-ranger"; });
test.afterEach(() => expect(problems).toEqual([]));

test.beforeAll(async ({ request }) => {
  // Keeps every test away from a real AI server on this computer.
  await request.patch("/api/settings", { data: { ai_enabled: false, ai_base_url: "http://127.0.0.1:9/v1" } });
});

test("a real truck without data is shown as unknown on every screen", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByText("Condition unknown: no data yet.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Connect the adapter" })).toBeVisible();
  await expect(banner(page)).toHaveCount(0);
  await shot(page, "real-truck-no-data");
  for (const [path, title] of Object.entries(SCREENS)) {
    await visit(page, path, title);
  }
  await page.goto("/#/codes");
  await expect(page.getByText("No codes have been read.")).toBeVisible();
});

test("sample history fills every screen without errors", async ({ page }) => {
  await page.goto("/#/simulator");
  await expect(banner(page)).toBeVisible();
  await page.getByRole("button", { name: "Create sample history" }).click();
  await expect(page.getByText("The simulated truck already has 12 sessions.")).toBeVisible({ timeout: 45_000 });
  for (const [path, title] of Object.entries(SCREENS)) {
    await visit(page, path, title);
    await expect(banner(page)).toBeVisible();
    if (path === "") await shot(page, "command-center");
    if (path === "ghosts") await shot(page, "ghost-hunter");
    if (path === "rules") await shot(page, "rule-studio");
    if (path === "connect") await shot(page, "wizard-simulated");
    if (path === "vehicle") await shot(page, "vehicle-synthetic");
    if (path === "fuel") await shot(page, "fuel-synthetic");
  }
});

test("a simulated fault is detected live and opens its investigation", async ({ page }) => {
  await page.goto("/#/simulator");
  await page.getByText("Intermittent electrical fault", { exact: true }).first().click();
  await page.getByRole("group", { name: "Speed" }).getByRole("button", { name: "30×" }).click();
  await shot(page, "simulator");
  await page.getByRole("button", { name: "Start simulation" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Live telemetry" })).toBeVisible();
  await expect(vehicle(page, "Simulated Ranger")).toHaveAttribute("aria-pressed", "true");
  const finding = page.getByRole("link", { name: "Sudden voltage dip while running" });
  await expect(finding).toBeVisible({ timeout: 30_000 });
  await shot(page, "live-telemetry");
  await finding.click();
  await expect(page.getByRole("heading", { level: 1, name: "Sudden voltage dip while running" })).toBeVisible();
  await expect(page.getByText("Not a probability.")).toBeVisible();
  await shot(page, "investigation");
  await page.getByRole("button", { name: /^EV-\d{6}$/ }).first().click();
  await expect(page.getByRole("dialog")).toContainText("Session");
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);

  // Resolving needs a confirmed cause.
  await page.getByRole("button", { name: "Resolve" }).click();
  await expect(page.getByRole("button", { name: "Save resolution" })).toBeDisabled();
  await page.getByLabel("Confirmed cause (required)").fill("Loose negative terminal (test entry)");
  await page.getByRole("button", { name: "Save resolution" }).click();
  await expect(page.getByRole("heading", { name: "Confirmed resolution" })).toBeVisible();
  await page.getByRole("button", { name: "Reopen" }).click();
  await expect(page.getByText("Status changed to open.")).toBeVisible();
  await page.request.post("/api/session/stop");
});

test("evidence cited from another investigation still opens", async ({ page, request }) => {
  const all = (await (await request.get("/api/investigations?vehicle_id=sim-ranger")).json()) as { id: string; title: string }[];
  const inv = all.find((i) => i.title === "Connection drops and recovers")!;
  await page.goto(`/#/investigations/${inv.id}`);
  const hypothesis = page.getByRole("listitem").filter({ hasText: "Voltage dipped in the same session" }).last();
  await hypothesis.getByRole("button").first().click();
  await expect(page.getByRole("dialog").getByText("Effect")).toBeVisible();
});

test("a stored session replays, pauses and seeks", async ({ page }) => {
  await startSimulated(page);
  await page.goto("/#/replay?session=S-000007&t=20");
  await expect(page.getByTestId("clock")).toContainText("0:20");
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByTestId("clock")).not.toContainText("0:20");
  await page.getByRole("button", { name: "Pause" }).click();
  await page.getByRole("button", { name: "Next finding" }).click();
  await page.getByRole("slider").focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("img", { name: /^Engine speed: \d/ })).toBeVisible();
  await shot(page, "session-replay");
});

test("charts zoom and the export downloads", async ({ page }) => {
  await startSimulated(page);
  await page.goto("/#/explorer?session=S-000007&signals=adapter_voltage,rpm");
  const plot = page.locator(".u-over").first();
  await plot.hover();
  const box = (await plot.boundingBox())!;
  await page.mouse.move(box.x + 100, box.y + 40);
  await page.mouse.down();
  await page.mouse.move(box.x + 300, box.y + 40, { steps: 5 });
  await page.mouse.up();
  await expect(page.getByRole("button", { name: "Show whole session" })).toBeVisible();
  await shot(page, "telemetry-explorer");
  const download = page.waitForEvent("download");
  await page.getByRole("link", { name: "Export CSV" }).click();
  expect((await download).suggestedFilename()).toBe("S-000007.csv");
});

const EMPTY = "No external logger recording imported for this session; see docs/LOGGER-IMPORT.md";
/** The sample history attaches one synthetic trace to one session; find it instead of guessing its id. */
async function sessionWithTrace(request: APIRequestContext) {
  const rows = (await (await request.get("/api/sessions?vehicle_id=sim-ranger&limit=500")).json()) as { id: string }[];
  for (const r of rows) {
    if (((await (await request.get(`/api/sessions/${r.id}/imports`)).json()) as unknown[]).length) return r.id;
  }
  throw new Error("no session has an imported logger trace");
}

test("the synthetic logger trace is plotted next to the adapter voltage, labelled and within its point budget", async ({ page, request }) => {
  await startSimulated(page);
  const demo = await sessionWithTrace(request);
  const detail = (await (await request.get(`/api/sessions/${demo}`)).json()) as { summary: { signals: Record<string, unknown> } };
  const urls: string[] = [];
  page.on("request", (r) => { if (r.url().includes("/telemetry")) urls.push(r.url()); });
  const first = page.waitForResponse((r) => r.url().includes("signals=logger_voltage"));
  await page.goto(`/#/explorer?session=${demo}&signals=adapter_voltage,module_voltage,logger_voltage`);
  const body = (await (await first).json()) as { series: { logger_voltage: { t: number[]; samples: number; external: boolean; synthetic: boolean } } };
  const sent = Number(new URL((await first).url()).searchParams.get("points"));
  expect(sent).toBeGreaterThanOrEqual(10);
  expect(sent).toBeLessThanOrEqual(2000); // chart budget, far below the API cap of 20000
  const got = body.series.logger_voltage;
  expect(got.external).toBe(true);
  expect(got.synthetic).toBe(true);
  expect(got.samples).toBeGreaterThan(got.t.length); // the trace was reduced, not sent whole
  expect(got.t.length).toBeLessThanOrEqual(sent);
  // One plot with each source named for what it is.
  const plot = page.getByRole("figure").filter({ hasText: "Voltage from separate sources" });
  await expect(plot.getByText("Adapter (OBD pin 16, about 1 sample/s)").first()).toBeVisible();
  await expect(plot.getByText("External logger (battery posts, fast)").first()).toBeVisible();
  if ("module_voltage" in detail.summary.signals) await expect(plot.getByText("Module (PCM)").first()).toBeVisible();
  else await expect(plot.getByText("Module (PCM)")).toHaveCount(0); // not recorded: left out, never drawn as zero
  await expect(page.getByRole("checkbox", { name: /External logger voltage/ })).toBeChecked();
  // Provenance.
  const panel = page.getByRole("region", { name: "External logger recording" }).or(page.locator("section", { hasText: "External logger recording" })).first();
  await expect(panel.getByText("SYNTHETIC TRACE")).toBeVisible();
  await expect(panel.getByText("synthetic demo trace")).toBeVisible();
  await expect(panel.getByText("synthetic-logger-demo.csv")).toBeVisible();
  await expect(panel.getByText("1,000 Hz")).toBeVisible();
  await expect(panel.getByText("4,000", { exact: true })).toBeVisible();
  await expect(panel.getByText("60 s", { exact: true })).toBeVisible();
  await expect(panel.getByText("NOT ALIGNED")).toHaveCount(0); // the demo trace carries an offset
  await expect(panel.getByText(/nothing here has been validated on a real truck/i)).toBeVisible();
  await expect(page.getByTestId("logger-points")).toContainText(`Plotted ${got.t.length.toLocaleString()} of 4,000`);
  // The whole session is asked for without a start, so data before t=0 is never clipped.
  expect(urls.filter((u) => /[?&]start=0(&|$)/.test(u))).toEqual([]);

  // Zooming asks again once, with the visible range and the same budget.
  const zoomed = page.waitForRequest((r) => r.url().includes("signals=logger_voltage") && r.url().includes("start="));
  const over = page.locator(".u-over").first();
  const box = (await over.boundingBox())!;
  await page.mouse.move(box.x + box.width * 0.2, box.y + 40);
  await page.mouse.down();
  await page.mouse.move(box.x + box.width * 0.5, box.y + 40, { steps: 8 });
  await page.mouse.up();
  const again = new URL((await zoomed).url());
  expect(Number(again.searchParams.get("points"))).toBeLessThanOrEqual(2000);
  await page.waitForTimeout(800);
  expect(urls.filter((u) => u.includes("signals=logger_voltage") && u.includes("start=")).length).toBe(1);
});

test("sessions without an import say so, and a trace that is not aligned says so", async ({ page, request }) => {
  await startSimulated(page);
  const demo = await sessionWithTrace(request);
  const none = ["S-000007", "S-000001"].find((id) => id !== demo)!;
  await page.goto(`/#/explorer?session=${none}&signals=adapter_voltage`);
  await expect(page.getByText(EMPTY)).toBeVisible();
  await page.getByRole("checkbox", { name: /External logger voltage/ }).check();
  await expect(page.getByText(EMPTY)).toBeVisible(); // still plain text, no zero line
  await expect(page.locator(".no-data")).toHaveCount(0);

  // Electrical health shows the same empty state for the latest session.
  await visit(page, "electrical", "Electrical health");
  await expect(page.getByText(EMPTY)).toBeVisible();

  // A trace without an offset, with a backend warning, is flagged everywhere it is described.
  await page.route(`**/api/sessions/${none}/imports`, (r) => r.fulfill({ json: [{
    id: "IMP-000099", session: none, signal: "logger_voltage", file_name: "C:\\logs\\crank.csv", sha256: "0", imported_at: "2026-01-01T00:00:00+00:00", format: "picoscope-style-csv",
    device: "Test logger", channel: "A", unit_original: "V", scale_to_volts: 1, samples: 10, rate_hz: 100, interval_s: 0.01, offset_s: 0, aligned: false, synthetic: false,
    note: "", t_first: 0, t_last: 0.1, warnings: ["Test warning: file may be cut off"] }] }));
  await page.goto(`/#/explorer?session=${none}&signals=adapter_voltage`);
  await page.reload();
  await expect(page.getByText("NOT ALIGNED")).toBeVisible();
  await expect(page.getByText("crank.csv")).toBeVisible();
  await expect(page.getByText("Test warning: file may be cut off")).toBeVisible();
  await expect(page.getByText("SYNTHETIC TRACE")).toHaveCount(0);
});

test("MOCKED responses: adapter, module and logger voltage render together in one plot", async ({ page }) => {
  // The demo never records module voltage (PID 0x42 is not in the simulator), so this test feeds the page mocked API answers.
  await startSimulated(page);
  const id = "S-000007";
  const N = 2000;
  const slow = Array.from({ length: 181 }, (_, i) => i);
  const fast = Array.from({ length: N }, (_, i) => 60 + i / 1000);
  const series = (t: number[], v: (x: number) => number, extra = {}) => ({ t, v: t.map(v), unit: "V", source: "mock", samples: t.length, ...extra });
  const asked: string[] = [];
  await page.route(`**/api/sessions/${id}/imports`, (r) => r.fulfill({ json: [{
    id: "IMP-000098", session: id, signal: "logger_voltage", file_name: "mock-logger.csv", sha256: "0", imported_at: "2026-01-01T00:00:00+00:00", format: "picoscope-style-csv",
    device: "mocked logger", channel: "A", unit_original: "V", scale_to_volts: 1, samples: N, rate_hz: 1000, interval_s: 0.001, offset_s: 60, aligned: true, synthetic: true,
    note: "", t_first: 60, t_last: 62, warnings: [] }] }));
  await page.route(new RegExp(`/api/sessions/${id}/telemetry`), (r) => {
    const url = r.request().url();
    asked.push(url);
    const logger = url.includes("signals=logger_voltage");
    return r.fulfill({ json: { session: id, series: logger
      ? { logger_voltage: series(fast, (x) => 12.5 + 0.05 * Math.sin(x * 50), { external: true, synthetic: true, aligned: true, imports: ["IMP-000098"] }) }
      : { adapter_voltage: series(slow, () => 13.9), module_voltage: series(slow, () => 13.7) } } });
  });
  await page.goto(`/#/explorer?session=${id}&signals=adapter_voltage,module_voltage,logger_voltage`);
  const plots = page.getByRole("figure").filter({ hasText: "Voltage from separate sources" });
  await expect(plots).toHaveCount(1);
  await expect(plots.getByText("Adapter (OBD pin 16, about 1 sample/s)").first()).toBeVisible();
  await expect(plots.getByText("Module (PCM)").first()).toBeVisible();
  await expect(plots.getByText("External logger (battery posts, fast)").first()).toBeVisible();
  await expect(page.getByText("SYNTHETIC TRACE")).toBeVisible();
  await expect(page.getByTestId("logger-points")).toHaveText(`Plotted all ${N.toLocaleString()} logger samples in view.`);
  const sent = asked.filter((u) => u.includes("signals=logger_voltage")).map((u) => Number(new URL(u).searchParams.get("points")));
  expect(sent.length).toBeGreaterThan(0);
  for (const p of sent) { expect(p).toBeLessThanOrEqual(2000); expect(p).toBeGreaterThanOrEqual(N); } // the mocked length fits the budget
});

test("reports keep the synthetic label", async ({ page }) => {
  await startSimulated(page);
  await page.goto("/#/reports");
  await page.getByRole("button", { name: "Investigation", exact: true }).click();
  await expect(page.getByRole("article")).toContainText("Synthetic data from the simulator");
  await expect(page.getByRole("heading", { name: "Hypotheses" })).toBeVisible();
  const popup = page.waitForEvent("popup");
  await page.getByRole("link", { name: "Open printable report" }).click();
  await expect((await popup).getByText(/SYNTHETIC DATA/)).toBeVisible();
});

test("the rule editor validates and tests against a recording", async ({ page }) => {
  await startSimulated(page);
  await page.goto("/#/rules");
  const rules = (await (await page.request.get("/api/rules")).json()) as { id: string; title: string }[];
  // Every installed rule must survive the trip through the YAML editor.
  for (const r of rules) {
    await page.getByRole("button", { name: r.id }).click();
    await page.getByRole("button", { name: "Check the format" }).click();
    await expect(page.getByText("The format is valid.")).toBeVisible();
  }
  await page.getByRole("button", { name: "RD-ELEC-004" }).click();
  await page.getByLabel("Recording").selectOption("S-000007");
  await page.getByRole("button", { name: "Test on this recording" }).click();
  await expect(page.getByText(/^Fired \d+ times in/)).toBeVisible();
  await page.getByLabel("Rule as YAML").fill("id: nope");
  await page.getByRole("button", { name: "Check the format" }).click();
  await expect(page.getByText("Not a valid rule")).toBeVisible();
});

test("answers say they came from the rules when the AI is off", async ({ page }) => {
  await startSimulated(page);
  await page.goto("/#/ai");
  await page.getByLabel("Your question").fill("Why does the voltage drop?");
  await page.getByRole("button", { name: "Ask" }).click();
  await expect(page.getByText("Answered by rules, not AI")).toBeVisible();
  await expect(page.getByRole("button", { name: /^EV-/ }).first()).toBeVisible();
});

test("an AI answer shows its caution and separates unsupported claims", async ({ page }) => {
  await startSimulated(page);
  // Canned reply: no AI server is contacted in these tests.
  await page.route("**/api/ai/ask", (r) => r.fulfill({ json: { source: "ai", model: "test-model", notice: "Wording not verified.", summary: "Voltage dips.",
    claims: [{ text: "It dipped.", evidence_ids: ["EV-000002"] }], unsupported_claims: [{ text: "The alternator is bad.", evidence_ids: [] }],
    uncertainty: "", next_steps: [], unsafe_items_removed: 0 } }));
  await page.goto("/#/ai");
  await page.getByLabel("Your question").fill("Why?!");
  await page.getByRole("button", { name: "Ask" }).click();
  await expect(page.getByText("Answered by AI: test-model")).toBeVisible();
  await expect(page.getByText("Wording not verified.")).toBeVisible();
  await expect(page.getByText("Not supported by the recorded evidence").locator("..")).toContainText("The alternator is bad.");
});

test("the live connection comes back by itself", async ({ page }) => {
  let opened = 0;
  await page.routeWebSocket("**/api/ws", (ws) => {
    ws.connectToServer();
    if (++opened === 1) setTimeout(() => void ws.close(), 1500);
  });
  await page.goto("/");
  await expect(page.getByText("Not recording")).toBeVisible();
  await expect(page.getByText("Server connection lost, retrying")).toBeVisible();
  await expect(page.getByText("Not recording")).toBeVisible();
  expect(opened).toBeGreaterThan(1);
});

test("detections, maintenance and units", async ({ page }) => {
  await startSimulated(page);
  await page.goto("/#/detections");
  await page.getByRole("link", { name: "Low resting voltage before start" }).first().click();
  await page.getByRole("button", { name: "Mark false positive" }).click();
  await expect(page.getByText("Marked as a false positive. The evidence is kept.")).toBeVisible();

  await page.goto("/#/settings");
  await page.getByRole("button", { name: /Imperial/ }).click();
  await expect(page.getByText("Settings saved.")).toBeVisible();
  await page.goto("/#/maintenance");
  await page.getByLabel("New reading (mi)").fill("100000");
  await page.getByRole("button", { name: "Save odometer" }).click();
  await expect(page.getByText("100,000 mi")).toBeVisible();
  const { odometer_km } = (await (await page.request.get("/api/vehicles/sim-ranger")).json()) as { odometer_km: number };
  expect(odometer_km).toBeCloseTo(160934.4, 0);
  await page.getByText("Add a reminder").click();
  await page.getByLabel("Item").fill("Oil change (test)");
  await page.getByLabel("Every (mi)").fill("5000");
  await page.getByLabel("Last done at (mi)").fill("94000");
  await page.getByRole("button", { name: "Add reminder" }).click();
  await expect(page.getByText("Overdue")).toBeVisible();
  await page.goto("/#/engine");
  await expect(page.getByText("°F").first()).toBeVisible();
  await page.request.patch("/api/settings", { data: { units: "metric" } });
});

test("the VIN helper suggests an engine and the owner confirms it", async ({ page }) => {
  await page.goto("/#/settings");
  await vehicle(page, "2004 Ford Ranger Edge 4x4").click();
  await page.getByLabel("Or look it up from the VIN").fill("1FTZR45E04PA00000"); // made-up serial number
  await page.getByRole("button", { name: "Look up" }).click();
  await page.getByRole("button", { name: "Confirm 4.0L" }).click();
  await expect(page.getByText("Engine set to 4.0L.")).toBeVisible();
  await page.goto("/#/hardware");
  await expect(page.getByRole("button", { name: "Connect and record" })).toBeDisabled();
});

test("no screen overflows a phone", async ({ page }) => {
  await startSimulated(page);
  await page.setViewportSize({ width: 390, height: 844 });
  // Titles come from the API: which finding gets which id depends on how the sample history was seeded.
  const [inv, det] = await Promise.all([
    page.request.get("/api/investigations/INV-000002").then((r) => r.json() as Promise<{ title: string }>),
    page.request.get("/api/detections/DET-000002").then((r) => r.json() as Promise<{ title: string }>)]);
  const details = { "investigations/INV-000002": inv.title, "detections/DET-000002": det.title };
  for (const [path, title] of Object.entries({ ...SCREENS, ...details })) {
    await visit(page, path, title);
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect(extra, `${path || "command center"} is ${extra}px too wide`).toBeLessThanOrEqual(0);
    if (path === "connect") await shot(page, "phone-wizard-simulated");
    if (path === "vehicle") await shot(page, "phone-vehicle-synthetic");
    if (path === "fuel") await shot(page, "phone-fuel-synthetic");
  }
  await page.goto("/");
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("dialog", { name: "Menu" }).getByRole("link", { name: "Investigations" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Investigations" })).toBeVisible();
  await expect(page.getByRole("dialog", { name: "Menu" })).toHaveCount(0);
  await page.goto("/");
  await page.waitForLoadState("networkidle");
  await shot(page, "phone-command-center");
});

test("fuel log on the demo vehicle: spend split, limits, a refused fill-up, add and delete", async ({ page }) => {
  await startSimulated(page);
  await visit(page, "fuel", "Fuel log");
  await expect(page.getByText("Made-up fill-ups for the simulated truck")).toBeVisible();
  const split = page.getByTestId("decomposition");
  await expect(split.getByRole("region", { name: "Spend change by factor" })).toContainText("Distance driven");
  await expect(split.getByText("SUPPORTED BY DATA").first()).toBeVisible();
  await expect(split.getByText("NONE YET").first()).toBeVisible();
  await expect(page.getByTestId("cannot-tell")).toContainText("Spending alone is not a fault diagnosis.");
  await expect(page.getByTestId("cannot-tell")).toContainText("A fuel leak or a smell of fuel is a safety issue.");
  await expect(page.getByText("Logged by hand. Economy is computed from fill-ups, not measured by the vehicle.")).toBeVisible();
  await expect(page.getByText("INCOMPLETE").first()).toBeVisible();
  const guided = page.getByTestId("guided-check");
  await expect(guided).toContainText("Possibilities, not confirmed");
  await expect(guided).toContainText("What is missing");
  await expect(guided).toContainText("Next checks");

  // Client check mirrors the API and stops before sending.
  await page.getByLabel("Odometer (km)").fill("95000");
  await page.getByLabel("Amount (litres)").fill("500");
  await page.getByRole("button", { name: "Save fill-up" }).click();
  await expect(page.getByRole("alert")).toContainText("at most 150 litres");

  // The server has the last word: an odometer below an earlier entry is refused with its own text.
  await page.getByLabel("Date").fill("2026-08-01");
  await page.getByLabel("Odometer (km)").fill("1000");
  await page.getByLabel("Amount (litres)").fill("20");
  await page.getByRole("button", { name: "Save fill-up" }).click();
  await expect(page.getByRole("alert")).toContainText("the odometer is lower than");
  problems = problems.filter((p) => !p.includes("status of 422")); // the browser logs every 4xx; this one is the point of the test

  // A good entry is saved, shown, and deleted again.
  await page.getByLabel("Date").fill("2026-12-01");
  await page.getByLabel("Odometer (km)").fill("95000");
  await page.getByLabel("Amount (litres)").fill("30");
  await page.getByLabel("Total cost (optional)").fill("40");
  await page.getByRole("button", { name: "Save fill-up" }).click();
  await expect(page.getByText("Fill-up saved.")).toBeVisible();
  const fills = page.getByRole("region", { name: "Fill-ups" });
  const row = fills.getByRole("row", { name: /2026-12-01/ });
  await expect(row).toBeVisible();
  page.once("dialog", (d) => void d.accept());
  await row.getByRole("button", { name: /^Delete fill-up/ }).click();
  await expect(page.getByText("Fill-up deleted.")).toBeVisible();
  await expect(fills.getByRole("row", { name: /2026-12-01/ })).toHaveCount(0);
});

test("deleting a vehicle's data needs its id typed", async ({ page }) => {
  await page.goto("/#/settings");
  await vehicle(page, "Simulated Ranger").click();
  const button = page.getByRole("button", { name: "Delete all data" });
  await expect(button).toBeDisabled();
  await page.getByLabel("Type sim-ranger to confirm").fill("sim-ranger");
  await button.click();
  await expect(page.getByText(/Deleted \d+ sessions/)).toBeVisible();
  await page.goto("/");
  await expect(page.getByText("The simulator has not run yet")).toBeVisible();
});
