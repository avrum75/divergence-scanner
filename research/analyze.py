"""Does a 'trending' filter improve divergence-signal outcomes? Usage: analyze.py <bt.json>"""
import json, sys, pandas as pd, numpy as np
pd.set_option('display.width', 200)
d = json.load(open(sys.argv[1]))
ev, base = pd.DataFrame(d['events']), pd.DataFrame(d['baseline'])
ev = ev[~ev.tk.str.startswith('X:')]; base = base[~base.tk.str.startswith('X:')]
H = {'1D': 'r10', '4H': 'r20'}   # main horizon: 10 trading days / 20 four-hour bars (~4 days)

def stats(g, col):
    r = g[col].dropna()
    return pd.Series(dict(n=len(r), win=round((r > 0).mean() * 100, 1), avg=round(r.mean() * 100, 2),
                          med=round(r.median() * 100, 2), xs=round(g['xs'].mean() * 100, 2),
                          xs_win=round((g['xs'] > 0).mean() * 100, 1)))

for tf, col in H.items():
    e, b = ev[ev.tf == tf].copy(), base[base.tf == tf]
    mkt = b.groupby('time')[col].mean()                      # same-bar average of the whole watchlist
    e['sgn'] = np.where(e.dir == 'Bullish', 1, -1)
    e['xs'] = (e[col] - e.time.map(mkt)) * e.sgn             # excess over watchlist, in trade direction
    e[col] = e[col] * e.sgn                                  # bearish = short
    e = e.dropna(subset=[col])
    br = b[col].dropna()
    print(f"\n===== {tf}  horizon {col}  ({e.time.min()[:10]} .. {e.time.max()[:10]}) =====")
    print(f"baseline: buy any watchlist stock on any bar: n={len(br)} win={100*(br>0).mean():.1f}% avg={100*br.mean():.2f}%")
    print(e.groupby('dir').apply(stats, col, include_groups=False))
    print(e.groupby(['dir', 'hidden']).apply(stats, col, include_groups=False))
    L = e[e.dir == 'Bullish'].copy()
    for name, bins in [('strength', pd.cut(L.strength, [0, 55, 70, 100])),
                       ('rvol (5d vol / prior 20d)', pd.cut(L.rvol, [0, .8, 1.2, 1.8, 99])),
                       ('ret20Rank (momentum vs watchlist)', pd.cut(L.ret20Rank, [0, .33, .66, 1])),
                       ('nearHigh (close / 20d high)', pd.cut(L.nearHigh, [0, .85, .95, 1.01])),
                       ('newsDays (big-move+volume days, last 10)', pd.cut(L.newsDays, [-1, 0, 1, 10]))]:
        print(f"\n-- bullish signals by {name}")
        print(L.groupby(bins, observed=True).apply(stats, col, include_groups=False))
    S = e[e.dir == 'Bearish'].copy()
    for name, bins in [('rvol', pd.cut(S.rvol, [0, .8, 1.2, 1.8, 99])),
                       ('ret20Rank', pd.cut(S.ret20Rank, [0, .33, .66, 1]))]:
        print(f"\n-- bearish (short) signals by {name}")
        print(S.groupby(bins, observed=True).apply(stats, col, include_groups=False))
