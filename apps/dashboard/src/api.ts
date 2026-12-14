import { useCallback, useEffect, useRef, useState } from "react";
import { useLive } from "./live";

export type Severity = "info" | "low" | "medium" | "high" | "critical";
export type Support = "supported" | "unsupported" | "unknown" | "no_answer" | "prohibited";
export type InvStatus = "open" | "monitoring" | "resolved" | "dismissed";

export interface Firmware { version: string | null; determinable: boolean; minimum_known: string | null; meets_minimum: boolean | null; note: string | null; check_with: string | null; read_from?: string }
/** Short adapter identity from GET /status and /wizard. All text is device-supplied: render as text only. */
export interface AdapterShort {
  profile_id: string; profile_name: string; identity_confidence: string; banner: string | null; firmware: Firmware | null;
  cautions: string[]; simulated: boolean; atrv_v: number | null;
}
export interface Status {
  version: string; running: boolean; session: string | null; synthetic: boolean | null;
  vehicle_id: string | null; rules_loaded: number; adapter?: AdapterShort | null;
}
export interface ProfileData {
  engines: { id: string; name: string; status: string; note: string }[];
  modules: { name: string; address?: string; network: string; reachable: string }[];
  services: Record<string, { expect: string; confidence: string; note?: string }>;
  protocol: { name: string; speed_kbps: number; pins: number[] };
  connector: string; expected_unsupported: string[];
  reference_values: Record<string, string>[];
}
export interface Vehicle {
  id: string; name: string; synthetic: boolean; engine: string; vin_masked: string | null;
  odometer_km: number | null; sessions: number; profile_data?: ProfileData | null;
}
export interface SignalDef {
  name: string; label: string; unit: string; group: string; source: string; lo: number; hi: number; pid: string | null; external?: boolean;
}
export interface LatestSignal {
  value: number | null; unit: string; label: string; source: string; t: number | null; age_s: number | null;
  support: Support; validity: "no_data" | "stale" | "valid"; end_reason?: string | null;
}
export interface Latest { session: string | null; running: boolean; synthetic: boolean; end_reason?: string | null; signals: Record<string, LatestSignal> }
export interface SessionRow {
  id: string; vehicle_id: string; started_at: string; ended_at: string | null; status: string; source: string;
  synthetic: boolean; scenario: string | null; seed: number | null; adapter: string | null; duration_s: number | null;
  distance_km: number | null; detections: number | null; codes: string[] | null; end_reason: string | null;
  start_min_voltage: number | null; comm_errors: number | null; reconnects: number | null;
}
export interface Detection {
  id: string; session: string; vehicle_id: string; rule_id: string; title: string; category: string; severity: Severity;
  confidence: number; t_first: number; t_last: number; count: number; status: "open" | "acknowledged" | "false_positive";
  investigation: string | null; session_started?: string; synthetic?: boolean;
}
export interface Evidence {
  id: string; session: string; detection: string | null; investigation: string | null; kind: string; stance: string;
  signal: string | null; t0: number | null; t1: number | null; value: number | null; statement: string;
}
export interface DetectionDetail extends Detection { evidence: Evidence[]; rule: Rule | null }
export interface Rule {
  id: string; title: string; category: string; severity: Severity; confidence: number; description: string;
  applicability: string; engines?: string[]; condition: Record<string, unknown>; threshold_basis: string;
  false_positives: string[]; references: string[]; enabled?: boolean;
}
export interface SessionEvent { t: number; kind: string; data: Record<string, unknown> }
export interface Capabilities {
  discovered: boolean; note?: string; session?: string; at?: string; signals: Record<string, Support>;
  services: Record<string, Support>; modules: { address: string; name: string; answers: string[] }[]; pids: string[];
  vin_masked?: string; engine_hint?: EngineHint | null;
  adapter?: {
    identity: string; stn: string | null; protocol_number: string; protocol_auto: boolean; link: string;
    profile_id?: string; profile_name?: string; identity_confidence?: string; banner?: string | null; firmware?: Firmware | null;
    supports_stn?: boolean; usb?: { vid: string; pid: string } | null; protocol_name?: string; atrv_v?: number | null;
    cautions?: string[]; unverified?: boolean; simulated?: boolean; genuine_clone_note?: string;
  };
}
export interface EngineHint { engine: string; name: string; basis: string; confidence: string }
export interface SessionDetail extends Omit<SessionRow, "duration_s" | "codes"> {
  capabilities: Partial<Capabilities>; events: SessionEvent[]; findings: Detection[];
  summary: {
    signals?: Record<string, { min: number; max: number; mean: number; n: number }>; duration_s?: number;
    codes?: string[]; end_reason?: string; rules_skipped?: Record<string, string>;
  } | null;
}
export interface Investigation {
  id: string; vehicle_id: string; category: string; title: string; rule_id: string; severity: Severity;
  confidence: number; status: InvStatus; created_at: string; updated_at: string; synthetic: boolean;
  top_hypothesis: string | null; sessions: string[]; occurrences: number;
}
export interface Clue { because: string; evidence: string[] }
export interface Hypothesis {
  id: string; title: string; score: number; supporting: Clue[]; contradicting: Clue[]; verify: string[];
}
export interface InvestigationDetail extends Investigation {
  hypotheses?: Hypothesis[]; related_codes?: string[]; missing_evidence?: string[]; cannot_show?: string[];
  safety?: string[]; next_steps?: string[]; ranking_note?: string; evidence: Evidence[]; detections: Detection[];
  timeline: { at: string; kind: string; ref: string; session?: string; t?: number; text: string }[];
  clean_sessions_since: number;
  resolution: { confirmed_cause?: string; repair?: string; outcome?: string; date?: string; recorded_at: string } | null;
}
export interface Code { code: string; title: string; meaning: string; system: string; causes: string[] }
export interface Codes {
  read: boolean; note?: string; session?: string; at?: string; t?: number; stored: Code[]; pending: Code[];
  permanent: Support; history: (Code & { first_seen: string; last_seen: string; sessions: string[] })[];
}
export interface FreezeFrame {
  available: boolean; session?: string; at?: string; t?: number; code?: string; values?: Record<string, number>;
}
export interface Readiness {
  available: boolean; session?: string; at?: string; mil?: boolean; dtc_count?: number;
  monitors: Record<string, "complete" | "incomplete" | "unsupported">; mode06_note: string;
  mode06: { name?: string; test: string; component: string; value: number; limit: number; limit_type: string; passed: boolean }[];
}
export interface Overview {
  vehicle: Vehicle; latest: Latest; sessions: SessionRow[]; investigations: Investigation[]; detections: Detection[];
  codes: Codes; readiness: Readiness;
}
export interface Maintenance {
  odometer_km: number | null;
  records: { id: string; date: string; kind: string; title: string; odometer_km: number | null; cost: number | null;
    receipt_ref: string | null; notes: string | null; investigation: string | null }[];
  reminders: { id: string; title: string; interval_km: number | null; interval_days: number | null; last_km: number | null;
    last_date: string | null; source: string | null; due: string; status: "ok" | "soon" | "overdue" | "unknown" }[];
}
export interface Ghosts {
  sessions: string[]; caution: string; repairs: Maintenance["records"];
  ghosts: { rule: string; title: string; category: string; severity: Severity; count: number; hits: number[];
    intermittent: boolean; recurring: boolean; clean_since: number; notes: string[];
    onsets: { session: string; t: number; coolant: number | null }[] }[];
  startups: { session: string; started_at: string; start_min_voltage: number | null; comm_errors: number | null;
    reconnects: number | null; detections: number | null }[];
}
export interface Scenario {
  id: string; title: string; description: string; category: string; duration_s: number; drive: string; expects: string[];
}
export interface Settings {
  ai_enabled: boolean; ai_base_url: string; ai_model: string; ai_allow_remote: boolean; ai_tools: boolean;
  ai_context_chars: number; ai_timeout_s: number; retention_days: number; raw_frame_retention_days: number;
  units: "metric" | "imperial"; min_request_interval_ms: number;
}
export interface Series { t: number[]; v: number[]; unit: string; source: string; samples: number; external?: boolean; aligned?: boolean; synthetic?: boolean }
/** One imported external logger recording (GET /sessions/{id}/imports). Times are session seconds. */
export interface LoggerImport {
  id: string; session: string; signal: string; file_name: string; sha256: string; imported_at: string; format: string;
  device: string; channel: string | null; unit_original: string; scale_to_volts: number; samples: number;
  rate_hz: number | null; interval_s: number | null; offset_s: number; aligned: boolean; synthetic: boolean; note: string;
  t_first: number; t_last: number; warnings: string[];
}
// -- connection wizard, vehicle record, fuel
export type StepStatus = "done" | "current" | "pending" | "blocked" | "needs_hardware" | "unavailable";
export interface WizardStep {
  id: string; title: string; status: StepStatus; plain_english_detail: string; next_action: string | null;
  evidence: Record<string, unknown>; endpoint: string | null; simulated: boolean;
}
export interface Wizard {
  vehicle_id: string; simulated: boolean; simulated_notice: string | null; parked_banner: string; read_only: boolean;
  vehicle_state: { state: "disconnected" | "key_on_engine_off" | "engine_running" | "unknown"; detail: string; rpm: number | null };
  session: { id: string; running: boolean; end_reason: string | null } | null; adapter: AdapterShort | null;
  current_step: string; steps: WizardStep[];
}
export interface VehicleRecord {
  vehicle_id: string; synthetic: boolean; label: string; verified_on_vehicle: boolean; verified_note: string;
  overlay: { status: "absent" | "loaded" | "refused" | "not_applicable"; message: string; example: boolean };
  evidence_classes: string[];
  fields: { key: string; label: string; value: unknown; evidence: string; source: string; example?: boolean }[];
}
export interface FuelEconomy {
  fill_id: string; from_fill_id: string | null; status: string; reason: string | null; distance_km: number | null; fuel_l: number | null;
  days: number | null; l_per_100km: number | null; mpg_us: number | null; cost: number | null; cost_per_km: number | null;
  cost_per_day: number | null; suspect: boolean; suspect_reason: string | null;
}
export interface Fill {
  id: string; date: string; odometer_km: number; volume_l: number; total_cost: number | null; full_tank: boolean;
  missed_before: boolean; fuel_grade: string | null; note: string | null; synthetic: boolean; price_per_l: number | null; economy: FuelEconomy | null;
}
export interface FuelFactor { before: number; after: number; ratio: number; contribution: number; share: number }
export interface Fuel {
  synthetic: boolean; units: { setting: string; stored: string; currency: string }; fills: Fill[]; intervals: FuelEconomy[];
  months: { month: string; fills: number; volume_l: number; spend: number | null; avg_price_per_l: number | null; distance_km: number | null;
    distance_note: string | null; l_per_100km: number | null; mpg_us: number | null; incomplete: boolean; incomplete_reasons: string[]; suspect_fills: number }[];
  summary: { fills: number; full_fills: number; intervals_with_value: number; suspect_intervals: number; distance_km: number | null;
    fuel_l: number | null; l_per_100km: number | null; mpg_us: number | null; last_fill_date: string | null };
  decomposition: {
    status: "ok" | "unknown"; periods: Record<"A" | "B", { month: string | null; distance_km: number | null; litres: number | null; spend: number | null }>;
    spend_change: number | null; dominant: string | null; mixed?: boolean; missing: string[];
    factors: Record<"distance" | "price" | "economy", FuelFactor | string>;
    explanations: { cause: string; evidence: string; detail: string }[]; what_this_cannot_tell_you: string[];
  };
  data_gaps: string[]; caution: string;
}
/** GET /vehicles/{id}/guided/{topic}: a playbook read against this vehicle's records. Read-only, never a diagnosis. */
export interface Guided {
  vehicle_id: string; topic: string; synthetic: boolean; labels: string[]; verdict_note: string;
  playbook: { id: string; title: string; safety: string[]; cannot_show: string[]; ranking_note: string;
    hypotheses: { id: string; title: string; verify: { kind: string; text: string }[] }[] };
  missing_evidence: string[]; next_checks: { order: number; kind: string; text: string }[];
}
export interface Telemetry { session: string; series: Record<string, Series> }
export interface Quality {
  requests: number; errors: number; errors_by_kind: Record<string, number>; good_percent: number | null;
  samples_per_second: Record<string, number>; latency: { median?: number; p95?: number; samples: number };
}

export async function api<T>(path: string, init?: { method?: string; body?: unknown; signal?: AbortSignal }): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`/api${path}`, {
      method: init?.method ?? (init?.body === undefined ? "GET" : "POST"),
      signal: init?.signal ?? null,
      ...(init?.body === undefined ? {} : { headers: { "Content-Type": "application/json" }, body: JSON.stringify(init.body) }),
    });
  } catch (e) {
    if ((e as Error).name === "AbortError") throw e;
    throw new Error("The RangerDanger server is not answering. Check that it is still running on this computer.");
  }
  if (res.ok) return res.json() as Promise<T>;
  const detail = ((await res.json().catch(() => null)) as { detail?: unknown } | null)?.detail;
  if (Array.isArray(detail))
    throw new Error(detail.map((d: { loc?: string[]; msg: string }) => `${d.loc?.slice(1).join(" ") ?? ""}: ${d.msg}`).join("; "));
  throw new Error(typeof detail === "string" ? detail : `The server answered with error ${res.status}.`);
}

export interface Loaded<T> { data: T | undefined; error: string | undefined; loading: boolean; reload: () => void }

/** GET with abort, keeping old data of the same path while reloading. `live` also reloads on new findings. */
export function useApi<T>(path: string | null, live = false): Loaded<T> {
  const rev = useLive((s) => (live ? s.rev : 0));
  const [tick, setTick] = useState(0);
  const [state, setState] = useState<{ path: string | null; data?: T; error?: string; loading: boolean }>({ path: null, loading: true });
  useEffect(() => {
    if (!path) return;
    const ctl = new AbortController();
    setState((s) => (s.path === path ? { ...s, loading: true } : { path, loading: true }));
    api<T>(path, { signal: ctl.signal }).then(
      (data) => { if (!ctl.signal.aborted) setState({ path, data, loading: false }); },
      (e: Error) => { if (!ctl.signal.aborted) setState({ path, error: e.message, loading: false }); },
    );
    return () => ctl.abort();
  }, [path, rev, tick]);
  const reload = useCallback(() => setTick((n) => n + 1), []);
  const current = state.path === path;
  return { data: current ? state.data : undefined, error: current ? state.error : undefined, loading: path !== null && (!current || state.loading), reload };
}

/** Calls `fn` every `ms` while `on` and the tab is visible. Nothing runs in a hidden tab; it catches up when the tab returns. */
export function usePoll(fn: () => void, ms: number, on: boolean) {
  useEffect(() => {
    if (!on) return;
    const tick = () => { if (!document.hidden) fn(); };
    const timer = setInterval(tick, ms);
    document.addEventListener("visibilitychange", tick);
    return () => { clearInterval(timer); document.removeEventListener("visibilitychange", tick); };
  }, [fn, ms, on]);
}

/** Runs an action and keeps its busy, error and success text. */
export function useAction() {
  const [state, setState] = useState<{ busy: boolean; error?: string; done?: string }>({ busy: false });
  const busy = useRef(false);
  const run = useCallback(async (fn: () => Promise<string | void>) => {
    if (busy.current) return;
    busy.current = true;
    setState({ busy: true });
    try {
      const done = await fn();
      setState({ busy: false, ...(done ? { done } : {}) });
    } catch (e) {
      setState({ busy: false, error: (e as Error).message });
    } finally {
      busy.current = false;
    }
  }, []);
  return { ...state, run };
}
