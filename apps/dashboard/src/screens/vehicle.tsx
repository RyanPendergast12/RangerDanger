import { useApi, type VehicleRecord } from "../api";
import { useApp, words } from "../context";
import { Badge, Load, Notice, Page, Panel, Table, Tag } from "../ui";

const OVERLAY_HELP = "No private overlay file found - add one under data/vehicle-local/, see docs (docs/API.md describes the owner file).";
const SECTIONS: [string, string][] = [
  ["identity", "Identity and expected protocol"], ["engine", "Engine"], ["transmission", "Transmission"], ["module", "Modules"], ["service", "Expected services"],
];

/** Objects become "key: value" text; nothing is rendered as HTML. */
function show(v: unknown): string {
  if (v === null || v === undefined) return "not stated";
  if (Array.isArray(v)) return v.map(show).join(", ");
  if (typeof v === "object") return Object.entries(v as Record<string, unknown>).filter(([, x]) => x !== null && x !== undefined)
    .map(([k, x]) => `${words(k)}: ${show(x)}`).join("; ");
  return String(v);
}
const section = (key: string) => {
  const head = key.split(":")[0]!;
  return head === "engine" || head === "transmission" || head === "module" || head === "service" ? head : "identity";
};

export function VehiclePage() {
  const { vehicle } = useApp();
  const record = useApi<VehicleRecord>(`/vehicles/${vehicle.id}/record`, true);
  return (
    <Page title="Vehicle record" lead="What is known about this truck, where each fact comes from, and how far to trust it. Read-only.">
      <Load from={record}>{(r) => {
        const owner = r.fields.filter((f) => f.evidence === "OWNER-REPORTED");
        return <>
          {r.synthetic && <Notice tone="blue"><Badge kind="synthetic" /> <span className="ml-2">{r.label}</span></Notice>}
          {r.verified_on_vehicle
            ? <Notice><strong className="font-semibold">A real session has measured something on this truck.</strong> Only fields marked MEASURED are measurements. {r.verified_note}</Notice>
            : <Notice tone="amber"><strong className="font-semibold">Nothing here has been measured on this truck yet.</strong> <span className="text-dim">{r.verified_note}</span></Notice>}
          <Panel title="Private overlay file" aside={<Tag>{r.overlay.status.replace("_", " ")}</Tag>}>
            <p data-testid="overlay-status">{r.overlay.status === "absent" ? OVERLAY_HELP : r.overlay.status === "loaded" ? "Private overlay file loaded." : r.overlay.status === "refused" ? "Private overlay file refused." : "Not applicable to this vehicle."}</p>
            <p className="text-dim mt-1">{r.overlay.message}</p>
            {r.overlay.example && <p className="mt-1"><Tag tone="amber">EXAMPLE</Tag> <span className="text-dim">This is the example file, not facts about the truck.</span></p>}
          </Panel>
          {owner.length > 0 && <Panel title="Owner-reported" aside={<Tag>OWNER-REPORTED</Tag>}>
            <Table label="Owner-reported facts" head={["Item", "Value", "Source"]}>{owner.map((f) => (
              <tr key={f.key}><td>{f.label}</td><td>{show(f.value)}</td><td className="text-dim">{f.source}</td></tr>))}</Table>
            <p className="text-dim text-[14px] mt-2">Things you told RangerDanger. They are not measurements and are not judged good or bad.</p></Panel>}
          {SECTIONS.map(([id, title]) => {
            const rows = r.fields.filter((f) => section(f.key) === id);
            return rows.length ? <Panel key={id} title={title} flush><div className="px-4 pb-4">
              <Table label={title} head={["Item", "Value", "Evidence", "Source"]}>{rows.map((f) => (
                <tr key={f.key}><td className="min-w-32">{f.label}</td><td className="min-w-48">{show(f.value)}{f.example && <> <Tag tone="amber">EXAMPLE</Tag></>}</td>
                  <td><Tag>{f.evidence}</Tag></td><td className="text-dim min-w-56">{f.source}</td></tr>))}</Table></div></Panel> : null;
          })}
          <Panel title="Evidence classes"><ul className="flex flex-wrap gap-2">{r.evidence_classes.map((c) => <li key={c}><Tag>{c}</Tag></li>)}</ul>
            <p className="text-dim text-[14px] mt-2">MEASURED means a real session read it from this truck. Everything else is a claim with a stated source, and a live reading always overrides it.</p></Panel>
        </>;
      }}</Load>
    </Page>
  );
}
