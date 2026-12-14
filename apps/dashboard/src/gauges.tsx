import { useApi, type Latest, type Support } from "./api";
import { convert, dateTime, endText, useApp, useUnits } from "./context";
import { useLive } from "./live";
import { supportText } from "./ui";

export interface Reading {
  value: number | null; state: "live" | "stale" | "recorded" | "none"; support: Support; age: number | null; reason?: string | null;
}
const LIVE_STALE_S = 15;

/** Current readings of the selected vehicle: live while it records, otherwise the last stored ones, marked as old. */
export function useReadings() {
  const { vehicle, signals } = useApp();
  const status = useLive((s) => s.status);
  const connected = useLive((s) => s.connected);
  const values = useLive((s) => s.values);
  const t = useLive((s) => s.t);
  const session = useLive((s) => s.session);
  const latest = useApi<Latest>(`/vehicles/${vehicle.id}/latest`, true);
  const live = Boolean(status?.running && status.vehicle_id === vehicle.id);
  const read = (name: string): Reading => {
    const stored = latest.data?.signals[name];
    const support = stored?.support ?? "unknown";
    if (live) {
      const v = session === status?.session ? values[name] : undefined;
      if (!v) return { value: null, state: "none", support, age: null };
      const age = Math.max(0, t - v[0]);
      return { value: v[1], state: !connected || age > LIVE_STALE_S ? "stale" : "live", support, age };
    }
    if (stored?.value == null || stored.validity === "no_data") return { value: null, state: "none", support, age: null };
    if (stored.validity === "stale") return { value: stored.value, state: "stale", support, age: stored.age_s, reason: stored.end_reason ?? latest.data?.end_reason ?? null };
    return { value: stored.value, state: "recorded", support, age: stored.age_s };
  };
  return { live, connected, read, latest, signals, session: live ? status!.session : latest.data?.session ?? null, t };
}

export function readingNote(r: Reading): string {
  if (r.state === "stale") {
    const why = r.reason ? `, ${endText(r.reason).toLowerCase()}` : "";
    return r.age && r.age > LIVE_STALE_S ? `STALE, ${Math.round(r.age)} s old${why}` : `STALE, connection lost${why}`;
  }
  if (r.state === "none") return r.support === "supported" ? "No data yet" : r.support === "unsupported" ? "Unavailable: not supported by the truck" : supportText(r.support);
  return "";
}

const polar = (deg: number, r: number) => {
  const a = ((deg - 90) * Math.PI) / 180;
  return [100 + r * Math.cos(a), 100 + r * Math.sin(a)] as const;
};
const SWEEP = 124;

export function Dial({ label, reading, max, step, scale = 1, unit }: {
  label: string; reading: Reading; max: number; step: number; scale?: number; unit: string;
}) {
  const { sys, num, unit: u } = useUnits();
  const v = reading.value === null ? null : convert(reading.value, unit, sys);
  const angle = (x: number) => -SWEEP + (Math.min(Math.max(x, 0), max) / max) * 2 * SWEEP;
  const ticks = Array.from({ length: Math.round(max / step) * 5 + 1 }, (_, i) => (i * step) / 5);
  const old = reading.state !== "live";
  return (
    <figure className="min-w-0 flex flex-col items-center" aria-label={`${label}: ${v === null ? readingNote(reading) : `${num(reading.value!, unit)} ${u(unit)}${old ? ", not live" : ""}`}`} role="img">
      <svg viewBox="0 8 200 166" className="w-full max-w-72" aria-hidden="true">
        {ticks.map((x, i) => {
          const major = i % 5 === 0;
          const [x1, y1] = polar(angle(x), 92);
          const [x2, y2] = polar(angle(x), major ? 80 : 87);
          const [tx, ty] = polar(angle(x), 67);
          return <g key={i}>
            <line {...{ x1, y1, x2, y2 }} stroke={major ? "var(--color-ink)" : "var(--color-edge)"} strokeWidth={major ? 2.5 : 1} />
            {major && <text x={tx} y={ty + 5} textAnchor="middle" fill="var(--color-dim)" className="num" fontSize="14">{x / scale}</text>}
          </g>;
        })}
        {v !== null && <g className="needle" style={{ transform: `rotate(${angle(v)}deg)`, transformOrigin: "100px 100px" }}>
          <path d="M98.6 100 99.3 18h1.4L101.4 100Z" fill={old ? "var(--color-edge)" : "var(--color-ink)"} /></g>}
        <circle cx="100" cy="100" r="7" fill="var(--color-raised)" stroke="var(--color-edge)" />
        <text x="100" y="144" textAnchor="middle" className="num" fontSize="32" fill={old ? "var(--color-faint)" : "var(--color-ink)"}>
          {v === null ? "– –" : num(reading.value!, unit)}</text>
        <text x="100" y="163" textAnchor="middle" fontSize="12.5" fill="var(--color-dim)">{u(unit)}{scale > 1 ? `, dial ×${scale}` : ""}</text>
      </svg>
      <figcaption className="text-center text-[14px]"><span className="font-medium">{label}</span>
        <span className="block text-faint min-h-5">{readingNote(reading)}</span></figcaption>
    </figure>
  );
}

/** Horizontal gauge with a tick scale, like the small gauges beside a speedometer. */
export function Bar({ label, reading, lo, hi, unit, sub }: {
  label: string; reading: Reading; lo: number; hi: number; unit: string; sub?: string;
}) {
  const { num, unit: u, sys } = useUnits();
  const v = reading.value;
  const at = (x: number) => ((Math.min(Math.max(x, lo), hi) - lo) / (hi - lo)) * 100;
  const old = reading.state !== "live";
  const note = readingNote(reading);
  return (
    <div className="min-w-0">
      <div className="flex items-baseline justify-between gap-3">
        <span className="text-[14px] leading-tight">{label}</span>
        <span className={`num text-[19px] whitespace-nowrap ${old ? "text-faint" : ""}`}>{v === null ? "– –" : num(v, unit)}{" "}
          <span className="text-[13px] text-dim font-medium">{u(unit)}</span></span>
      </div>
      <div className="relative h-4 mt-0.5" aria-hidden="true">
        <div className={`absolute inset-x-0 bottom-0 h-2 ${v === null ? "no-data" : "bg-line/50"}`} />
        {[0, 25, 50, 75, 100].map((p) => <i key={p} className="absolute bottom-0 h-2 w-px bg-edge" style={{ left: `calc(${p}% - ${p / 100}px)` }} />)}
        {v !== null && <i className={`absolute bottom-0 h-4 w-[3px] ${old ? "bg-edge" : "bg-ink"}`} style={{ left: `calc(${at(v)}% - 1.5px)` }} />}
      </div>
      <div className="flex justify-between text-[12px] text-faint mt-0.5">
        <span>{Math.round(convert(lo, unit, sys))}</span><span className="text-center">{note || sub}</span><span>{Math.round(convert(hi, unit, sys))}</span></div>
    </div>
  );
}

export const BARS: Record<string, [number, number]> = {
  coolant_temp: [-20, 130], intake_temp: [-20, 80], adapter_voltage: [8, 16], throttle: [0, 100], engine_load: [0, 100],
  maf: [0, 150], trim_total_1: [-30, 30], trim_total_2: [-30, 30], timing_advance: [-10, 50],
};
export function SignalBar({ name, read, label }: { name: string; read: (n: string) => Reading; label?: string }) {
  const { signals } = useApp();
  const s = signals[name]!;
  const [lo, hi] = BARS[name] ?? [s.lo, s.hi];
  return <Bar label={label ?? s.label} reading={read(name)} lo={lo} hi={hi} unit={s.unit} />;
}

export function Cluster({ read }: { read: (n: string) => Reading }) {
  const { sys } = useUnits();
  return (
    <div className="grid gap-x-8 gap-y-5 items-center grid-cols-2 xl:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_minmax(0,2.1fr)]">
      <Dial label="Engine speed" reading={read("rpm")} max={7000} step={1000} scale={1000} unit="rpm" />
      <Dial label="Road speed" reading={read("speed")} max={sys === "imperial" ? 120 : 200} step={sys === "imperial" ? 20 : 40} unit="km/h" />
      <div className="col-span-2 xl:col-span-1 grid sm:grid-cols-2 gap-x-8 gap-y-3.5">
        {["coolant_temp", "adapter_voltage", "engine_load", "throttle", "trim_total_1", "trim_total_2"].map((n) =>
          <SignalBar key={n} name={n} read={read} />)}
      </div>
    </div>
  );
}

/** One line that says whether the numbers on screen are live or old. */
export function Freshness({ from }: { from: ReturnType<typeof useReadings> }) {
  const { session, live, connected, t } = from;
  const started = useApi<{ started_at: string }>(!live && session ? `/sessions/${session}` : null);
  if (live) return <span className="inline-flex items-center gap-2"><i className={`size-2.5 rounded-full ${connected ? "bg-red rec-dot" : "border border-edge"}`} aria-hidden="true" />
    {connected ? `Recording ${session}` : `Connection to ${session} lost, values are stale`}, {Math.floor(t)} s</span>;
  if (!session) return <span>No recording yet</span>;
  return <span>Not live. Last values of {session}{started.data ? `, ${dateTime(started.data.started_at)}` : ""}</span>;
}
