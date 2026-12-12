import { useState } from "react";
import { api, useAction, useApi, type Investigation, type Maintenance, type SessionRow } from "../api";
import { Chart } from "../chart";
import { dateTime, toKm, useApp, useRoute, useUnits, words } from "../context";
import { ActionResult, Bullets, Choice, Empty, Field, Load, Notice, Page, Panel, Table, Tag } from "../ui";
import { sessionName } from "./recordings";

// -- reports
interface Report {
  title: string; generated_at: string; version: string; synthetic: boolean; disclaimer: string;
  sections: ({ heading: string } & ({ kind: "text"; content: string } | { kind: "list"; content: string[] } | { kind: "table"; content: (string | number)[][] }))[];
}
type Kind = "vehicle" | "investigation" | "session";

export function Reports() {
  const { vehicle } = useApp();
  const { query } = useRoute();
  const invs = useApi<Investigation[]>(`/investigations?vehicle_id=${vehicle.id}`);
  const sessions = useApi<SessionRow[]>(`/sessions?vehicle_id=${vehicle.id}&limit=500`);
  const [kind, setKind] = useState<Kind>(query.get("session") ? "session" : "vehicle");
  const [picked, setPicked] = useState<Record<string, string>>({ session: query.get("session") ?? "" });
  const ids = kind === "investigation" ? invs.data?.map((i) => i.id) : sessions.data?.map((s) => s.id);
  const id = kind === "vehicle" ? "" : picked[kind] || ids?.[0] || "";
  const path = `/report?vehicle_id=${vehicle.id}${id ? `&${kind}=${id}` : ""}&fmt=`;
  const ok = kind === "vehicle" || Boolean(id);
  const report = useApi<Report>(ok ? `${path}json` : null);
  const name = id || vehicle.id;
  return (
    <Page title="Reports" lead="A plain summary to print or hand to a mechanic. It keeps the evidence, the limits and the synthetic label.">
      <div className="flex flex-wrap items-end gap-4">
        <Choice label="Report type" value={kind} onChange={setKind} options={[["vehicle", "Whole vehicle"], ["investigation", "Investigation"], ["session", "Session"]]} />
        {kind !== "vehicle" && ids?.length ? <div className="w-96 max-w-full"><Field label={words(kind)}><select value={id} onChange={(e) => setPicked({ ...picked, [kind]: e.target.value })}>
          {kind === "investigation" ? invs.data!.map((i) => <option key={i.id} value={i.id}>{i.id}: {i.title}</option>) : sessions.data!.map((s) => <option key={s.id} value={s.id}>{sessionName(s)}</option>)}</select></Field></div> : null}
        {ok && <div className="flex flex-wrap gap-2"><a className="btn btn-main" href={`/api${path}html`} target="_blank" rel="noreferrer">Open printable report</a>
          <a className="btn" href={`/api${path}md`} download={`${name}.md`}>Markdown</a><a className="btn" href={`/api${path}json`} download={`${name}.json`}>JSON</a></div>}
      </div>
      {!ok ? (ids && <Empty title={`No ${kind} to report on`}>Record a session first, or choose the whole vehicle report.</Empty>) : <Load from={report}>{(r) => (
        <article className="bg-panel px-5 sm:px-8 py-7 flex flex-col gap-6 max-w-5xl" aria-label="Report preview">
          <header><h2 className="text-[22px]">{r.title}</h2><p className="text-dim">Generated {dateTime(r.generated_at)} by RangerDanger {r.version}</p></header>
          {r.synthetic && <Notice tone="blue">Synthetic data from the simulator. It does not describe a real vehicle.</Notice>}
          <p className="text-dim max-w-[75ch]">{r.disclaimer}</p>
          {r.sections.map((s) => <section key={s.heading}><h3 className="mb-1.5">{s.heading}</h3>
            {s.kind === "text" ? <p className="max-w-[75ch]">{s.content}</p> : s.kind === "list" ? <Bullets items={s.content} none="None." />
              : s.content.length < 2 ? <p className="text-dim">{s.content[0]?.length === 1 ? s.content[0][0] : "None."}</p>
                : <Table label={s.heading} head={s.content[0]!}>{s.content.slice(1).map((row, i) => <tr key={i}>{row.map((c, j) => <td key={j}>{c}</td>)}</tr>)}</Table>}</section>)}
        </article>)}</Load>}
    </Page>
  );
}

// -- maintenance
const today = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
/** Reads a form into an object without the blank fields. */
function values(form: HTMLFormElement): Record<string, string> {
  return Object.fromEntries([...new FormData(form)].map(([k, v]) => [k, String(v).trim()]).filter(([, v]) => v));
}

export function MaintenanceLog() {
  const { vehicle, reloadVehicles } = useApp();
  const { show, unit, sys } = useUnits();
  const log = useApi<Maintenance>(`/vehicles/${vehicle.id}/maintenance`, true);
  const act = useAction();
  const save = (form: HTMLFormElement, done: string, send: (f: Record<string, string>) => Promise<unknown>) => act.run(async () => {
    await send(values(form));
    form.reset();
    log.reload();
    reloadVehicles();
    return done;
  });
  const remove = (table: string, id: string, title: string) => {
    if (confirm(`Delete "${title}"? This cannot be undone.`)) void act.run(async () => { await api(`/${table}/${id}`, { method: "DELETE" }); log.reload(); return "Deleted."; });
  };
  const km = (v: string | undefined) => (v === undefined ? undefined : Math.round(toKm(Number(v), sys) * 10) / 10);
  const dist = unit("km");
  const STATE = { ok: <Tag tone="green">Not due</Tag>, soon: <Tag tone="amber">Due soon</Tag>, overdue: <Tag tone="red">Overdue</Tag>, unknown: <Tag>Unknown</Tag> };
  return (
    <Page title="Maintenance" lead="Repairs, services and reminders you enter. Repairs also appear in ghost hunter and investigation timelines.">
      <ActionResult {...act} />
      <Load from={log}>{(m) => <>
        <Panel title="Odometer"><form className="flex flex-wrap items-end gap-4" onSubmit={(e) => { e.preventDefault(); void save(e.currentTarget, "Odometer saved.", (f) => api(`/vehicles/${vehicle.id}`, { method: "PATCH", body: { odometer_km: km(f.odometer) } })); }}>
          <p className="num text-[28px] leading-none pb-1">{m.odometer_km === null ? <span className="font-sans font-normal text-[16px] text-dim">Not entered. OBD does not report it on this truck.</span> : show(m.odometer_km, "km")}</p>
          <div className="w-40"><Field label={`New reading (${dist})`}><input name="odometer" type="number" min={0} step="any" required /></Field></div><button className="btn">Save odometer</button></form></Panel>

        <Panel title="Reminders">{m.reminders.length ? <Table label="Reminders" head={["Item", "State", "Due", "Interval", "Source", ""]}>{m.reminders.map((r) => (
          <tr key={r.id}><td className="min-w-40">{r.title}</td><td>{STATE[r.status]}</td><td className="min-w-40">{sys === "imperial" ? r.due.replace(/(-?\d+) km/, (_, n: string) => show(Number(n), "km")) : r.due}</td>
            <td>{[r.interval_km && show(r.interval_km, "km"), r.interval_days && `${r.interval_days} days`].filter(Boolean).join(" or ")}</td><td className="text-dim">{r.source ?? "Not given"}</td>
            <td><button className="underline" onClick={() => remove("reminders", r.id, r.title)} aria-label={`Delete reminder ${r.title}`}>Delete</button></td></tr>))}</Table>
          : <p className="text-dim">No reminders. Take intervals from the owner's manual for your engine.</p>}
          <details className="mt-4"><summary className="font-medium">Add a reminder</summary>
            <form className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 mt-3" onSubmit={(e) => { e.preventDefault(); void save(e.currentTarget, "Reminder added.", (f) => api("/reminders", { body: {
              vehicle_id: vehicle.id, title: f.title, interval_km: km(f.every), interval_days: f.days && Number(f.days), last_km: km(f.last_km), last_date: f.last_date, source: f.source } })); }}>
              <Field label="Item"><input name="title" required maxLength={200} /></Field><Field label={`Every (${dist})`}><input name="every" type="number" min={1} step="any" /></Field><Field label="Every (days)"><input name="days" type="number" min={1} /></Field>
              <Field label={`Last done at (${dist})`}><input name="last_km" type="number" min={0} step="any" /></Field><Field label="Last done on"><input name="last_date" type="date" /></Field>
              <Field label="Where the interval comes from"><input name="source" maxLength={300} /></Field>
              <div className="sm:col-span-2 lg:col-span-3"><button className="btn btn-main" disabled={act.busy}>Add reminder</button></div></form></details></Panel>

        <Panel title="Service log">{m.records.length ? <Table label="Service log" head={["Date", "Kind", "What", `Odometer`, "Cost", "Receipt", ""]}>{m.records.map((r) => (
          <tr key={r.id}><td className="whitespace-nowrap">{r.date}</td><td>{words(r.kind)}</td><td className="min-w-56">{r.title}{r.notes && <span className="block text-dim">{r.notes}</span>}
            {r.investigation && <a className="num" href={`#/investigations/${r.investigation}`}>{r.investigation}</a>}</td><td className="whitespace-nowrap">{r.odometer_km === null ? "" : show(r.odometer_km, "km")}</td>
            <td className="num">{r.cost === null ? "" : r.cost.toFixed(2)}</td><td>{r.receipt_ref}</td><td><button className="underline" onClick={() => remove("maintenance", r.id, r.title)} aria-label={`Delete entry ${r.title}`}>Delete</button></td></tr>))}</Table>
          : <p className="text-dim">No entries yet.</p>}
          <details className="mt-4" open={!m.records.length}><summary className="font-medium">Add an entry</summary>
            <form className="grid sm:grid-cols-2 lg:grid-cols-3 gap-4 mt-3" onSubmit={(e) => { e.preventDefault(); void save(e.currentTarget, "Entry added.", (f) => api("/maintenance", { body: {
              vehicle_id: vehicle.id, date: f.date, kind: f.kind, title: f.title, odometer_km: km(f.odometer), cost: f.cost && Number(f.cost), receipt_ref: f.receipt, notes: f.notes } })); }}>
              <Field label="What was done"><input name="title" required maxLength={200} /></Field><Field label="Kind"><select name="kind"><option value="repair">Repair</option><option value="service">Service</option><option value="inspection">Inspection</option><option value="note">Note</option></select></Field>
              <Field label="Date"><input name="date" type="date" defaultValue={today()} required /></Field><Field label={`Odometer (${dist})`}><input name="odometer" type="number" min={0} step="any" /></Field>
              <Field label="Cost"><input name="cost" type="number" min={0} step="0.01" /></Field><Field label="Receipt reference"><input name="receipt" maxLength={200} /></Field>
              <div className="sm:col-span-2 lg:col-span-3"><Field label="Notes"><textarea name="notes" rows={2} maxLength={4000} /></Field></div>
              <div><button className="btn btn-main" disabled={act.busy}>Add entry</button></div></form></details></Panel>
        <Trends repairs={m.records.filter((r) => r.kind === "repair")} /></>}</Load>
    </Page>
  );
}

const TREND_ORDER = ["adapter_voltage", "coolant_temp", "trim_total_1", "trim_total_2", "maf", "rpm"];
function Trends({ repairs }: { repairs: Maintenance["records"] }) {
  const { vehicle } = useApp();
  const trends = useApi<{ note: string; signals: Record<string, { label: string; unit: string; points: { session: string; at: string; value: number }[] }> }>(`/vehicles/${vehicle.id}/trends`, true);
  return <Panel title={<>Trends <span className="ml-2 align-middle"><Tag>Experimental</Tag></span></>}><Load from={trends}>{(d) => {
    const keys = TREND_ORDER.filter((k) => (d.signals[k]?.points.length ?? 0) > 1);
    return <><p className="text-dim mb-4">{d.note}</p>{keys.length ? <div className="grid gap-x-6 gap-y-5 md:grid-cols-2">{keys.map((k) => {
      const s = d.signals[k]!;
      return <Chart key={k} title={s.label} unit={s.unit} dates lines={[{ label: s.label, t: s.points.map((p) => Date.parse(p.at) / 1000), v: s.points.map((p) => p.value), dots: true }]}
        marks={repairs.map((r) => ({ t: Date.parse(`${r.date}T12:00`) / 1000, label: r.title }))} />;
    })}</div> : <p className="text-dim">Needs at least two sessions with a warm idle.</p>}{keys.length > 0 && repairs.length > 0 && <p className="text-faint text-[13px] mt-3">Dashed lines mark logged repairs.</p>}</>;
  }}</Load></Panel>;
}
