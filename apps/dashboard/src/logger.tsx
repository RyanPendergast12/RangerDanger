import { useEffect, useRef, useState } from "react";
import { useApi, type Loaded, type LoggerImport, type Series, type Telemetry } from "./api";
import { Chart, type Line } from "./chart";
import { Load, Notice, Tag } from "./ui";

/** The three voltage readings, each with its true source. None of them is "battery voltage" as a verdict. */
export const VOLTS = ["adapter_voltage", "module_voltage", "logger_voltage"];
const VOLT_LABEL: Record<string, string> = {
  adapter_voltage: "Adapter (OBD pin 16, about 1 sample/s)", module_voltage: "Module (PCM)", logger_voltage: "External logger (battery posts, fast)",
};

/** Lines for the voltage comparison plot; a source with no readings is left out, never drawn as zero. */
export function voltageLines(series: Record<string, Series | undefined>, names: string[]): Line[] {
  return VOLTS.filter((n) => names.includes(n) && series[n]?.t.length).map((n): Line => ({ label: VOLT_LABEL[n]!, t: series[n]!.t, v: series[n]!.v, dash: n === "module_voltage", slot: VOLTS.indexOf(n) }));
}

export function useWidth(): [(el: HTMLElement | null) => void, number] {
  const [el, setEl] = useState<HTMLElement | null>(null);
  const [width, setWidth] = useState(0);
  useEffect(() => {
    if (!el) return;
    const read = () => setWidth(el.clientWidth);
    read();
    const watch = new ResizeObserver(read);
    watch.observe(el);
    return () => watch.disconnect();
  }, [el]);
  return [setEl, width];
}
/** About two points per pixel, in steps of 250 so a resize cannot cause a request storm. The API accepts 10 to 20000. */
export const budget = (width: number) => Math.min(2000, Math.max(250, Math.ceil((2 * width) / 250) * 250));

/**
 * Imports of a session, and the reduced logger series for the visible range. A zoom is sent after 300 ms
 * of quiet. `query` is the range every other request of the screen must use, so all plots show the same span.
 */
export function useLogger(session: string, zoom: [number, number] | null, want: boolean, width: number) {
  const imports = useApi<LoggerImport[]>(`/sessions/${session}/imports`);
  const [settled, setSettled] = useState(zoom);
  useEffect(() => {
    const timer = setTimeout(() => setSettled(zoom), 300);
    return () => clearTimeout(timer);
  }, [zoom?.[0], zoom?.[1]]); // eslint-disable-line
  const pending = zoom !== null && (settled?.[0] !== zoom[0] || settled?.[1] !== zoom[1]);
  const query = zoom && !pending ? `&start=${zoom[0]}&end=${zoom[1]}` : "";
  const points = budget(width);
  const path = want && width > 0 && imports.data?.length && !pending ? `/sessions/${session}/telemetry?signals=logger_voltage&points=${points}${query}` : null;
  const data = useApi<Telemetry>(path);
  const last = useRef<Telemetry>(undefined); // keep the old picture while a zoom loads
  if (data.data) last.current = data.data;
  const shown = data.data ?? (last.current?.session === session ? last.current : undefined);
  return { imports, series: want ? shown?.series.logger_voltage : undefined, points, pending, query, error: data.error, loading: data.loading };
}

const base = (name: string) => name.split(/[\\/]/).pop() ?? name;

/** Where the logger trace came from, how it was lined up, and what it cannot tell. Shown even when empty. */
export function LoggerProvenance({ imports, series, points }: { imports: Loaded<LoggerImport[]>; series: Series | undefined; points: number }) {
  return <Load from={imports}>{(rows) => !rows.length
    ? <p className="text-dim">No external logger recording imported for this session; see docs/LOGGER-IMPORT.md</p>
    : <div className="flex flex-col gap-3">
      <div className="overflow-x-auto"><table className="w-full text-[14px]" aria-label="External logger imports">
        <thead><tr className="text-left text-dim"><th className="pr-4">Device</th><th className="pr-4">File</th><th className="pr-4">Sample rate</th><th className="pr-4">Samples</th><th className="pr-4">Offset into session</th><th>Status</th></tr></thead>
        <tbody>{rows.map((r) => <tr key={r.id} className="align-top">
          <td className="pr-4">{r.device}</td><td className="pr-4 break-all">{base(r.file_name)}</td>
          <td className="pr-4 num whitespace-nowrap">{r.rate_hz ? `${Math.round(r.rate_hz).toLocaleString()} Hz` : "unknown"}</td>
          <td className="pr-4 num">{r.samples.toLocaleString()}</td><td className="pr-4 num whitespace-nowrap">{r.aligned ? `${r.offset_s} s` : "not set"}</td>
          <td className="flex flex-wrap gap-1.5">{!r.aligned && <Tag tone="amber">NOT ALIGNED</Tag>}{r.synthetic && <Tag tone="blue">SYNTHETIC TRACE</Tag>}</td></tr>)}</tbody></table></div>
      {rows.some((r) => r.warnings.length) && <ul className="list-disc pl-5 text-[14px]" aria-label="Import warnings">{rows.flatMap((r) => r.warnings.map((w) => <li key={r.id + w}><span className="font-medium">Warning:</span> {w}</li>))}</ul>}
      {rows.map((r) => r.note && <p key={r.id} className="text-dim text-[14px]">Note on {r.id}: {r.note}</p>)}
      {series && <p className="text-dim text-[14px]" data-testid="logger-points">{series.t.length < series.samples
        ? `Plotted ${series.t.length.toLocaleString()} of ${series.samples.toLocaleString()} logger samples in view (at most ${points.toLocaleString()} for this width). The plot keeps the lowest and highest of each stretch, so a short dip is not lost.`
        : `Plotted all ${series.samples.toLocaleString()} logger samples in view.`}</p>}
      <p className="text-faint text-[13px]">The logger has its own clock and drifts against the adapter. Alignment is set by hand from an event you can see in both traces and is not checked.
        This is a separate measurement, not a verdict on the battery. Nothing here has been validated on a real truck.</p></div>}</Load>;
}

/** Electrical view plot: adapter, module and external logger voltage on one time axis. */
export function VoltageSources({ session }: { session: string }) {
  const [zoom, setZoom] = useState<[number, number] | null>(null);
  const [box, width] = useWidth();
  const logger = useLogger(session, zoom, true, width);
  const telemetry = useApi<Telemetry>(logger.pending ? null : `/sessions/${session}/telemetry?signals=adapter_voltage,module_voltage&points=1500${logger.query}`);
  const kept = useRef<Telemetry>(undefined);
  if (telemetry.data) kept.current = telemetry.data;
  const shown = telemetry.data ?? (kept.current?.session === session ? kept.current : undefined);
  useEffect(() => setZoom(null), [session]);
  const lines = shown ? voltageLines({ ...shown.series, logger_voltage: logger.series }, VOLTS) : [];
  const missing = shown ? VOLTS.filter((n) => !lines.some((l) => l.label === VOLT_LABEL[n])) : [];
  return <div ref={box} className="flex flex-col gap-3">
    <Load from={telemetry}>{() => <>
      <Chart title="Voltage from separate sources" unit="V" lines={lines.length ? lines : [{ label: VOLT_LABEL.adapter_voltage!, t: [], v: [] }]} {...(zoom ? { range: zoom } : {})} onZoom={setZoom} sync="electrical" />
      <div className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[14px] text-dim">
        {zoom && <button className="btn" onClick={() => setZoom(null)}>Show whole session</button>}
        {missing.length > 0 && <span>No readings in this session or range: {missing.map((n) => VOLT_LABEL[n]).join("; ")}. This is not a value of zero.</span>}
        <span>Drag across the plot to zoom.</span></div></>}</Load>
    <LoggerProvenance imports={logger.imports} series={logger.series} points={logger.points} />
    <Notice>The three lines measure different places and are not interchangeable. The adapter reads at the OBD port about once a second, the module reports its own reading, and the logger probes the battery posts.</Notice>
  </div>;
}
