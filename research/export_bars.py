"""Dump bars from backend/divergence.db to JSON for the backtest."""
import sqlite3, json, sys, os
here = os.path.dirname(os.path.abspath(__file__))
c = sqlite3.connect(os.path.join(here, '..', 'backend', 'divergence.db'))
out = {}
for t, tf, time, o, h, l, cl, v in c.execute(
        "select ticker,timeframe,time,open,high,low,close,volume from bars "
        "where timeframe in ('1D','4H') and ticker!='TEST' order by ticker,timeframe,time"):
    out.setdefault(t, {}).setdefault(tf, []).append(
        dict(time=time, open=o, high=h, low=l, close=cl, volume=v))
json.dump(out, open(sys.argv[1], 'w'))
print(len(out), 'tickers')
