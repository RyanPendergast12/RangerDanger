import { useEffect, useMemo, useRef, useState } from "react";
import { useApi, type Series, type SessionDetail, type SessionRow, type Telemetry } from "../api";
import { Chart, indexAt, type Line } from "../chart";
import { clock, convert, dateTime, digits, endText, eventText, plural, unitOf, useApp, useRecordVehicle, useRoute, useUnits } from "../context";
import { Cluster, type Reading } from "../gauges";
import { LoggerProvenance, useLogger, useWidth, VOLTS, voltageLines } from "../logger";
import { Choice, Empty, Field, Load, NoSessions, Page, Panel, Sev, Table } from "../ui";
import { SessionTable } from "./monitor";

function useSessions() {
  const { vehicle } = useApp();
  return useApi<SessionRow[]>(`/sessions?vehicle_id=${vehicle.id}&limit=500`, true);
}
/** Keeps screen state in the address, so links to a moment in a recording work. */
function setQuery(page: string, values: Record<string, string>) {
  history.replaceState(null, "", `#/${page}?${new URLSearchParams(values)}`);
}
export const sessionName = (s: SessionRow) => `${s.id}, ${dateTime(s.started_at)}${s.scenario ? `, ${s.scenario.replaceAll("_", " ")}` : ""}`;
function SessionPicker({ rows, value, onChange, label = "Session" }: { rows: SessionRow[]; value: string; onChange: (id: string) => void; label?: string }) {
  return <Field label={label}><select value={value} onChange={(e) => onChange(e.target.value)}>{!rows.some((r) => r.id === value) && <option value={value}>{value}</option>}
    {rows.map((s) => <option key={s.id} value={s.id}>{sessionName(s)}</option>)}</select></Field>;
}

// -- telemetry explorer
const DEFAULT_SIGNALS = ["rpm", "adapter_voltage", "speed", "coolant_temp"];
export function Explorer() {
  const { query } = useRoute();
  const sessions = useSessions();
  return <Page title="Telemetry explorer" lead="Look closely at any stored signal. Drag across a chart to zoom in.">
    <Load from={sessions}>{(rows) => rows.length || query.get("session") ? <Explore rows={rows} first={query.get("session") ?? rows[0]!.id} pick={query.get("signals")?.split(",")} /> : <NoSessions what="stored signals" />}</Load></Page>;
}

function Explore({ rows, first, pick }: { rows: SessionRow[]; first: string; pick: string[] | undefined }) {
  const { signals } = useApp();
  const { show } = useUnits();
  const [id, setId] = useState(first);
  const [on, setOn] = useState<string[]>(pick ?? DEFAULT_SIGNALS);
  const [zoom, setZoom] = useState<[number, number] | null>(null);
  const session = useApi<SessionDetail>(`/sessions/${id}`, true);
  useRecordVehicle(session.data?.vehicle_id);
  useEffect(() => setQuery("explorer", { session: id, signals: on.join(",") }), [id, on]);
  const end = session.data?.summary?.duration_s ?? 0;
  const stats = session.data?.summary?.signals ?? {};
  const [box, width] = useWidth();
  const logger = useLogger(id, zoom, on.includes("logger_voltage"), width);
  // Logger data can start before the trigger (negative session time) or run past the end, so the whole-session range grows to hold it.
  const held = on.includes("logger_voltage") ? logger.imports.data ?? [] : [];
  const range: [number, number] = zoom ?? [Math.min(0, ...held.map((i) => i.t_first)), Math.max(end, ...held.map((i) => i.t_last))];
  const plain = on.filter((s) => s !== "logger_voltage");
  // The whole session is requested without start or end, so nothing before t=0 is clipped. A zoom waits for the logger's debounce.
  const data = useApi<Telemetry>(plain.length && !logger.pending ? `/sessions/${id}/telemetry?signals=${plain.join(",")}&points=1500${logger.query}` : null);
  const last = useRef<Telemetry>(undefined); // keep the old picture while a zoom loads
  if (data.data) last.current = data.data;
  const shown = data.data ?? (last.current?.session === id ? last.current : undefined);
  const recorded = Object.keys(signals).filter((s) => stats[s]);
  return <>
    <div className="grid gap-4 md:grid-cols-[minmax(0,26rem)_auto] items-end justify-between">
      <SessionPicker rows={rows} value={id} onChange={(v) => { setId(v); setZoom(null); }} />
      <div className="flex flex-wrap gap-2"><a className="btn" href={`#/replay?session=${id}`}>Replay</a>
        <a className="btn" href={`/api/sessions/${id}/export.csv`} download>Export CSV</a><a className="btn" href={`/api/sessions/${id}/export.json`} download>Export JSON</a></div>
    </div>
    <div className="grid gap-6 lg:grid-cols-[230px_minmax(0,1fr)] items-start">
      <Panel title="Signals" aside={<button className="underline" onClick={() => setOn([])}>Clear</button>}>
        {recorded.length ? <fieldset className="flex flex-wrap lg:flex-col gap-x-5 gap-y-1.5 max-h-56 lg:max-h-none overflow-y-auto"><legend className="sr-only">Signals to plot</legend>{[...recorded, ...(signals.logger_voltage ? ["logger_voltage"] : [])].map((s) => (
          <label key={s} className="flex gap-2 items-start text-[14px]"><input type="checkbox" className="mt-0.5" checked={on.includes(s)}
            onChange={() => setOn(on.includes(s) ? on.filter((x) => x !== s) : [...on, s])} />{signals[s]!.label}{s === "logger_voltage" && logger.imports.data?.length === 0 && " (none imported)"}</label>))}</fieldset>
          : <p className="text-dim">{session.loading ? "Loading" : "This session has no summary yet. It may still be recording."}</p>}
      </Panel>
      <div ref={box} className="flex flex-col gap-6 min-w-0">
        <form className="flex flex-wrap items-end gap-3" key={`${range}`} onSubmit={(e) => { e.preventDefault(); const f = new FormData(e.currentTarget); const [a, b] = [Number(f.get("from")), Number(f.get("to"))]; if (b > a) setZoom([a, b]); }}>
          <div className="w-28"><Field label="From (s)"><input name="from" type="number" min={Math.floor(range[0])} step="any" defaultValue={range[0].toFixed(0)} /></Field></div>
          <div className="w-28"><Field label="To (s)"><input name="to" type="number" min={Math.floor(range[0])} step="any" defaultValue={range[1].toFixed(0)} /></Field></div>
          <button className="btn">Show range</button>
          {zoom && <button type="button" className="btn" onClick={() => setZoom(null)}>Show whole session</button>}
        </form>
        {!on.length ? <Empty title="No signals selected">Tick a signal to plot it.</Empty> : <Panel>
          {data.error ? <Load from={data}>{() => null}</Load> : !shown && plain.length ? <p className="text-dim">Loading</p> : <div className="flex flex-col gap-5">{(() => {
            const all: Record<string, Series | undefined> = { ...shown?.series, logger_voltage: logger.series };
            const volts = on.filter((s) => VOLTS.includes(s));
            const combined = volts.length > 1; // two or more voltage sources: one plot, so they can be compared on one axis
            const marks = session.data?.findings.map((f) => ({ t: f.t_first, label: f.title, strong: true })) ?? [];
            const span = range[1] > range[0] ? range : [0, 1] as [number, number];
            return <>{combined && voltageLines(all, volts).length > 0 && <Chart title="Voltage from separate sources" unit="V" lines={voltageLines(all, volts)} range={span} onZoom={setZoom} sync="explorer" marks={marks} />}
              {on.filter((s) => (!combined || !VOLTS.includes(s)) && all[s]).map((s) => {
                const x = all[s]!;
                return <Chart key={s} title={signals[s]!.label} unit={x.unit} lines={[{ label: signals[s]!.label, t: x.t, v: x.v }]} range={span} onZoom={setZoom} sync="explorer" marks={marks} />;
              })}</>;
          })()}<p className="text-faint text-[13px]">Amber dashed lines mark findings. Breaks in a line mean nothing was recorded. Long recordings are thinned for display, keeping every high and low.</p></div>}</Panel>}
        <Panel title="External logger recording" aside="Imported from a separate fast voltage logger"><LoggerProvenance imports={logger.imports} series={logger.series} points={logger.points} /></Panel>
        {on.some((s) => stats[s]) && <Panel title="Statistics" aside="Whole session"><Table label="Statistics" head={["Signal", "Lowest", "Average", "Highest", "Samples", "Source"]}>{on.filter((s) => stats[s]).map((s) => {
          const [x, u] = [stats[s]!, signals[s]!.unit];
          return <tr key={s}><td className="min-w-40">{signals[s]!.label}</td><td className="num whitespace-nowrap">{show(x.min, u)}</td><td className="num whitespace-nowrap">{show(x.mean, u)}</td><td className="num whitespace-nowrap">{show(x.max, u)}</td><td className="num">{x.n.toLocaleString()}</td><td className="text-dim min-w-48">{signals[s]!.source}</td></tr>;
        })}</Table></Panel>}
      </div>
    </div></>;
}

// -- session replay
export function Replay() {
  const { query } = useRoute();
  const sessions = useSessions();
  const id = query.get("session");
  return <Page title="Session replay" lead="Plays back stored telemetry in this browser. Nothing is sent to the vehicle.">
    <Load from={sessions}>{(rows) => rows.length || id ? <Player key={id} rows={rows} id={id ?? rows[0]!.id} start={Number(query.get("t") ?? 0)} /> : <NoSessions what="recordings to replay" />}</Load></Page>;
}

const REPLAY = ["rpm", "speed", "coolant_temp", "adapter_voltage", "engine_load", "throttle", "trim_total_1", "trim_total_2"];
const PLOTS: [string, string, [string, string][]][] = [["Engine speed", "rpm", [["rpm", "Engine speed"]]], ["Adapter voltage (OBD pin 16)", "V", [["adapter_voltage", "OBD pin 16"]]],
  ["Road speed", "km/h", [["speed", "Road speed"]]], ["Total fuel trim", "%", [["trim_total_1", "Bank 1"], ["trim_total_2", "Bank 2"]]]];

function Player({ rows, id, start }: { rows: SessionRow[]; id: string; start: number }) {
  const session = useApi<SessionDetail>(`/sessions/${id}`, true);
  useRecordVehicle(session.data?.vehicle_id);
  const data = useApi<Telemetry>(`/sessions/${id}/telemetry?signals=${REPLAY.join(",")}&points=20000`);
  const [t, setT] = useState(Math.max(0, start));
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(5);
  const end = useMemo(() => Math.max(1, ...Object.values(data.data?.series ?? {}).map((s) => s.t.at(-1) ?? 0)), [data.data]);
  useEffect(() => {
    if (!playing) return;
    let before = performance.now();
    const timer = setInterval(() => {
      const now = performance.now();
      const step = ((now - before) / 1000) * speed;
      before = now;
      setT((x) => Math.min(end, x + step));
    }, 100);
    return () => clearInterval(timer);
  }, [playing, speed, end]);
  useEffect(() => { if (t >= end && data.data) setPlaying(false); }, [t, end, data.data]);

  const read = (name: string): Reading => {
    const s = data.data?.series[name];
    const i = s ? indexAt(s.t, t) : -1;
    const support = session.data?.capabilities.signals?.[name] ?? "unknown";
    if (!s || i < 0) return { value: null, state: "none", support, age: null };
    const age = t - s.t[i]!;
    return { value: s.v[i]!, state: age > 15 ? "stale" : "live", support, age };
  };
  const findings = session.data?.findings ?? [];
  const events = (session.data?.events ?? []).filter((e) => e.kind !== "readiness" || e.t < 5);
  const log = [...events.map((e) => ({ t: e.t, text: eventText(e.kind, e.data), finding: null as (typeof findings)[number] | null })),
    ...findings.map((f) => ({ t: f.t_first, text: f.title, finding: f }))].sort((a, b) => a.t - b.t);
  const jump = (x: number) => setT(Math.min(end, Math.max(0, x)));
  const now = log.filter((x) => x.t <= t).length - 1;
  return <>
    <div className="grid gap-4 md:grid-cols-[minmax(0,26rem)_auto] items-end justify-between">
      <SessionPicker rows={rows} value={id} onChange={(v) => { location.hash = `#/replay?session=${v}`; }} />
      <div className="flex flex-wrap gap-2"><a className="btn" href={`#/explorer?session=${id}`}>Explore signals</a>
        {session.data && <a className="btn" href={`#/reports?session=${id}`}>Session report</a>}</div></div>
    <Load from={data}>{(d) => d.series.rpm!.t.length + d.series.adapter_voltage!.t.length === 0 ? <Empty title="This session has no telemetry">
      {endText(session.data?.summary?.end_reason)}. The vehicle or adapter sent no usable readings.</Empty> : <>
      <Panel title="Instruments at this moment" aside={`${endText(session.data?.summary?.end_reason)}, ${clock(end)} long`}><Cluster read={read} /></Panel>
      <div className="sticky top-(--bar) z-20 bg-raised border-y border-edge px-4 py-3">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <button className="btn btn-main w-20" onClick={() => { if (t >= end) setT(0); setPlaying(!playing); }}>{playing ? "Pause" : "Play"}</button>
          <span className="num text-[20px] whitespace-nowrap" data-testid="clock">{clock(t)} <span className="text-dim text-[15px]">of {clock(end)}</span></span>
          <Choice label="Playback speed" value={speed} onChange={setSpeed} options={[[1, "1×"], [5, "5×"], [20, "20×"], [60, "60×"]]} />
          {findings.length > 0 && <button className="btn" onClick={() => jump((findings.map((f) => f.t_first).sort((a, b) => a - b).find((x) => x - 5 > t + 1) ?? Math.min(...findings.map((f) => f.t_first))) - 5)}>Next finding</button>}
        </div>
        <div className="relative mt-2 pt-4">
          {/* Range thumbs are inset by half their width, so the marker lane is too. */}
          <div className="absolute inset-x-2 top-0 h-4" aria-hidden="true">{log.map((x, i) => <i key={i} title={`${clock(x.t)} ${x.text}`}
            className={`absolute bottom-0 -ml-px ${x.finding ? "h-4 w-[3px] bg-amber" : "h-2 w-px bg-edge"}`} style={{ left: `${(x.t / end) * 100}%` }} />)}</div>
          <input type="range" className="w-full block" aria-label="Position in the recording" aria-valuetext={`${clock(t)} of ${clock(end)}`} min={0} max={end} step={0.5} value={t} onChange={(e) => jump(Number(e.target.value))} />
        </div>
      </div>
      <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_330px] items-start">
        <Panel><div className="grid gap-x-6 gap-y-5 md:grid-cols-2">{PLOTS.map(([title, unit, names]) => (
          <Chart key={title} title={title} unit={unit} range={[0, end]} head={t} marks={findings.map((f) => ({ t: f.t_first, label: f.title, strong: true }))}
            lines={names.map(([n, label], i): Line => ({ label, t: d.series[n]!.t, v: d.series[n]!.v, dash: i > 0 }))} />))}</div></Panel>
        <Panel title="Events and findings"><ol className="flex flex-col max-h-96 overflow-y-auto">{log.map((x, i) => (
          <li key={i}><button className={`flex gap-3 w-full text-left py-1.5 px-2 -outline-offset-2! ${i === now ? "bg-raised" : ""} ${x.t > t ? "text-faint" : ""}`} onClick={() => jump(x.t - (x.finding ? 5 : 0))}>
            <span className="num w-11 shrink-0">{clock(x.t)}</span><span>{x.finding && <span className="block"><Sev level={x.finding.severity} /></span>}{x.text}</span></button>
            {x.finding && <a className="text-[14px] ml-[4.2rem]" href={`#/detections/${x.finding.id}`}>See the evidence</a>}</li>))}</ol></Panel>
      </div></>}</Load></>;
}

// -- trip analytics
interface Comparison {
  warm_idle: Record<string, { label: string; a: number; b: number; unit: string; change: number }>;
  codes_only_a: string[]; codes_only_b: string[]; rules_only_a: string[]; rules_only_b: string[]; start_min_voltage: { a: number | null; b: number | null };
}
export function Trips() {
  const sessions = useSessions();
  const { show } = useUnits();
  return <Page title="Trip analytics" lead="Every recorded session, and a side-by-side comparison of any two.">
    <Load from={sessions}>{(rows) => {
      if (!rows.length) return <NoSessions what="trips" />;
      const sum = (f: (s: SessionRow) => number | null) => rows.reduce((n, s) => n + (f(s) ?? 0), 0);
      return <>
        <dl className="flex flex-wrap gap-x-10 gap-y-3">{([["Sessions", String(rows.length)], ["Recorded time", clock(sum((s) => s.duration_s))], ["Distance", show(sum((s) => s.distance_km), "km", 1)],
          ["Sessions with findings", String(rows.filter((s) => s.detections).length)]] as const).map(([k, v]) => <div key={k}><dt className="text-dim">{k}</dt><dd className="num text-[24px]">{v}</dd></div>)}</dl>
        {rows.length > 1 && <Compare rows={rows} />}
        <Panel title="All sessions"><SessionTable rows={rows} /></Panel></>;
    }}</Load></Page>;
}

function Compare({ rows }: { rows: SessionRow[] }) {
  const { settings: { units } } = useApp();
  const [a, setA] = useState(rows[1]!.id);
  const [b, setB] = useState(rows[0]!.id);
  const cmp = useApi<Comparison>(`/sessions/compare?a=${a}&b=${b}`);
  const only = (x: string[]) => x.length ? x.join(", ") : "None";
  return <Panel title="Compare two sessions" aside="Averages while warm and idling">
    <div className="grid gap-4 sm:grid-cols-2 mb-4"><SessionPicker label="Session A" rows={rows} value={a} onChange={setA} /><SessionPicker label="Session B" rows={rows} value={b} onChange={setB} /></div>
    <Load from={cmp}>{(c) => <>
      {Object.keys(c.warm_idle).length ? <Table label="Comparison" head={["Signal", "A", "B", "Change"]}>{Object.entries(c.warm_idle).map(([k, x]) => {
        const d = digits(unitOf(x.unit, units));
        const places = d === 0 ? 1 : d;
        const delta = convert(x.change, x.unit, units, true);
        return <tr key={k}><td className="min-w-44">{x.label} <span className="text-dim">({unitOf(x.unit, units)})</span></td><td className="num">{convert(x.a, x.unit, units).toFixed(places)}</td>
          <td className="num">{convert(x.b, x.unit, units).toFixed(places)}</td><td className="num">{Math.abs(delta) < 0.5 * 10 ** -places ? <span className="text-faint">No change</span> : `${delta > 0 ? "+" : "−"}${Math.abs(delta).toFixed(places)}`}</td></tr>;
      })}</Table> : <p className="text-dim">At least one of these sessions has no warm idle to compare: the engine must be warm and the truck standing still for a while.</p>}
      <div className="mt-4"><Table label="Other differences" head={["", "A", "B"]}>
        <tr><td>Lowest start voltage (OBD pin 16)</td><td className="num">{c.start_min_voltage.a ?? "Not recorded"}</td><td className="num">{c.start_min_voltage.b ?? "Not recorded"}</td></tr>
        <tr><td>Codes seen only here</td><td className="num">{only(c.codes_only_a)}</td><td className="num">{only(c.codes_only_b)}</td></tr>
        <tr><td>Rules fired only here</td><td className="num">{only(c.rules_only_a)}</td><td className="num">{only(c.rules_only_b)}</td></tr></Table></div>
      <p className="text-dim text-[14px] mt-3">A difference between {plural(2, "session")} can come from weather, load or driving. It is not a fault by itself.</p></>}</Load></Panel>;
}
