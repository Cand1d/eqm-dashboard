"""Halving clock: lows about 500 days before a halving, tops about 500 days after it, each give or take 10% (BT0132),
the same clock as calendar years (BT0121) and as a holding rule, and what earlier cycles did from one fixed day of the
clock on, with BTC since that day drawn over it (BT0148). One clock in four views."""
import os
import re

import numpy as np
import pandas as pd

from .common import GRAY, HIGH, INK, LOW, day, iso, month, off, pct, read_json, rows, sig, usd

HALV = 210000
DAYS, SLACK = 500, 0.10      # the rule: 500 days before and after a halving, +/- 10%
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
        """Low window 550 to 450 days before each halving, top window 450 to 550 days after it."""
        self.halvings = [self.date_at(k * HALV).normalize() for k in range(1, 12)]
        near, far = (pd.Timedelta(days=round(DAYS * (1 + s))) for s in (-SLACK, SLACK))
        self.windows = [w for h in self.halvings for w in ({'kind': 'low', 'from': h - far, 'to': h - near}, {'kind': 'top', 'from': h + near, 'to': h + far})]

    def distance(self, kind, d):
        """Days from a low to the next halving, or from the last halving to a top."""
        return min((h - d).days for h in self.halvings if h > d) if kind == 'low' else min(((d - h).days for h in self.halvings if h <= d), default=None)

    def next(self, kind):
        return next(w for w in self.windows if w['kind'] == kind and w['to'] >= self.now)

    def turns(self):
        return [('low', l['date']) for l in self.lows] + [('top', t['date']) for t in self.tops]


YEARS4 = 1461.0      # days in one turn of the dial


def dial_position(c, d):
    """Where a day sits on the dial: (cycle number + share of the turn, days after its halving, days before the next).
    The dial counts in days, as the rule does. Up to the end of the top window a day after the halving is 1/1461 of a
    turn, and so is a day before the next halving from the start of the low window on. The stretch in between is drawn
    longer or shorter for each cycle, because the cycles ran 1,319 to about 1,450 days."""
    edge = DAYS * (1 + SLACK)
    k = max(i for i, h in enumerate(c.halvings) if h <= d)
    after, length = (d - c.halvings[k]).days, (c.halvings[k + 1] - c.halvings[k]).days
    a, b = edge / YEARS4, 1 - edge / YEARS4
    f = after / YEARS4 if after <= edge else 1 - (length - after) / YEARS4 if after >= length - edge else a + (after - edge) / (length - 2 * edge) * (b - a)
    return k + 1 + f, after, length - after


def dial_day(f, start, end):
    """dial_position read backwards: the day of the cycle from start to end that sits at share f of the turn."""
    edge, length = DAYS * (1 + SLACK), (end - start).days
    a, b = edge / YEARS4, 1 - edge / YEARS4
    after = f * YEARS4 if f <= a else length - (1 - f) * YEARS4 if f >= b else edge + (f - a) / (b - a) * (length - 2 * edge)
    return start + pd.Timedelta(days=round(after))


def dial(c):
    """The price wound around the halving cycle: angle from dial_position, distance from the centre the price."""
    days = [d for d in pd.date_range(c.halvings[0], c.now, freq='7D')] + [c.now]
    spot = lambda d: [round(dial_position(c, d)[0], 5), *dial_position(c, d)[1:]]
    turn = lambda t: {'date': iso(t['date']), 'price': sig(t['price']), 'pos': spot(t['date'])[0], 'after': spot(t['date'])[1], 'before': spot(t['date'])[2]}
    near, far = DAYS * (1 - SLACK) / YEARS4, DAYS * (1 + SLACK) / YEARS4
    return {'path': [[iso(d), *spot(d)[:1], sig(c.px.asof(d)), *spot(d)[1:]] for d in days],
            'tops': [turn(t) for t in c.tops if t['date'] >= c.halvings[0]], 'lows': [turn(l) for l in c.lows if l['date'] >= c.halvings[0]],
            'windows': [['top', round(near, 4), round(far, 4)], ['low', round(1 - far, 4), round(1 - near, 4)]]}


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
    nxt = next(d for d in c.halvings if d > now)
    dist = lambda kind, evs: ', '.join(str(n) for n in (c.distance(kind, e['date']) for e in evs) if n is not None)
    return {'title': 'Windows', 'asof': iso(now),
            'state': {'low': [iso(lo['from']), iso(lo['to'])], 'top': [iso(hi['from']), iso(hi['to'])], 'halving': iso(nxt),
                      'open': is_open[0]['kind'] if is_open else None},
            'question': 'Do lows come about 500 days before a halving and tops about 500 days after it?',
            'facts': [['Today', today],
                      ['Windows', '500 days before and after each halving, plus and minus 10%.'],
                      ['Dial', 'One turn is one halving cycle, with the halving at twelve o\'clock. The right half counts days after the halving, the left half days before the next one; the further out, the higher the price, each ring ten times the one inside it. Tops and lows of every cycle fall into the same sectors.'],
                      ['Own test', f"Days from low to halving: {dist('low', c.lows)}. Days from halving to top: {dist('top', c.tops)}. Only the first cycle was faster. The 500 days were set knowing these cycles (BT0132)."]],
            'dial': dial(c),
            'chart': {'log': True, 'unit': 'usd', 'min': 3, 'from': '2012-01-01', 'to': iso(end), 'series': [['BTC', INK]],
                      'rows': rows(wk.index, wk),
                      'bands': [[iso(w['from']), iso(w['to']), LOW if w['kind'] == 'low' else HIGH] for w in c.windows if w['from'] < end and w['to'] > pd.Timestamp('2012-01-01')],
                      'marks': [iso(h) for h in c.halvings if h < end], 'mark_name': 'Halving',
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


def rule_model(c):
    """BTC held only from 500 days before to 500 days after each halving, switched at that day's close."""
    px = c.px.reindex(pd.date_range(c.px.index[0], c.px.index[-1], freq='D')).ffill()
    now, span_ = px.index[-1], pd.Timedelta(days=DAYS)
    wins = [(h - span_, h + span_) for h in c.halvings]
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
    today = (f"Holding since {day(since)}, next exit around {day(cur[1])}." if cur else f"Out since {day(since)}, next entry around {day(nxt[0])}.")
    return {'title': 'Holding rule', 'asof': iso(now), 'state': {'in': bool(cur), 'since': iso(since), 'ratio': ratio,
                                                               'next': iso(cur[1] if cur else nxt[0])},
            'question': 'What if you held BTC only from 500 days before to 500 days after each halving?',
            'facts': [['Today', today],
                      ['Own test', f"Since 2011 {ratio:.0f} times the result of always holding. With 450 or 550 days the lead is similar, but the rule was set knowing these cycles (BT0132)."]],
            'chart': {'log': True, 'unit': 'usd', 'to': iso(shown[-1][1] + pd.Timedelta(days=60)), 'series': [['Always holding', INK], ['Only in the window', LOW]],
                      'rows': rows(keep, hold, rule), 'bands': [[iso(a), iso(b), LOW] for a, b in shown], 'band_names': [['Holding window', LOW]]}}


GENESIS = pd.Timestamp('2009-01-03')      # the cycle before the first halving starts here
RUN_IN = 84                               # days drawn before today
BLUR = 3                                  # the day is known to about a week (the next halving is an estimate): 7-day mean of the log price
SHADES = [GRAY, 'gray2', 'gray3', 'gray4']
# The average of earlier cycles as it was published once. A build only reads this file; tools/fix_ahead.py writes it, by hand.
FIXED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'ahead_fixed.json')


def same_day(c, d, n):
    """The day n cycles before d that sits where d sits on the dial; None before the first cycle."""
    turn, _, _ = dial_position(c, d)
    k, starts = int(turn) - 1, [GENESIS] + list(c.halvings)
    return dial_day(turn % 1, starts[k + 1 - n], starts[k + 2 - n]) if n <= k + 1 else None


def earlier(c, end):
    """The earlier cycles from today's day of the halving clock to `end`, as log paths from that day (BT0148).
    Every day of the chart is read off each earlier cycle at the same place of the dial, so within 550 days of a
    halving the cycles run day for day and every halving falls on the same day of the chart. A cycle's outcome hangs
    on its exact start day (2011: -28% to +55% after a year within one week), so prices are the mean over the seven
    days around each day. The average is the mean of the log paths, the latest cycle counting 1 and each one before
    it half as much. An average of the past, not a forecast."""
    px = c.px.reindex(pd.date_range(c.px.index[0], c.px.index[-1], freq='D')).ffill()
    lp, now = np.log(px), px.index[-1]
    ls = lp.rolling(2 * BLUR + 1, center=True).mean()
    dates = list(pd.date_range(now - pd.Timedelta(days=RUN_IN), end, freq='D'))
    f0, cyc = RUN_IN, []
    for n in range(1, len(c.halvings) + 2):
        d = same_day(c, now, n)
        if d is None:
            break
        v = ls.reindex([same_day(c, x, n) for x in dates]).values - ls.get(d, np.nan)
        if np.isfinite(v[f0:]).all():                               # a cycle counts if it has prices for the whole way
            cyc.append((n, d, v))
    if not cyc:
        raise RuntimeError('no earlier cycle with prices from this day to the end of the chart')
    w = np.array([0.5 ** (n - 1) for n, _, _ in cyc])
    w = w / w.sum()
    path = np.array([v for _, _, v in cyc])
    fwd = path[:, f0:]
    _, after, before = dial_position(c, now)
    return {'now': now, 'p0': float(px.iloc[-1]), 'dates': dates, 'f0': f0, 'days': [d for _, d, _ in cyc], 'w': w, 'path': path, 'fwd': fwd,
            'avg': w @ fwd, 'lo': fwd.min(0), 'hi': fwd.max(0), 'own': lp.reindex(dates).values - lp[now], 'after': after, 'before': before}


def earlier_chart(e, marks=()):
    """In dollars from today's price: BTC up to today, the average from today on, the cycles behind it, their range shaded.
    Drawn every seventh day counted from today, and on the last day."""
    p0, f0, dates = e['p0'], e['f0'], e['dates']
    keep = [i for i in range(len(dates)) if (i - f0) % 7 == 0 or i == len(dates) - 1]
    ix = lambda v: None if not np.isfinite(v) else sig(p0 * np.exp(v))
    seen = p0 * np.exp(np.concatenate([e['path'][np.isfinite(e['path'])], e['own'][np.isfinite(e['own'])]]))
    steps = (1, 2, 5) if seen.max() / seen.min() < 60 else (1, 3)
    chart = {'log': True, 'unit': 'usd', 'line': sig(p0), 'ticks': [m * 10 ** x for x in range(9) for m in steps if seen.min() * .9 <= m * 10 ** x <= seen.max() * 1.15],
             'series': [['BTC', INK], ['Weighted average of earlier cycles', 'wave', 2.5]] + [[f'From {month(d)}', SHADES[min(i, len(SHADES) - 1)], 1.25] for i, d in enumerate(e['days'])],
             'rows': [[iso(dates[i]), ix(e['own'][i]) if i <= f0 else None, ix(e['avg'][i - f0]) if i >= f0 else None] + [ix(p[i]) for p in e['path']] for i in keep],
             'span': [[iso(dates[i]), ix(e['lo'][i - f0]), ix(e['hi'][i - f0])] for i in keep if i >= f0],
             'band_names': [['Range of the cycles', 'gray']]}
    if marks:
        chart.update({'marks': [iso(h) for h in marks], 'mark_name': 'Halving'})
    return chart


def earlier_facts(c, e):
    where = f"day {e['after']} after the halving" if e['after'] <= DAYS * (1 + SLACK) else f"{e['before']} days before the next halving"
    return [['Today', f"BTC is {where}. The same day in earlier cycles: {', '.join(day(d) for d in e['days'])}."],
            ['How it is built', f"Every cycle is set to today's price on its day, taken as the mean over the seven start days around it. The average is the mean of the log paths; "
                                f"the latest cycle counts 1, each one before it half as much ({', '.join(f'{x:.0%}' for x in e['w'])})."]]


def ahead_status(a):
    """On the card itself: the day the average was fixed, how far BTC is from it now, where the average peaks and how far
    such averages have run too high. Without a fixed version: the average taken from today, and that it is the past."""
    at = lambda k: usd(a['price'] * (1 + a[k]))
    over = a['over_top'] + a['over_end']
    wide = f"such averages ran {min(over):.1f} to {max(over):.1f} times too high before" if over else ''
    if 'fixed' in a:
        gap = 'at it' if abs(a['gap']) < .005 else f"{off(a['gap'])} it"
        return (f"Average of {a['cycles']} earlier cycles, fixed on {day(a['fixed'])} at {usd(a['price'])}. BTC is now {gap}. "
                f"It peaks at {at('top')} in {month(a['top_date'])}" + (f'; {wide}.' if wide else '.'))
    return (f"{a['cycles']} earlier cycles, recent ones weighted higher: average highest at {at('top')} in {month(a['top_date'])} ({pct(a['top'])}), "
            f"{at('end')} at the end in {month(a['end_date'])} ({pct(a['end'])})." + (f' S{wide[1:]}.' if wide else '') + ' The past, not a forecast.')


def ahead_since(c, f):
    """The average as it was published on one day (ahead_fixed.json, kept unchanged), with BTC since that day drawn over it.
    Nothing of the average is recalculated. BTC is added on the days the chart draws and on the latest day; the distance
    compares the latest close with the average for that day, read off between the two drawn days around it."""
    px = c.px.reindex(pd.date_range(c.px.index[0], c.px.index[-1], freq='D')).ffill()
    start, st = pd.Timestamp(f['asof']), f['state']
    if px.index[-1] < start:
        raise RuntimeError(f"prices end before {iso(start)}, the day the average was fixed")
    table = [list(r) for r in f['chart']['rows']]
    now = min(px.index[-1], pd.Timestamp(table[-1][0]))                  # past the last day of the chart nothing is added
    for r in table:
        if start < pd.Timestamp(r[0]) <= now:
            r[1] = sig(px[pd.Timestamp(r[0])])
    i = next(k for k, r in enumerate(table) if r[0] >= iso(now))
    if table[i][0] != iso(now):                                          # the latest day lies between two drawn days
        a, b = table[i - 1], table[i]
        t = (now - pd.Timestamp(a[0])).days / (pd.Timestamp(b[0]) - pd.Timestamp(a[0])).days
        table.insert(i, [iso(now), sig(px[now])] + [None if u is None or v is None else sig(float(np.exp(np.log(u) + t * np.log(v / u)))) for u, v in zip(a[2:], b[2:])])
    price, avg = (st['price'], st['price']) if now == start else (float(px[now]), float(table[i][2]))
    gap, since = price / avg - 1, int((now - start).days)
    seen = [v for r in table for v in r[1:] if v is not None]
    steps = (1, 2, 5) if max(seen) / min(seen) < 60 else (1, 3)
    ticks = sorted(set(f['chart']['ticks']) | {m * 10 ** x for x in range(9) for m in steps if min(seen) * .9 <= m * 10 ** x <= max(seen) * 1.15})
    then = lambda text: re.sub(r"\btoday('s)?\b", lambda m: 'that day' + (m.group(1) or ''), text)
    facts = [['Fixed', f"The average is kept as it was published on {day(start)}, starting from {usd(st['price'])}. It is not recalculated; the BTC line shows what happened since."]]
    if since:
        facts.append(['Since then', f"{since} days on, BTC is at {usd(price)} and the average at {usd(avg)}: BTC is {'at it' if abs(gap) < .005 else off(gap) + ' it'}."])
    facts += [[day(start), then(v).replace('BTC is ', 'BTC was ', 1)] if k == 'Today' else [k, then(v)] for k, v in f['facts']]
    return {'title': f['title'], 'asof': iso(px.index[-1]),
            'state': {**st, 'fixed': iso(start), 'now': price, 'path': avg, 'gap': gap, 'since': since},
            'question': f"What did BTC do in earlier cycles over the four years from where the halving clock stood on {day(start)}, and what has it done since?",
            'facts': facts, 'chart': {**f['chart'], 'rows': table, 'ticks': ticks}}


def ahead_model(c, fixed=FIXED):
    """The card: the fixed average with BTC since (ahead_since). Without a fixed file, the average taken from today (ahead_fresh)."""
    return ahead_since(c, read_json(fixed)) if fixed and os.path.exists(fixed) else ahead_fresh(c)


def ahead_fresh(c):
    """What earlier cycles did over the four years from today's day of the clock: one turn of the dial, from today to the same day of the next cycle. The latest earlier cycle
    ends today, so the turn stops the few days short that the seven-day mean needs. The card shows this once, fixed (ahead_since); this function builds a new one."""
    now = c.px.index[-1]
    turn, _, _ = dial_position(c, now)
    k = int(turn) - 1
    end = dial_day(turn % 1, c.halvings[k + 1], c.halvings[k + 2])
    while same_day(c, end, 1) > now - pd.Timedelta(days=BLUR):
        end -= pd.Timedelta(days=1)
    e = earlier(c, end)
    p0, avg, lo, hi, fwd, n, fdates = e['p0'], e['avg'], e['lo'], e['hi'], e['fwd'], len(e['days']), e['dates'][e['f0']:]
    top = int(avg.argmax())
    dip = top + int(avg[top:].argmin())
    # the one check four years allow: for each earlier cycle, the same average built from the cycles before it
    over_top, over_end = [], []
    for i in range(n - 1):
        w = np.array([0.5 ** j for j in range(n - 1 - i)])
        said = (w / w.sum()) @ fwd[i + 1:]
        over_top.append(float(np.exp(said.max() - fwd[i].max())))
        over_end.append(float(np.exp(said[-1] - fwd[i][-1])))
    tops = [float(np.exp(p.max())) for p in fwd]
    ends = [float(np.exp(p[-1])) for p in fwd]
    state = {'cycles': n, 'days': [iso(d) for d in e['days']], 'weights': [float(x) for x in e['w']], 'price': p0, 'after': e['after'], 'before': e['before'],
             'top': float(np.expm1(avg[top])), 'top_date': iso(fdates[top]), 'top_low': float(np.expm1(lo[top])), 'top_high': float(np.expm1(hi[top])),
             'dip': float(np.expm1(avg[dip])), 'dip_date': iso(fdates[dip]),
             'end': float(np.expm1(avg[-1])), 'end_date': iso(fdates[-1]), 'end_low': float(np.expm1(lo[-1])), 'end_high': float(np.expm1(hi[-1])),
             'tops': tops, 'ends': ends, 'over_top': over_top, 'over_end': over_end}
    at = lambda v: usd(p0 * np.exp(v))
    halvings = [h for h in c.halvings if now < h < end]
    times = lambda xs: ', '.join(f'{x:.1f}' for x in xs[:-1]) + (' and ' if len(xs) > 1 else '') + f'{xs[-1]:.1f}'
    each = '; '.join(f"from {month(d)} {a:.0f} times at its top and {b:.1f} at the end" for d, a, b in zip(e['days'], tops, ends))
    today, built = earlier_facts(c, e)
    mid = lambda t: f"{at(avg[t])} ({pct(float(np.expm1(avg[t])))}), range {at(lo[t])} to {at(hi[t])}"
    first = f"After 12 months {mid(365)}. " + ''.join(f"At the halving in {month(h)} {mid((h - now).days)}. " for h in halvings[:1])
    thin = (f"Only {n} cycles ran these four years, and the latest of them ends today. The one check this allows has {n - 1} cases: the average of the cycles before each "
            f"ran {times(over_top[::-1])} times too high at the top and {times(over_end[::-1])} times at the end, because each cycle gained less than the one before it. "
            'Built the same way on 257 earlier days since 2018, it was too high at the top and at the end every time, typically 4 to 8 times at the top. '
            'The timing held up better than the height: in the median the top of the average came within about two weeks of the real one (BT0148).'
            if n > 1 else 'One earlier cycle only: there is nothing to check this against.')
    return {'title': 'Earlier cycles, four years', 'asof': iso(now), 'state': state,
            'question': 'What did BTC do in earlier cycles over the four years after this day of the halving clock?',
            'facts': [today,
                      ['What followed', f"Carried over to today's {usd(p0)}. {first}The average is highest at {at(avg[top])} in {month(fdates[top])} ({pct(state['top'])}), where the cycles range from {at(lo[top])} to {at(hi[top])}. "
                                        f"It ends at {at(avg[-1])} in {month(fdates[-1])} ({pct(state['end'])}), range {at(lo[-1])} to {at(hi[-1])}. Each cycle against its own start: {each}."],
                      [built[0], built[1] + ' Beyond 550 days from a halving the cycles are laid over each other by the halving clock, so every halving falls on the same day of the chart.'],
                      ['Own test', thin],
                      ['Good to know', 'The older a cycle, the larger its gain, so this average says more about the past than about the next four years. An average of the past, not a forecast.']],
            'chart': earlier_chart(e, halvings)}
