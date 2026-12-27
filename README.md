# Bitcoin Cycle

Where Bitcoin stands in its cycle, rebuilt every day by GitHub Actions: https://cand1d.github.io/eqm-dashboard/

    pip install -r requirements.txt
    python build.py                          # writes site/
    python build.py --single preview.html    # the whole page in one file, opens without a server
    python -m unittest discover -s tests     # offline

| Path | What it holds |
|---|---|
| `board/sources.py` | all outside data, with fallbacks (`BOARD_FAIL=yahoo,fred` rehearses an outage) |
| `board/valuation.py`, `band.py`, `path.py`, `clock.py`, `conditions.py`, `eqm.py` | the models; each returns question, facts and a chart or table |
| `board/verdict.py` | the answer at the top: Price-to-Volatility gives the zone, the 20-week average the direction |
| `build.py` | puts the page together; a model that fails keeps its last published version and date |
| `web/` | page, style and one chart component; a chart loads shortly before it scrolls into view |
| `narratives.csv`, `narratives.json` | attention for ten story types by month, a maintained file: `python tools/update_narratives.py` (Google Trends and GDELT lock out keyless clients after a few requests, so the daily build does not call them) |
| `cycle_belief.json` | how many of 29 well-known people on X say this Bitcoin cycle runs as before or that this time is different (better, no direction, worse), and for which reason, by period; counts only, sorted by fixed written rules, the last period updated every quarter |
| `forecasts.json` | dated forecasts, append-only: add entries, never edit them |
| `ahead_fixed.json` | the four-year average of earlier cycles as it was published on 2026-12-25, from $50,200; the build only reads it and draws BTC since that day over it. A new one is fixed by hand: `python tools/fix_ahead.py --write` |
| `archive/` | ideas and assets that are no longer updated, frozen on 2026-12-17 |
| `seed/` | the models as of 2026-12-17, used if a feed fails before the first version is online |

A new model is a function that returns the same dictionary, one line in `models()` and its name in `CARDS` (a chart on the page) or `MORE` (behind a button) in `build.py`.

The previous dashboard (one file, 18 assets, ten ideas) is commit `b1391e7`.

Sources: yfinance, Coin Metrics community data (`btc_early.csv` holds the closes before November 2014), blockchain.com, Federal Reserve, FRED. Price-to-Volatility is a formula by Plan C. Not financial advice.
