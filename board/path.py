"""Long-term path: the power-law trend with a sine wave, and the line through the cycle lows."""
import os

import numpy as np
import pandas as pd

from .common import INK, LOW, day, iso, month, off, read_json, sig, usd

GENESIS = pd.Timestamp('2009-01-03')
LOG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'forecasts.json')


class Wave:
    """log10 P = c0 + c1 log10(t - t0) + a sin(2 pi t/T) + b cos(2 pi t/T), t in days since the genesis block.
    t0 and T come from a grid search, the rest from least squares. Walk-forward test: BT0131."""

    def __init__(self, price):
        px = price[price > 0.01]
        t = (px.index - GENESIS).days.values.astype(float)
        y, n = np.log10(px.values), len(px)
        t0s = np.arange(-5475, 521, 15.0)
        L = np.log10(t[None, :] - t0s[:, None])
        l1, l2, ly, best = L.sum(1), (L ** 2).sum(1), (L * y).sum(1), None
        for T in np.arange(600, 2401, 20.0):
            w = 2 * np.pi * t / T
            s, c = np.sin(w), np.cos(w)
            ls, lc = (L * s).sum(1), (L * c).sum(1)
            one = np.ones(len(t0s))
            X = np.array([[n * one, l1, s.sum() * one, c.sum() * one],
                          [l1, l2, ls, lc],
                          [s.sum() * one, ls, (s * s).sum() * one, (s * c).sum() * one],
                          [c.sum() * one, lc, (s * c).sum() * one, (c * c).sum() * one]]).transpose(2, 0, 1)
            r = np.array([y.sum() * one, ly, (s * y).sum() * one, (c * y).sum() * one]).T
            b = np.linalg.solve(X, r[..., None])[..., 0]
            sse = (y * y).sum() - (b * r).sum(1)
            j = int(np.argmin(sse))
            if best is None or sse[j] < best[0]:
                best = (sse[j], t0s[j], T, b[j])
        _, self.t0, self.T, self.c = best
        self.years = self.T / 365.25

    def at(self, dates):
        return self._price((pd.DatetimeIndex(dates) - GENESIS).days.values.astype(float))

    def _price(self, t):
        w, c = 2 * np.pi * t / self.T, self.c
        return 10 ** (c[0] + c[1] * np.log10(t - self.t0) + c[2] * np.sin(w) + c[3] * np.cos(w))

    def next(self, kind, after):
        """Next crest ('top') or trough ('low') of the wave after a date: (day, price)."""
        phi, aim = np.arctan2(self.c[3], self.c[2]), np.pi / 2 if kind == 'top' else 3 * np.pi / 2
        k = np.ceil((2 * np.pi * (pd.Timestamp(after) - GENESIS).days / self.T + phi - aim) / (2 * np.pi) + 1e-9)
        t = (aim - phi + 2 * np.pi * k) * self.T / (2 * np.pi)
        return GENESIS + pd.Timedelta(days=int(t)), float(self._price(t))


def median_line(x, y):
    """Least absolute deviation line; with one regressor an optimum runs through two of the points."""
    best = None
    for i in range(len(x)):
        for j in range(i + 1, len(x)):
            s = (y[j] - y[i]) / (x[j] - x[i])
            a = y[i] - s * x[i]
            e = np.abs(y - a - s * x).sum()
            if best is None or e < best[0] - 1e-12:
                best = (e, a, s)
    return best[1], best[2]


def low_line(lows):
    """Power law of cycle lows: log close on log block height through the bear-market lows (BT0116)."""
    a, s = median_line(np.log10([l['h'] for l in lows]), np.log10([l['price'] for l in lows]))
    return lambda h: 10 ** (a + s * np.log10(h))


def called(lows, k):
    """Low k as called from the lows before it, at their mean gap in blocks: projected / actual - 1."""
    gap = float(np.mean(np.diff([l['h'] for l in lows[:k]])))
    return float(low_line(lows[:k])(lows[k - 1]['h'] + gap) / lows[k]['price'] - 1)


def path_model(src, clock):
    try:
        feed = src.onchain()['price']
    except RuntimeError:
        feed = clock.px
    px, now = clock.px, clock.now
    wave, line = Wave(feed), low_line(clock.lows)
    w_now, l_now, p = float(wave.at([now])[0]), float(line(clock.h_at([now]))[0]), float(px.iloc[-1])
    (top, p_top), (low, p_low) = wave.next('top', now), wave.next('low', now)
    end = max(top, low) + pd.Timedelta(days=120)
    dates = [d for d in pd.date_range('2012-01-06', now, freq='W-FRI')] + [now] + [l['date'] for l in clock.lows if l['date'] >= pd.Timestamp('2012-01-01')]
    dates = pd.DatetimeIndex(sorted(set(dates) | set(pd.date_range(now, end, freq='28D')) | {top, low}))
    wv, ln = wave.at(dates), line(clock.h_at(dates))
    run = len(clock.lows) - 1
    miss = called(clock.lows, run)
    side = lambda v: 'below' if v < 0 else 'above'
    vw, vl = p / w_now - 1, p / l_now - 1
    c_top = clock.next('top')
    same = c_top['from'].year == top.year
    return {'title': 'Wave and low line', 'asof': iso(feed.index[-1]),
            'state': {'wave': w_now, 'line': l_now, 'vs_wave': vw, 'vs_line': vl, 'years': wave.years, 't0': iso(GENESIS + pd.Timedelta(days=wave.t0)),
                      'next_top': iso(top), 'next_top_price': p_top, 'next_low': iso(low), 'next_low_price': p_low,
                      'side': side(vw) if side(vw) == side(vl) else None},
            'question': 'How far is BTC from its power-law wave and from the line through the cycle lows?',
            'facts': [['Wave today', f"{usd(w_now)}, BTC {off(vw)}. Next top around {month(top)}."],
                      ['Low line today', f"{usd(l_now)}, BTC {off(vl)}."],
                      ['Two rhythms', f"The wave beats every {wave.years:.1f} years, the halving clock about every four. "
                       + ('This time both have the next top in the same year.' if same else
                          f"So the wave has the next top in {top.year}, the clock in {c_top['from'].year}.")],
                      ['Own test', 'Fitted only on earlier data, the wave came within six months of 5 of 8 turns a year ahead; counting four years from the last turn gives 6 (BT0131). '
                       f"The low line called the {clock.lows[run]['date']:%Y} low {abs(miss):.0%} too {'high' if miss > 0 else 'low'} (BT0116)."]],
            'chart': {'log': True, 'unit': 'usd', 'min': 3, 'from': '2012-01-01', 'to': iso(end),
                      'series': [['BTC', INK], ['Power-law wave', 'wave'], ['Line of cycle lows', LOW]],
                      'rows': [[iso(d), sig(px.get(d)), sig(a), sig(b)] for d, a, b in zip(dates, wv, ln)],
                      'dots': [[iso(l['date']), sig(l['price']), LOW] for l in clock.lows if l['date'] >= pd.Timestamp('2012-01-01')],
                      'dot_names': [['Cycle low', LOW]]}}


def forecast_log(clock):
    """Dated forecasts, never rewritten: forecasts.json is append-only, only the outcome column is worked out here."""
    out = []
    for f in read_json(LOG):
        made = pd.Timestamp(f['made'])
        said = (f"{f['kind'].capitalize()} {day(f['date'])}" if 'date' in f else f"{f['kind'].capitalize()} {month(f['from'])} to {month(f['to'])}") \
            + (f" at ${f['price']:,.0f}" if 'price' in f else '')
        hits = [t for t in (clock.lows if f['kind'] == 'low' else clock.tops) if t['date'] > made]
        res = 'Open'
        if hits:
            t = hits[0]
            res = f"{'Lowest' if f['kind'] == 'low' else 'Highest'} close{'' if t.get('final', True) else ' so far'}: {day(t['date'])} at ${t['price']:,.0f}."
            if 'date' in f:
                n = (t['date'] - pd.Timestamp(f['date'])).days
                res += f" {abs(n)} days {'later' if n > 0 else 'earlier'}" + (f", {abs(t['price'] / f['price'] - 1):.0%} {'lower' if t['price'] < f['price'] else 'higher'}." if 'price' in f else '.')
            else:
                res += ' Inside.' if pd.Timestamp(f['from']) <= t['date'] <= pd.Timestamp(f['to']) else ' Outside.'
        out.append([f['model'], said, day(made), res])
    return {'title': 'Forecast log', 'asof': iso(clock.now), 'state': {'open': sum(r[3] == 'Open' for r in out)},
            'question': 'What did the models say in advance, and what came of it?',
            'facts': [['Record', 'Each entry is saved on the day it is made and never changed afterwards. The June 2026 entry is in this site\'s public code history (commit 7babc5e).']],
            'table': {'head': ['Model', 'Forecast', 'Made', 'Outcome'], 'rows': out}}
