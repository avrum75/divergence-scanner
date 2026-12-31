# Research: do "trending" stocks give better divergence signals?

Walk-forward backtest of the app's own detector (`utils/technicalAnalysis.ts`) on the bars in
`backend/divergence.db`, with volume and momentum based "trending" proxies measured at signal time.

```bash
python3 research/export_bars.py /tmp/bars.json
npx tsx research/backtest.ts /tmp/bars.json /tmp/bt.json
python3 research/analyze.py /tmp/bt.json      # outcome tables by trending bucket
python3 research/robustness.py /tmp/bt.json   # split periods, bootstrap by ticker, de-duplicated trades
```

Entry is the next bar's open after a signal first appears; exit is the close N bars later.
"Excess" is the return minus the average of the whole watchlist over the same bars.
No news data is used here: the proxies are relative volume, momentum rank, distance from the
20 day high, and a count of big-move, heavy-volume days.
