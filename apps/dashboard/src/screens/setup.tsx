import { useState, type ReactNode } from "react";
import { api, useAction, useApi, type Capabilities, type EngineHint, type Quality, type Rule, type Scenario, type SessionRow, type Settings } from "../api";
import { clock, dateTime, go, plural, useApp, words } from "../context";
import { refreshStatus, useLive } from "../live";
import { ActionResult, Bullets, Check, Choice, Empty, Facts, Field, Load, Notice, Page, Panel, SessionLink, Sev, Table, Tag } from "../ui";
import { RuleCard } from "./investigate";
import { sessionName } from "./recordings";

const stopRecording = async () => { await api("/session/stop", { method: "POST" }); await refreshStatus(); return "Recording stopped and saved."; };
const DRIVING = "Do not use the dashboard while driving.";

// -- hardware
interface Port { port: string; description: string; manufacturer: string | null; likely_adapter: boolean; kind: string }
export function Hardware() {
  const { vehicle, vehicles, selectVehicle } = useApp();
  const status = useLive((s) => s.status);
  const ports = useApi<Port[]>("/hardware/ports");
  const [port, setPort] = useState("");
  const [baud, setBaud] = useState("");
  const [parked, setParked] = useState(false);
  const act = useAction();
  const real = vehicles.find((v) => !v.synthetic)!;
  const chosen = port || ports.data?.find((p) => p.likely_adapter)?.port || "";
  const start = () => act.run(async () => {
    await api("/hardware/start", { body: { port: chosen, confirm_parked: true, ...(baud ? { baud: Number(baud) } : {}) } });
    await refreshStatus();
    selectVehicle(real.id);
    go("live");
  });
  return (
    <Page title="Hardware manager" lead={<>Connect an ELM327-compatible adapter to the {real.name}. Requests are read-only. <a href="#/connect">Step-by-step connection wizard</a></>}>
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)] items-start">
        <Panel title="Connect" aside={<button className="underline" onClick={ports.reload}>Look again</button>}>
          <Load from={ports}>{(list) => <form className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); void start(); }}>
            {list.length ? <fieldset className="flex flex-col gap-2"><legend className="font-medium text-[14px] mb-2">Serial port</legend>{list.map((p) => (
              <label key={p.port} className="flex gap-3 items-start border border-line has-checked:border-ink rounded-sm px-3 py-2"><input type="radio" name="port" className="mt-1.5 accent-ink" checked={chosen === p.port} onChange={() => setPort(p.port)} />
                <span><span className="num mr-2">{p.port}</span>{p.description} <span className="block text-dim text-[14px]">{p.kind === "bluetooth" ? "Bluetooth" : "USB"}{p.likely_adapter ? ", looks like an OBD adapter by name" : ", not recognised as an adapter"}</span></span></label>))}</fieldset>
              : <Empty title="No serial ports found">Plug in a USB adapter, or pair a Bluetooth adapter in Windows so it appears as a COM port. Then choose "Look again". Wi-Fi adapters are not supported.</Empty>}
            <div className="w-56"><Field label="Speed (baud)" hint="Automatic tries 115200, 38400 and 9600."><select value={baud} onChange={(e) => setBaud(e.target.value)}><option value="">Automatic</option>
              {[9600, 38400, 115200, 230400].map((b) => <option key={b}>{b}</option>)}</select></Field></div>
            <Check checked={parked} onChange={setParked}>The truck is parked with the parking brake on. If the engine runs, it is outdoors or well ventilated.</Check>
            <p className="text-dim text-[14px]">{DRIVING}</p>
            <div className="flex flex-wrap gap-2"><button className="btn btn-main" disabled={!chosen || !parked || act.busy || status?.running}>{act.busy ? "Connecting" : "Connect and record"}</button>
              {status?.running && <button type="button" className="btn" onClick={() => act.run(stopRecording)}>Stop recording {status.session}</button>}</div>
            <ActionResult {...act} />
          </form>}</Load></Panel>
        <Panel title="What RangerDanger will never do"><Bullets items={["Clear trouble codes or reset monitors", "Run actuator tests", "Program or write to any module", "Open a port you did not choose"]} />
          <p className="text-dim mt-3">Leaving an adapter plugged in can drain the battery. Recording stops by itself when the engine has been off for 10 minutes.</p></Panel>
      </div>
      <LastConnection key={vehicle.id} />
    </Page>
  );
}

const PROTOCOLS: Record<string, string> = { "0": "Automatic", "1": "SAE J1850 PWM", "2": "SAE J1850 VPW", "3": "ISO 9141-2", "4": "ISO 14230-4 KWP (slow)", "5": "ISO 14230-4 KWP (fast)",
  "6": "CAN 11 bit, 500 kbit/s", "7": "CAN 29 bit, 500 kbit/s", "8": "CAN 11 bit, 250 kbit/s", "9": "CAN 29 bit, 250 kbit/s" };
function LastConnection() {
  const { vehicle } = useApp();
  const caps = useApi<Capabilities>(`/vehicles/${vehicle.id}/capabilities`, true);
  const quality = useApi<Quality>(caps.data?.session ? `/sessions/${caps.data.session}/quality` : null, true);
  return <Load from={caps}>{(c) => !c.discovered || !c.adapter ? <Panel title={`Last connection to ${vehicle.name}`}><p className="text-dim">Never connected. Adapter, protocol and data quality are unknown.</p></Panel>
    : <div className="grid gap-6 lg:grid-cols-2 items-start">
      <Panel title={`Last connection to ${vehicle.name}`}><Facts rows={[["Session", <SessionLink id={c.session!} />], ["When", dateTime(c.at!)], ["Adapter", c.adapter.identity], ["Chip", c.adapter.stn ?? "Not an STN chip, or it did not say"],
        ["Link", c.adapter.link], ["Protocol", `${PROTOCOLS[c.adapter.protocol_number] ?? `Number ${c.adapter.protocol_number}`}${c.adapter.protocol_auto ? ", found by automatic search" : ""}`],
        ["VIN", c.vin_masked ? <span className="num">{c.vin_masked}</span> : "Not read"]]} /></Panel>
      <Panel title="Data quality"><Load from={quality}>{(q) => <><Facts rows={[["Usable replies", q.good_percent === null ? "Not measured" : `${q.good_percent}% of ${q.requests.toLocaleString()} requests`],
        ["Failed replies", q.errors ? Object.entries(q.errors_by_kind).map(([k, n]) => `${words(k)}: ${n}`).join(", ") : "None"],
        ["Typical latency", q.latency.median ? `${q.latency.median.toFixed(0)} ms, 95% under ${q.latency.p95?.toFixed(0)} ms` : "Not measured"],
        ["Engine speed rate", q.samples_per_second.rpm ? `${q.samples_per_second.rpm} readings per second` : "Not recorded"]]} />
        <p className="text-dim text-[14px] mt-3">Events shorter than about a second can be missed at this rate.</p></>}</Load></Panel></div>}</Load>;
}

// -- simulator
export function Simulator() {
  const { vehicles, selectVehicle, reloadVehicles } = useApp();
  const sim = vehicles.find((v) => v.synthetic)!;
  const scenarios = useApi<Scenario[]>("/simulator/scenarios");
  const rules = useApi<Rule[]>("/rules");
  const status = useLive((s) => s.status);
  const [id, setId] = useState("intermittent_electrical");
  const [seed, setSeed] = useState("1");
  const [speed, setSpeed] = useState(10);
  const [length, setLength] = useState("");
  const act = useAction();
  const start = () => act.run(async () => {
    await api("/simulator/start", { body: { scenario: id, seed: Number(seed), speed, ...(length ? { duration_s: Number(length) } : {}) } });
    await refreshStatus();
    reloadVehicles();
    selectVehicle(sim.id);
    go("live");
  });
  return (
    <Page title="Vehicle simulator" lead="Runs a made-up truck through the same collector, rules and storage as a real one. Everything it produces is labelled synthetic.">
      {status?.running && <Notice tone={status.synthetic ? "blue" : "amber"}><span className="flex flex-wrap items-center gap-3">{status.session} is recording. Stop it before starting another.
        <button className="btn" disabled={act.busy} onClick={() => act.run(stopRecording)}>Stop recording</button><a href="#/live">Watch it live</a></span></Notice>}
      <Load from={scenarios}>{(list) => {
        const s = list.find((x) => x.id === id)!;
        const groups = [...new Set(list.map((x) => x.category))];
        return <div className="grid gap-6 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)] items-start">
          <Panel title="Scenario" aside={plural(list.length, "scenario")}><div className="flex flex-col gap-5">{groups.map((g) => (
            <fieldset key={g}><legend className="text-dim text-[14px] mb-1.5">{g === "baseline" ? "Nothing wrong" : words(g)}</legend><div className="flex flex-wrap gap-1.5">{list.filter((x) => x.category === g).map((x) => (
              <label key={x.id} className="border border-line rounded-sm px-3 py-1.5 cursor-pointer hover:border-edge has-checked:bg-ink has-checked:text-ground has-checked:border-ink has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ink">
                <input type="radio" name="scenario" value={x.id} checked={id === x.id} onChange={() => setId(x.id)} className="sr-only" />{x.title}</label>))}</div></fieldset>))}</div></Panel>
          <Panel title={s.title}><form className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); void start(); }}>
            <p>{s.description}</p>
            <div><h3 className="text-[14px] mb-1">Rules this should trigger</h3>{s.expects.length ? <ul>{s.expects.map((r) => <li key={r}><span className="num mr-2">{r}</span>{rules.data?.find((x) => x.id === r)?.title}</li>)}</ul> : <p className="text-dim">None. It is meant to stay quiet.</p>}</div>
            <div className="grid grid-cols-2 gap-4"><Field label="Seed" hint="Same seed, same run."><input type="number" min={0} max={1e9} required value={seed} onChange={(e) => setSeed(e.target.value)} /></Field>
              <Field label="Length (s)" hint={`Normally ${s.duration_s} s.`}><input type="number" min={10} max={3600} placeholder={String(s.duration_s)} value={length} onChange={(e) => setLength(e.target.value)} /></Field></div>
            <div><p className="font-medium text-[14px] mb-1">Speed</p><Choice label="Speed" value={speed} onChange={setSpeed} options={[[1, "Real time"], [10, "10×"], [30, "30×"], [60, "60×"]]} /></div>
            <button className="btn btn-main self-start" disabled={act.busy || status?.running}>{act.busy ? "Starting" : "Start simulation"}</button><ActionResult {...act} /></form></Panel></div>;
      }}</Load>
      <SeedHistory has={sim.sessions} done={() => { reloadVehicles(); selectVehicle(sim.id); }} running={Boolean(status?.running)} />
    </Page>
  );
}

function SeedHistory({ has, done, running }: { has: number; done: () => void; running: boolean }) {
  const act = useAction();
  return <Panel title="Sample history"><p className="max-w-[70ch] mb-3">Creates 12 synthetic sessions over two weeks, with an electrical fault that comes and goes and a repair in between. Useful for trying ghost hunter, trends and reports.</p>
    {has ? <p className="text-dim">The simulated truck already has {plural(has, "session")}. Delete its data in <a href="#/settings">Settings</a> to create a fresh history.</p>
      : <button className="btn" disabled={act.busy || running} onClick={() => act.run(async () => { await api("/simulator/seed-history", { method: "POST" }); done(); return "Two weeks of sample history created."; })}>{act.busy ? "Creating, about 10 seconds" : "Create sample history"}</button>}
    <div className="mt-3"><ActionResult {...act} /></div></Panel>;
}

// -- rule studio
const PREDICATE_DEFAULTS: Record<string, unknown> = { agg: "last", min_samples: 3, state: "any", new: false, count_ge: 1, for_s: 0, clear_s: 30, cooldown_s: 60, enabled: true };
/** Writes a rule as YAML, leaving out the defaults the API fills in. */
export function toYaml(v: unknown, pad = ""): string {
  const skip = (k: string, x: unknown) => PREDICATE_DEFAULTS[k] === x || (Array.isArray(x) && !x.length);
  const scalar = (x: unknown) => (typeof x === "string" && !/^[A-Za-z][\w ,.()/'-]*$/.test(x)) || ["true", "false", "null", "yes", "no", "on", "off"].includes(String(x).toLowerCase()) && typeof x === "string" ? JSON.stringify(x) : String(x);
  if (Array.isArray(v)) return v.map((x) => typeof x === "object" ? `${pad}- ${toYaml(x, `${pad}  `).trimStart()}` : `${pad}- ${scalar(x)}`).join("\n");
  return Object.entries(v as object).filter(([k, x]) => !skip(k, x)).map(([k, x]) =>
    typeof x === "object" && x !== null ? `${pad}${k}:\n${toYaml(x, `${pad}  `)}` : `${pad}${k}: ${scalar(x)}`).join("\n");
}

interface TestResult { valid: boolean; errors?: string[]; note?: string; session?: string; skipped?: Record<string, string>; firings?: { title: string; t: number; confidence: number; evidence: string[] }[] }
export function RuleStudio() {
  const { vehicle } = useApp();
  const rules = useApi<Rule[]>("/rules");
  const sessions = useApi<SessionRow[]>(`/sessions?vehicle_id=${vehicle.id}&limit=100`);
  const [open, setOpen] = useState("");
  const [find, setFind] = useState("");
  const [text, setText] = useState<string | null>(null);
  const [session, setSession] = useState("");
  const [result, setResult] = useState<TestResult | null>(null);
  const act = useAction();
  return (
    <Page title="Rule studio" lead="Read the detection rules and where their limits come from, then try changes against a recording.">
      <Load from={rules}>{(list) => {
        const rule = list.find((r) => r.id === open) ?? list[0]!;
        const yaml = text ?? toYaml(rule);
        const shown = list.filter((r) => `${r.id} ${r.title} ${r.category}`.toLowerCase().includes(find.toLowerCase()));
        const check = (withSession: boolean) => act.run(async () => setResult(await api<TestResult>("/rules/test", { body: { yaml, ...(withSession && session ? { session } : {}) } })));
        return <>
          <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)] items-start">
            <Panel title={plural(list.length, "rule")}><Field label="Find a rule"><input type="search" value={find} onChange={(e) => setFind(e.target.value)} /></Field>
              <ul className="mt-3 max-h-[560px] overflow-y-auto">{shown.map((r) => <li key={r.id}><button aria-current={r.id === rule.id} onClick={() => { setOpen(r.id); setText(null); setResult(null); }}
                className={`grid grid-cols-[6rem_minmax(0,1fr)] gap-x-3 w-full text-left px-2 py-2 border-b border-line -outline-offset-2! ${r.id === rule.id ? "bg-raised" : "hover:bg-raised/50"}`}><Sev level={r.severity} /><span>{r.title}<span className="block num text-faint text-[13px]">{r.id}</span></span></button></li>)}
                {!shown.length && <li className="text-dim">No rule matches.</li>}</ul></Panel>
            <RuleCard rule={rule} />
          </div>
          <Panel title="Try a change" aside={text !== null && <button className="underline" onClick={() => { setText(null); setResult(null); }}>Discard changes</button>}>
            <div className="grid gap-6 lg:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)] items-start"><div className="flex flex-col gap-3">
              <Field label="Rule as YAML"><textarea className="font-mono! text-[13px] leading-relaxed" rows={22} spellCheck={false} value={yaml} onChange={(e) => setText(e.target.value)} /></Field>
              <Notice>Nothing is saved here. To install a rule, add it as a YAML file in the <code>rules/</code> folder of RangerDanger and restart.</Notice></div>
              <div className="flex flex-col gap-4">
                <button className="btn self-start" disabled={act.busy} onClick={() => check(false)}>Check the format</button>
                {sessions.data?.length ? <><Field label="Recording"><select value={session} onChange={(e) => setSession(e.target.value)}><option value="">Pick a recording</option>{sessions.data.map((s) => <option key={s.id} value={s.id}>{sessionName(s)}</option>)}</select></Field>
                  <button className="btn btn-main self-start" disabled={act.busy || !session} onClick={() => check(true)}>{act.busy ? "Testing" : "Test on this recording"}</button></>
                  : <p className="text-dim">Record a session to test rules against it.</p>}
                <ActionResult {...act} />
                <div aria-live="polite">{result && <RuleResult r={result} />}</div>
              </div></div></Panel></>;
      }}</Load>
    </Page>
  );
}

function RuleResult({ r }: { r: TestResult }) {
  if (!r.valid) return <Notice tone="red"><strong className="font-semibold">Not a valid rule</strong><Bullets items={r.errors} /></Notice>;
  const skipped = Object.values(r.skipped ?? {});
  return <div className="flex flex-col gap-3"><Notice>The format is valid. {r.note}</Notice>
    {skipped.length > 0 && <Notice tone="amber">The rule could not run on this recording: {skipped.join("; ")}.</Notice>}
    {r.firings && !skipped.length && (r.firings.length ? <div><h3 className="mb-1">Fired {plural(r.firings.length, "time")} in <SessionLink id={r.session!} /></h3>
      <ol className="flex flex-col gap-2">{r.firings.slice(0, 8).map((f, i) => <li key={i} className="border-t border-line pt-2"><a className="num" href={`#/replay?session=${r.session}&t=${Math.max(0, Math.floor(f.t - 10))}`}>{clock(f.t)}</a> {f.evidence.join("; ")}</li>)}</ol>
      {r.firings.length > 8 && <p className="text-dim mt-2">And {r.firings.length - 8} more.</p>}</div> : <p>It did not fire on this recording.</p>)}</div>;
}

// -- settings
export function SettingsPage() {
  const { settings: s, reloadSettings } = useApp();
  const act = useAction();
  const save = (change: Partial<Settings>) => act.run(async () => { await api("/settings", { method: "PATCH", body: change }); reloadSettings(); return "Settings saved."; });
  const number = (k: "retention_days" | "raw_frame_retention_days" | "min_request_interval_ms" | "ai_timeout_s" | "ai_context_chars", label: string, min: number, max: number, hint?: string) =>
    <Field label={label} hint={hint}><input name={k} type="number" min={min} max={max} required defaultValue={s[k]} /></Field>;
  const submit = (e: React.FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    void save(Object.fromEntries([...new FormData(e.currentTarget)].map(([k, v]) => [k, typeof s[k as keyof Settings] === "number" ? Number(v) : String(v).trim()])));
  };
  return (
    <Page title="Settings">
      <div className="sticky top-(--bar) z-20 empty:hidden"><ActionResult {...act} /></div>
      <div className="grid gap-6 xl:grid-cols-2 items-start">
        <Panel title="Display"><p className="font-medium text-[14px] mb-1">Units</p><Choice label="Units" value={s.units} onChange={(units) => save({ units })} options={[["metric", "Metric (°C, km/h)"], ["imperial", "Imperial (°F, mph)"]]} />
          <p className="text-dim text-[14px] mt-2">Only the display changes. Data, rules and exports stay metric.</p></Panel>
        <EngineSetting />
        <Panel title="AI mechanic"><div className="flex flex-col gap-4">
          <Check checked={s.ai_enabled} onChange={(ai_enabled) => save({ ai_enabled })}>Use an AI model to explain recorded data. Off by default; the rules answer instead.</Check>
          <form key={s.ai_base_url + s.ai_model + s.ai_timeout_s + s.ai_context_chars} className="grid sm:grid-cols-2 gap-4" onSubmit={submit}>
            <Field label="Address" hint="Any OpenAI-compatible server."><input name="ai_base_url" type="url" required defaultValue={s.ai_base_url} /></Field>
            <Field label="Model" hint="Leave empty to use the first one it lists."><input name="ai_model" defaultValue={s.ai_model} /></Field>
            {number("ai_timeout_s", "Give up after (s)", 5, 900)}{number("ai_context_chars", "Most text to send (characters)", 2000, 200000)}
            <div className="sm:col-span-2"><button className="btn" disabled={act.busy}>Save AI settings</button></div></form>
          <Check checked={s.ai_allow_remote} onChange={(ai_allow_remote) => save({ ai_allow_remote })}>Allow an address outside this computer. This sends recorded vehicle data to that server.</Check>
          <Check checked={s.ai_tools} onChange={(ai_tools) => save({ ai_tools })}>Let the model look up more recorded data by itself. Lookups are read-only.</Check>
          <AiCheck /></div></Panel>
        <Panel title="Recording and storage"><form key={`${s.retention_days}${s.raw_frame_retention_days}${s.min_request_interval_ms}`} className="grid sm:grid-cols-2 gap-4" onSubmit={submit}>
          {number("retention_days", "Keep sessions (days)", 1, 3650, "Older sessions are deleted when RangerDanger starts.")}{number("raw_frame_retention_days", "Keep raw adapter messages (days)", 0, 3650)}
          {number("min_request_interval_ms", "Shortest pause between requests (ms)", 20, 5000, "100 ms suits this truck's network. Lower values can overload it.")}
          <div className="sm:col-span-2 flex flex-wrap gap-2"><button className="btn" disabled={act.busy}>Save storage settings</button>
            <button type="button" className="btn" onClick={() => { if (confirm("Delete everything older than the saved limits now?")) void act.run(async () => {
              const r = await api<{ sessions_deleted: number; raw_frames_deleted: number }>("/retention/apply", { method: "POST" }); return `Deleted ${plural(r.sessions_deleted, "session")} and ${plural(r.raw_frames_deleted, "raw message")}.`; }); }}>Delete old data now</button>
            <button type="button" className="btn" onClick={() => act.run(async () => `Backup saved to ${(await api<{ file: string }>("/backup", { method: "POST" })).file}`)}>Back up the database</button></div></form></Panel>
        <DeleteData /><Audit />
      </div>
    </Page>
  );
}

function AiCheck() {
  const act = useAction();
  return <div className="flex flex-col gap-3 items-start"><button type="button" className="btn" disabled={act.busy} onClick={() => act.run(async () => {
    const r = await api<{ reachable: boolean; models: string[]; error?: string }>("/ai/status");
    if (!r.reachable) throw new Error(`The AI server did not answer: ${r.error ?? "no reason given"}`);
    return `The AI server answers. Models: ${r.models.join(", ") || "none listed"}.`;
  })}>Check the connection</button><ActionResult {...act} /></div>;
}

function EngineSetting() {
  const { vehicle, reloadVehicles } = useApp();
  const caps = useApi<Capabilities>(`/vehicles/${vehicle.id}/capabilities`);
  const act = useAction();
  const [vin, setVin] = useState("");
  const [found, setFound] = useState<{ vin_masked: string; model_year_2004: boolean; is_ford_truck: boolean; suggestion: EngineHint | null } | null>(null);
  const hint = found?.suggestion ?? caps.data?.engine_hint;
  const set = (engine: string) => act.run(async () => { await api(`/vehicles/${vehicle.id}`, { method: "PATCH", body: { engine } }); reloadVehicles(); return `Engine set to ${engine}.`; });
  let body: ReactNode = <p className="text-dim">The simulated truck has no real engine to confirm. Select the real truck at the top of the page.</p>;
  if (!vehicle.synthetic) body = <div className="flex flex-col gap-4">
    <Choice label="Engine" value={vehicle.engine} onChange={set} options={[["unconfirmed", "Not confirmed"], ["4.0L", "4.0L V6"], ["3.0L", "3.0L V6"], ["2.3L", "2.3L four"]]} />
    <p className="text-dim text-[14px]">The emission label under the hood states the engine size. Some rules only run once the engine is confirmed.</p>
    <form className="flex flex-wrap gap-3 items-end" onSubmit={(e) => { e.preventDefault(); void act.run(async () => { setFound(await api("/identify", { body: { vin } })); setVin(""); }); }}>
      <div className="grow max-w-72"><Field label="Or look it up from the VIN"><input value={vin} onChange={(e) => setVin(e.target.value)} maxLength={40} autoComplete="off" spellCheck={false} /></Field></div>
      <button className="btn" disabled={act.busy || vin.trim().length < 17}>Look up</button></form>
    <p className="text-dim text-[14px]">The VIN is read on this computer and is not stored or logged.</p>
    {found && <Facts rows={[["VIN", <span className="num">{found.vin_masked}</span>], ["Model year 2004", found.model_year_2004 ? "Yes" : "No, this profile may not fit"], ["Ford truck", found.is_ford_truck ? "Yes" : "No, this profile does not fit"]]} />}
    {hint ? <Notice><span className="flex flex-wrap items-center gap-3">Suggestion: {hint.name}. {hint.basis}. Confidence: {hint.confidence}.
      {hint.engine !== vehicle.engine && <button className="btn" onClick={() => set(hint.engine)}>Confirm {hint.engine}</button>}</span></Notice> : found && <p>This VIN does not match a known 2004 Ranger engine.</p>}
  </div>;
  return <Panel title="Engine" aside={!vehicle.synthetic && vehicle.engine === "unconfirmed" && <Tag tone="amber">Not confirmed</Tag>}>{body}<div className="mt-3"><ActionResult {...act} /></div></Panel>;
}

function DeleteData() {
  const { vehicle, reloadVehicles } = useApp();
  const [typed, setTyped] = useState("");
  const act = useAction();
  return <Panel title={`Delete all data of ${vehicle.name}`}><form className="flex flex-col gap-3" onSubmit={(e) => { e.preventDefault(); void act.run(async () => {
    const r = await api<{ sessions_deleted: number }>(`/vehicles/${vehicle.id}/data?confirm=${encodeURIComponent(typed)}`, { method: "DELETE" });
    setTyped(""); reloadVehicles(); return `Deleted ${plural(r.sessions_deleted, "session")} and everything linked to them.`; }); }}>
    <p>Removes {plural(vehicle.sessions, "session")}, all investigations, maintenance entries and reminders of this vehicle. Back up first if you may want them again.</p>
    <Field label={`Type ${vehicle.id} to confirm`}><input value={typed} onChange={(e) => setTyped(e.target.value)} autoComplete="off" spellCheck={false} /></Field>
    <button className="btn self-start border-red text-red" disabled={typed !== vehicle.id || act.busy}>Delete all data</button><ActionResult {...act} /></form></Panel>;
}

function Audit() {
  const log = useApi<{ at: string; kind: string; detail: string }[]>("/audit?limit=100");
  return <Panel title="Audit log" aside={<button className="underline" onClick={log.reload}>Refresh</button>}><Load from={log}>{(rows) => rows.length ? <div className="max-h-96 overflow-y-auto">
    <Table label="Audit log" head={["When", "What", "Detail"]}>{rows.map((r, i) => <tr key={i}><td className="whitespace-nowrap">{dateTime(r.at)}</td><td>{words(r.kind)}</td><td className="break-all">{r.detail}</td></tr>)}</Table></div>
    : <p className="text-dim">Nothing logged yet.</p>}</Load></Panel>;
}
