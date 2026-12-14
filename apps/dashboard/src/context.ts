import { createContext, useContext, useEffect, useSyncExternalStore } from "react";
import type { Settings, SignalDef, Vehicle } from "./api";

export interface AppState {
  vehicle: Vehicle; vehicles: Vehicle[]; signals: Record<string, SignalDef>; settings: Settings;
  selectVehicle: (id: string) => void; reloadVehicles: () => void; reloadSettings: () => void;
}
export const AppContext = createContext<AppState | null>(null);
export function useApp(): AppState {
  const app = useContext(AppContext);
  if (!app) throw new Error("useApp needs AppContext");
  return app;
}

/** Opening a record by link switches to its vehicle, so the synthetic frame always matches what is shown. */
export function useRecordVehicle(id: string | undefined) {
  const { vehicle, selectVehicle } = useApp();
  useEffect(() => { if (id && id !== vehicle.id) selectVehicle(id); }, [id]); // eslint-disable-line
}

// -- hash routes such as #/investigations/INV-000001?tab=x
const onHash = (l: () => void) => { addEventListener("hashchange", l); return () => removeEventListener("hashchange", l); };
export function useRoute() {
  const hash = useSyncExternalStore(onHash, () => location.hash);
  const [path = "", query = ""] = hash.replace(/^#\/?/, "").split("?");
  const [page = "", id] = path.split("/");
  return { page, id, query: new URLSearchParams(query) };
}
export const go = (path: string) => { location.hash = `#/${path}`; };

// -- units: the API always speaks metric, conversion is for display only
type System = Settings["units"];
const IMPERIAL: Record<string, [string, number, number]> = {
  "°C": ["°F", 1.8, 32], "km/h": ["mph", 0.621371, 0], km: ["mi", 0.621371, 0],
};
const DIGITS: Record<string, number> = {
  rpm: 0, "°C": 0, "°F": 0, "km/h": 0, mph: 0, V: 2, "%": 1, "g/s": 2, km: 0, mi: 0, kPa: 0, s: 0, ms: 0, "° BTDC": 1, code: 0,
};
export const unitOf = (unit: string, sys: System) => (sys === "imperial" ? IMPERIAL[unit]?.[0] : undefined) ?? unit;
export function convert(v: number, unit: string, sys: System, difference = false): number {
  const f = sys === "imperial" ? IMPERIAL[unit] : undefined;
  return f ? v * f[1] + (difference ? 0 : f[2]) : v;
}
export const toKm = (v: number, sys: System) => (sys === "imperial" ? v / 0.621371 : v);
export const digits = (unit: string) => DIGITS[unit] ?? 1;

export function useUnits() {
  const sys = useApp().settings.units;
  return {
    sys,
    unit: (u: string) => unitOf(u, sys),
    num: (v: number, u: string, d?: number) => convert(v, u, sys).toLocaleString("en-US", {
      minimumFractionDigits: d ?? digits(unitOf(u, sys)), maximumFractionDigits: d ?? digits(unitOf(u, sys)) }),
    show: (v: number | null | undefined, u: string, d?: number) => v == null ? "Not recorded"
      : `${convert(v, u, sys).toLocaleString("en-US", { maximumFractionDigits: d ?? digits(unitOf(u, sys)) })}${
        u === "%" ? "" : " "}${unitOf(u, sys)}`,
  };
}

// -- time and text
export const dateTime = (iso: string) => new Date(iso).toLocaleString(undefined, {
  month: "short", day: "numeric", hour: "numeric", minute: "2-digit",
  ...(new Date(iso).getFullYear() === new Date().getFullYear() ? {} : { year: "numeric" }) });
export function clock(s: number): string {
  const n = Math.max(0, Math.floor(s));
  const [h, m, sec] = [Math.floor(n / 3600), Math.floor((n % 3600) / 60), n % 60];
  return `${h ? `${h}:${String(m).padStart(2, "0")}` : m}:${String(sec).padStart(2, "0")}`;
}
export const percent = (x: number) => `${Math.round(x * 100)}%`;
export const plural = (n: number, one: string, many = `${one}s`) => `${n.toLocaleString()} ${n === 1 ? one : many}`;
const ACRONYMS: Record<string, string> = { pcm: "PCM", egr: "EGR", evap: "EVAP", o2: "O2", ac: "A/C", mil: "MIL", mode06: "Mode $06", vin: "VIN" };
export function words(key: string): string {
  const text = key.split("_").map((w) => ACRONYMS[w] ?? w).join(" ");
  return text.charAt(0).toUpperCase() + text.slice(1);
}
const EVENTS: Record<string, string> = {
  engine_started: "Engine started", engine_stopped: "Engine stopped", adapter_reset: "Adapter restarted itself",
  disconnect: "Connection lost", reconnected: "Connection restored", mode06: "Monitor test results read",
  invalid_value: "Impossible value discarded", collector_crash: "Recorder stopped on an error",
};
export function eventText(kind: string, data: Record<string, unknown>): string {
  if (kind === "dtc") {
    const list = (k: string) => (data[k] as string[]).join(", ");
    const [st, pe] = [list("stored"), list("pending")];
    return st || pe ? `Codes read: ${[st && `stored ${st}`, pe && `pending ${pe}`].filter(Boolean).join("; ")}` : "Codes read: none reported";
  }
  if (kind === "freeze_frame") return `Freeze frame for ${String(data.code)}`;
  if (kind === "readiness") return `Readiness read${data.mil ? ", check engine light on" : ""}`;
  return EVENTS[kind] ?? words(kind);
}
const REASONS: Record<string, string> = {
  never_connected: "Never connected", completed: "Finished", stopped: "Stopped by you", interrupted: "Interrupted", error: "Ended by an error",
  vehicle_stopped_answering: "Vehicle stopped answering", engine_off_battery_saver: "Stopped to spare the battery",
  adapter_unsafe: "Stopped: adapter not safe to use on this truck", port_busy: "Stopped: another program holds the COM port",
  wrong_protocol: "Stopped: adapter reported a protocol other than J1850 PWM",
};
/** Unknown reasons read as neutral words, never as an error or a raw code. */
export const endText = (r: string | null | undefined) => (r ? REASONS[r] ?? `Ended (${words(r).toLowerCase()})` : "Recording");
const REASON_MORE: Record<string, string> = {
  adapter_unsafe: "The adapter searched for a protocol, reported automatic mode or a protocol other than J1850 PWM, or refused a required setup command. Nothing more was sent and it was not retried. Do not use this adapter on the truck.",
  port_busy: "Another program (for example FORScan) holds the COM port. Close it fully, then start again.",
  vehicle_stopped_answering: "The truck answered at first, then went quiet. Every value is shown as stale, not as a reading.",
  never_connected: "The truck never answered. Nothing was measured.",
};
/** One extra plain sentence for a reason, or undefined. */
export const endMore = (r: string | null | undefined) => (r ? REASON_MORE[r] : undefined);
