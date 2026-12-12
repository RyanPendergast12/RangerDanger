import { useEffect, useRef, useState } from "react";
import { api, useAction, useApi, type Code, type Codes, type FreezeFrame, type Ghosts, type Investigation, type Maintenance, type Readiness } from "../api";
import { Chart } from "../chart";
import { clock, plural, useApp, useUnits } from "../context";
import { ActionResult, Bullets, Empty, EvidenceIds, Field, Load, NoSessions, Notice, Page, Panel, SessionLink, Sev, supportText, Table, Tag, When } from "../ui";

export function Diagnostics() {
  const { vehicle, signals } = useApp();
  const { show } = useUnits();
  const codes = useApi<Codes>(`/vehicles/${vehicle.id}/codes`, true);
  const frame = useApi<FreezeFrame>(`/vehicles/${vehicle.id}/freeze-frame`, true);
  const ready = useApi<Readiness>(`/vehicles/${vehicle.id}/readiness`, true);
  return (
    <Page title="Diagnostics" lead="Trouble codes the engine computer reported. RangerDanger reads codes and never clears them.">
      <Load from={codes}>{(c) => !c.read ? <>
        <Notice><strong className="font-semibold">No codes have been read.</strong> {c.note}</Notice><NoSessions what="trouble codes" /></> : <>
        <p className="text-dim">Last read <When at={c.at} t={c.t} />, session <SessionLink id={c.session!} />.{" "}
          {ready.data?.available && <>Check engine light was {ready.data.mil ? <strong className="text-amber font-semibold">on</strong> : "off"}.</>}</p>
        <div className="grid gap-6 lg:grid-cols-2 items-start">
          <Panel title="Stored codes" aside="The computer has confirmed these"><CodeList codes={c.stored} /></Panel>
          <Panel title="Pending codes" aside="Seen, not yet confirmed"><CodeList codes={c.pending} /></Panel>
        </div>
        <Panel title="Permanent codes"><p>{supportText(c.permanent)}. <span className="text-dim">Trucks before model year 2010 normally do not have this feature, so the absence of permanent codes says nothing.</span></p></Panel>
        <Panel title="Freeze frame" aside={frame.data?.available && <>Captured for <span className="num text-ink">{frame.data.code}</span></>}>
          <Load from={frame}>{(f) => !f.available ? <p className="text-dim">None recorded. The engine computer stores one when it sets an emissions code.</p> : <>
            <p className="text-dim mb-3">Conditions at the moment the code was set, read in <SessionLink id={f.session!} t={f.t} />.</p>
            <dl className="grid gap-4 grid-cols-2 md:grid-cols-4">{Object.entries(f.values ?? {}).map(([k, v]) => (
              <div key={k}><dt className="text-dim text-[14px]">{signals[k]?.label ?? k}</dt><dd className="num text-[20px]">{show(v, signals[k]?.unit ?? "")}</dd></div>))}</dl></>}</Load>
        </Panel>
        <Panel title="Code history">{c.history.length ? <Table label="Code history" head={["Code", "Meaning", "First seen", "Last seen", "Sessions"]}>
          {c.history.map((h) => <tr key={h.code}><td className="num">{h.code}</td><td className="min-w-48">{h.title}</td><td><When at={h.first_seen} /></td><td><When at={h.last_seen} /></td>
            <td>{h.sessions.slice(-4).map((s) => <span key={s} className="mr-2"><SessionLink id={s} /></span>)}{h.sessions.length > 4 && `and ${h.sessions.length - 4} more`}</td></tr>)}</Table>
          : <p className="text-dim">No code has been reported in any recorded session.</p>}</Panel></>}</Load>
    </Page>
  );
}

function CodeList({ codes }: { codes: Code[] }) {
  if (!codes.length) return <p className="text-dim">None reported at the last read.</p>;
  return <ul className="flex flex-col divide-y divide-line">{codes.map((c) => (
    <li key={c.code} className="py-3 first:pt-0 last:pb-0"><div className="flex items-baseline gap-3"><span className="num text-[22px]">{c.code}</span><h3 className="text-[16px]">{c.title}</h3></div>
      {c.meaning && <p className="mt-1 max-w-[65ch]">{c.meaning}</p>}
      {c.causes.length > 0 && <details className="mt-2"><summary className="text-dim">Typical causes, most are not proven by the code alone</summary><div className="mt-1.5"><Bullets items={c.causes} /></div></details>}</li>))}</ul>;
}

export function GhostHunter() {
  const { vehicle } = useApp();
  const ghosts = useApi<Ghosts>(`/vehicles/${vehicle.id}/ghosts`, true);
  const { show, sys } = useUnits();
  // Server notes mention °C; convert the number for imperial readers.
  const local = (s: string) => sys === "metric" ? s : s.replace(/(-?\d+) °C/g, (_, n: string) => show(Number(n), "°C"));
  return (
    <Page title="Ghost hunter" lead="For faults that come and go: which findings return, in which sessions, and what changed after a repair.">
      <Load from={ghosts}>{(g) => !g.sessions.length ? <NoSessions what="patterns across sessions" /> : <>
        <Panel title="Findings by session" aside={`Oldest to newest, ${plural(g.sessions.length, "session")}`}>
          {g.ghosts.length ? <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label="Findings by session">
            <table className="border-separate border-spacing-0.5 text-[14px]">
              <thead><tr><th scope="col" className="pr-4 min-w-48">Finding</th>{g.sessions.map((s, i) => {
                const at = g.startups[i]?.started_at;
                return <th key={s} scope="col" className="text-center text-[12px] leading-tight px-0.5 min-w-11"><a href={`#/replay?session=${s}`} title={s} className="no-underline hover:underline">
                  {at ? new Date(at).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : s.slice(-3)}<span className="sr-only">, {s}</span></a></th>;
              })}</tr></thead>
              <tbody>{g.ghosts.map((x) => (
                <tr key={x.rule}><th scope="row" className="text-ink! pr-4 py-1 font-normal!">{x.title}</th>{g.sessions.map((s, i) => {
                  const onset = x.onsets.find((o) => o.session === s);
                  return <td key={s} className="p-0 h-9">{x.hits.includes(i)
                    ? <a href={`#/replay?session=${s}&t=${Math.max(0, Math.floor((onset?.t ?? 0) - 10))}`} className="num grid place-items-center h-full bg-ink text-ground no-underline hover:bg-white text-[12px]"
                      title={`${x.title} at ${clock(onset?.t ?? 0)} in ${s}`}><span className="sr-only">Seen at </span>{clock(onset?.t ?? 0)}</a>
                    : <span className="grid h-full bg-raised/60"><span className="sr-only">Not seen</span></span>}</td>;
                })}</tr>))}</tbody>
            </table>
            <p className="text-faint text-[13px] mt-2">A filled cell shows how far into the session the finding started. An empty cell means the rule did not fire, not that the fault was absent.</p></div>
            : <p className="text-dim">No rule has fired in these sessions, so there is nothing to compare yet.</p>}
        </Panel>
        {g.ghosts.some((x) => x.recurring) && <div className="grid gap-6 md:grid-cols-2 xl:grid-cols-3">{g.ghosts.filter((x) => x.recurring).map((x) => (
          <Panel key={x.rule} title={x.title}><div className="flex flex-wrap gap-3 items-center mb-3"><Sev level={x.severity} />{x.intermittent && <Tag>Comes and goes</Tag>}</div>
            <Bullets items={[...x.notes.map(local), x.clean_since ? `${plural(x.clean_since, "session")} since it was last seen` : "Seen in the newest session"]} /></Panel>))}</div>}
        <Panel title="Startup comparison"><Chart title="Lowest voltage in the first 30 seconds (OBD pin 16)" unit="V" dates height={170} note={g.caution}
          lines={[(() => { const p = g.startups.filter((s) => s.start_min_voltage !== null);
            return { label: "Lowest voltage", t: p.map((s) => Date.parse(s.started_at) / 1000), v: p.map((s) => s.start_min_voltage!), dots: true }; })()]}
          marks={g.repairs.map((r) => ({ t: Date.parse(`${r.date}T12:00`) / 1000, label: r.title }))} />
          {g.repairs.length > 0 && <p className="text-dim text-[14px] mt-1">Dashed lines mark logged repairs.</p>}
          <details className="mt-3"><summary className="text-dim">Show as a table</summary><Table label="Startup comparison" head={["Session", "Started", "Lowest voltage", "Communication errors", "Reconnects", "Detections"]}>
            {g.startups.map((s) => <tr key={s.session}><td><SessionLink id={s.session} /></td><td><When at={s.started_at} /></td><td className="num">{s.start_min_voltage === null ? "Not recorded" : show(s.start_min_voltage, "V", 1)}</td>
              <td className="num">{s.comm_errors}</td><td className="num">{s.reconnects}</td><td className="num">{s.detections}</td></tr>)}</Table></details>
        </Panel>
        <BeforeAfter repairs={g.repairs} titles={Object.fromEntries(g.ghosts.map((x) => [x.rule, x.title]))} />
      </>}</Load>
    </Page>
  );
}

interface Side { sessions: number; with_findings: number; comm_errors_per_session: number | null; mean_start_min_voltage: number | null; rules: Record<string, number> }
function BeforeAfter({ repairs, titles }: { repairs: Maintenance["records"]; titles: Record<string, string> }) {
  const { vehicle } = useApp();
  const [date, setDate] = useState(repairs[0]?.date ?? "");
  const cmp = useApi<{ before: Side; after: Side; enough_data: boolean; verdict: string }>(date ? `/vehicles/${vehicle.id}/before-after?date=${date}` : null);
  const row = (label: string, f: (s: Side) => string | number | null, d: { before: Side; after: Side }) =>
    <tr key={label}><th scope="row" className="font-normal!">{label}</th><td className="num">{f(d.before) ?? "Not recorded"}</td><td className="num">{f(d.after) ?? "Not recorded"}</td></tr>;
  return <Panel title="Before and after a repair">
    <div className="flex flex-wrap gap-4 items-end mb-4">
      {repairs.length > 0 && <div className="w-80 max-w-full"><Field label="Logged repair"><select value={repairs.some((r) => r.date === date) ? date : ""} onChange={(e) => setDate(e.target.value)}>
        <option value="" disabled>Pick a repair</option>{repairs.map((r) => <option key={r.id} value={r.date}>{r.date}: {r.title}</option>)}</select></Field></div>}
      <div className="w-44"><Field label={repairs.length ? "Or any date" : "Repair date"}><input type="date" value={date} onChange={(e) => setDate(e.target.value)} /></Field></div>
    </div>
    {!date ? <p className="text-dim">Pick a date to compare the sessions before it with the sessions after it. Repairs come from the <a href="#/maintenance">maintenance log</a>.</p>
      : <Load from={cmp}>{(d) => <>
        <Table label="Before and after" head={["", "Before", "After"]}>
          {row("Sessions", (s) => s.sessions, d)}{row("Sessions with findings", (s) => s.with_findings, d)}
          {row("Communication errors per session", (s) => s.comm_errors_per_session, d)}
          {row("Average lowest start voltage (V, OBD pin 16)", (s) => s.mean_start_min_voltage, d)}
          {[...new Set([...Object.keys(d.before.rules), ...Object.keys(d.after.rules)])].map((r) => row(`${titles[r] ?? r}, sessions`, (s) => s.rules[r] ?? 0, d))}
        </Table><div className="mt-3"><Notice tone={d.enough_data ? "plain" : "amber"}>{d.verdict}</Notice></div></>}</Load>}
  </Panel>;
}

interface Answer {
  source: "ai" | "rules"; model: string | null; notice?: string; summary: string; claims: { text: string; evidence_ids: string[] }[];
  unsupported_claims: { text: string; evidence_ids: string[] }[]; uncertainty: string; next_steps: string[]; unsafe_items_removed: number;
}
export function AiMechanic() {
  const { vehicle, settings } = useApp();
  const invs = useApi<Investigation[]>(`/investigations?vehicle_id=${vehicle.id}`);
  const [question, setQuestion] = useState("");
  const [scope, setScope] = useState("");
  const [log, setLog] = useState<{ q: string; a: Answer; n: number }[]>([]);
  const act = useAction();
  const top = useRef<HTMLDivElement>(null);
  useEffect(() => { if (log.length) top.current?.focus(); }, [log.length]);
  const ask = (q: string) => act.run(async () => {
    const a = await api<Answer>("/ai/ask", { body: { question: q, vehicle_id: vehicle.id, ...(scope ? { investigation: scope } : {}) } });
    setLog((l) => [{ q, a, n: l.length }, ...l]);
    setQuestion("");
  });
  return (
    <Page title="AI mechanic" lead="Ask about the recorded data. Answers cite evidence you can open. It cannot talk to the vehicle.">
      <Notice tone={settings.ai_enabled ? "plain" : "amber"}>{settings.ai_enabled
        ? <>The AI is on and uses {settings.ai_base_url}. If it does not answer, the rules answer instead and the reply says so.</>
        : <>The AI is off, so answers here come from the detection rules and playbooks, and do not respond to the wording of your question. You can turn the AI on in <a href="#/settings">Settings</a>.</>}</Notice>
      {!vehicle.sessions && <NoSessions what="something to ask about" />}
      <Panel>
        <form className="flex flex-col gap-4" onSubmit={(e) => { e.preventDefault(); void ask(question); }}>
          <Field label="Your question"><textarea rows={3} maxLength={2000} value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Why does the voltage drop out sometimes?" /></Field>
          <div className="flex flex-wrap items-end gap-4"><div className="w-96 max-w-full"><Field label="About"><select value={scope} onChange={(e) => setScope(e.target.value)}>
            <option value="">All open investigations</option>{invs.data?.map((i) => <option key={i.id} value={i.id}>{i.id}: {i.title}</option>)}</select></Field></div>
            <button className="btn btn-main" disabled={act.busy || question.trim().length < 2}>{act.busy ? "Working" : "Ask"}</button></div>
          <ActionResult {...act} />
        </form>
      </Panel>
      <div ref={top} tabIndex={-1} className="flex flex-col gap-6 outline-none" aria-live="polite">
        {log.map(({ q, a, n }) => <AnswerCard key={n} q={q} a={a} />)}</div>
      {!log.length && vehicle.sessions > 0 && <Empty title="No questions yet">Good questions name a symptom and when it happens, for example "It cranks slowly after sitting overnight".</Empty>}
    </Page>
  );
}

function AnswerCard({ q, a }: { q: string; a: Answer }) {
  return <Panel title={q} aside={a.source === "ai" ? <Tag>Answered by AI: {a.model}</Tag> : <Tag>Answered by rules, not AI</Tag>}>
    <div className="flex flex-col gap-4 max-w-[80ch]">
      {a.notice && <Notice tone="amber">{a.notice}</Notice>}
      <p className="text-[17px]">{a.summary}</p>
      {a.claims.length > 0 && <div><h3 className="mb-1">Backed by evidence</h3><ul className="flex flex-col gap-2">{a.claims.map((c, i) => <li key={i}>{c.text} <EvidenceIds ids={c.evidence_ids} /></li>)}</ul></div>}
      {a.unsupported_claims.length > 0 && <div className="border border-amber border-dashed p-3"><h3 className="mb-1 text-amber">Not supported by the recorded evidence</h3>
        <p className="text-dim text-[14px] mb-2">The AI said this without citing evidence that exists. Treat it as a guess.</p><Bullets items={a.unsupported_claims.map((c) => c.text)} /></div>}
      {a.uncertainty && <div><h3 className="mb-1">What is uncertain</h3><p>{a.uncertainty}</p></div>}
      {a.next_steps.length > 0 && <div><h3 className="mb-1">Next checks</h3><Bullets items={a.next_steps} /></div>}
      {a.unsafe_items_removed > 0 && <p className="text-dim">{plural(a.unsafe_items_removed, "item")} removed because the advice was unsafe.</p>}
    </div></Panel>;
}
