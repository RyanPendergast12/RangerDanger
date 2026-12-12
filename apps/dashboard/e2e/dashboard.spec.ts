import { mkdirSync } from "node:fs";
import { expect, test, type Page } from "@playwright/test";

const SCREENS: Record<string, string> = {
  "": "Command center", live: "Live telemetry", investigations: "Investigations", detections: "Detections", codes: "Diagnostics",
  ghosts: "Ghost hunter", ai: "AI mechanic", electrical: "Electrical health", engine: "Engine health", transmission: "Transmission",
  emissions: "Emissions", modules: "Vehicle modules", explorer: "Telemetry explorer", replay: "Session replay", trips: "Trip analytics",
  reports: "Reports", maintenance: "Maintenance", hardware: "Hardware manager", simulator: "Vehicle simulator", rules: "Rule studio", settings: "Settings",
};
const banner = (page: Page) => page.getByText("SYNTHETIC", { exact: true });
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
  const details = { "investigations/INV-000002": "Sudden voltage dip while running", "detections/DET-000002": "Sudden voltage dip while running" };
  for (const [path, title] of Object.entries({ ...SCREENS, ...details })) {
    await visit(page, path, title);
    const extra = await page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect(extra, `${path || "command center"} is ${extra}px too wide`).toBeLessThanOrEqual(0);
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
