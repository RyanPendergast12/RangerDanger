import type { ReactNode } from "react";
import { useApi, type Capabilities, type Codes, type Detection, type Readiness, type Telemetry } from "../api";
import { Chart, type Line } from "../chart";
import { useApp, useUnits, words } from "../context";
import { VoltageSources } from "../logger";
import { Freshness, readingNote, SignalBar, useReadings } from "../gauges";
import { DetectionTable, Load, NoSessions, Notice, Page, Panel, SessionLink, SupportTag, Table, Tag, When } from "../ui";

interface Plot { title: string; unit: string; names: [string, string][] }
interface System { title: string; lead: string; categories: string[]; bars: string[]; signals: string[]; plots: Plot[]; note: ReactNode }

/** One layout for every system page: current readings, last session, findings, and what cannot be known. */
function SystemPage({ system: s, children }: { system: System; children?: ReactNode }) {
  const { vehicle, signals } = useApp();
  const { show } = useUnits();
  const readings = useReadings();
  const detections = useApi<Detection[]>(`/detections?vehicle_id=${vehicle.id}&limit=1000`, true);
  const names = s.plots.flatMap((p) => p.names.map(([n]) => n));
  const telemetry = useApi<Telemetry>(readings.session && names.length ? `/sessions/${readings.session}/telemetry?signals=${names.join(",")}` : null, true);
  return (
    <Page title={s.title} lead={s.lead}>
      {!readings.session && !readings.latest.loading && <NoSessions what={`${s.title.toLowerCase()} readings`} />}
      {s.bars.length > 0 && <Panel title="Readings" aside={<Freshness from={readings} />}>
        <div className="grid gap-x-8 gap-y-5 sm:grid-cols-2 xl:grid-cols-4">{s.bars.map((n) => <SignalBar key={n} name={n} read={readings.read} />)}</div></Panel>}
      {children}
      {readings.session && s.plots.length > 0 && <Panel title={<>Session {readings.session}</>} aside={<a href={`#/explorer?session=${readings.session}&signals=${names.join(",")}`}>Open in telemetry explorer</a>}>
        <Load from={telemetry}>{(d) => <div className="grid gap-x-6 gap-y-5 md:grid-cols-2">{s.plots.map((p) => (
          <Chart key={p.title} title={p.title} unit={p.unit} sync="system" lines={p.names.map(([n, label], i): Line => ({ label, t: d.series[n]!.t, v: d.series[n]!.v, dash: i > 0 }))} />))}</div>}</Load></Panel>}
      {readings.session && <Panel title="Findings about this system"><Load from={detections}>{(rows) => {
        const mine = rows.filter((d) => s.categories.includes(d.category));
        return mine.length ? <DetectionTable rows={mine.slice(0, 12)} /> : <p className="text-dim">No rule about this system has fired. Rules can only judge the signals listed below as supported.</p>;
      }}</Load></Panel>}
      {s.signals.length > 0 && <Panel title="What can be measured"><Table label="Signals" head={["Signal", "Last value", "On this vehicle", "Where it comes from"]}>{s.signals.map((n) => {
        const [r, def] = [readings.read(n), signals[n]!];
        return <tr key={n}><td className="min-w-40">{def.label}</td><td className={`num whitespace-nowrap ${r.state === "live" ? "" : "text-faint"}`}>{r.value === null ? <span className="font-sans font-normal italic">{r.support === "unsupported" ? "Unavailable" : "No data"}</span> : show(r.value, def.unit)}{r.state === "stale" && <span className="font-sans font-normal text-amber"> ({readingNote(r)})</span>}</td>
          <td className="whitespace-nowrap"><SupportTag value={r.support} /></td><td className="text-dim min-w-52">{def.source}</td></tr>;
      })}</Table></Panel>}
      <Notice>{s.note}</Notice>
    </Page>
  );
}

export const Electrical = () => <SystemPage system={{
  title: "Electrical health", lead: "Voltage as the adapter sees it at OBD pin 16, and how reliably the truck answers.",
  categories: ["electrical", "communication"], bars: ["adapter_voltage"], signals: ["adapter_voltage", "module_voltage", "latency_ms"],
  plots: [{ title: "Adapter voltage (OBD pin 16)", unit: "V", names: [["adapter_voltage", "OBD pin 16"]] }, { title: "Response latency", unit: "ms", names: [["latency_ms", "Latency"]] }],
  note: <>This is not battery terminal voltage. Wiring between the battery and the OBD port drops some of it, and about one sample per second misses the true cranking minimum.
    Check the battery with a multimeter before buying parts. <a href="#/ghosts">Compare startups in ghost hunter</a>.</> }}><VoltageSection /></SystemPage>;

function VoltageSection() {
  const { session } = useReadings();
  return session ? <Panel title="Voltage from three sources" aside={`Session ${session}`}><VoltageSources session={session} /></Panel> : null;
}

export const Engine = () => <SystemPage system={{
  title: "Engine health", lead: "Air, fuel, temperature and idle behaviour from the engine computer.",
  categories: ["cooling", "fuel_air", "idle", "misfire", "oxygen_sensor", "plausibility"],
  bars: ["coolant_temp", "engine_load", "maf", "intake_temp", "trim_total_1", "trim_total_2", "timing_advance", "throttle"],
  signals: ["rpm", "coolant_temp", "intake_temp", "maf", "map", "engine_load", "throttle", "timing_advance", "trim_total_1", "trim_total_2", "o2_b1s1", "o2_b2s1", "baro", "ambient_temp"],
  plots: [{ title: "Engine speed", unit: "rpm", names: [["rpm", "Engine speed"]] }, { title: "Coolant temperature", unit: "°C", names: [["coolant_temp", "Coolant"]] },
    { title: "Total fuel trim", unit: "%", names: [["trim_total_1", "Bank 1"], ["trim_total_2", "Bank 2"]] }, { title: "Mass airflow", unit: "g/s", names: [["maf", "Airflow"]] }],
  note: <>Oil pressure, compression and fuel pressure are not available over OBD on this truck, so nothing here can rule out a problem with them.</> }}><ReferenceValues /></SystemPage>;

function ReferenceValues() {
  const { vehicle, signals } = useApp();
  const rows = vehicle.profile_data === undefined ? null : vehicle.profile_data?.reference_values;
  const full = useApi<{ profile_data: { reference_values: Record<string, string>[] } | null }>(rows ? null : `/vehicles/${vehicle.id}`);
  const values = rows ?? full.data?.profile_data?.reference_values;
  if (!values?.length) return null;
  return <Panel title="Typical values for this model" aside="From published sources, not measured on your truck">
    <Table label="Typical values" head={["Signal", "Condition", "4.0L", "3.0L", "Unit"]}>{values.map((r) => (
      <tr key={r.signal! + r.condition}><td>{signals[r.signal!]?.label ?? r.signal}</td><td className="min-w-44">{r.condition}</td><td className="num whitespace-nowrap">{r["4.0L"]}</td><td className="num whitespace-nowrap">{r["3.0L"]}</td><td>{r.unit}</td></tr>))}</Table>
    <p className="text-dim text-[14px] mt-2">Engine setting: {vehicle.engine === "unconfirmed" ? <>not confirmed. <a href="#/settings">Confirm the engine</a></> : vehicle.engine}.</p></Panel>;
}

export function Transmission() {
  const { vehicle } = useApp();
  const codes = useApi<Codes>(`/vehicles/${vehicle.id}/codes`, true);
  return <SystemPage system={{
    title: "Transmission", lead: "Very little can be seen here. This page says what is known and what is not.",
    categories: ["transmission"], bars: [], signals: ["rpm", "speed", "engine_load"],
    plots: [{ title: "Engine speed", unit: "rpm", names: [["rpm", "Engine speed"]] }, { title: "Road speed", unit: "km/h", names: [["speed", "Road speed"]] }],
    note: <>Slipping, harsh shifts, noises or leaks need a road test and a fluid check by a person. A quiet page here is not a healthy transmission.</> }}>
    <Panel title="Not available in this release"><Table label="Unavailable transmission data" head={["Reading", "Status"]}>
      {["Fluid temperature", "Current gear and shift commands", "Torque converter slip", "Line pressure", "Solenoid states", "4WD control module"].map((x) => (
        <tr key={x}><td>{x}</td><td className="text-faint italic">Not supported: needs Ford-specific requests that RangerDanger does not send</td></tr>))}</Table></Panel>
    <Panel title="Transmission codes"><Load from={codes}>{(c) => {
      if (!c.read) return <p><strong className="font-semibold">No codes read.</strong> <span className="text-dim">{c.note}</span></p>;
      const mine = [...c.stored.map((x) => ({ ...x, state: "Stored" })), ...c.pending.map((x) => ({ ...x, state: "Pending" }))].filter((x) => /^P(07|17|27)/.test(x.code));
      return mine.length ? <ul className="flex flex-col gap-2">{mine.map((x) => <li key={x.code + x.state}><span className="num text-[18px] mr-3">{x.code}</span>{x.title} <span className="text-dim">({x.state.toLowerCase()})</span></li>)}</ul>
        : <p>No P07xx, P17xx or P27xx code was reported <When at={c.at} t={c.t} />. <span className="text-dim">Mechanical wear often sets no code.</span></p>;
    }}</Load></Panel>
  </SystemPage>;
}

export function Emissions() {
  const { vehicle } = useApp();
  const ready = useApi<Readiness>(`/vehicles/${vehicle.id}/readiness`, true);
  const STATE = { complete: <Tag tone="green">Finished</Tag>, incomplete: <Tag tone="amber">Not finished</Tag>, unsupported: <span className="text-faint italic">Not fitted or not supported</span> };
  return <SystemPage system={{
    title: "Emissions", lead: "Self-tests run by the engine computer, as an inspection station would read them.",
    categories: ["emissions", "oxygen_sensor"], bars: [], signals: ["o2_b1s1", "o2_b1s2", "o2_b2s1", "o2_b2s2", "mil_distance"],
    plots: [{ title: "Upstream O2 sensors", unit: "V", names: [["o2_b1s1", "Bank 1"], ["o2_b2s1", "Bank 2"]] }, { title: "Downstream O2 sensors", unit: "V", names: [["o2_b1s2", "Bank 1"], ["o2_b2s2", "Bank 2"]] }],
    note: <>Finished monitors are one part of an inspection. This page does not predict whether the truck will pass.</> }}>
    <Load from={ready}>{(r) => <div className="grid gap-6 xl:grid-cols-2 items-start">
      <Panel title="Readiness monitors" aside={r.available && <>Read <When at={r.at} /></>}>{!r.available ? <p><strong className="font-semibold">Not read.</strong> <span className="text-dim">The state of every monitor is unknown.</span></p> : <>
        <Table label="Readiness monitors" head={["Monitor", "Self-test"]}>{Object.entries(r.monitors).map(([k, v]) => <tr key={k}><td>{words(k)}</td><td>{STATE[v]}</td></tr>)}</Table>
        <p className="text-dim text-[14px] mt-2">Finished means the self-test ran. Faults it found appear as trouble codes.</p></>}</Panel>
      <Panel title="Monitor test results (Mode $06)" aside="Raw values">{!r.mode06.length ? <p className="text-dim">{r.available ? "The engine computer returned no test results." : "Not read."}</p> : <>
        <Table label="Mode $06 results" head={["Test", "Component", "Value", "Limit", "Computer's own result"]}>{r.mode06.map((m) => (
          <tr key={m.test + m.component}><td>{m.name ?? "Unnamed test"} <span className="text-faint num">${m.test}</span></td><td className="num">${m.component}</td><td className="num">{m.value}</td><td className="num whitespace-nowrap">{m.limit_type} {m.limit}</td>
            <td>{m.passed ? "Within limit" : <Tag tone="amber">Outside limit</Tag>}</td></tr>))}</Table>
        <p className="text-dim text-[14px] mt-2">{r.mode06_note}</p></>}</Panel>
    </div>}</Load>
  </SystemPage>;
}

const REACH: Record<string, string> = { supported: "Expected to answer", not_in_this_release: "Not read in this release" };
export function Modules() {
  const { vehicle, signals } = useApp();
  const caps = useApi<Capabilities>(`/vehicles/${vehicle.id}/capabilities`, true);
  const full = useApi<typeof vehicle>(`/vehicles/${vehicle.id}`);
  const p = full.data?.profile_data;
  return (
    <Page title="Vehicle modules" lead="Which computers answered, and what they can report. Measured answers always override the published expectations.">
      <Load from={caps}>{(c) => <>
        {!c.discovered && <NoSessions what="the modules that answer" />}
        <Panel title="Modules that answered" aside={c.discovered && <>From <SessionLink id={c.session!} /></>}>{c.modules.length ? <Table label="Modules found" head={["Address", "Module", "Answers"]}>
          {c.modules.map((m) => <tr key={m.address}><td className="num">${m.address}</td><td>{m.name}</td><td>{m.answers.join(", ")}</td></tr>)}</Table> : <p className="text-dim">{c.note ?? "None answered."}</p>}</Panel>
        {p && <Panel title="Modules expected on this model" aside="From published sources, not confirmed on your truck"><Table label="Expected modules" head={["Module", "Network", "In RangerDanger"]}>
          {p.modules.map((m) => <tr key={m.name}><td className="min-w-48">{m.name}</td><td className="whitespace-nowrap">{m.network}</td><td className={m.reachable === "supported" ? "" : "text-faint italic"}>{REACH[m.reachable] ?? words(m.reachable)}</td></tr>)}</Table>
          <p className="text-dim text-[14px] mt-2">A module that is not read has an unknown state. Airbag, ABS and 4WD faults will not appear here.</p></Panel>}
        <div className="grid gap-6 xl:grid-cols-2 items-start">
          <Panel title="Diagnostic services"><Table label="Diagnostic services" head={["Service", "On this vehicle", "Expected"]}>
            {[...new Set([...Object.keys(c.services), ...Object.keys(p?.services ?? {})])].map((s) => <tr key={s}><td>{words(s)}</td><td><SupportTag value={c.services[s]} /></td>
              <td className="text-dim">{p?.services[s] ? `${words(p.services[s].expect)}${p.services[s].note ? `. ${p.services[s].note}` : ""}` : ""}</td></tr>)}</Table></Panel>
          <Panel title="Signals"><Table label="Signals" head={["Signal", "PID", "On this vehicle"]}>{Object.entries(signals).map(([n, s]) => (
            <tr key={n}><td>{s.label}</td><td className="num">{s.pid ? `$${s.pid}` : ""}</td><td className="whitespace-nowrap"><SupportTag value={c.signals[n]} /></td></tr>))}</Table></Panel>
        </div></>}</Load>
    </Page>
  );
}
