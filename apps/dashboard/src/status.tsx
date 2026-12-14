import { useApi, type Capabilities, type Latest, type Wizard } from "./api";
import { endMore, endText, useUnits } from "./context";
import { Badge, Facts, Load, Notice, Panel, supportText, Table, Tag } from "./ui";

export const FIRMWARE_UNREADABLE = "not readable with the read-only command set - see the hardware guide (docs/HARDWARE-BUYING-GUIDE.md)";
export const STATE_TEXT: Record<Wizard["vehicle_state"]["state"], string> = {
  disconnected: "Disconnected", key_on_engine_off: "Key on, engine off", engine_running: "Engine running", unknown: "Unknown",
};

/** Connection, adapter identity, firmware, protocol and adapter voltage in one place. Nothing here sends anything. */
export function ConnectionStatus({ wizard }: { wizard: Wizard }) {
  const caps = useApi<Capabilities>(`/vehicles/${wizard.vehicle_id}/capabilities`, true);
  const a = wizard.adapter;
  const c = caps.data?.adapter;
  const fw = a?.firmware ?? c?.firmware ?? null;
  const proto = c?.protocol_number;
  const volts = a?.atrv_v ?? c?.atrv_v ?? null;
  const s = wizard.session;
  const state = wizard.vehicle_state;
  return (
    <Panel title="Connection status" aside={wizard.simulated ? <Badge kind="simulated" /> : <Badge kind="real" />}>
      <Facts rows={[
        ["Link", !s ? "No session yet" : s.running ? `Recording ${s.id}` : `${s.id} ended: ${endText(s.end_reason)}`],
        ["Vehicle state", <span><strong className="font-semibold" data-testid="vehicle-state">{STATE_TEXT[state.state]}</strong> <span className="text-dim">{state.detail}</span></span>],
        ["Adapter", !a ? "No adapter identified yet" : <span>{a.profile_name} {a.simulated && <Badge kind="simulated" />}</span>],
        ["Identity", !a ? "Unknown" : <span>{a.identity_confidence === "banner match" ? "Banner match" : "Unknown"}
          <span className="block text-dim text-[14px]">A banner shows what the adapter prints, and a copy can print the same. USB vendor and product codes alone are never proof.</span></span>],
        ["Firmware", fw?.determinable && fw.version ? <span>{fw.version}{fw.meets_minimum === false && <Tag tone="amber">below the known minimum {fw.minimum_known}</Tag>}
          {fw.note && <span className="block text-dim text-[14px]">{fw.note}</span>}</span> : <span className="italic">{FIRMWARE_UNREADABLE}</span>],
        ["Protocol", !proto ? "Not known yet" : <span>{proto}: {c?.protocol_name ?? "name not reported"}{proto !== "1" && <> <Tag tone="red">NOT J1850 PWM</Tag>
          <span className="block text-dim text-[14px]">This truck uses SAE J1850 PWM (protocol 1). Do not use this adapter on it.</span></>}</span>],
        ["Adapter voltage", volts === null ? "Not read" : <span className="num">{volts} V <span className="font-sans font-normal text-dim text-[14px]">adapter voltage at OBD pin 16, not battery voltage</span></span>],
      ]} />
      {s && !s.running && endMore(s.end_reason) && <div className="mt-3"><Notice tone={["adapter_unsafe", "port_busy"].includes(s.end_reason ?? "") ? "amber" : "plain"}>{endMore(s.end_reason)}</Notice></div>}
      {a?.cautions.length ? <ul className="mt-3 list-disc pl-5 text-[14px]">{a.cautions.map((x) => <li key={x}>{x}</li>)}</ul> : null}
    </Panel>
  );
}

/** Supported, unsupported, no data and stale are four different things; none of them is shown as a zero. */
export function Coverage({ vehicleId }: { vehicleId: string }) {
  const latest = useApi<Latest>(`/vehicles/${vehicleId}/latest`, true);
  const { show } = useUnits();
  return (
    <Panel title="Telemetry coverage" aside={latest.data?.session ? `Session ${latest.data.session}` : "No session yet"}>
      <Load from={latest}>{(l) => {
        const rows = Object.entries(l.signals);
        const n = (f: (x: Latest["signals"][string]) => boolean) => rows.filter(([, x]) => f(x)).length;
        const unsupported = (x: Latest["signals"][string]) => x.support === "unsupported";
        return <>
          <p className="mb-3" data-testid="coverage-summary">
            {n((x) => x.validity === "valid")} valid, {n((x) => x.validity === "stale")} stale, {n((x) => x.validity === "no_data" && !unsupported(x))} no data yet,{" "}
            {n(unsupported)} unavailable (not supported by this truck). <span className="text-dim">These are four different things. Missing is not zero and not fine.</span></p>
          <Table label="Telemetry coverage" head={["Signal", "State", "Last value", "Detail"]}>{rows.map(([name, x]) => {
            const state = unsupported(x) ? <Badge kind="unavailable" /> : x.validity === "stale" ? <Badge kind="stale" />
              : x.validity === "valid" ? <Tag tone="green">VALID</Tag> : <Tag>NO DATA</Tag>;
            const detail = unsupported(x) ? "The truck does not support this signal." : x.validity === "stale"
              ? `Last value ${x.age_s === null ? "of unknown age" : `${Math.round(x.age_s)} s`} old${x.end_reason ? `; ${endText(x.end_reason)}` : ""}`
              : x.validity === "no_data" ? `Not received yet. ${supportText(x.support)}.` : "";
            return <tr key={name}><td className="min-w-40">{x.label}</td><td className="whitespace-nowrap">{state}</td>
              <td className={`num whitespace-nowrap ${x.validity === "valid" ? "" : "text-faint"}`}>{x.value === null || unsupported(x) ? <span className="font-sans font-normal italic">none</span> : show(x.value, x.unit)}</td>
              <td className="text-dim min-w-52">{detail}</td></tr>;
          })}</Table></>;
      }}</Load>
    </Panel>
  );
}
