import { useState } from "react";
import { api, useAction, useApi, type Fuel, type FuelFactor, type Guided } from "../api";
import { toKm, useApp, useUnits } from "../context";
import { ActionResult, Badge, Field, Load, Notice, Page, Panel, Table, Tag } from "../ui";

const GAL = 3.785411784;
const money = (n: number | null | undefined) => (n == null ? "" : n.toFixed(2));
const today = () => { const d = new Date(); return new Date(d.getTime() - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
const FACTORS: [keyof Fuel["decomposition"]["factors"], string][] = [["distance", "Distance driven"], ["price", "Price per litre"], ["economy", "Litres per km (economy)"]];

export function FuelLog() {
  const { vehicle, settings } = useApp();
  const { show } = useUnits();
  const imperial = settings.units === "imperial";
  const [a, setA] = useState("");
  const [b, setB] = useState("");
  const q = a && b ? `?a=${a}&b=${b}` : "";
  const fuel = useApi<Fuel>(`/vehicles/${vehicle.id}/fuel${q}`, true);
  const act = useAction();
  const [problem, setProblem] = useState<string>();
  const vol = (l: number) => (imperial ? `${(l / GAL).toFixed(2)} gal` : `${l.toFixed(2)} L`);
  const economy = (e: { l_per_100km: number | null; mpg_us: number | null } | null) =>
    !e || e.l_per_100km === null ? "" : imperial ? `${e.mpg_us} mpg (US)` : `${e.l_per_100km} L/100 km`;

  const submit = (form: HTMLFormElement) => {
    const f = new FormData(form);
    const text = (k: string) => String(f.get(k) ?? "").trim();
    const date = text("date");
    const odo = toKm(Number(text("odometer")), settings.units);
    const volume = Number(text("volume")) * (imperial ? GAL : 1);
    const cost = text("cost");
    const tomorrow = new Date(Date.now() + 86_400_000 + 12 * 3_600_000).toISOString().slice(0, 10);
    // Same limits as the server (docs/FUEL-TRACKING.md); the server still has the last word.
    const bad = !date || date < "1990-01-01" ? "Enter a date from 1990 on."
      : date > tomorrow ? "The date cannot be in the future."
      : !text("odometer") || !(odo >= 0 && odo <= 3_000_000) ? "The odometer must be between 0 and 3,000,000 km."
      : !(volume > 0 && volume <= 150) ? "The amount must be more than 0 and at most 150 litres."
      : cost && !(Number(cost) > 0) ? "The cost must be more than 0, or left empty." : undefined;
    setProblem(bad);
    if (bad) return;
    void act.run(async () => {
      await api("/fillups", { body: { vehicle_id: vehicle.id, date, odometer_km: Math.round(odo * 10) / 10, volume_l: Math.round(volume * 1000) / 1000,
        total_cost: cost ? Number(cost) : null, full_tank: f.get("full") === "on", missed_before: f.get("missed") === "on", fuel_grade: text("grade"), note: text("note") } });
      form.reset();
      fuel.reload();
      return "Fill-up saved.";
    });
  };
  const remove = (id: string) => {
    if (confirm(`Delete fill-up ${id}? This cannot be undone.`)) void act.run(async () => { await api(`/fillups/${id}`, { method: "DELETE" }); fuel.reload(); return "Fill-up deleted."; });
  };

  return (
    <Page title="Fuel log" lead="Fill-ups you enter by hand. Nothing here is read from the truck, and nothing measures fuel economy automatically.">
      <Load from={fuel}>{(d) => {
        const dateOf = (id: string) => d.fills.find((x) => x.id === id)?.date ?? id;
        const months = d.months.map((m) => m.month);
        return <>
          {d.synthetic && <Notice tone="blue"><Badge kind="synthetic" /> <span className="ml-2">Made-up fill-ups for the simulated truck. They say nothing about a real one.</span></Notice>}
          <Notice><strong className="font-semibold">{d.caution}</strong> Stored as {d.units.stored}; money is {d.units.currency}.</Notice>
          {d.data_gaps.length > 0 && <Notice tone="amber"><strong className="font-semibold">Gaps in the data.</strong>
            <ul className="list-disc pl-5">{d.data_gaps.map((g) => <li key={g}>{g}</li>)}</ul></Notice>}

          <Panel title="Add a fill-up">
            <form className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4" noValidate onSubmit={(e) => { e.preventDefault(); submit(e.currentTarget); }}>
              <Field label="Date"><input name="date" type="date" defaultValue={today()} required /></Field>
              <Field label={`Odometer (${imperial ? "mi" : "km"})`}><input name="odometer" type="number" min={0} step="any" required /></Field>
              <Field label={`Amount (${imperial ? "US gallons" : "litres"})`}><input name="volume" type="number" min={0} step="any" required /></Field>
              <Field label="Total cost (optional)"><input name="cost" type="number" min={0} step="0.01" /></Field>
              <Field label="Fuel grade"><input name="grade" maxLength={40} /></Field>
              <div className="sm:col-span-2 lg:col-span-3"><Field label="Note"><input name="note" maxLength={200} /></Field></div>
              <div className="sm:col-span-2 lg:col-span-4 flex flex-col gap-2">
                <label className="flex gap-2.5 items-start"><input type="checkbox" name="full" defaultChecked className="mt-1" /><span>Full tank, filled to the first click of the pump</span></label>
                <label className="flex gap-2.5 items-start"><input type="checkbox" name="missed" className="mt-1" /><span>I missed logging earlier fills (economy restarts here)</span></label>
              </div>
              <div className="sm:col-span-2 lg:col-span-4 flex flex-wrap items-center gap-3"><button className="btn btn-main" disabled={act.busy}>Save fill-up</button>
                {problem && <p role="alert" className="text-red">{problem}</p>}</div>
            </form>
            <div className="mt-3"><ActionResult {...act} /></div>
          </Panel>

          <Panel title="Where the spend went" aside={<span className="flex flex-wrap items-center gap-2">
            <label className="flex items-center gap-1.5">Earlier month <select aria-label="Earlier month" className="w-32!" value={a} onChange={(e) => setA(e.target.value)}><option value="">Auto</option>{months.map((m) => <option key={m}>{m}</option>)}</select></label>
            <label className="flex items-center gap-1.5">Later month <select aria-label="Later month" className="w-32!" value={b} onChange={(e) => setB(e.target.value)}><option value="">Auto</option>{months.map((m) => <option key={m}>{m}</option>)}</select></label></span>}>
            <Decomposition d={d} />
          </Panel>

          <GuidedCheck vehicleId={vehicle.id} />

          <Panel title="Fill-ups" flush><div className="px-4 pb-4">{d.fills.length ? <Table label="Fill-ups" head={["Date", "Odometer", "Amount", "Cost", "Flags", "Economy", ""]}>{[...d.fills].reverse().map((f) => (
            <tr key={f.id}><td className="whitespace-nowrap">{f.date}</td><td className="whitespace-nowrap">{show(f.odometer_km, "km", 0)}</td><td className="whitespace-nowrap">{vol(f.volume_l)}</td>
              <td className="num">{f.total_cost === null ? <span className="font-sans font-normal text-faint">not entered</span> : money(f.total_cost)}</td>
              <td className="flex flex-wrap gap-1">{!f.full_tank && <Tag>PARTIAL</Tag>}{f.missed_before && <Tag tone="amber">EARLIER FILL MISSED</Tag>}{f.economy?.suspect && <Tag tone="amber">SUSPECT</Tag>}</td>
              <td className="whitespace-nowrap">{economy(f.economy) || <span className="text-faint">{f.economy?.reason ?? ""}</span>}</td>
              <td><button className="underline" aria-label={`Delete fill-up ${f.id} from ${f.date}`} onClick={() => remove(f.id)}>Delete</button></td></tr>))}</Table>
            : <p className="text-dim pt-3">No fill-ups logged yet. Economy and spend cannot be worked out until you add some.</p>}</div></Panel>

          <Panel title="Economy between full fill-ups" flush><div className="px-4 pb-4">
            <p className="text-dim mb-2">Summary: {d.summary.intervals_with_value} intervals with a value{d.summary.l_per_100km !== null && <>; overall {imperial ? `${d.summary.mpg_us} mpg (US)` : `${d.summary.l_per_100km} L/100 km`}</>}. A single interval is noisy; look at several.</p>
            {d.intervals.length ? <Table label="Economy intervals" head={["Ending", "Distance", "Fuel", "Economy", "Cost per km", "Note"]}>{d.intervals.map((i) => (
              <tr key={i.fill_id} className={i.suspect ? "text-amber" : ""}><td className="whitespace-nowrap">{dateOf(i.fill_id)}</td><td>{i.distance_km === null ? "" : show(i.distance_km, "km", 0)}</td><td>{i.fuel_l === null ? "" : vol(i.fuel_l)}</td>
                <td className="whitespace-nowrap">{economy(i)}</td><td className="num">{money(i.cost_per_km)}</td>
                <td className="min-w-52">{i.suspect ? <><Tag tone="amber">SUSPECT</Tag> {i.suspect_reason} Kept so a typo stays visible.</> : <span className="text-dim">{i.reason ?? ""}</span>}</td></tr>))}</Table> : <p className="text-dim">None yet.</p>}</div></Panel>

          <Panel title="Monthly spend" flush><div className="px-4 pb-4">{d.months.length ? <Table label="Monthly spend" head={["Month", "Fill-ups", "Spend", "Amount", "Average price per litre", "Distance", "Economy", "Completeness"]}>{d.months.map((m) => (
            <tr key={m.month}><td>{m.month}</td><td className="num">{m.fills}</td><td className="num">{money(m.spend)}</td><td className="whitespace-nowrap">{vol(m.volume_l)}</td><td className="num">{money(m.avg_price_per_l)}</td>
              <td className="whitespace-nowrap">{m.distance_km === null ? <span className="text-faint">{m.distance_note}</span> : show(m.distance_km, "km", 0)}</td><td className="whitespace-nowrap">{economy(m)}</td>
              <td className="min-w-44">{m.incomplete ? <><Tag tone="amber">INCOMPLETE</Tag> <span className="text-dim">{m.incomplete_reasons.join("; ")}</span></> : "Complete"}</td></tr>))}</Table>
            : <p className="text-dim pt-3">No months yet.</p>}</div></Panel>
        </>;
      }}</Load>
    </Page>
  );
}

function Decomposition({ d }: { d: Fuel }) {
  const x = d.decomposition;
  const { A, B } = x.periods;
  return (
    <div className="flex flex-col gap-4" data-testid="decomposition">
      {x.status === "ok" ? <>
        <p>Spend went from <strong className="num">{money(A.spend)}</strong> in {A.month} to <strong className="num">{money(B.spend)}</strong> in {B.month}, a change of <strong className="num">{(x.spend_change ?? 0) > 0 ? "+" : ""}{money(x.spend_change)}</strong>.
          The change is split among three factors that add up exactly. A share is part of the change in spend, not a measure of certainty.</p>
        <Table label="Spend change by factor" head={["Factor", "Before", "After", "Contribution", "Share of the change"]}>{FACTORS.map(([k, label]) => {
          const f = x.factors[k] as FuelFactor;
          const pct = Math.round(f.share * 100);
          return <tr key={k}><td className="min-w-40">{label}{x.dominant === k && <> <Tag>LARGEST</Tag></>}</td><td className="num">{Number(f.before.toPrecision(4))}</td><td className="num">{Number(f.after.toPrecision(4))}</td>
            <td className="num">{f.contribution > 0 ? "+" : ""}{money(f.contribution)}</td>
            <td className="min-w-48"><div className="flex items-center gap-2"><div className="h-3 flex-1 bg-line/50" aria-hidden="true"><div className="h-3 bg-ink" style={{ width: `${Math.min(100, Math.abs(pct))}%` }} /></div><span className="num w-12 text-right">{pct}%</span></div></td></tr>;
        })}</Table></>
        : <Notice tone="amber"><strong className="font-semibold">Unknown - missing:</strong>
          <ul className="list-disc pl-5">{x.missing.map((m) => <li key={m}>{m}</li>)}</ul>
          <span className="text-dim">Nothing is attributed to any factor while data is missing.</span></Notice>}
      <div><h3 className="mb-1">Things to check, with the evidence for each</h3>
        <ul className="flex flex-col gap-2">{x.explanations.map((e) => (
          <li key={e.cause} className="border-t border-line pt-2"><span className="font-medium">{e.cause}</span> <Tag>{e.evidence.toUpperCase()}</Tag><span className="block text-dim">{e.detail}</span></li>))}</ul></div>
      <div role="note" className="border-2 border-amber bg-panel px-4 py-3" data-testid="cannot-tell">
        <h3 className="mb-1">What this cannot tell you</h3>
        <ul className="list-disc pl-5 flex flex-col gap-1">{x.what_this_cannot_tell_you.map((t) => <li key={t}>{t}</li>)}</ul></div>
    </div>
  );
}

/** The fuel playbook read against this truck's records. Possibilities to check, in the playbook's order, never a diagnosis. */
function GuidedCheck({ vehicleId }: { vehicleId: string }) {
  const g = useApi<Guided>(`/vehicles/${vehicleId}/guided/fuel`);
  if (!g.data) return g.error ? <Notice tone="amber">The guided check is not available: {g.error}</Notice> : null;
  const d = g.data;
  return (
    <Panel title={`Guided check: ${d.playbook.title}`} aside={d.synthetic ? <Badge kind="synthetic" /> : undefined}>
      <div className="flex flex-col gap-4" data-testid="guided-check">
        <p className="text-dim">{d.verdict_note} {d.playbook.ranking_note}</p>
        {d.playbook.safety[0] && <Notice tone="amber"><strong className="font-semibold">Safety first. </strong>{d.playbook.safety[0]}</Notice>}
        <div><h3 className="mb-1">Possibilities, not confirmed</h3>
          <ul className="flex flex-col gap-2">{d.playbook.hypotheses.map((h) => (
            <li key={h.id}><details><summary className="font-medium">{h.title}</summary>
              <ul className="list-disc pl-5 mt-1 flex flex-col gap-1">{h.verify.map((v) => <li key={v.text}>{v.text}</li>)}</ul></details></li>))}</ul></div>
        <div><h3 className="mb-1">What is missing</h3>
          <ul className="list-disc pl-5 flex flex-col gap-1">{d.missing_evidence.map((m) => <li key={m}>{m}</li>)}</ul></div>
        <div><h3 className="mb-1">Next checks</h3>
          <ol className="list-decimal pl-5 flex flex-col gap-1">{d.next_checks.map((c) => <li key={c.order}>{c.text}</li>)}</ol></div>
        {d.labels.length > 0 && <ul className="text-dim text-[14px] list-disc pl-5">{d.labels.map((l) => <li key={l}>{l}</li>)}</ul>}
      </div>
    </Panel>
  );
}
