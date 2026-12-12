import { useSyncExternalStore } from "react";
import type { Status } from "./api";

interface LiveState {
  connected: boolean;
  status: Status | null;
  /** Session that `values` and `history` belong to. */
  session: string | null;
  t: number;
  values: Record<string, [number, number]>;
  history: Record<string, { t: number[]; v: number[] }>;
  events: { t: number; kind: string; data: Record<string, unknown> }[];
  endReason: string | null;
  /** Bumped when stored findings may have changed, so screens reload. */
  rev: number;
}

const HISTORY = 4000;
const blank = { t: 0, values: {}, history: {}, events: [], endReason: null };
let state: LiveState = { connected: false, status: null, session: null, rev: 0, ...blank };
const listeners = new Set<() => void>();
let paint = 0;
let revTimer = 0;
let retry = 500;

/** Messages arrive far faster than the screen needs at high simulator speed, so paint at 8 Hz. */
function set(patch: Partial<LiveState>, now = false) {
  state = { ...state, ...patch };
  if (now) {
    listeners.forEach((l) => l());
  } else if (!paint) {
    paint = window.setTimeout(() => { paint = 0; listeners.forEach((l) => l()); }, 125);
  }
}
function bump() {
  if (!revTimer) revTimer = window.setTimeout(() => { revTimer = 0; set({ rev: state.rev + 1 }); }, 900);
}

export async function refreshStatus() {
  try {
    const status = (await (await fetch("/api/status")).json()) as Status;
    set({ status, ...(status.running && status.session !== state.session ? { session: status.session, ...blank } : {}) }, true);
    if (status.running && status.session) void backfill(status.session);
  } catch { /* the socket reports the outage */ }
}

const CORE = ["rpm", "speed", "throttle", "engine_load", "maf", "coolant_temp", "intake_temp", "adapter_voltage",
  "trim_total_1", "trim_total_2", "o2_b1s1", "o2_b2s1", "o2_b1s2", "o2_b2s2", "timing_advance", "latency_ms"];

/** Loads what was recorded before this page connected, so a reload or dropped socket leaves no hole. */
async function backfill(session: string) {
  const res = await fetch(`/api/sessions/${session}/telemetry?signals=${CORE.join(",")}&points=${HISTORY / 2}`).catch(() => null);
  if (!res?.ok || state.session !== session) return;
  const { series } = (await res.json()) as { series: Record<string, { t: number[]; v: number[] }> };
  const history = { ...state.history };
  const values = { ...state.values };
  for (const [name, s] of Object.entries(series)) {
    const live = history[name] ?? { t: [], v: [] };
    const last = s.t.at(-1) ?? -1;
    const from = live.t.findIndex((t) => t > last);
    const tail = from < 0 ? { t: [], v: [] } : { t: live.t.slice(from), v: live.v.slice(from) };
    history[name] = { t: [...s.t, ...tail.t], v: [...s.v, ...tail.v] };
    if (!values[name] && s.t.length) values[name] = [last, s.v.at(-1)!];
  }
  set({ history, values, t: Math.max(state.t, ...Object.values(values).map((v) => v[0])) });
}

type Message = { type: string; session?: string } & Record<string, unknown>;

function receive(m: Message) {
  if (m.type === "hello") {
    const status = m as unknown as Status;
    set({ connected: true, status }, true);
    if (status.running) void refreshStatus();
    bump();
    return;
  }
  if (m.session && m.session !== state.session) {
    set({ session: m.session, ...blank });
    void refreshStatus();
  }
  if (m.type === "telemetry") {
    const fresh = m.values as Record<string, [number, number]>;
    const history = { ...state.history };
    for (const [name, [t, v]] of Object.entries(fresh)) {
      const h = history[name] ?? { t: [], v: [] };
      if (t <= (h.t.at(-1) ?? -1)) continue;
      const cut = h.t.length >= HISTORY ? HISTORY / 4 : 0;
      history[name] = { t: [...h.t.slice(cut), t], v: [...h.v.slice(cut), v] };
    }
    set({ t: m.t as number, values: { ...state.values, ...fresh }, history });
  } else if (m.type === "event") {
    set({ events: [...state.events.slice(-99), { t: m.t as number, kind: m.kind as string, data: m.data as Record<string, unknown> }] });
    if (m.kind === "dtc" || m.kind === "freeze_frame") bump();
  } else if (m.type === "detection") {
    bump(); // screens read the stored finding, so a page opened mid-session shows earlier ones too
  } else if (m.type === "session_end") {
    set({ endReason: m.reason as string, status: state.status && { ...state.status, running: false, session: null } }, true);
    bump();
    void refreshStatus();
  }
}

export function connectLive() {
  const sock = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/api/ws`);
  sock.onopen = () => { retry = 500; };
  sock.onmessage = (e) => receive(JSON.parse(e.data as string) as Message);
  sock.onclose = () => {
    set({ connected: false }, true);
    window.setTimeout(connectLive, retry);
    retry = Math.min(retry * 2, 10_000);
  };
}

export function useLive<T>(pick: (s: LiveState) => T): T {
  return useSyncExternalStore((l) => { listeners.add(l); return () => listeners.delete(l); }, () => pick(state));
}
