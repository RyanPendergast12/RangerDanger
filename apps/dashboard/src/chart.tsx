import { useEffect, useRef, useState } from "react";
import uPlot from "uplot";
import { clock, convert, digits, unitOf, useApp } from "./context";

export interface Line { label: string; t: number[]; v: number[]; dash?: boolean; dots?: boolean; /** Fixed style slot, so a source keeps its look when another line is missing. */ slot?: number }
export interface Mark { t: number; label: string; strong?: boolean }
interface Props {
  title: string; unit: string; lines: Line[]; range?: [number, number]; height?: number; marks?: Mark[];
  bands?: [number, number][]; /** Playback position in seconds. */ head?: number | undefined;
  onZoom?: (range: [number, number]) => void; /** Charts with the same key share a crosshair. */ sync?: string;
  dates?: boolean; note?: string;
}
// Three lines at most share a plot: solid light, dashed grey, then a muted sand. None is a severity colour.
const STROKES = ["#eeece6", "#a3abaf", "#c9b88a"]; // a third line (voltage sources) is told apart by colour and by its label

/** Breaks the line where nothing was recorded, so silence never looks like a steady value. */
function withGaps(t: number[], v: number[]): [number[], (number | null)[]] {
  if (t.length < 3) return [t, v];
  const steps = t.slice(1).map((x, i) => x - t[i]!).sort((a, b) => a - b);
  const limit = Math.max(8, steps[steps.length >> 1]! * 8);
  const [ot, ov]: [number[], (number | null)[]] = [[], []];
  t.forEach((x, i) => {
    if (i && x - t[i - 1]! > limit) { ot.push(t[i - 1]! + 0.01); ov.push(null); }
    ot.push(x); ov.push(v[i]!);
  });
  return [ot, ov];
}

/** Index of the last time at or before t, or -1. */
export function indexAt(ts: number[], t: number): number {
  let [lo, hi] = [0, ts.length];
  while (lo < hi) { const mid = (lo + hi) >> 1; if (ts[mid]! <= t) lo = mid + 1; else hi = mid; }
  return lo - 1;
}

const day = (s: number) => new Date(s * 1000).toLocaleDateString(undefined, { month: "short", day: "numeric" });

export function Chart({ title, unit, lines, range, height = 150, marks = [], bands = [], head, onZoom, sync, dates, note }: Props) {
  const { settings } = useApp();
  const box = useRef<HTMLDivElement>(null);
  const plot = useRef<uPlot>(null);
  const live = useRef({ marks, bands, head, range, onZoom });
  live.current = { marks, bands, head, range, onZoom };
  const [at, setAt] = useState<{ x: number; y: (number | null)[] } | null>(null);
  const shown = unitOf(unit, settings.units);
  const places = digits(shown);
  const when = dates ? day : clock;

  const series = lines.map((l) => withGaps(l.t, l.v.map((y) => convert(y, unit, settings.units))));
  const data = series.length === 1 ? (series[0] as uPlot.AlignedData)
    : uPlot.join(series as uPlot.AlignedData[], series.map(() => [1, 2]));
  const shape = lines.map((l) => `${l.label}${l.dash}${l.dots}${l.slot}`).join() + shown + height + sync + dates;

  useEffect(() => {
    const el = box.current!;
    const axis: uPlot.Axis = { stroke: "#b3b7b8", font: "12px Barlow, sans-serif", grid: { stroke: "#32373a", width: 1 }, ticks: { show: false } };
    const u = new uPlot({
      width: el.clientWidth, height, legend: { show: false }, padding: [8, 16, 0, 0],
      cursor: { y: false, points: { size: 7 }, drag: { x: Boolean(live.current.onZoom), y: false, setScale: false },
        ...(sync ? { sync: { key: sync } } : {}) },
      scales: {
        x: { time: false, range: (_u, lo, hi) => live.current.range ?? (lo === hi ? [lo - 1, hi + 1] : dates ? [lo - 43200, hi + 43200] : [lo, hi]) },
        y: { range: (_u, lo, hi) => {
          if (lo == null || hi == null) return [0, 1];
          const least = ({ V: 0.5, "%": 4, rpm: 100, "°C": 6, "°F": 10, "km/h": 10, mph: 10 } as Record<string, number>)[shown] ?? 1;
          const pad = Math.max((hi - lo) * 0.12, (least - (hi - lo)) / 2, 0);
          return [lo >= 0 ? Math.max(0, lo - pad) : lo - pad, hi + pad];
        } },
      },
      axes: [{ ...axis, size: 26, space: 70, values: (_u, v) => v.map((x) => when(x)) },
        { ...axis, size: 50, space: 32, values: (_u, v) => v.map((x) => x.toLocaleString("en-US")) }],
      series: [{}, ...lines.map((l, i): uPlot.Series => ({
        label: l.label, stroke: STROKES[l.slot ?? i] ?? STROKES[0]!, width: l.dots ? 1 : 1.75, spanGaps: false, dash: l.dash ? [5, 4] : [],
        points: { show: Boolean(l.dots), size: 8, fill: STROKES[l.slot ?? i] ?? "#fff", stroke: "#222527" } }))],
      hooks: {
        setCursor: [(u) => {
          const i = u.cursor.idx;
          setAt(i == null || (u.cursor.left ?? -1) < 0 ? null
            : { x: u.data[0][i]!, y: u.data.slice(1).map((ys) => {
              // joined series have holes: show the last value at or before the pointer
              for (let k = i; k >= 0 && k > i - 12; k--) if (ys[k] != null) return ys[k]!;
              return null;
            }) });
        }],
        setSelect: [(u) => {
          if (u.select.width < 8) return;
          live.current.onZoom?.([u.posToVal(u.select.left, "x"), u.posToVal(u.select.left + u.select.width, "x")]);
          u.setSelect({ left: 0, top: 0, width: 0, height: 0 }, false);
        }],
        drawClear: [(u) => {
          const { ctx, bbox } = u;
          ctx.save();
          ctx.fillStyle = "rgba(243,192,75,.16)";
          for (const [a, b] of live.current.bands) {
            const x0 = Math.max(bbox.left, u.valToPos(a, "x", true));
            const x1 = Math.min(bbox.left + bbox.width, u.valToPos(b, "x", true));
            if (x1 >= bbox.left) ctx.fillRect(x0, bbox.top, Math.max(2, x1 - x0), bbox.height);
          }
          ctx.restore();
        }],
        draw: [(u) => {
          const { ctx, bbox } = u;
          const line = (t: number, color: string, w: number, dash: number[]) => {
            const x = u.valToPos(t, "x", true);
            if (x < bbox.left || x > bbox.left + bbox.width) return;
            ctx.beginPath(); ctx.setLineDash(dash); ctx.strokeStyle = color; ctx.lineWidth = w * devicePixelRatio;
            ctx.moveTo(x, bbox.top); ctx.lineTo(x, bbox.top + bbox.height); ctx.stroke();
          };
          ctx.save();
          for (const m of live.current.marks) line(m.t, m.strong ? "#f3c04b" : "#7a8287", 1, [3, 3]);
          if (live.current.head !== undefined) line(live.current.head, "#eeece6", 2, []);
          ctx.restore();
        }],
      },
    }, data, el);
    plot.current = u;
    const size = new ResizeObserver(() => u.setSize({ width: el.clientWidth, height }));
    size.observe(el);
    return () => { size.disconnect(); u.destroy(); plot.current = null; };
  }, [shape]); // eslint-disable-line

  const stamp = lines.map((l) => `${l.t.length}/${l.t[0]}/${l.t.at(-1)}/${l.v.at(-1)}`).join() + range?.join();
  useEffect(() => { plot.current?.setData(data); }, [stamp, shape]); // eslint-disable-line
  useEffect(() => { plot.current?.redraw(false); }, [head, marks.length, bands.length]);

  const empty = lines.every((l) => !l.t.length);
  const read = (y: number | null | undefined) => (y == null ? "no value" : `${y.toFixed(places)} ${shown}`);
  // During playback the caption follows the playhead, not the end of the recording.
  const latest = lines.map((l) => {
    const v = l.v[head === undefined ? l.v.length - 1 : indexAt(l.t, head)];
    return v === undefined ? null : convert(v, unit, settings.units);
  });
  return (
    <figure className="min-w-0">
      <figcaption className="flex flex-wrap items-baseline justify-between gap-x-4 text-[14px] min-h-6">
        <span className="font-medium">{title}</span>
        <span className="text-dim flex flex-wrap gap-x-4">
          {lines.length > 1 ? lines.map((l, i) => (
            <span key={l.label} className="inline-flex items-center gap-1.5">
              <svg width="18" height="4" aria-hidden="true"><line x1="0" x2="18" y1="2" y2="2" stroke={STROKES[l.slot ?? i]} strokeWidth="2" strokeDasharray={l.dash ? "5 4" : ""} /></svg>
              {l.label} <span className="num text-ink">{read(at ? at.y[i] : latest[i])}</span></span>))
            : <span className="num text-ink">{read(at ? at.y[0] : latest[0])}</span>}
          {at && <span>{dates ? "on" : "at"} {when(at.x)}</span>}
        </span>
      </figcaption>
      <div className="relative">
        <div ref={box} aria-hidden="true" style={{ height }} />
        {empty && <p className="absolute inset-0 grid place-items-center text-dim no-data">No readings in this range</p>}
      </div>
      {note && <p className="text-faint text-[13px]">{note}</p>}
      <span className="sr-only">{`Chart of ${title}. ` + lines.map((l, i) => l.v.length ? `${l.label}: ${l.v.length} points, last value ${read(latest[i])}.` : `${l.label}: no readings.`).join(" ")}</span>
    </figure>
  );
}
