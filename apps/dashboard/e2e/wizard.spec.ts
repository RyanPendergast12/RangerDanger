import { expect, test, type Page } from "@playwright/test";

// Runs after dashboard.spec.ts (alphabetical), so everything that needs seeded data lives there; these tests use the
// server's real answers for the shape and mocked answers for states a simulator cannot produce.

let problems: string[];
test.beforeEach(async ({ page }) => {
  problems = [];
  page.on("console", (m) => { if (m.type() === "error") problems.push(`${page.url()}: ${m.text()}`); });
  page.on("pageerror", (e) => problems.push(`${page.url()}: ${e.message}`));
});
test.afterEach(() => expect(problems).toEqual([]));
const startSimulated = (page: Page) => page.addInitScript(() => { localStorage.vehicle ??= "sim-ranger"; });
const banner = (page: Page) => page.locator("strong").filter({ hasText: /^SYNTHETIC$/ });

type Step = { id: string; status: string; plain_english_detail: string; next_action: string | null; [k: string]: unknown };
type Wiz = { steps: Step[]; session: unknown; adapter: unknown; vehicle_state: unknown; [k: string]: unknown };
/** The real wizard answer for the real truck, edited by `edit`, served for every wizard request. */
async function mockWizard(page: Page, edit: (w: Wiz) => void) {
  const base = (await (await page.request.get("/api/wizard?vehicle_id=ranger-2004")).json()) as Wiz;
  edit(base);
  await page.route("**/api/wizard*", (r) => r.fulfill({ json: base }));
}

test("the wizard shows 15 steps, the parked banner and the simulated notice", async ({ page }) => {
  await startSimulated(page);
  await page.goto("/#/connect");
  await expect(page.getByRole("heading", { level: 1, name: "Connection wizard" })).toBeVisible();
  await expect(page.getByRole("list", { name: "Connection steps" }).locator("li[data-step]")).toHaveCount(15);
  await expect(page.getByTestId("parked-banner")).toContainText("Do this parked - do not use the laptop while driving");
  await expect(page.getByText("simulated: this proves the software path, not your truck").first()).toBeVisible();
  await expect(page.getByTestId("vehicle-state")).toBeVisible();
  // Every step says its state in words, not only by colour.
  for (const li of await page.locator("li[data-step]").all()) await expect(li).toContainText(/Done|Do this next|Waiting|BLOCKED|Needs the adapter|Unavailable/);
  // Nothing on the page can send a command or tick the parked confirmation.
  await expect(page.getByRole("checkbox")).toHaveCount(0);
  await expect(page.getByRole("button", { name: /start|connect and record/i })).toHaveCount(0);
});

const BLOCKS = [
  { id: "protocol", quirk: "no_pwm", end: "adapter_unsafe", text: "Do not use it on this truck. Use an adapter that lists J1850 PWM, or ask the seller; keep the return window open." },
  { id: "port", quirk: "port_busy", end: "port_busy", text: "Close FORScan and any other scan tool (fully, not minimised) and a second RangerDanger window, then start again." },
  { id: "adapter", quirk: "searching", end: "adapter_unsafe", text: "Unplug the adapter for 10 seconds and try again. If it repeats, do not use it on the truck." },
];
for (const b of BLOCKS) {
  test(`MOCKED: a blocked ${b.id} step (${b.quirk}) shows the plain next action verbatim`, async ({ page }) => {
    await mockWizard(page, (w) => {
      const s = w.steps.find((x) => x.id === b.id)!;
      s.status = "blocked"; s.plain_english_detail = "The adapter reports something this truck cannot use."; s.next_action = b.text;
      w.session = { id: "S-000099", running: false, end_reason: b.end };
    });
    await page.goto("/#/connect");
    const step = page.locator(`li[data-step="${b.id}"]`);
    await expect(step).toHaveAttribute("data-status", "blocked");
    await expect(step).toContainText("BLOCKED");
    await expect(step.getByText(b.text, { exact: false })).toBeVisible();
    await expect(page.getByText(/Stopped: (adapter not safe|another program holds)/).first()).toBeVisible();
    await expect(page.getByRole("heading", { level: 1 })).toBeVisible();
  });
}

test("MOCKED: unknown end reasons read neutrally and firmware is never guessed", async ({ page }) => {
  await mockWizard(page, (w) => {
    w.session = { id: "S-000098", running: false, end_reason: "some_future_reason" };
    w.adapter = { profile_id: "generic_elm327", profile_name: "Generic ELM327", identity_confidence: "unknown", banner: null, cautions: [], simulated: false, atrv_v: 12.4,
      firmware: { version: null, determinable: false, minimum_known: null, meets_minimum: null, note: null, check_with: null } };
  });
  await page.route("**/api/vehicles/*/capabilities", (r) => r.fulfill({ json: { discovered: true, session: "S-000098", signals: {}, services: {}, modules: [], pids: [],
    adapter: { identity: "ELM327", stn: null, protocol_number: "6", protocol_name: "CAN 11 bit, 500 kbit/s", protocol_auto: false, link: "COM9" } } }));
  await page.goto("/#/connect");
  await expect(page.getByText("not readable with the read-only command set - see the hardware guide")).toBeVisible();
  await expect(page.getByText("Ended (some future reason)")).toBeVisible();
  await expect(page.getByText("Banner match")).toHaveCount(0);
  await expect(page.getByText("NOT J1850 PWM")).toBeVisible();
  await expect(page.getByText("adapter voltage at OBD pin 16, not battery voltage")).toBeVisible();
  await expect(banner(page)).toHaveCount(0);
});

test("vehicle record: evidence badges, unverified banner, overlay help, no synthetic label on the real truck", async ({ page }) => {
  await page.goto("/#/vehicle");
  await expect(page.getByRole("heading", { level: 1, name: "Vehicle record" })).toBeVisible();
  await expect(page.getByText("Nothing here has been measured on this truck yet")).toBeVisible();
  await expect(page.getByTestId("overlay-status")).toContainText("No private overlay file found - add one under data/vehicle-local/");
  await expect(page.getByText("AUTHORITATIVE-RESEARCH").first()).toBeVisible();
  await expect(page.getByText("UNVERIFIED-ASSUMPTION").first()).toBeVisible();
  await expect(page.getByRole("region", { name: "Owner-reported facts" })).toContainText("Engine"); // the engine chosen in Settings is owner-reported
  await expect(banner(page)).toHaveCount(0);
  await expect(page.getByText("SYNTHETIC DATA", { exact: true })).toHaveCount(0);
});

test("vehicle record of the demo vehicle says SYNTHETIC and shows the public profile only", async ({ page }) => {
  await startSimulated(page);
  await page.goto("/#/vehicle");
  await expect(page.getByText("SYNTHETIC: public profile only. This is not a real vehicle.")).toBeVisible();
  await expect(page.getByText("SYNTHETIC DATA", { exact: true })).toBeVisible();
  await expect(page.getByText("Nothing here has been measured on this truck yet")).toBeVisible();
  await expect(page.getByText("OWNER-REPORTED", { exact: true })).toHaveCount(1);
  await expect(page.getByTestId("overlay-status")).toContainText("Not applicable");
  await expect(banner(page)).toBeVisible();
});

test("MOCKED: owner-reported battery info is labelled and a refused overlay says why", async ({ page }) => {
  await page.route("**/api/vehicles/*/record", async (r) => {
    const real = (await (await r.fetch()).json()) as { fields: unknown[]; overlay: unknown };
    real.fields.push({ key: "owner:battery", label: "Battery", value: { age_years: 3 }, evidence: "OWNER-REPORTED", source: "owner file (test)" });
    real.overlay = { status: "refused", message: "The file holds a value that looks like a VIN, so it was not loaded.", example: false };
    await r.fulfill({ json: real });
  });
  await page.goto("/#/vehicle");
  const panel = page.getByRole("region", { name: "Owner-reported facts" });
  await expect(panel).toContainText("Battery");
  await expect(panel).toContainText("Age years: 3");
  await expect(page.getByTestId("overlay-status")).toContainText("refused");
  await expect(page.getByText("so it was not loaded")).toBeVisible();
});

test("MOCKED: valid, stale, no data and unavailable are four different things", async ({ page }) => {
  const sig = (label: string, over: object) => ({ value: null, unit: "rpm", label, source: "x", t: null, age_s: null, support: "supported", validity: "no_data", ...over });
  await page.route("**/api/vehicles/*/latest", (r) => r.fulfill({ json: { session: "S-000097", running: false, synthetic: false, end_reason: "vehicle_stopped_answering", signals: {
    rpm: sig("Engine RPM", { value: 850, t: 100, age_s: 1, validity: "valid" }),
    coolant_temp: sig("Coolant temperature", { value: 92, unit: "°C", t: 60, age_s: 40, validity: "stale", end_reason: "vehicle_stopped_answering" }),
    maf: sig("Mass airflow", {}),
    map: sig("Manifold pressure", { support: "unsupported" }),
  } } }));
  await page.goto("/#/connect");
  const table = page.getByRole("region", { name: "Telemetry coverage" });
  await expect(table.getByRole("row", { name: /Engine RPM/ })).toContainText("VALID");
  await expect(table.getByRole("row", { name: /Coolant temperature/ })).toContainText("STALE");
  await expect(table.getByRole("row", { name: /Coolant temperature/ })).toContainText("40 s old; Vehicle stopped answering");
  await expect(table.getByRole("row", { name: /Mass airflow/ })).toContainText("NO DATA");
  await expect(table.getByRole("row", { name: /Mass airflow/ })).not.toContainText(/\b0\b/);
  await expect(table.getByRole("row", { name: /Manifold pressure/ })).toContainText("UNAVAILABLE");
  await expect(page.getByTestId("coverage-summary")).toContainText("1 valid, 1 stale, 1 no data yet, 1 unavailable");
  // Existing screens follow the same rule: the stale value is labelled, the missing ones are never zero.
  await page.goto("/#/engine");
  await expect(page.getByText(/STALE, 40 s old, vehicle stopped answering/).first()).toBeVisible();
  await expect(page.getByRole("row", { name: /Manifold pressure/ })).toContainText("Unavailable");
  await expect(page.getByRole("row", { name: /Mass airflow/ }).last()).toContainText("No data");
  problems = problems.filter((p) => !p.includes("status of 404")); // the mocked session has no telemetry
});
