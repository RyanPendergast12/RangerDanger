import { useEffect, useRef } from "react";
import { useApi, usePoll, type StepStatus, type Wizard, type WizardStep } from "../api";
import { useApp } from "../context";
import { useLive } from "../live";
import { Coverage, ConnectionStatus, STATE_TEXT } from "../status";
import { Badge, cx, Load, Notice, Page, Panel } from "../ui";

const POLL_MS = 10_000; // only while a session records and the tab is visible; otherwise the page asks once, plus "Check again"
const STATUS: Record<StepStatus, [string, string, string]> = {
  done: ["✓", "Done", "text-green"], current: ["▶", "Do this next", "text-ink"], pending: ["○", "Waiting", "text-faint"],
  blocked: ["✕", "BLOCKED", "text-red"], needs_hardware: ["⌁", "Needs the adapter", "text-amber"], unavailable: ["–", "Unavailable", "text-faint"],
};
const HARDWARE_STEPS = new Set(["port", "connect", "parked", "baseline"]);

function Step({ n, step }: { n: number; step: WizardStep }) {
  const [glyph, word, tone] = STATUS[step.status];
  const blocked = step.status === "blocked";
  return (
    <li data-step={step.id} data-status={step.status} className={cx("border-l-3 bg-panel px-4 py-3", blocked ? "border-red" : step.status === "current" ? "border-ink" : "border-line")}>
      <div className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
        <span className={cx("font-semibold whitespace-nowrap", tone)}><span aria-hidden="true">{glyph} </span>{word}</span>
        <h3 className="text-[16px]"><span className="text-faint num mr-1">{n}.</span>{step.title}</h3>
        {step.simulated && <Badge kind="simulated" />}
      </div>
      <p className="mt-1 max-w-[80ch]">{step.plain_english_detail}</p>
      {step.next_action && (blocked ? <div className="mt-2"><Notice tone="red"><strong className="font-semibold">What to do: </strong>{step.next_action}</Notice></div>
        : <p className="mt-1.5"><strong className="font-semibold">Next: </strong>{step.next_action}</p>)}
      <div className="mt-1.5 flex flex-wrap gap-x-5 gap-y-1 text-[14px]">
        {HARDWARE_STEPS.has(step.id) && step.status !== "done" && <a href="#/hardware">Open the Hardware manager</a>}
        {step.id === "profile" && <a href="#/vehicle">Open the vehicle record</a>}
        {step.id === "report" && <a href="#/reports">Open reports</a>}
        {Object.keys(step.evidence).length > 0 && <details><summary>Evidence</summary>
          <pre className="mt-1 whitespace-pre-wrap break-words text-dim text-[13px] max-w-[90ch]">{JSON.stringify(step.evidence, null, 2)}</pre></details>}
      </div>
    </li>
  );
}

export function Connect() {
  const { vehicle } = useApp();
  const wizard = useApi<Wizard>(`/wizard?vehicle_id=${vehicle.id}`);
  const running = useLive((s) => Boolean(s.status?.running));
  const ended = useLive((s) => s.endReason);
  const first = useRef(true);
  useEffect(() => { if (first.current) { first.current = false; return; } wizard.reload(); }, [running, ended]); // eslint-disable-line
  usePoll(wizard.reload, POLL_MS, running);
  return (
    <Page title="Connection wizard" lead="Fifteen steps from a plugged-in adapter to a first report. This page only reads; it starts and sends nothing."
      actions={<><button className="btn" onClick={wizard.reload}>Check again</button><a className="btn btn-main" href="#/hardware">Hardware manager</a></>}>
      <Load from={wizard}>{(w) => <>
        <div role="note" className="border-2 border-amber bg-panel px-4 py-3" data-testid="parked-banner">
          <p className="font-semibold text-[17px]">Do this parked - do not use the laptop while driving</p>
          <p className="text-dim mt-1">{w.parked_banner}</p>
        </div>
        {w.simulated && <Notice tone="blue"><strong className="font-semibold">SIMULATED. </strong>{w.simulated_notice}</Notice>}
        <div className="bg-panel px-4 py-3 flex flex-wrap items-baseline gap-x-4 gap-y-1" aria-live="polite">
          <span className="text-dim">Vehicle state</span>
          <span className="num text-[24px]">{STATE_TEXT[w.vehicle_state.state]}</span>
          <span className="text-dim">{w.vehicle_state.detail} Decided by engine speed only, never by voltage.</span>
        </div>
        <ConnectionStatus wizard={w} />
        <Panel title="Steps" aside={`Current step: ${w.steps.find((s) => s.id === w.current_step)?.title ?? w.current_step}`}>
          <ol className="flex flex-col gap-2" aria-label="Connection steps">{w.steps.map((s, i) => <Step key={s.id} n={i + 1} step={s} />)}</ol>
          <p className="text-dim text-[14px] mt-3">The parked confirmation is a box on the Hardware manager. This page cannot tick it for you.</p>
        </Panel>
        <Coverage vehicleId={w.vehicle_id} />
      </>}</Load>
    </Page>
  );
}
