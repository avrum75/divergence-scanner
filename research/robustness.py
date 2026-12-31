"""Robustness of the 'trending' filter on 4H bullish signals. Usage: robustness.py <bt.json>"""
import json, sys, pandas as pd, numpy as np
d = json.load(open(sys.argv[1]))
ev, base = pd.DataFrame(d['events']), pd.DataFrame(d['baseline'])
ev = ev[(~ev.tk.str.startswith('X:')) & (ev.tf == '4H') & (ev.dir == 'Bullish')].copy()
base = base[(~base.tk.str.startswith('X:')) & (base.tf == '4H')]
rng = np.random.default_rng(0)
for col in ['r10', 'r20', 'r40']:
    e = ev.dropna(subset=[col, 'rvol']).copy()
    e['xs'] = e[col] - e.time.map(base.groupby('time')[col].mean())
    e['trend'] = (e.rvol > 1.2)
    e['half'] = np.where(e.time < '2025-10-10', 'Jul-Oct', 'Oct-Dec')
    def row(g): return f"n={len(g):4d} win={100*(g[col]>0).mean():5.1f}% avg={100*g[col].mean():5.2f}% excess={100*g['xs'].mean():5.2f}%"
    print(f"\n=== horizon {col} (4H bars) ===")
    for k, g in e.groupby('trend'): print(f"  trending={k!s:5}  {row(g)}")
    for (h, k), g in e.groupby(['half', 'trend']): print(f"  {h} trending={k!s:5}  {row(g)}")
    # bootstrap by ticker (signals within a ticker are correlated)
    tks = e.tk.unique(); diffs = []
    groups = {t: g for t, g in e.groupby('tk')}
    for _ in range(2000):
        s = pd.concat([groups[t] for t in rng.choice(tks, len(tks))])
        a, b = s[s.trend]['xs'], s[~s.trend]['xs']
        if len(a) and len(b): diffs.append(a.mean() - b.mean())
    diffs = np.array(diffs) * 100
    print(f"  excess-return gap trending vs not: {diffs.mean():.2f}%  95% CI [{np.percentile(diffs,2.5):.2f}, {np.percentile(diffs,97.5):.2f}]  P(gap<=0)={np.mean(diffs<=0):.3f}")
    t = e[e.trend]
    print(f"  trending signals: {t.tk.nunique()} tickers; top: {t.tk.value_counts().head(6).to_dict()}")
    # one trade per ticker per week to mimic a real, non-overlapping book
    t = t.sort_values('time').copy(); t['wk'] = pd.to_datetime(t.time).dt.strftime('%G-%V')
    f = t.groupby(['tk', 'wk']).head(1)
    print(f"  de-duplicated (1 per ticker per week): {row(f)}  over {(pd.to_datetime(e.time.max())-pd.to_datetime(e.time.min())).days} days")
