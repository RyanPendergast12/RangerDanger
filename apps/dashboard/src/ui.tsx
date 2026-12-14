import { useEffect, useRef, useState, type ReactNode } from "react";
import { api, useApi, type Detection, type Evidence, type Loaded, type Severity, type Support } from "./api";
import { Chart } from "./chart";
import { clock, dateTime, useApp, words } from "./context";
import { useLive } from "./live";

export const cx = (...c: (string | false | undefined)[]) => c.filter(Boolean).join(" ");

export function Page({ title, lead, actions, children }: { title: string; lead?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  useEffect(() => { document.title = `${title} | RangerDanger`; }, [title]);
  return (
    <div className="flex flex-col gap-6">
      <header className="flex flex-wrap items-end justify-between gap-x-6 gap-y-3">
        <div className="min-w-0">
          <h1 tabIndex={-1} id="page-title" className="outline-none">{title}</h1>
          {lead && <p className="text-dim max-w-[72ch] mt-1">{lead}</p>}
        </div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </header>
      {children}
    </div>
  );
}

export function Panel({ title, aside, children, className, flush }: {
  title?: ReactNode; aside?: ReactNode; children: ReactNode; className?: string; flush?: boolean;
}) {
  return (
    <section className={cx("bg-panel min-w-0", className)}>
      {title && (
        <div className="flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1 px-4 pt-3.5 pb-2.5">
          <h2>{title}</h2>
          {aside && <div className="text-dim text-[14px]">{aside}</div>}
        </div>
      )}
      <div className={cx(flush ? "" : "px-4 pb-4", !title && !flush && "pt-4")}>{children}</div>
    </section>
  );
}

export function Empty({ title, children, action }: { title: string; children?: ReactNode; action?: ReactNode }) {
  return (
    <div className="border border-line border-dashed rounded-sm px-5 py-6 max-w-[70ch]">
      <p className="font-semibold text-[17px]">{title}</p>
      {children && <div className="text-dim mt-1">{children}</div>}
      {action && <div className="mt-4 flex flex-wrap gap-2">{action}</div>}
    </div>
  );
}

/** Empty state for a vehicle that has never been recorded. Null when there is data. */
export function NoSessions({ what }: { what: string }) {
  const { vehicle } = useApp();
  return vehicle.synthetic ? (
    <Empty title="The simulator has not run yet" action={<a className="btn btn-main" href="#/simulator">Open the simulator</a>}>
      Run a scenario or create two weeks of sample history, and {what} will show up here.
    </Empty>
  ) : (
    <Empty title="Nothing has been recorded from this truck yet" action={<>
      <a className="btn btn-main" href="#/hardware">Connect the adapter</a>
      <a className="btn" href="#/simulator">Try the simulator instead</a></>}>
      Plug an ELM327-compatible adapter into the OBD port with the truck parked, then connect it to see {what}.
      Until then the condition of the truck is unknown, not good.
    </Empty>
  );
}

const TONES = { red: "border-red", amber: "border-amber", blue: "border-blue", green: "border-green", plain: "border-edge" };
export function Notice({ tone = "plain", children }: { tone?: keyof typeof TONES; children: ReactNode }) {
  return <div role={tone === "red" ? "alert" : "note"} className={cx("border-l-3 bg-panel px-4 py-2.5 text-[14px]", TONES[tone])}>{children}</div>;
}
export function ActionResult({ error, done }: { error?: string; done?: string }) {
  if (error) return <Notice tone="red">{error}</Notice>;
  return done ? <div role="status"><Notice>{done}</Notice></div> : null;
}

export function Load<T>({ from, children }: { from: Loaded<T>; children: (data: T) => ReactNode }) {
  if (from.data !== undefined) return <>{children(from.data)}</>;
  if (from.error) return <Notice tone="red">{from.error} <button className="underline" onClick={from.reload}>Try again</button></Notice>;
  return <p className="text-dim py-6" role="status">Loading</p>;
}

// -- severity and status: shape and word first, colour second
const SEV: Record<Severity, [number, string]> = {
  info: [1, "text-dim"], low: [2, "text-dim"], medium: [3, "text-amber"], high: [4, "text-orange"], critical: [5, "text-red"] };
export function Sev({ level }: { level: Severity }) {
  const [n, color] = SEV[level];
  return (
    <span className={cx("inline-flex items-center gap-2 whitespace-nowrap font-medium", color)}>
      <svg viewBox="0 0 19 12" width="19" height="12" aria-hidden="true">
        {[1, 2, 3, 4, 5].map((i) => <rect key={i} x={(i - 1) * 4} y={12 - i * 2.2 - 1} width="3" height={i * 2.2 + 1}
          fill={i <= n ? "currentColor" : "var(--color-line)"} />)}
      </svg>
      {words(level)}
    </span>
  );
}

const SUPPORT: Record<Support, string> = {
  supported: "Supported", unsupported: "Not supported by the truck", unknown: "Unknown", no_answer: "Asked, no answer",
  prohibited: "Blocked by design" };
export const supportText = (s: Support | undefined) => SUPPORT[s ?? "unknown"];
export function SupportTag({ value }: { value: Support | undefined }) {
  return <span className={value === "supported" ? "" : "text-faint italic"}>{supportText(value)}</span>;
}

export function Tag({ children, tone }: { children: ReactNode; tone?: "red" | "amber" | "green" | "blue" }) {
  const c = tone && { red: "border-red text-red", amber: "border-amber text-amber", green: "border-green text-green", blue: "border-blue text-blue" }[tone];
  return <span className={cx("inline-block border rounded-sm px-1.5 text-[13px] leading-5 whitespace-nowrap", c || "border-edge text-dim")}>{children}</span>;
}
export const SyntheticTag = () => <Tag tone="blue">Synthetic</Tag>;

/** One set of text badges for where a value comes from or how good it is. Text carries the meaning, colour only helps. */
const BADGES = {
  simulated: ["SIMULATED", "blue"], synthetic: ["SYNTHETIC DATA", "blue"], real: ["REAL", undefined],
  unavailable: ["UNAVAILABLE", undefined], stale: ["STALE", "amber"],
} as const;
export function Badge({ kind }: { kind: keyof typeof BADGES }) {
  const [text, tone] = BADGES[kind];
  return <Tag {...(tone ? { tone } : {})}>{text}</Tag>;
}

export function Field({ label, hint, children }: { label: string; hint?: ReactNode; children: ReactNode }) {
  return <label className="flex flex-col gap-1 min-w-0"><span className="font-medium text-[14px]">{label}</span>{children}
    {hint && <span className="text-faint text-[13px]">{hint}</span>}</label>;
}
export function Check({ checked, onChange, children }: { checked: boolean; onChange: (v: boolean) => void; children: ReactNode }) {
  return <label className="flex gap-2.5 items-start"><input type="checkbox" className="mt-1" checked={checked}
    onChange={(e) => onChange(e.target.checked)} /><span>{children}</span></label>;
}
export function Choice<T extends string | number>({ label, value, options, onChange }: {
  label: string; value: T; options: (readonly [T, string])[]; onChange: (v: T) => void;
}) {
  return (
    <div role="group" aria-label={label} className="inline-flex flex-wrap border border-edge rounded-sm">
      {options.map(([v, text]) => (
        <button key={String(v)} type="button" aria-pressed={v === value} onClick={() => onChange(v)}
          className={cx("px-3 py-1.5 font-medium", v === value ? "bg-ink text-ground" : "text-dim hover:text-ink")}>{text}</button>
      ))}
    </div>
  );
}
export function Facts({ rows }: { rows: [string, ReactNode][] }) {
  return <dl className="grid grid-cols-[minmax(8rem,auto)_1fr] gap-x-5 gap-y-1.5">
    {rows.map(([k, v]) => <div key={k} className="contents"><dt className="text-dim">{k}</dt><dd className="min-w-0 break-words">{v}</dd></div>)}</dl>;
}
export function Bullets({ items, none }: { items: string[] | undefined; none?: string }) {
  if (!items?.length) return <p className="text-dim">{none ?? "None listed."}</p>;
  return <ul className="list-disc pl-5 flex flex-col gap-1.5 max-w-[75ch] marker:text-edge">{items.map((x) => <li key={x}>{x}</li>)}</ul>;
}
/** Wide tables scroll inside their own box, never the page. */
export function Table({ head, children, label }: { head: ReactNode[]; children: ReactNode; label: string }) {
  return <div className="relative overflow-x-auto" tabIndex={0} role="region" aria-label={label}><table className="tbl">
    <thead><tr>{head.map((h, i) => <th key={i} scope="col">{h}</th>)}</tr></thead><tbody>{children}</tbody></table></div>;
}

export const SessionLink = ({ id, t }: { id: string; t?: number | null | undefined }) =>
  <a className="num whitespace-nowrap" href={`#/replay?session=${id}${t ? `&t=${Math.floor(t)}` : ""}`}>{id}</a>;
export const When = ({ at, t }: { at: string | undefined; t?: number | undefined }) =>
  <time dateTime={at} className="whitespace-nowrap">{at ? dateTime(at) : ""}{t !== undefined && <span className="text-dim">, {clock(t)} in</span>}</time>;

export function DetectionTable({ rows, showSession = true }: { rows: Detection[]; showSession?: boolean }) {
  return (
    <Table label="Detections" head={["Severity", "Finding", ...(showSession ? ["Session"] : []), "First seen", "Repeats", "Status"]}>
      {rows.map((d) => (
        <tr key={d.id} className={d.status === "false_positive" ? "text-faint" : ""}>
          <td><Sev level={d.severity} /></td>
          <td className="min-w-52"><a href={`#/detections/${d.id}`}>{d.title}</a></td>
          {showSession && <td><SessionLink id={d.session} t={d.t_first - 10} /></td>}
          <td><When at={d.session_started} t={d.t_first} /></td>
          <td className="num">{d.count}</td>
          <td className="whitespace-nowrap">{words(d.status)}</td>
        </tr>
      ))}
    </Table>
  );
}

// -- evidence: every EV id in the app opens the measurement behind it
export function EvidenceIds({ ids, known = [] }: { ids: string[]; known?: Evidence[] }) {
  const [open, setOpen] = useState<string | null>(null);
  const [found, setFound] = useState<Evidence | null | "missing">(null);
  const show = (id: string) => {
    setOpen(id);
    const local = known.find((e) => e.id === id);
    setFound(local ?? null);
    if (!local) api<Evidence>(`/evidence/${id}`).then(setFound, () => setFound("missing"));
  };
  return <>
    {ids.map((id) => <button key={id} type="button" className="num whitespace-nowrap text-[14px] underline decoration-edge underline-offset-3 hover:decoration-ink mr-2"
      aria-haspopup="dialog" onClick={() => show(id)}>{id}</button>)}
    {open && <Modal title={`Evidence ${open}`} onClose={() => setOpen(null)}>
      {found === null ? <p role="status">Loading</p> : found === "missing"
        ? <p>This evidence is no longer stored. The session it came from may have been deleted.</p>
        : <EvidenceDetail e={found} />}
    </Modal>}
  </>;
}

function EvidenceDetail({ e }: { e: Evidence }) {
  const { signals } = useApp();
  const signal = signals[e.signal?.split(".")[0] ?? ""];
  const from = Math.max(0, (e.t0 ?? 0) - 45);
  const to = (e.t1 ?? 0) + 45;
  const series = useApi<{ series: Record<string, { t: number[]; v: number[] }> }>(
    signal && e.t0 !== null ? `/sessions/${e.session}/telemetry?signals=${signal.name}&start=${from}&end=${to}` : null);
  return (
    <div className="flex flex-col gap-4">
      <p className="text-[17px] max-w-[65ch]">{e.statement}</p>
      {signal && e.t0 !== null && e.t1 !== null && <Load from={series}>{(d) => (
        <Chart title={signal.label} unit={signal.unit} range={[from, to]} height={170}
          lines={[{ label: signal.label, ...d.series[signal.name]! }]} bands={[[e.t0!, e.t1!]]} />)}</Load>}
      <Facts rows={[
        ["Effect", words(e.stance)], ["Kind", words(e.kind)], ["Session", <SessionLink id={e.session} t={e.t0} />],
        ...(e.t0 !== null ? [["Time", `${clock(e.t0)} to ${clock(e.t1 ?? e.t0)}`] as [string, ReactNode]] : []),
        ...(e.detection ? [["Finding", <a className="num" href={`#/detections/${e.detection}`}>{e.detection}</a>] as [string, ReactNode]] : []),
        ...(e.investigation ? [["Investigation", <a className="num" href={`#/investigations/${e.investigation}`}>{e.investigation}</a>] as [string, ReactNode]] : []),
      ]} />
    </div>
  );
}

export function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    ref.current?.showModal();
    addEventListener("hashchange", onClose);
    return () => removeEventListener("hashchange", onClose);
  }, []); // eslint-disable-line
  return (
    <dialog ref={ref} onClose={onClose} onClick={(e) => { if (e.target === ref.current) ref.current?.close(); }}
      className="w-[min(720px,calc(100vw-24px))]" aria-label={title}>
      <div className="p-5">
        <div className="flex justify-between items-center mb-4"><h2>{title}</h2>
          <button type="button" className="btn btn-quiet" onClick={() => ref.current?.close()}>Close</button></div>
        {children}
      </div>
    </dialog>
  );
}

/** Says when a live recording belongs to the other vehicle, so its data is never mistaken for this one. */
export function OtherVehicleNotice() {
  const { vehicle, vehicles, selectVehicle } = useApp();
  const status = useLive((s) => s.status);
  if (!status?.running || !status.vehicle_id || status.vehicle_id === vehicle.id) return null;
  const other = vehicles.find((v) => v.id === status.vehicle_id);
  return <Notice tone={other?.synthetic ? "blue" : "amber"}>{other?.name} is recording now. This page shows {vehicle.name}.{" "}
    <button className="underline" onClick={() => selectVehicle(status.vehicle_id!)}>Switch to {other?.name}</button></Notice>;
}

