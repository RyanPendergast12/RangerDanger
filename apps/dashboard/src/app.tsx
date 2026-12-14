import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState, type ComponentType, type CSSProperties } from "react";
import { useApi, type Settings, type SignalDef, type Vehicle } from "./api";
import { AppContext, clock, useRoute, type AppState } from "./context";
import { connectLive, useLive } from "./live";
import { cx, OtherVehicleNotice, Page } from "./ui";

const from = <K extends string>(load: () => Promise<Record<K, ComponentType>>, name: K) =>
  lazy(async () => ({ default: (await load())[name] }));
const monitor = () => import("./screens/monitor");
const investigate = () => import("./screens/investigate");
const diagnose = () => import("./screens/diagnose");
const systems = () => import("./screens/systems");
const recordings = () => import("./screens/recordings");
const workshop = () => import("./screens/workshop");
const setup = () => import("./screens/setup");
const connect = () => import("./screens/connect");
const vehicleScreen = () => import("./screens/vehicle");
const fuel = () => import("./screens/fuel");

const NAV: [string, [string, string, ComponentType][]][] = [
  ["Monitor", [
    ["", "Command center", from(monitor, "CommandCenter")],
    ["live", "Live telemetry", from(monitor, "LiveTelemetry")],
  ]],
  ["Investigate", [
    ["investigations", "Investigations", from(investigate, "Investigations")],
    ["detections", "Detections", from(investigate, "Detections")],
    ["codes", "Diagnostics", from(diagnose, "Diagnostics")],
    ["ghosts", "Ghost hunter", from(diagnose, "GhostHunter")],
    ["ai", "AI mechanic", from(diagnose, "AiMechanic")],
  ]],
  ["Truck systems", [
    ["electrical", "Electrical health", from(systems, "Electrical")],
    ["engine", "Engine health", from(systems, "Engine")],
    ["transmission", "Transmission", from(systems, "Transmission")],
    ["emissions", "Emissions", from(systems, "Emissions")],
    ["modules", "Vehicle modules", from(systems, "Modules")],
    ["vehicle", "Vehicle record", from(vehicleScreen, "VehiclePage")],
  ]],
  ["Recordings", [
    ["explorer", "Telemetry explorer", from(recordings, "Explorer")],
    ["replay", "Session replay", from(recordings, "Replay")],
    ["trips", "Trip analytics", from(recordings, "Trips")],
    ["reports", "Reports", from(workshop, "Reports")],
    ["maintenance", "Maintenance", from(workshop, "MaintenanceLog")],
    ["fuel", "Fuel log", from(fuel, "FuelLog")],
  ]],
  ["Set up", [
    ["connect", "Connection wizard", from(connect, "Connect")],
    ["hardware", "Hardware manager", from(setup, "Hardware")],
    ["simulator", "Vehicle simulator", from(setup, "Simulator")],
    ["rules", "Rule studio", from(setup, "RuleStudio")],
    ["settings", "Settings", from(setup, "SettingsPage")],
  ]],
];
const PAGES = new Map(NAV.flatMap(([, items]) => items.map(([id, , C]) => [id, C] as const)));

const stored = () => { try { return localStorage.getItem("vehicle"); } catch { return null; } };

export function App() {
  useEffect(connectLive, []);
  const vehicles = useApi<Vehicle[]>("/vehicles", true);
  const signals = useApi<SignalDef[]>("/signals");
  const settings = useApi<Settings>("/settings");
  const error = vehicles.error ?? signals.error ?? settings.error;
  if (vehicles.data && signals.data && settings.data)
    return <Shell vehicles={vehicles.data} signals={signals.data} settings={settings.data}
      reloadVehicles={vehicles.reload} reloadSettings={settings.reload} />;
  return <main className="p-8"><h1>RangerDanger</h1><p className="mt-2 text-dim" role={error ? "alert" : "status"}>{error ?? "Starting"}</p>
    {error && <button className="btn mt-4" onClick={() => location.reload()}>Try again</button>}</main>;
}

function Shell({ vehicles, signals, ...rest }: {
  vehicles: Vehicle[]; signals: SignalDef[]; settings: Settings; reloadVehicles: () => void; reloadSettings: () => void;
}) {
  const { page, id } = useRoute();
  const [chosen, setChosen] = useState(stored);
  const vehicle = vehicles.find((v) => v.id === chosen) ?? vehicles.find((v) => !v.synthetic) ?? vehicles[0]!;
  const selectVehicle = useCallback((v: string) => {
    try { localStorage.setItem("vehicle", v); } catch { /* private window: keep it for this visit */ }
    setChosen(v);
  }, []);
  const byName = useMemo(() => Object.fromEntries(signals.map((s) => [s.name, s])), [signals]);
  const app: AppState = { vehicle, vehicles, signals: byName, selectVehicle, ...rest };

  const menu = useRef<HTMLDialogElement>(null);
  const first = useRef(true);
  useEffect(() => {
    menu.current?.close();
    if (first.current) { first.current = false; return; }
    scrollTo(0, 0);
    // Lazy screens mount a moment later; move focus to the new heading for keyboard and screen reader users.
    const timer = setTimeout(() => document.getElementById("page-title")?.focus({ preventScroll: true }), 120);
    return () => clearTimeout(timer);
  }, [page, id]);

  const Screen = PAGES.get(page);
  // The simulator screen only ever deals in synthetic data, whichever vehicle is selected.
  const synthetic = vehicle.synthetic || page === "simulator";
  return (
    <AppContext value={app}>
      <a href="#page-title" onClick={(e) => { e.preventDefault(); document.getElementById("page-title")?.focus(); }}
        className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-ink focus:text-ground focus:px-3 focus:py-2">Skip to content</a>
      {synthetic && <div className="synthetic-frame" aria-hidden="true" />}
      <div className="min-h-screen lg:grid lg:grid-cols-[212px_minmax(0,1fr)]">
        <div className="hidden lg:block border-r border-line"><div className="sticky top-0 h-screen overflow-y-auto"><Brand /><Nav page={page} /></div></div>
        <div className="min-w-0" style={{ "--bar": synthetic ? "84px" : "51px" } as CSSProperties}>
          <div className="sticky top-0 z-30">
            {synthetic && <div role="note" className="hatch bg-[#1c2a38] border-b border-blue px-4 lg:px-7 py-1.5 text-[14px]">
              <strong className="font-semibold bg-blue text-ground px-1.5 rounded-sm">SYNTHETIC</strong> data made by the simulator. <span className="hidden sm:inline">It says nothing about the real truck.</span></div>}
            <div className="bg-ground border-b border-line px-4 lg:px-7 py-2.5 flex flex-wrap items-center gap-x-3 sm:gap-x-5 gap-y-2">
              <button className="btn px-2.5! lg:hidden" onClick={() => menu.current?.showModal()}>Menu</button>
              <VehicleSwitch {...{ vehicles, vehicle, selectVehicle }} />
              <Recorder />
            </div>
          </div>
          <main className="px-4 lg:px-7 py-6 max-w-[1480px]">
            <div className="flex flex-col gap-5">
              {page !== "simulator" && page !== "settings" && <OtherVehicleNotice />}
              <Suspense fallback={<p className="text-dim" role="status">Loading</p>}>
                {Screen ? <Screen key={`${page}:${vehicle.id}`} /> : <Page title="Page not found"><p><a href="#/">Go to the command center</a></p></Page>}
              </Suspense>
            </div>
          </main>
        </div>
      </div>
      <dialog ref={menu} aria-label="Menu" onClick={(e) => { if (e.target === menu.current) menu.current?.close(); }}
        className="m-0 h-dvh max-h-none w-72 max-w-[85vw] border-y-0 border-l-0">
        <div className="flex justify-between items-center pr-3"><Brand /><button className="btn btn-quiet" onClick={() => menu.current?.close()}>Close</button></div>
        <Nav page={page} />
      </dialog>
    </AppContext>
  );
}

const Brand = () => (
  <a href="#/" className="flex items-center gap-2.5 px-4 py-4 no-underline num text-[19px]">
    <svg viewBox="0 0 32 26" width="26" aria-hidden="true"><path d="M5 24a13 13 0 1 1 22 0" fill="none" stroke="var(--color-edge)" strokeWidth="3" strokeDasharray="1.5 3.6" />
      <path d="M16 19 24 8" stroke="var(--color-ink)" strokeWidth="2.6" /><circle cx="16" cy="19" r="2.6" fill="var(--color-ink)" /></svg>
    RangerDanger</a>
);

function Nav({ page }: { page: string }) {
  return (
    <nav aria-label="Main" className="pb-8">
      {NAV.map(([group, items]) => (
        <div key={group} className="mb-3">
          <p className="px-4 pb-1 text-faint text-[13px]">{group}</p>
          <ul>{items.map(([id, label]) => (
            <li key={id}><a href={`#/${id}`} aria-current={page === id ? "page" : undefined}
              className={cx("block px-4 py-1 no-underline border-l-3 -outline-offset-2!", page === id
                ? "border-ink bg-raised font-medium" : "border-transparent text-dim hover:text-ink")}>{label}</a></li>))}</ul>
        </div>))}
    </nav>
  );
}

function VehicleSwitch({ vehicles, vehicle, selectVehicle }: Pick<AppState, "vehicles" | "vehicle" | "selectVehicle">) {
  return (
    <div role="group" aria-label="Vehicle" className="flex border border-edge rounded-sm min-w-0">
      {vehicles.map((v) => {
        const on = v.id === vehicle.id;
        return <button key={v.id} aria-pressed={on} onClick={() => selectVehicle(v.id)}
          className={cx("px-3 py-1 text-left font-medium leading-tight", !on ? "text-dim hover:text-ink" : v.synthetic ? "bg-blue text-ground" : "bg-ink text-ground")}>
          <span className="sm:hidden">{v.synthetic ? "Simulated" : "Real truck"}</span><span className="hidden sm:inline">{v.name}</span></button>;
      })}
    </div>
  );
}

function Recorder() {
  const connected = useLive((s) => s.connected);
  const status = useLive((s) => s.status);
  const t = useLive((s) => Math.floor(s.t));
  return (
    <div className="ml-auto text-[14px] flex items-center gap-3">
      <span role="status" className="flex items-center gap-2">
        {!connected && !status ? <span className="text-dim">Connecting</span> : !connected ? <><i className="size-2.5 border border-amber" aria-hidden="true" /><span><span className="hidden sm:inline">Server connection lost, retrying</span><span className="sm:hidden">Offline</span></span></>
          : status?.running ? <><i className="size-2.5 rounded-full bg-red rec-dot" aria-hidden="true" /><a href="#/live"><span className="sr-only sm:not-sr-only">{status.synthetic ? "Recording the simulator" : "Recording"}</span><span className="sm:hidden" aria-hidden="true">Rec</span></a></>
            : <span className="text-dim"><span className="sr-only sm:not-sr-only">Not recording</span><span className="sm:hidden" aria-hidden="true">Idle</span></span>}
      </span>
      {connected && status?.running && status.adapter && <span className="text-faint hidden md:inline" title="Adapter identity, as reported by the adapter">{status.adapter.profile_name}{status.adapter.simulated ? " (simulated)" : ""}</span>}
      {connected && status?.running && <span className="num sm:w-12">{clock(t)}</span>}
      <span className="text-faint hidden xl:inline" title="RangerDanger never clears codes, runs actuator tests or writes to the truck">Read-only</span>
    </div>
  );
}
