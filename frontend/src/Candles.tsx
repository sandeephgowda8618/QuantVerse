import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from 'react';
import type { Price } from './api';
import { day, num } from './format';
import { useMe } from './me';

export type Candle = Pick<Price, 'date' | 'open' | 'high' | 'low' | 'close' | 'volume'>;
export interface Drawing {
  data: Candle[];
  /** Empty slots kept at the right, in candles. */
  pad?: number;
  /** Prices the axis must include, so it holds still during a replay. */
  include?: [number, number];
  marks?: { date: string; label: string }[];
  shade?: [from: number, to: number, color: string, label?: string][];
  /** The band where the next open should land. */
  range?: [number, number];
}
const PALETTES = { 'green-red': { up: '#0E9F6E', down: '#E5384A', upName: 'green', downName: 'red' }, 'blue-orange': { up: '#2F6FE0', down: '#E07A1F', upName: 'blue', downName: 'orange' } };
export const colours = { ...PALETTES['green-red'] };
/** Charts are drawn on a canvas, so they cannot pick the colours up from CSS. */
export function setColours(name: keyof typeof PALETTES) { Object.assign(colours, PALETTES[name]); document.documentElement.dataset.candles = name; }
const INK = '#0C1317', MUTED = '#55636B';

const scale = (el: HTMLElement) => el.getBoundingClientRect().width / el.clientWidth || 1;

/** Draws a standard candlestick chart: price axis, time axis, volume and crosshair. Returns the candle being read. */
export function paint(el: HTMLCanvasElement, o: Drawing, cursor: { x: number; y: number } | null, focus: number | null): number {
  const W = el.clientWidth, H = el.clientHeight, D = o.data, q = Math.min(4, Math.max(2, (window.devicePixelRatio || 1) * scale(el)));
  if (!W || !D.length) return -1;
  if (el.width !== Math.round(W * q) || el.height !== Math.round(H * q)) { el.width = Math.round(W * q); el.height = Math.round(H * q); }
  const g = el.getContext('2d')!;
  g.setTransform(q, 0, 0, q, 0, 0); g.clearRect(0, 0, W, H);
  const axis = 64, PW = W - axis, PH = H - 28, vh = PH * 0.17, top = 26, ph = PH - vh - top - 10, slot = PW / (D.length + (o.pad || 1));
  const lows = D.map((c) => c.low), highs = D.map((c) => c.high), most = Math.max(...D.map((c) => c.volume)) || 1;
  let lo = Math.min(...lows, ...(o.include ?? [])), hi = Math.max(...highs, ...(o.include ?? []));
  const margin = (hi - lo) * 0.05 || 1; lo -= margin; hi += margin;
  const X = (i: number) => (i + 0.5) * slot, Y = (p: number) => top + (hi - p) / (hi - lo) * ph, dec = hi >= 10000 ? 0 : 2, last = D[D.length - 1];
  const line = (x0: number, y0: number, x1: number, y1: number, color: string, dash: number[] = []) => { g.strokeStyle = color; g.setLineDash(dash); g.beginPath(); g.moveTo(x0, y0); g.lineTo(x1, y1); g.stroke(); g.setLineDash([]); };
  g.font = '500 14px Supreme, Arial, sans-serif'; g.textBaseline = 'middle'; g.lineWidth = 1;

  const raw = (hi - lo) / 5, mag = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 5, 10].map((k) => k * mag).find((k) => k >= raw)!;
  for (let p = Math.ceil(lo / step) * step; p < hi; p += step) {
    const y = Math.round(Y(p)) + 0.5;
    line(0, y, PW, y, 'rgba(12,19,23,.09)');
    if (Math.abs(y - Y(last.close)) >= 21) { g.fillStyle = MUTED; g.textAlign = 'left'; g.fillText(num(p, dec), PW + 8, y); }
  }
  for (const [a, b, color, label] of o.shade ?? []) {
    const x0 = a * slot, x1 = Math.min(PW, b * slot);
    g.fillStyle = color; g.fillRect(x0, 0, x1 - x0, PH);
    if (label && x1 - x0 > g.measureText(label).width) { g.fillStyle = INK; g.textAlign = 'center'; g.fillText(label, (x0 + x1) / 2, 13); }
  }
  const every = Math.max(1, Math.round(D.length / (W < 520 ? 3 : 7)));
  let lastX = -99;
  D.forEach((c, i) => {
    if ((D.length - 1 - i) % every || X(i) - lastX < 62) return;
    lastX = X(i);
    line(Math.round(X(i)) + 0.5, 0, Math.round(X(i)) + 0.5, PH, 'rgba(12,19,23,.05)');
    g.fillStyle = MUTED; g.textAlign = 'center'; g.fillText(day(c.date, false), Math.min(PW - 20, Math.max(22, X(i))), PH + 16);
  });
  const bw = Math.max(1, Math.min(16, slot * 0.68));
  D.forEach((c, i) => {
    const x = X(i), a = Y(Math.max(c.open, c.close)), b = Y(Math.min(c.open, c.close)), v = c.volume / most * vh;
    g.fillStyle = c.close >= c.open ? colours.up : colours.down;
    g.globalAlpha = 0.3; g.fillRect(x - bw / 2, PH - v, bw, v); g.globalAlpha = 1;
    g.fillRect(x - 0.6, Y(c.high), 1.2, Y(c.low) - Y(c.high)); g.fillRect(x - bw / 2, a, bw, Math.max(1.2, b - a));
  });
  (o.marks ?? []).forEach((k, n) => {
    const i = D.findIndex((c) => c.date === k.date), y = 30 + n * 20;
    if (i < 0) return;
    const x = Math.round(X(i)) + 0.5, flip = x + g.measureText(k.label).width + 12 > PW;
    line(x, y - 8, x, PH, INK, [3, 4]);
    g.fillStyle = INK; g.textAlign = flip ? 'right' : 'left'; g.fillText(k.label, x + (flip ? -7 : 7), y);
  });
  const tag = (y: number, s: string, color: string) => { g.fillStyle = color; g.fillRect(PW + 1, y - 11, axis - 1, 22); g.fillStyle = '#fff'; g.textAlign = 'left'; g.fillText(s, PW + 8, y + 0.5); };
  const ly = Math.round(Y(last.close)) + 0.5, lc = last.close >= last.open ? colours.up : colours.down;
  line(0, ly, PW, ly, lc, [2, 3]); tag(ly, num(last.close, dec), lc);
  if (o.range) {
    const x0 = D.length * slot, y0 = Y(o.range[1]), y1 = Y(o.range[0]);
    g.fillStyle = 'rgba(12,19,23,.14)'; g.fillRect(x0, y0, PW - x0, y1 - y0);
    g.fillStyle = INK; g.fillRect(x0, y0 - 1, PW - x0, 2); g.fillRect(x0, y1 - 1, PW - x0, 2);
  }
  const hover = cursor && cursor.x < PW && cursor.y < PH ? cursor : null;
  if (!hover && focus === null) return D.length - 1;
  const at = Math.max(0, Math.min(D.length - 1, hover ? Math.floor(hover.x / slot) : focus!)), x = Math.round(X(at)) + 0.5;
  line(x, 0, x, PH, MUTED, [4, 4]);
  if (hover) {
    const y = Math.round(hover.y) + 0.5;
    line(0, y, PW, y, MUTED, [4, 4]);
    if (y > top && y < top + ph) tag(y, num(hi - (y - top) / ph * (hi - lo), dec), INK);
  }
  const w = 64, bx = Math.max(0, Math.min(PW - w, x - w / 2));
  g.fillStyle = INK; g.fillRect(bx, PH + 5, w, 22); g.fillStyle = '#fff'; g.textAlign = 'center'; g.fillText(day(D[at].date, false), bx + w / 2, PH + 16.5);
  return at;
}

export function readout(data: Candle[], i: number): { text: string; up: boolean } {
  const c = data[i], before = i ? data[i - 1].close : c.open, change = (c.close / before - 1) * 100;
  return { text: `${day(c.date)}   O ${num(c.open, 2)}   H ${num(c.high, 2)}   L ${num(c.low, 2)}   C ${num(c.close, 2)}   ${change < 0 ? '−' : '+'}${num(Math.abs(change), 2)}%`, up: change >= 0 };
}

export function Candles({ label, height, header, ...drawing }: Drawing & { label: string; height: number; header?: React.ReactNode }) {
  const canvas = useRef<HTMLCanvasElement>(null), read = useRef<HTMLDivElement>(null), cursor = useRef<{ x: number; y: number } | null>(null);
  const [focus, setFocus] = useState<number | null>(null), n = drawing.data.length;
  const redraw = useRef(() => {});
  redraw.current = () => {
    if (!canvas.current) return;
    const i = paint(canvas.current, drawing, cursor.current, focus === null ? null : Math.min(focus, n - 1));
    if (i >= 0 && read.current) { const r = readout(drawing.data, i); read.current.textContent = r.text; read.current.style.color = r.up ? 'var(--up-text)' : 'var(--down-text)'; }
  };
  useEffect(() => redraw.current());
  useEffect(() => {
    const seen = new ResizeObserver(() => redraw.current());
    seen.observe(canvas.current!);
    document.fonts.load('500 14px Supreme').then(() => redraw.current(), () => {});
    return () => seen.disconnect();
  }, []);
  const move = (e: PointerEvent) => { const r = canvas.current!.getBoundingClientRect(), z = scale(canvas.current!); cursor.current = { x: (e.clientX - r.left) / z, y: (e.clientY - r.top) / z }; redraw.current(); };
  const leave = () => { cursor.current = null; redraw.current(); };
  const key = (e: KeyboardEvent) => {
    const to = { ArrowLeft: (focus ?? n - 1) - 1, ArrowRight: (focus ?? n - 1) + 1, Home: 0, End: n - 1 }[e.key];
    if (to === undefined) return;
    e.preventDefault(); setFocus(Math.max(0, Math.min(n - 1, to)));
  };
  return <>
    {header ? <div className="bar">{header}<div ref={read} className="read" aria-live={focus === null ? 'off' : 'polite'} /></div> : <div ref={read} className="read" aria-live={focus === null ? 'off' : 'polite'} />}
    <canvas ref={canvas} className="chart" style={{ flex: `1 0 ${height}px`, height, maxHeight: height + 160 }} role="img" tabIndex={0} aria-label={`${label} Use the left and right arrow keys to read each day.`}
      onPointerMove={move} onPointerDown={move} onPointerLeave={leave} onKeyDown={key} onBlur={() => setFocus(null)} />
  </>;
}

const SPANS: [number, string][] = [[22, '1 month'], [45, '2 months'], [90, '4 months']];

/** The panel every page shares: ticker, time buttons, chart. */
export function PricePanel({ ticker, prices, height, start = 45, note, extra, className = '', draw, children }: {
  ticker: string; prices: Price[] | undefined; height: number; start?: number; note?: string; extra?: React.ReactNode; className?: string;
  draw?: (data: Price[]) => Partial<Drawing>; children?: React.ReactNode;
}) {
  const { data: me } = useMe(), [span, setSpan] = useState<number>(me?.settings.chart_days ?? start);
  const data = prices?.slice(-span) ?? [];
  return <div className={`panel ${className}`}>
    <div className="bar apart"><h2 className="h3">{ticker}</h2>{extra}
      <div role="group" aria-label="Time shown" className="spans">{SPANS.map(([n, name]) => <button key={n} aria-pressed={n === span} onClick={() => setSpan(n)}>{name}</button>)}</div></div>
    {data.length ? <Candles height={height} label={`${ticker} daily candlestick chart with volume, ${day(data[0].date)} to ${day(data[data.length - 1].date)}.`} data={data} {...draw?.(data)} />
      : <div className="wait" style={{ height: height + 32 }} />}
    {note && <span className="small muted">{note}</span>}
    {children}
  </div>;
}
