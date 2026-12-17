"""Financial conditions: real 2-year yield, dollar and high-yield spread in one 0-100 tightness reading (BT0113/0114)."""
import os

import numpy as np
import pandas as pd

from .common import HIGH, INK, LOW, iso, usd

# the stored composite goes back before FRED's three-year window for the spread (derived series, no raw ICE data)
HISTORY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'bci_composite_history.csv')
SCALES = {'real2y': 0.634134, 'dxy': 4.481029, 'hy': 1.311951}
MAX_LAG = {'real2y': 21, 'dxy': 4, 'hy': 5}          # days an input still counts for after its last print
WINDOW, LOOSE, TIGHT = 156, 50, 72


def tightness(src, today=None):
    today = today or pd.Timestamp.now(tz='UTC').tz_localize(None).normalize()
    hist = pd.read_csv(HISTORY, index_col=0, parse_dates=True)['composite']
    inputs, live = {}, pd.Series(dtype=float)
    for k in SCALES:
        try:
            inputs[k] = getattr(src, k)()
        except RuntimeError:
            pass
    if len(inputs) == len(SCALES):
        lv = pd.DataFrame(inputs).loc['2009':].ffill().resample('W-FRI').last()
        for k, s in inputs.items():
            lv.loc[lv.index > s.index.max() + pd.Timedelta(days=MAX_LAG[k]), k] = np.nan
        lv = lv[lv.index < today]                                    # a week counts once its Friday has passed
        live = pd.DataFrame({k: (100 * np.log(lv[k]) if k == 'dxy' else lv[k]) / SCALES[k] for k in SCALES}).dropna().mean(axis=1)
    if not len(live):
        raise RuntimeError('an input is missing: ' + ', '.join(sorted(set(SCALES) - set(inputs))))
    comp = live.combine_first(hist).sort_index()
    lo, hi = comp.rolling(WINDOW).min(), comp.rolling(WINDOW).max()
    return ((comp - lo) / (hi - lo) * 100).dropna().loc['2014-01-03':]


def conditions_model(src, turns=()):
    t = tightness(src)
    now = float(t.iloc[-1])
    bands, start = [], None
    for d, v in t.items():
        if v < LOOSE and start is None:
            start = d
        if start is not None and (v >= LOOSE or d == t.index[-1]):
            bands.append([iso(start), iso(d), HIGH])
            start = None
    dots = []
    for k, d in turns:
        i = int(np.searchsorted(t.index.values, np.datetime64(d)))
        if t.index[0] <= d and i < len(t):
            dots.append([iso(t.index[i]), round(float(t.iloc[i]), 1), LOW if k == 'low' else HIGH])
        elif d > t.index[-1]:
            dots.append([iso(t.index[-1]), round(now, 1), LOW if k == 'low' else HIGH])
    read = 'tight' if now >= LOOSE else 'loose'
    return {'title': 'Financial conditions', 'asof': iso(t.index[-1]), 'state': {'t': now, 'read': read},
            'question': 'Are real yields, the dollar and credit spreads tight or loose?',
            'facts': [['Today', f"{now:.0f} of 100, where 100 is the tightest of the last three years. " + ('Below 50 it would be time to stop adding.' if now >= LOOSE else 'Below 50: hold back new buys.')],
                      ['Own test', 'Buys in loose weeks stood 8% lower after 26 weeks, all others 39% higher (average log return, BT0114).']],
            'chart': {'unit': 'pts', 'min': 0, 'max': 104, 'ticks': [0, 25, 50, 75, 100], 'line': 50, 'series': [['Tightness, 0 to 100', INK]],
                      'rows': [[iso(d), round(float(v), 1)] for d, v in t.items()], 'bands': bands,
                      'band_names': [['Below 50: stop adding', HIGH]], 'dots': dots, 'dot_names': [['BTC low', LOW], ['BTC top', HIGH]]}}


def trend(price):
    """Last completed Friday close against its 20-week average, and since when BTC has been on that side."""
    fri = pd.date_range(price.index[0], price.index[-1], freq='W-FRI')
    fri = fri[fri < price.index[-1]] if price.index[-1].weekday() == 4 else fri
    c = price.reindex(price.index.union(fri)).ffill().reindex(fri)
    avg = c.rolling(20).mean().dropna()
    up = (c.reindex(avg.index) >= avg)
    flip = up.index[up != up.iloc[-1]]
    return {'up': bool(up.iloc[-1]), 'line': float(avg.iloc[-1]), 'week': iso(avg.index[-1]), 'since': iso(up.index[up.index > flip[-1]][0] if len(flip) else up.index[0])}
