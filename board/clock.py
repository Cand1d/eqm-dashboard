"""Cycle clock: where cycle lows and tops fell, counted in blocks from the halvings (BT0118), and the same clock as
calendar years (BT0121) and as a holding rule (BT0125). One clock in three views."""
import numpy as np
import pandas as pd

from .common import HIGH, INK, LOW, day, iso, month, pct, rows, sig

HALV = 210000
# (date, block height at that day's close, close) of the bear-market lows, as in BT0116
LOWS = [('2011-11-18', 153884, 2.11), ('2015-01-14', 338981, 176.0), ('2018-12-15', 554002, 3185.0), ('2022-11-09', 762494, 15758.0)]
LAST_TOP = '2025-10-06'
BEAR = 0.40      # a low counts once BTC has closed this far under the last high (cycle falls so far: 53% to 93%)


class Clock:
    """Maps dates to block heights and back, at the trailing year's pace beyond the last known block."""

    def __init__(self, price, heights):
        self.px, self.hd = price, heights
        self.rate = float((heights.iloc[-1] - heights.iloc[-366]) / 365)
        self.last_d, self.last_h = heights.index[-1], float(heights.iloc[-1])
        self.now = price.index[-1]
        self._turns()
        self._windows()

    def h_at(self, dates):
        dates = pd.DatetimeIndex(dates)
        out = self.hd.reindex(dates).values.astype(float)
        late = dates > self.last_d
        out[late] = self.last_h + self.rate * (dates[late] - self.last_d).days
        return out

    def date_at(self, h):
        if h <= self.last_h:
            return self.hd.index[min(int(np.searchsorted(self.hd.values, h)), len(self.hd) - 1)]
        return self.last_d + pd.Timedelta(days=(h - self.last_h) / self.rate)

    def _turns(self):
        """Past lows are fixed. The running low is the lowest close since the last top; once BTC closes above that top
        the low is final and the highest close from then on is the new top."""
        px = self.px
        self.lows = [{'date': pd.Timestamp(d), 'h': float(h), 'price': float(p), 'final': True} for d, h, p in LOWS]
        top = pd.Timestamp(LAST_TOP)
        while True:
            after = px.loc[top:]
            higher = after[after > after.iloc[0]]
            seg = after.loc[:higher.index[0]] if len(higher) else after
            if seg.min() <= (1 - BEAR) * after.iloc[0]:
                d = seg.idxmin()
                self.lows.append({'date': d, 'h': float(self.h_at([d])[0]), 'price': float(seg.min()), 'final': bool(len(higher))})
            if not len(higher):
                break
            rise = px.loc[higher.index[0]:]                          # the new top: highest close before a fall of BEAR
            fell = rise[rise <= (1 - BEAR) * rise.cummax()]
            top = (rise.loc[:fell.index[0]] if len(fell) else rise).idxmax()
        self.top = top
        self.tops = []
        bounds = [px.index[0]] + [l['date'] for l in self.lows]
        for a, b in zip(bounds[:-1], bounds[1:]):
            w = px.loc[a:b]
            d = w.idxmax()
            h = float(self.h_at([d])[0])
            if np.isfinite(h):
                self.tops.append({'date': d, 'h': h, 'price': float(w.max())})

    def _windows(self):
        """Each window is the halving -/+ the range of offsets of all earlier events of its kind, so past windows are
        walk-forward; windows after the next one use all offsets so far."""
        self.windows = []
        tops = [t for t in self.tops if t['h'] >= HALV]
        for kind, evs in (('low', self.lows), ('top', tops)):
            low = kind == 'low'
            offs = [((e['h'] // HALV + 1) * HALV - e['h']) if low else e['h'] % HALV for e in evs]
            for i in range(2, len(evs) + 4):
                hv = ((evs[i]['h'] // HALV + low) if i < len(evs) else (evs[-1]['h'] // HALV + low + 1 + i - len(evs))) * HALV
                p = offs[:i]
                lo, hi = (hv - max(p), hv - min(p)) if low else (hv + min(p), hv + max(p))
                self.windows.append({'kind': kind, 'lo': lo, 'hi': hi, 'from': self.date_at(lo), 'to': self.date_at(hi),
                                     'hit': bool(lo <= evs[i]['h'] <= hi) if i < len(evs) else None})

    def early(self):
        """Windows around the halvings before the walk-forward ones start, drawn with the offsets of all finished turns.
        They hold their turns by construction, so they illustrate the rhythm and are no test."""
        out = []
        for kind, evs in (('low', [l for l in self.lows if l['final']]), ('top', [t for t in self.tops if t['h'] >= HALV])):
            low = kind == 'low'
            offs = [((e['h'] // HALV + 1) * HALV - e['h']) if low else e['h'] % HALV for e in evs]
            first = min(w['lo'] for w in self.windows if w['kind'] == kind)
            for k in range(1, 9):
                lo, hi = (k * HALV - max(offs), k * HALV - min(offs)) if low else (k * HALV + min(offs), k * HALV + max(offs))
                if hi < first:
                    out.append({'kind': kind, 'from': self.date_at(lo), 'to': self.date_at(hi)})
        return out

    def next(self, kind):
        return next(w for w in self.windows if w['kind'] == kind and w['to'] >= self.now)

    def turns(self):
        return [('low', l['date']) for l in self.lows] + [('top', t['date']) for t in self.tops]


def windows_model(c):
    lo, hi, now = c.next('low'), c.next('top'), c.now
    is_open = [w for w in (lo, hi) if w['from'] <= now]
    wk = c.px.resample('W-FRI').last().dropna()
    if wk.index[-1] > now:                                           # the running week is labelled by its coming Friday
        wk = pd.concat([wk.iloc[:-1], c.px.iloc[-1:]])
    extra = c.px.reindex([d for _, d in c.turns() if d >= pd.Timestamp('2012-01-01')]).dropna()
    wk = pd.concat([wk, extra])
    wk = wk[~wk.index.duplicated()].sort_index().loc['2012-01-01':]
    end = max(lo['to'], hi['to']) + pd.Timedelta(days=10)
    names = {'low': 'Low window', 'top': 'Top window'}
    first = is_open[0] if is_open else min((lo, hi), key=lambda w: w['from'])
    other = hi if first is lo else lo
    today = (f"{names[first['kind']]} {'open' if is_open else 'next'}: {day(first['from'])} to {day(first['to'])}. "
             f"After it: {names[other['kind']].lower()} {month(other['from'])} to {month(other['to'])}.")
    halv = [c.date_at(k * HALV) for k in range(1, 40)]
    nxt = next(d for d in halv if d > now)
    return {'title': 'Windows', 'asof': iso(now),
            'state': {'low': [iso(lo['from']), iso(lo['to'])], 'top': [iso(hi['from']), iso(hi['to'])], 'halving': iso(nxt),
                      'open': is_open[0]['kind'] if is_open else None},
            'question': 'When did tops and lows come, counted in blocks from the halvings?',
            'facts': [['Today', today],
                      ['Own test', 'Each window computed only from earlier cycles: the tops of 2021 and 2025 and the lows of 2018 and 2022 fell inside (BT0118). The paler windows before that use the distances of all cycles and fit by design.']],
            'chart': {'log': True, 'unit': 'usd', 'min': 3, 'from': '2012-01-01', 'to': iso(end), 'series': [['BTC', INK]],
                      'rows': rows(wk.index, wk),
                      'bands': [[iso(w['from']), iso(w['to']), LOW if w['kind'] == 'low' else HIGH, 1] for w in c.early() if w['to'] > pd.Timestamp('2012-01-01')]
                      + [[iso(w['from']), iso(w['to']), LOW if w['kind'] == 'low' else HIGH] for w in c.windows if w['from'] < end],
                      'band_names': [['Low window', LOW], ['Top window', HIGH]],
                      'dots': [[iso(d), sig(c.px.loc[d]), LOW if k == 'low' else HIGH] for k, d in c.turns() if d >= pd.Timestamp('2012-01-01')],
                      'dot_names': [['Low', LOW], ['Top', HIGH]]}}


def years_model(c):
    px, names = c.px, ['Bear', 'Recovery', 'Halving', 'Top']
    def ret(y):
        a, b = px.loc[:f'{y - 1}-12-31'], px.loc[f'{y}-01-01':f'{y}-12-31']
        return None if not len(a) or not len(b) else (float(b.iloc[-1] / a.iloc[-1] - 1), bool(b.index[-1] >= pd.Timestamp(f'{y}-12-31')))
    grid = [[[y0 + k, *(ret(y0 + k) or (None, False))] for k in range(4)] for y0 in range(2014, c.now.year + 1, 4)]
    k, r = (c.now.year - 2014) % 4, ret(c.now.year)
    done = lambda j: [g[j] for g in grid if g[j][2]]
    up = lambda j: f"{sum(v[1] > 0 for v in done(j))} of {len(done(j))}"
    return {'title': 'Years', 'asof': iso(c.now), 'state': {'year': c.now.year, 'phase': names[k], 'ret': r[0] if r else None},
            'question': 'How did calendar years do in the four-year rhythm?',
            'facts': [['Today', f"{c.now.year} is a {names[k].lower()} year" + (f", {pct(r[0])} so far. " if r else '. ')
                       + f"{c.now.year + 1} would be a {names[(k + 1) % 4].lower()} year."],
                      ['Own test', f"Bear years that closed higher: {up(0)}. Recovery years: {up(1)}. 2011 and 2013 do not fit the pattern (BT0121)."]],
            'table': {'head': ['Cycle'] + [f'{n} year' for n in names], 'grid': grid}}


def rule_model(c, before=6, after=18):
    """BTC held only from the month-end close 6 months before to the month-end close 18 months after each halving."""
    px = c.px.reindex(pd.date_range(c.px.index[0], c.px.index[-1], freq='D')).ffill()
    now, n = px.index[-1], int(float(c.h_at([px.index[-1]])[0]) // HALV)
    mend = lambda ts, k: (pd.Timestamp(ts).to_period('M') + k).to_timestamp(how='end').normalize()
    wins = [(mend(h, -before), mend(h, after)) for h in (c.date_at(k * HALV).normalize() for k in range(1, n + 3))]
    start = wins[0][0]
    span = px.loc[start:]
    idx, r = span.index[1:], np.diff(np.log(span.values))
    pos = np.zeros(len(idx), bool)
    for a, b in wins:                                                # bought at the entry close, sold at the exit close
        pos |= (idx > a) & (idx <= b)
    hold = pd.Series(np.r_[span.iloc[0], span.iloc[0] * np.exp(np.cumsum(r))], index=span.index)
    rule = pd.Series(np.r_[span.iloc[0], span.iloc[0] * np.exp(np.cumsum(np.where(pos, r, 0.0)))], index=span.index)
    cur = next((w for w in wins if w[0] <= now < w[1]), None)
    nxt = next(w for w in wins if w[0] > now)
    since = cur[0] if cur else max(w[1] for w in wins if w[1] <= now)
    ratio = float(rule.iloc[-1] / hold.iloc[-1])
    shown = [w for w in wins if w[0] <= (cur or nxt)[0]]
    keep = [d for d in sorted(set(pd.date_range(span.index[0], now, freq='W-FRI')) | {span.index[0], now} | {d for w in wins for d in w}) if d in hold.index]
    today = (f"Holding since {day(since)}, next exit {day(cur[1])}." if cur else f"Out since {day(since)}, next entry {day(nxt[0])}.")
    return {'title': 'Holding rule', 'asof': iso(now), 'state': {'in': bool(cur), 'since': iso(since), 'ratio': ratio,
                                                               'next': iso(cur[1] if cur else nxt[0])},
            'question': 'What if you held BTC only from 6 months before to 18 months after each halving?',
            'facts': [['Today', today],
                      ['Own test', f"Since 2012 {ratio:.0f} times the result of always holding. The lead hangs on the exact dates: start and end two months later and it is gone (BT0125)."]],
            'chart': {'log': True, 'unit': 'usd', 'to': iso(shown[-1][1] + pd.Timedelta(days=60)), 'series': [['Always holding', INK], ['Only in the window', LOW]],
                      'rows': rows(keep, hold, rule), 'bands': [[iso(a), iso(b), LOW] for a, b in shown], 'band_names': [['Holding window', LOW]]}}
