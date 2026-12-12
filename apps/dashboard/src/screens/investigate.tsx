import { useState, type ReactNode } from "react";
import { api, useAction, useApi, type Clue, type Detection, type DetectionDetail, type Evidence, type Investigation, type InvestigationDetail, type InvStatus, type Rule } from "../api";
import { clock, dateTime, percent, plural, useApp, useRecordVehicle, useRoute, words } from "../context";
import { ActionResult, Bullets, Choice, DetectionTable, Empty, EvidenceIds, Facts, Field, Load, NoSessions, Notice, Page, Panel, SessionLink, Sev, Table, Tag, When } from "../ui";
import { InvestigationRows } from "./monitor";

const STATUSES: [InvStatus, string][] = [["open", "Open"], ["monitoring", "Monitoring"], ["resolved", "Resolved"], ["dismissed", "Dismissed"]];

export function Investigations() {
  const { id } = useRoute();
  return id ? <Detail key={id} id={id} /> : <InvestigationList />;
}

function InvestigationList() {
  const { vehicle } = useApp();
  const list = useApi<Investigation[]>(`/investigations?vehicle_id=${vehicle.id}`, true);
  const [status, setStatus] = useState<InvStatus | "all">("all");
  return (
    <Page title="Investigations" lead="Related findings are grouped into one case with evidence, ranked hypotheses and next checks.">
      <Load from={list}>{(rows) => {
        if (!rows.length && !vehicle.sessions) return <NoSessions what="investigations" />;
        if (!rows.length) return <Empty title="No investigations" action={<a className="btn" href="#/detections">See all detections</a>}>
          An investigation opens when a rule of medium severity or higher fires. None has on the recorded data. That is not proof of good health.</Empty>;
        const shown = rows.filter((r) => status === "all" || r.status === status);
        return <>
          <Choice label="Status" value={status} onChange={setStatus} options={[["all", `All ${rows.length}`] as const,
            ...STATUSES.map(([s, t]) => [s, `${t} ${rows.filter((r) => r.status === s).length}`] as const)]} />
          <Panel flush>{shown.length ? <InvestigationRows rows={shown} /> : <p className="p-4 text-dim">None with this status.</p>}</Panel></>;
      }}</Load>
    </Page>
  );
}

function Detail({ id }: { id: string }) {
  const inv = useApi<InvestigationDetail>(`/investigations/${id}`, true);
  useRecordVehicle(inv.data?.vehicle_id);
  return <Load from={inv}>{(i) => <Case i={i} reload={inv.reload} />}</Load>;
}

function Case({ i, reload }: { i: InvestigationDetail; reload: () => void }) {
  const { settings } = useApp();
  const act = useAction();
  const [resolving, setResolving] = useState(false);
  const setStatus = (status: InvStatus) => act.run(async () => {
    await api(`/investigations/${i.id}/status`, { body: { status } });
    reload();
    return `Status changed to ${status}.`;
  });
  const report = `/api/report?vehicle_id=${i.vehicle_id}&investigation=${i.id}&fmt=`;
  const against = i.evidence.filter((e) => e.stance === "contradicts");
  const support = i.evidence.filter((e) => e.stance !== "contradicts");
  return (
    <Page title={i.title} lead={<span className="flex flex-wrap gap-x-5 gap-y-1 items-center">
      <a href="#/investigations">All investigations</a><span className="num">{i.id}</span><Sev level={i.severity} /><span>{words(i.status)}</span>
      <span>Seen {plural(i.occurrences, "time")} in {plural(i.sessions.length, "session")}</span>
      <span>{i.clean_sessions_since ? `${plural(i.clean_sessions_since, "session")} recorded since it was last seen` : "Seen in the newest session"}</span></span>}
      actions={<>
        {i.status !== "monitoring" && <button className="btn" disabled={act.busy} onClick={() => setStatus("monitoring")}>Monitor</button>}
        {i.status === "open" && <button className="btn" disabled={act.busy} onClick={() => setStatus("dismissed")}>Dismiss</button>}
        {i.status !== "open" && <button className="btn" disabled={act.busy} onClick={() => setStatus("open")}>Reopen</button>}
        {i.status !== "resolved" && <button className="btn btn-main" aria-expanded={resolving} onClick={() => setResolving(!resolving)}>Resolve</button>}
      </>}>
      <ActionResult {...act} />
      {resolving && <ResolveForm id={i.id} done={() => { setResolving(false); reload(); }} />}
      {i.resolution?.confirmed_cause ? <Panel title={i.status === "resolved" ? "Confirmed resolution" : "Earlier resolution, since reopened"}><Facts rows={[
        ["Confirmed cause", i.resolution.confirmed_cause], ["Repair", i.resolution.repair ?? "Not recorded"],
        ["Outcome", i.resolution.outcome ?? "Not recorded"], ["Recorded", dateTime(i.resolution.recorded_at)]]} /></Panel>
        : <Notice>No cause has been confirmed. Everything below is measured evidence and ranked possibilities.</Notice>}
      {i.safety?.length ? <Notice tone="amber"><strong className="font-semibold">Before you check anything</strong><Bullets items={i.safety} /></Notice> : null}

      <div className="grid gap-6 xl:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)] items-start">
        <div className="flex flex-col gap-6 min-w-0">
          <Panel title="Ranked hypotheses" aside="Rank score, 0 to 1. Not a probability.">
            {i.hypotheses?.length ? <ol className="flex flex-col">{i.hypotheses.map((h) => (
              <li key={h.id} className="grid grid-cols-[4.6rem_minmax(0,1fr)] gap-x-3 py-4 border-t border-line first:border-t-0 first:pt-1">
                <div><span className="num text-[24px] leading-none">{h.score.toFixed(2)}</span><span className="block text-faint text-[13px]">rank score</span></div>
                <div className="min-w-0"><h3 className="text-[16px]">{h.title}</h3>
                  <Clues title="For" clues={h.supporting} known={i.evidence} none="Nothing measured supports this yet." />
                  <Clues title="Against" clues={h.contradicting} known={i.evidence} none="Nothing measured speaks against it." />
                </div></li>))}</ol> : <p className="text-dim">No playbook covers this kind of finding, so there are no ranked hypotheses.</p>}
          </Panel>
          <Panel title="Evidence" aside={settings.units === "imperial" ? "Recorded statements use metric units" : plural(i.evidence.length, "observation")}>
            <EvidenceList title="Supports the finding or a hypothesis" rows={support} />
            {against.length > 0 && <EvidenceList title="Speaks against a hypothesis" rows={against} />}
          </Panel>
        </div>
        <div className="flex flex-col gap-6 min-w-0">
          <Panel title="Next checks">{i.next_steps?.length
            ? <ol className="list-decimal pl-5 flex flex-col gap-2 marker:text-faint">{i.next_steps.map((s) => <li key={s}>{s}</li>)}</ol>
            : <p className="text-dim">None listed.</p>}</Panel>
          <Panel title="What is missing">
            <Bullets items={i.missing_evidence} none="Every signal the playbook asks for was available." />
            {i.cannot_show?.length ? <><h3 className="mt-4 mb-1">This data cannot show</h3><Bullets items={i.cannot_show} /></> : null}
          </Panel>
          {i.related_codes?.length ? <Panel title="Codes in the same sessions"><p className="num text-[17px]">{i.related_codes.join(", ")}</p></Panel> : null}
          <Panel title="Timeline"><ol className="flex flex-col border-l border-edge ml-1">{i.timeline.map((x, n) => (
            <li key={n} className="relative pl-4 pb-3.5 last:pb-0"><i aria-hidden="true" className={`absolute -left-[4.5px] top-2 size-2 ${
              x.kind === "detection" ? "bg-ink" : x.kind === "maintenance" ? "bg-ground border-2 border-ink" : "bg-edge rounded-full"}`} />
              <span className="text-dim text-[14px] block">{x.kind === "maintenance" ? new Date(x.at).toLocaleDateString(undefined, { month: "short", day: "numeric" }) : dateTime(x.at)}</span>
              {x.kind === "maintenance" ? <a href="#/maintenance">{x.text}</a> : x.kind === "detection" ? <a href={`#/detections/${x.ref}`}>{x.text}</a>
                : <>{x.text} <SessionLink id={x.ref} /></>}</li>))}</ol></Panel>
          <Panel title="Report"><p className="text-dim mb-3">Includes the evidence, hypotheses and limits on this page.</p>
            <div className="flex flex-wrap gap-2"><a className="btn" href={`${report}html`} target="_blank" rel="noreferrer">Open printable report</a>
              <a className="btn" href={`${report}md`} download={`${i.id}.md`}>Markdown</a><a className="btn" href={`${report}json`} download={`${i.id}.json`}>JSON</a></div></Panel>
        </div>
      </div>
    </Page>
  );
}

function Clues({ title, clues, known, none }: { title: string; clues: Clue[]; known: Evidence[]; none: string }) {
  return <div className="mt-2 grid grid-cols-[4rem_minmax(0,1fr)] gap-x-2 text-[14px]"><span className="text-dim">{title}</span>
    {clues.length ? <ul className="flex flex-col gap-1">{clues.map((c) => <li key={c.because}>{c.because} <EvidenceIds ids={c.evidence} known={known} /></li>)}</ul>
      : <span className="text-faint">{none}</span>}</div>;
}

function EvidenceList({ title, rows }: { title: string; rows: Evidence[] }) {
  const [all, setAll] = useState(false);
  return <div className="mb-3"><h3 className="text-[14px] text-dim font-medium mb-1">{title}</h3>
    <Table label={title} head={["Evidence", "Session", "Time", "Observation"]}>{(all ? rows : rows.slice(0, 10)).map((e) => (
      <tr key={e.id}><td><EvidenceIds ids={[e.id]} known={rows} /></td><td><SessionLink id={e.session} t={e.t0} /></td>
        <td className="num whitespace-nowrap">{e.t0 === null ? "" : clock(e.t0)}</td><td className="min-w-64">{e.statement}</td></tr>))}</Table>
    {rows.length > 10 && <button className="btn btn-quiet underline mt-1" onClick={() => setAll(!all)}>{all ? "Show fewer" : `Show all ${rows.length}`}</button>}</div>;
}

function ResolveForm({ id, done }: { id: string; done: () => void }) {
  const act = useAction();
  const [f, setF] = useState({ confirmed_cause: "", repair: "", outcome: "", date: "" });
  const bind = (k: keyof typeof f) => ({ value: f[k], onChange: (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value }) });
  return <Panel title="Resolve this investigation">
    <form className="grid sm:grid-cols-2 gap-4" onSubmit={(e) => { e.preventDefault(); void act.run(async () => {
      await api(`/investigations/${id}/status`, { body: { status: "resolved", ...Object.fromEntries(Object.entries(f).filter(([, v]) => v.trim())) } }); done(); }); }}>
      <Field label="Confirmed cause (required)" hint="What you or a mechanic actually found, not the top hypothesis."><input required maxLength={500} {...bind("confirmed_cause")} /></Field>
      <Field label="Repair done" hint="Also added to the maintenance log."><input maxLength={200} {...bind("repair")} /></Field>
      <Field label="Outcome"><textarea rows={2} maxLength={1000} {...bind("outcome")} /></Field>
      <Field label="Repair date"><input type="date" {...bind("date")} /></Field>
      <div className="sm:col-span-2 flex flex-col gap-3 items-start"><button className="btn btn-main" disabled={act.busy || !f.confirmed_cause.trim()}>Save resolution</button><ActionResult {...act} /></div>
    </form></Panel>;
}

// -- detections
export function Detections() {
  const { id } = useRoute();
  return id ? <DetectionPage key={id} id={id} /> : <DetectionList />;
}

function DetectionList() {
  const { vehicle } = useApp();
  const list = useApi<Detection[]>(`/detections?vehicle_id=${vehicle.id}&limit=1000`, true);
  const [f, setF] = useState({ status: "", severity: "", category: "", text: "" });
  const pick = (k: keyof typeof f, label: string, values: string[]) => (
    <Field label={label}><select value={f[k]} onChange={(e) => setF({ ...f, [k]: e.target.value })}>
      <option value="">Any</option>{values.map((v) => <option key={v} value={v}>{words(v)}</option>)}</select></Field>);
  return (
    <Page title="Detections" lead="Every time a rule fired on recorded data. Severity says how much it matters if true.">
      <Load from={list}>{(rows) => {
        if (!rows.length) return vehicle.sessions ? <Empty title="No detections">No rule has fired on the recorded data. Rules only see what was measured.</Empty> : <NoSessions what="detections" />;
        const shown = rows.filter((d) => (!f.status || d.status === f.status) && (!f.severity || d.severity === f.severity)
          && (!f.category || d.category === f.category) && `${d.title} ${d.rule_id} ${d.session}`.toLowerCase().includes(f.text.toLowerCase()));
        return <>
          <div className="grid gap-3 grid-cols-2 md:grid-cols-4">
            <Field label="Search"><input type="search" value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} /></Field>
            {pick("severity", "Severity", ["critical", "high", "medium", "low", "info"])}
            {pick("category", "Category", [...new Set(rows.map((d) => d.category))].sort())}
            {pick("status", "Status", ["open", "acknowledged", "false_positive"])}
          </div>
          <Panel title={plural(shown.length, "detection")}>{shown.length ? <DetectionTable rows={shown} /> : <p className="text-dim">Nothing matches these filters.</p>}</Panel></>;
      }}</Load>
    </Page>
  );
}

const PREDICATE_KEYS = ["signal", "dtc", "event", "monitors_incomplete_ge", "recurrence"];
const AGG: Record<string, string> = { mean: "average", min: "lowest", max: "highest", std: "variation (std)", range: "spread", rate: "rate of change of", count: "count of", crossings: "crossings of", age: "age of" };
const OPS: Record<string, string> = { ">=": "≥", "<=": "≤", "==": "=", "!=": "≠" };
const opText = (op: string) => OPS[op] ?? op;
/** Reads a rule condition aloud. */
export function Condition({ p }: { p: Record<string, unknown> }): ReactNode {
  const { signals } = useApp();
  for (const [k, word] of [["all", "All of these"], ["any", "Any of these"]] as const)
    if (Array.isArray(p[k])) return <div>{word}<ul className="list-disc pl-5 marker:text-edge">{(p[k] as Record<string, unknown>[]).map((c, i) => <li key={i}><Condition p={c} /></li>)}</ul></div>;
  const kind = PREDICATE_KEYS.find((k) => p[k] != null);
  const win = p.window_s ? ` over ${String(p.window_s)} s` : "";
  if (kind === "signal") {
    const s = signals[p.signal as string];
    const agg = (p.agg as string | undefined) ?? "last";
    const than = p.than as { signal: string; times?: number; plus?: number } | undefined;
    const base = p.baseline as { min_delta: number } | undefined;
    const unit = agg === "count" || agg === "crossings" ? "times" : agg === "age" ? "s" : agg === "rate" ? `${s?.unit} per s` : s?.unit ?? "";
    const target = than ? `${than.times && than.times !== 1 ? `${than.times} × ` : ""}${signals[than.signal]?.label}${than.plus ? ` ${than.plus > 0 ? "+" : "-"} ${Math.abs(than.plus)}` : ""}`
      : base ? `this truck's own warm idle history by ${base.min_delta} ${s?.unit} or more` : `${String(p.value)} ${unit}`;
    const where = ((p.where ?? []) as { signal: string; op: string; value: number }[]).map((w) => `${signals[w.signal]?.label} ${opText(w.op)} ${w.value}`).join(" and ");
    return <>{agg === "last" ? "" : `${words(AGG[agg] ?? agg)} `}{agg === "last" ? s?.label : s?.label.replace(/^[A-Z](?=[a-z])/, (c) => c.toLowerCase())}{p.level != null ? ` through ${String(p.level)}` : ""}{win} {p.op ? opText(p.op as string) : "differs from"} {target}{where && `, while ${where}`}</>;
  }
  if (kind === "dtc") return <>{p.new ? "New trouble code" : "Trouble code"} matching <code className="num break-all">{p.dtc as string}</code>{p.state && p.state !== "any" ? ` (${String(p.state)})` : ""}</>;
  if (kind === "event") return <>Event "{words(p.event as string)}" at least {String(p.count_ge ?? 1)} times{win}</>;
  if (kind === "monitors_incomplete_ge") return <>At least {String(p.monitors_incomplete_ge)} emissions monitors not finished</>;
  if (kind === "recurrence") {
    const r = p.recurrence as { rule: string; sessions_ge?: number; last_sessions?: number };
    return <>Rule {r.rule} fired in {r.sessions_ge ?? 2} of the last {r.last_sessions ?? 10} sessions</>;
  }
  return null;
}

function DetectionPage({ id }: { id: string }) {
  const det = useApi<DetectionDetail>(`/detections/${id}`, true);
  const session = useApi<{ started_at: string }>(det.data ? `/sessions/${det.data.session}` : null);
  useRecordVehicle(det.data?.vehicle_id);
  const act = useAction();
  const mark = (status: string, text: string) => act.run(async () => {
    await api(`/detections/${id}/status?status=${status}`, { method: "POST" });
    det.reload();
    return text;
  });
  return <Load from={det}>{(d) => (
    <Page title={d.title} lead={<span className="flex flex-wrap gap-x-5 gap-y-1 items-center"><a href="#/detections">All detections</a><span className="num">{d.id}</span>
      <Sev level={d.severity} /><span>Rule confidence {percent(d.confidence)}</span><span>{words(d.status)}</span></span>}
      actions={<>
        {d.status !== "acknowledged" && <button className="btn" disabled={act.busy} onClick={() => mark("acknowledged", "Acknowledged.")}>Acknowledge</button>}
        {d.status !== "false_positive" && <button className="btn" disabled={act.busy} onClick={() => mark("false_positive", "Marked as a false positive. The evidence is kept.")}>Mark false positive</button>}
        {d.status !== "open" && <button className="btn" disabled={act.busy} onClick={() => mark("open", "Reopened.")}>Reopen</button>}
        {d.investigation && <a className="btn btn-main" href={`#/investigations/${d.investigation}`}>Open investigation</a>}</>}>
      <ActionResult {...act} />
      <div className="grid gap-6 xl:grid-cols-2 items-start">
        <Panel title="What was measured">
          <Facts rows={[["Session", <SessionLink id={d.session} t={d.t_first - 10} />], ["First seen", <When at={session.data?.started_at} t={d.t_first} />],
            ["Last seen", `${clock(d.t_last)} into the session`], ["Repeats", plural(d.count, "time")]]} />
          <div className="mt-4"><Table label="Evidence" head={["Evidence", "Time", "Observation"]}>{d.evidence.map((e) => (
            <tr key={e.id}><td><EvidenceIds ids={[e.id]} known={d.evidence} /></td><td className="num">{e.t0 === null ? "" : clock(e.t0)}</td><td className="min-w-56">{e.statement}</td></tr>))}</Table></div>
        </Panel>
        {d.rule ? <RuleCard rule={d.rule} /> : <Panel title="Rule"><p>The rule {d.rule_id} is no longer installed.</p></Panel>}
      </div>
    </Page>)}</Load>;
}

export function RuleCard({ rule }: { rule: Rule }) {
  const sources = useApi<Record<string, { title: string; url?: string }>>("/rule-sources");
  const part = (title: string, body: ReactNode) => <div><h3 className="mb-1">{title}</h3>{body}</div>;
  return <Panel title={rule.title} aside={<span className="num">{rule.id}</span>}>
    <div className="flex flex-col gap-4 [&_p]:max-w-[70ch]">
      <p>{rule.description}</p>
      <div className="flex flex-wrap gap-x-4 gap-y-2 items-center"><Sev level={rule.severity} /><Tag>{words(rule.category)}</Tag><span className="text-dim">Rule confidence {percent(rule.confidence)}</span></div>
      {part("Fires when", <Condition p={rule.condition} />)}
      {part("Where the limit comes from", <p>{rule.threshold_basis}</p>)}
      {part("Other explanations", <Bullets items={rule.false_positives} />)}
      {part("Applies to", <p>{rule.applicability}{rule.engines?.length ? ` Engines: ${rule.engines.join(", ")}.` : ""}</p>)}
      {part("Sources", <ul className="flex flex-col gap-1">{rule.references.map((r) => {
        const s = sources.data?.[r];
        return <li key={r}>{s?.url ? <a href={s.url} target="_blank" rel="noreferrer">{s.title}</a> : s?.title ?? r}</li>;
      })}</ul>)}
    </div></Panel>;
}
