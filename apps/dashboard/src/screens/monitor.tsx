import { useEffect, useRef, useState } from "react";
import { api, useAction, useApi, type Codes, type Detection, type Investigation, type Overview, type Readiness, type SessionRow, type Wizard } from "../api";
import { Chart, type Line } from "../chart";
import { clock, endText, eventText, plural, useApp, useUnits } from "../context";
import { Cluster, Freshness, useReadings } from "../gauges";
import { ConnectionStatus } from "../status";
import { refreshStatus, useLive } from "../live";
import { ActionResult, Choice, DetectionTable, Empty, Load, NoSessions, Page, Panel, SessionLink, Sev, Table, When } from "../ui";

function Status({ vehicleId }: { vehicleId: string }) {
  // One request per page visit, and again only when a recording starts or ends.
  const wizard = useApi<Wizard>(`/wizard?vehicle_id=${vehicleId}`);
  const running = useLive((s) => Boolean(s.status?.running));
  const ended = useLive((s) => s.endReason);
  const first = useRef(true);
  useEffect(() => { if (first.current) { first.current = false; return; } wizard.reload(); }, [running, ended]); // eslint-disable-line
  return <Load from={wizard}>{(w) => <ConnectionStatus wizard={w} />}</Load>;
}

const ORDER = ["info", "low", "medium", "high", "critical"];

export function CommandCenter() {
  const { vehicle } = useApp();
  const overview = useApi<Overview>(`/vehicles/${vehicle.id}/overview`, true);
  const readings = useReadings();
  const invs = [...overview.data?.investigations ?? []].sort((a, b) => ORDER.indexOf(b.severity) - ORDER.indexOf(a.severity));
  const worst = invs[0];
  const lead = !overview.data ? undefined : !overview.data.sessions.length ? "Condition unknown: no data yet."
    : worst ? `${plural(invs.length, "open investigation")}. Most serious: ${worst.title.toLowerCase()} (${worst.severity}).`
      : "No open investigations. That means no rule fired on the recorded data, not that the truck is proven healthy.";
  return (
    <Page title="Command center" lead={lead} actions={<a className="btn" href="#/live">Open live telemetry</a>}>
      <Panel title="Instruments" aside={<Freshness from={readings} />}><Cluster read={readings.read} /></Panel>
      <Status vehicleId={vehicle.id} />
      <Load from={overview}>{(o) => !o.sessions.length ? <NoSessions what="gauges, trouble codes and findings" /> : <>
        <div className="grid gap-6 lg:grid-cols-[minmax(0,1.7fr)_minmax(0,1fr)] items-start">
          <Panel title="Open investigations" aside={<a href="#/investigations">All investigations</a>} flush>
            {invs.length ? <InvestigationRows rows={invs} /> : <p className="px-4 pb-4 text-dim">None open.</p>}
          </Panel>
          <Panel title="Trouble codes and monitors" aside={<a href="#/codes">Diagnostics</a>}><CodeSummary codes={o.codes} ready={o.readiness} /></Panel>
        </div>
        <Panel title="Latest detections" aside={<a href="#/detections">All detections</a>}>
          {o.detections.length ? <DetectionTable rows={o.detections.slice(0, 6)} /> : <p className="text-dim">No rule has fired on this vehicle.</p>}
        </Panel>
        <Panel title="Recent sessions" aside={<a href="#/trips">Trip analytics</a>}><SessionTable rows={o.sessions.slice(0, 6)} /></Panel>
      </>}</Load>
    </Page>
  );
}

const INV_STATUS = { open: "Open", monitoring: "Monitoring", resolved: "Resolved", dismissed: "Dismissed" };
export function InvestigationRows({ rows }: { rows: Investigation[] }) {
  return (
    <ul>{rows.map((i) => (
      <li key={i.id} className="border-t border-line">
        <a href={`#/investigations/${i.id}`} className="grid sm:grid-cols-[6.5rem_minmax(0,1fr)] gap-x-4 gap-y-1 px-4 py-3 no-underline hover:bg-raised -outline-offset-2!">
          <Sev level={i.severity} />
          <span className="min-w-0">
            <span className="font-medium text-[16px] block">{i.title}</span>
            <span className="text-dim block">{i.top_hypothesis ? `Leading hypothesis, not confirmed: ${i.top_hypothesis}` : "No hypothesis yet"}</span>
            <span className="text-faint text-[14px] flex flex-wrap gap-x-4"><span className="num">{i.id}</span><span>{INV_STATUS[i.status]}</span>
              <span>Seen {plural(i.occurrences, "time")} in {plural(i.sessions.length, "session")}</span></span>
          </span>
        </a>
      </li>))}</ul>
  );
}

function CodeSummary({ codes, ready }: { codes: Codes; ready: Readiness }) {
  const left = Object.values(ready.monitors).filter((m) => m === "incomplete").length;
  return (
    <div className="flex flex-col gap-3">
      {!codes.read ? <p><strong className="font-semibold">No codes read.</strong> <span className="text-dim">{codes.note}</span></p>
        : codes.stored.length + codes.pending.length === 0
          ? <p><strong className="font-semibold">No codes reported</strong> <span className="text-dim">at the last read, <When at={codes.at} t={codes.t} />.</span></p>
          : <ul className="flex flex-col gap-2">{(["stored", "pending"] as const).flatMap((k) => codes[k].map((c) => (
            <li key={k + c.code} className="flex gap-3"><span className={`num text-[17px] ${k === "stored" ? "text-amber" : ""}`}>{c.code}</span>
              <span>{c.title} <span className="text-dim">({k})</span></span></li>)))}</ul>}
      <p className="border-t border-line pt-3">{!ready.available ? <span className="text-dim">Check engine light and monitor status unknown.</span> : <>
        Check engine light {ready.mil ? <strong className="text-amber font-semibold">on</strong> : "off"}.{" "}
        {left ? `${plural(left, "emissions monitor")} not finished.` : "All supported emissions monitors have finished."}</>}</p>
    </div>
  );
}

export function SessionTable({ rows }: { rows: SessionRow[] }) {
  const { show } = useUnits();
  return <Table label="Sessions" head={["Session", "Started", "What", "Length", "Distance", "Codes", "Detections", "Ended"]}>
    {rows.map((s) => <tr key={s.id}>
      <td><SessionLink id={s.id} /></td><td><When at={s.started_at} /></td>
      <td className="min-w-40">{s.scenario ? `Simulated: ${s.scenario.replaceAll("_", " ")}` : s.source}</td>
      <td className="num">{s.duration_s == null ? "" : clock(s.duration_s)}</td>
      <td className="whitespace-nowrap">{s.distance_km == null ? "" : show(s.distance_km, "km", 1)}</td>
      <td className="num">{s.codes?.join(", ") || <span className="text-faint font-sans font-normal">None seen</span>}</td>
      <td className="num">{s.detections ?? ""}</td><td className="whitespace-nowrap">{endText(s.end_reason)}</td></tr>)}
  </Table>;
}

const GROUPS: { title: string; unit: string; names: [string, string][]; on: boolean }[] = [
  { title: "Engine speed", unit: "rpm", names: [["rpm", "Engine speed"]], on: true },
  { title: "Adapter voltage (OBD pin 16)", unit: "V", names: [["adapter_voltage", "OBD pin 16"]], on: true },
  { title: "Road speed", unit: "km/h", names: [["speed", "Road speed"]], on: true },
  { title: "Coolant temperature", unit: "°C", names: [["coolant_temp", "Coolant"]], on: true },
  { title: "Total fuel trim", unit: "%", names: [["trim_total_1", "Bank 1"], ["trim_total_2", "Bank 2"]], on: true },
  { title: "Mass airflow", unit: "g/s", names: [["maf", "Airflow"]], on: true },
  { title: "Calculated load", unit: "%", names: [["engine_load", "Load"]], on: false },
  { title: "Throttle position", unit: "%", names: [["throttle", "Throttle"]], on: false },
  { title: "Upstream O2 sensors", unit: "V", names: [["o2_b1s1", "Bank 1"], ["o2_b2s1", "Bank 2"]], on: false },
  { title: "Response latency", unit: "ms", names: [["latency_ms", "Latency"]], on: false },
];

export function LiveTelemetry() {
  const readings = useReadings();
  const history = useLive((s) => s.history);
  const events = useLive((s) => s.events);
  const liveT = useLive((s) => s.t);
  const held = useLive((s) => s.session);
  const ended = useLive((s) => s.endReason);
  const [span, setSpan] = useState(120);
  const [on, setOn] = useState(() => new Set(GROUPS.filter((g) => g.on).map((g) => g.title)));
  const stop = useAction();
  const { live, session } = readings;
  const found = useApi<Detection[]>(session ? `/detections?session=${session}` : null, true).data ?? [];
  // Keep the last picture after a recording ends, clearly marked as finished.
  const mine = live || (held !== null && held === session);
  const marks = found.map((d) => ({ t: d.t_first, label: d.title, strong: true }));
  return (
    <Page title="Live telemetry" lead="Readings as they arrive from the vehicle. Do not use the dashboard while driving."
      actions={live ? <button className="btn btn-main" disabled={stop.busy} onClick={() => stop.run(async () => {
        await api("/session/stop", { method: "POST" }); await refreshStatus(); return "Recording stopped and saved.";
      })}>Stop recording</button> : <><a className="btn" href="#/hardware">Connect the adapter</a><a className="btn" href="#/simulator">Run the simulator</a></>}>
      <ActionResult {...stop} />
      <Panel title="Instruments" aside={<Freshness from={readings} />}><Cluster read={readings.read} /></Panel>
      {!mine ? (session ? <Empty title="Nothing is recording" action={<a className="btn" href={`#/replay?session=${session}`}>Replay {session}</a>}>
        The gauges show the last stored values. Start a recording to see live charts.</Empty> : <NoSessions what="live gauges and charts" />) : <>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-3">
          <Choice label="Time window" value={span} onChange={setSpan} options={[[60, "1 min"], [120, "2 min"], [600, "10 min"], [1e6, "All"]]} />
          <details className="relative"><summary className="btn">Choose charts</summary>
            <div className="absolute z-20 mt-1 bg-raised border border-edge p-3 flex flex-col gap-2 w-72">{GROUPS.map((g) => (
              <label key={g.title} className="flex gap-2.5 items-center"><input type="checkbox" checked={on.has(g.title)} onChange={() => {
                const next = new Set(on); if (!next.delete(g.title)) next.add(g.title); setOn(next);
              }} />{g.title}</label>))}</div></details>
          {!live && ended && <span className="text-dim">{session}: {endText(ended).toLowerCase()} at {clock(liveT)}</span>}
        </div>
        <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_330px] items-start">
          <div className="grid gap-x-6 gap-y-5 md:grid-cols-2 bg-panel p-4">
            {GROUPS.filter((g) => on.has(g.title)).map((g) => {
              const from = Math.max(0, liveT - span);
              const lines = g.names.map(([n, label], i): Line => {
                const h = history[n] ?? { t: [], v: [] };
                const first = h.t.findIndex((t) => t >= from);
                const start = first < 0 ? h.t.length : Math.max(0, first - 1);
                return { label, t: h.t.slice(start), v: h.v.slice(start), dash: i > 0 };
              });
              return <Chart key={g.title} title={g.title} unit={g.unit} lines={lines} range={[from, Math.max(liveT, from + 10)]} marks={marks} sync="live" />;
            })}
          </div>
          <div className="flex flex-col gap-6">
            <Panel title="Findings this session">
              {found.length ? <ul className="flex flex-col gap-3">{found.map((d) => (
                <li key={d.id} className="flash"><Sev level={d.severity} />
                  <a className="block" href={d.investigation ? `#/investigations/${d.investigation}` : `#/detections/${d.id}`}>{d.title}</a>
                  <span className="text-dim text-[14px]">Seen {plural(d.count, "time")}, first at {clock(d.t_first)}</span></li>))}</ul>
                : <p className="text-dim">No rule has fired so far.</p>}
            </Panel>
            <Panel title="Event log">
              {events.length ? <ol className="flex flex-col gap-1.5 max-h-80 overflow-y-auto text-[14px]" tabIndex={0} aria-label="Event log">
                {[...events].reverse().map((e, i) => <li key={events.length - i} className="flex gap-3"><span className="num text-dim w-11 shrink-0">{clock(e.t)}</span>{eventText(e.kind, e.data)}</li>)}</ol>
                : <p className="text-dim">Nothing yet.</p>}
            </Panel>
          </div>
        </div>
      </>}
    </Page>
  );
}
