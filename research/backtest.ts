/**
 * Walk-forward backtest of the app's own divergence detector.
 * For every bar, run scanForDivergences on data up to that bar only (no look-ahead),
 * record each newly appearing fresh signal, and measure forward returns.
 * Also records "trending" proxies known at signal time (from daily bars).
 *
 * Usage: npx tsx research/backtest.ts <bars.json> <out.json>
 */
import fs from 'fs';
import { calculateRSI, calculateMACD, scanForDivergences } from '../utils/technicalAnalysis';
import { IndicatorType } from '../types';

type Bar = { time: string; open: number; high: number; low: number; close: number; volume: number };
const [, , inPath, outPath] = process.argv;
const all: Record<string, Record<string, Bar[]>> = JSON.parse(fs.readFileSync(inPath, 'utf8'));
const HORIZONS: Record<string, number[]> = { '1D': [5, 10, 20], '4H': [10, 20, 40] };
const WARMUP = 60;

const withInd = (bars: Bar[]) => {
  const closes = bars.map(b => b.close);
  const rsi = calculateRSI(closes);
  const { macdLine, signalLine, histogram } = calculateMACD(closes);
  return bars.map((b, i) => ({ ...b, rsi: rsi[i], macd: macdLine[i], macdSignal: signalLine[i], macdHist: histogram[i] }));
};
const mean = (a: number[]) => a.reduce((x, y) => x + y, 0) / a.length;
const std = (a: number[]) => { const m = mean(a); return Math.sqrt(mean(a.map(x => (x - m) ** 2))); };

// ---- daily "trending" features, causal, keyed by ticker -> date ----
const feats: Record<string, Record<string, any>> = {};
for (const [tk, tfs] of Object.entries(all)) {
  const d = tfs['1D']; if (!d) continue;
  feats[tk] = {};
  const rets = d.map((b, i) => i ? b.close / d[i - 1].close - 1 : 0);
  for (let i = 25; i < d.length; i++) {
    const vol5 = mean(d.slice(i - 4, i + 1).map(b => b.volume));
    const vol20prior = mean(d.slice(i - 24, i - 4).map(b => b.volume));
    let newsDays = 0; // big move on heavy volume = something happened
    for (let j = i - 9; j <= i; j++) {
      const s = std(rets.slice(j - 20, j)), v = mean(d.slice(j - 20, j).map(b => b.volume));
      if (Math.abs(rets[j]) > 2 * s && d[j].volume > 1.5 * v) newsDays++;
    }
    feats[tk][d[i].time.slice(0, 10)] = {
      rvol: vol20prior > 0 ? vol5 / vol20prior : NaN,
      ret20: d[i].close / d[i - 20].close - 1,
      ret5: d[i].close / d[i - 5].close - 1,
      nearHigh: d[i].close / Math.max(...d.slice(i - 19, i + 1).map(b => b.high)),
      newsDays,
    };
  }
}
// cross-sectional momentum rank (stocks only) per date
const dates = new Set<string>();
for (const tk in feats) if (!tk.startsWith('X:')) Object.keys(feats[tk]).forEach(x => dates.add(x));
for (const dt of dates) {
  const rows = Object.keys(feats).filter(tk => !tk.startsWith('X:') && feats[tk][dt]).map(tk => feats[tk][dt]);
  for (const k of ['ret20', 'rvol']) {
    const sorted = rows.map(r => r[k]).sort((a, b) => a - b);
    rows.forEach(r => { r[k + 'Rank'] = sorted.filter(v => v <= r[k]).length / sorted.length; });
  }
}
const featAt = (tk: string, time: string, strictlyBefore: boolean) => {
  const f = feats[tk]; if (!f) return null;
  const day = time.slice(0, 10);
  const keys = Object.keys(f).filter(k => strictlyBefore ? k < day : k <= day).sort();
  return keys.length ? f[keys[keys.length - 1]] : null;
};

const events: any[] = [], baseline: any[] = [];
for (const [tk, tfs] of Object.entries(all)) {
  for (const tf of ['1D', '4H']) {
    const raw = tfs[tf]; if (!raw || raw.length < WARMUP + 5) continue;
    const bars = withInd(raw); // all indicators are causal, so computing once is look-ahead free
    let active = new Set<string>();
    for (let t = WARMUP; t < bars.length - 1; t++) {
      const prefix = bars.slice(0, t + 1);
      const fwd: Record<string, number> = {};
      const entry = bars[t + 1].open;
      for (const h of HORIZONS[tf]) if (t + h < bars.length) fwd['r' + h] = bars[t + h].close / entry - 1;
      const f = featAt(tk, bars[t].time, tf === '4H');
      baseline.push({ tk, tf, time: bars[t].time, ...fwd });

      const rsi = scanForDivergences(prefix as any, IndicatorType.RSI, 3).filter(s => !s.isStale);
      const macd = scanForDivergences(prefix as any, IndicatorType.MACD, 3).filter(s => !s.isStale);
      const now = new Set<string>();
      for (const dir of ['Bullish', 'Bearish']) {
        const r = rsi.find(s => s.signalType.startsWith(dir)), m = macd.find(s => s.signalType.startsWith(dir));
        if (!r && !m) continue;
        now.add(dir);
        if (active.has(dir)) continue; // only the bar where it first appears
        const confirmed = !!(r && m);
        const best = [r, m].filter(Boolean).sort((a, b) => b.strength - a.strength)[0];
        events.push({
          tk, tf, time: bars[t].time, dir, hidden: best.isHidden, triple: best.isTriple, confirmed,
          strength: Math.min(best.strength + (confirmed ? 10 : 0), 100),
          ind: confirmed ? 'BOTH' : r ? 'RSI' : 'MACD', ...f, ...fwd,
        });
      }
      active = now;
    }
  }
}
fs.writeFileSync(outPath, JSON.stringify({ events, baseline }));
console.log(events.length, 'events;', baseline.length, 'baseline bars');
