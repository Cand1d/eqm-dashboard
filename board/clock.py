"""Halving clock: lows about 500 days before a halving, tops about 500 days after it, each give or take 10% (BT0132),
the same clock as calendar years (BT0121) and as a holding rule, and what earlier cycles did from today's day of the
clock on (BT0148). One clock in four views."""
import numpy as np
import pandas as pd

from .common import GRAY, HIGH, INK, LOW, day, iso, month, pct, rows, sig, usd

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
AHEAD, RUN_IN = 365, 90                   # days drawn after and before today
BLUR = 3                                  # the day is known to about a week (the next halving is an estimate): mean over the 7 start days around it
SHADES = [GRAY, 'gray2', 'gray3', 'gray4']


def ahead_status(a):
    """How many cycles it rests on and that it is the past: both belong on the card itself, not behind the i."""
    at = lambda k: usd(a['price'] * (1 + a[k]))                    # every cycle carried over to today's price
    return (f"{a['cycles']} earlier cycles, recent ones weighted higher: {at('avg')} after 12 months on average ({pct(a['avg'])}), range {at('low')} to {at('high')}; "
            f"low on the way {at('worst')} ({pct(a['worst'])}). The past, not a forecast.")


def ahead_model(c):
    """What earlier cycles did from today's day of the halving clock on (BT0148). Every earlier cycle is set to today's
    price on the day that sits where today sits on the dial, then followed for a year. The average is the mean of the log paths,
    the latest cycle counting 1 and each one before it half as much. A cycle's outcome hangs on its exact start day (2011:
    -28% to +55% after a year within one week), so each path is the mean over the seven start days around its day.
    An average of the past, not a forecast."""
    px = c.px.reindex(pd.date_range(c.px.index[0], c.px.index[-1], freq='D')).ffill()
    lp, now = np.log(px), px.index[-1]
    turn, after, before = dial_position(c, now)
    k, starts = int(turn) - 1, [GENESIS] + list(c.halvings)
    days = [(n, dial_day(turn % 1, starts[k + 1 - n], starts[k + 2 - n])) for n in range(1, k + 2)]
    days = [(n, d) for n, d in days if d - pd.Timedelta(days=BLUR) >= px.index[0] and d + pd.Timedelta(days=AHEAD + BLUR) <= now]
    if not days:
        raise RuntimeError('no earlier cycle with a full year after this day')
    w = np.array([0.5 ** (n - 1) for n, _ in days])
    w = w / w.sum()
    span = np.arange(-RUN_IN, AHEAD + 1)
    path = np.array([np.mean([lp.reindex(d + pd.to_timedelta(span + s, unit='D')).values - lp[d + pd.Timedelta(days=s)] for s in range(-BLUR, BLUR + 1)], axis=0)
                     for _, d in days])                              # one row per cycle
    fwd = path[:, RUN_IN:]
    avg, lo, hi = w @ fwd, fwd.min(0), fwd.max(0)
    own = lp.reindex(now + pd.to_timedelta(span, unit='D')).values - lp[now]
    keep = [i for i, t in enumerate(span) if t % 7 == 0 or t == AHEAD]
    p0 = float(px.iloc[-1])
    ix = lambda v: None if not np.isfinite(v) else sig(p0 * np.exp(v))    # in dollars, from today's price
    seen = p0 * np.exp(np.concatenate([path[np.isfinite(path)], own[np.isfinite(own)]]))
    date = lambda t: iso(now + pd.Timedelta(days=int(t)))
    names = [f"From {month(d)}" for _, d in days]
    state = {'cycles': len(days), 'days': [iso(d) for _, d in days], 'weights': [float(x) for x in w], 'after': after, 'before': before,
             'avg': float(np.expm1(avg[-1])), 'low': float(np.expm1(lo[-1])), 'high': float(np.expm1(hi[-1])), 'worst': float(np.expm1(fwd.min())),
             'higher': int((fwd[:, -1] > 0).sum()), 'price': float(px.iloc[-1])}
    where = f"day {after} after the halving" if after <= DAYS * (1 + SLACK) else f"{before} days before the next halving"
    mid = lambda t: f"{usd(p0 * np.exp(avg[t]))} ({pct(float(np.expm1(avg[t])))}), range {usd(p0 * np.exp(lo[t]))} to {usd(p0 * np.exp(hi[t]))}"
    return {'title': 'Earlier cycles from here', 'asof': iso(now), 'state': state,
            'question': 'What did BTC do in earlier cycles over the year after this day of the halving clock?',
            'facts': [['Today', f"BTC is {where}. The same day in earlier cycles: {', '.join(day(d) for _, d in days)}."],
                      ['What followed', f"Carried over to today's {usd(p0)}. After 3 months {mid(91)}. After 6 months {mid(182)}. After 12 months {mid(AHEAD)}. "
                                        f"{state['higher']} of {len(days)} cycles stood higher after 12 months; the deepest fall on the way was {pct(state['worst'])}, which would be {usd(p0 * (1 + state['worst']))}."],
                      ['How it is built', f"Every cycle is set to today's price on its day, taken as the mean over the seven start days around it. The average is the mean of the log paths; the latest cycle counts 1, each one before it half as much "
                                          f"({', '.join(f'{x:.0%}' for x in w)})."],
                      ['Own test', 'Built the same way on 413 earlier days since 2018, the average had the direction right on 80% of them but ran too high: what came was about 40% less. '
                                   'Its typical 12-month error was as large as assuming no change. On this day of the clock, the three earlier cycles each ended above the average of those before them (BT0148).'],
                      ['Good to know', f"{len(days)} cycles are few, and the oldest ran in a far smaller market. An average of the past, not a forecast."]],
            'chart': {'log': True, 'unit': 'usd', 'line': sig(p0), 'ticks': [m * 10 ** e for e in range(9) for m in (1, 2, 5) if seen.min() * .9 <= m * 10 ** e <= seen.max() * 1.15],
                      'series': [['BTC', INK], ['Weighted average of earlier cycles', 'wave', 2.5]] + [[n, SHADES[min(i, len(SHADES) - 1)], 1.25] for i, n in enumerate(names)],
                      'rows': [[date(span[i]), ix(own[i]) if span[i] <= 0 else None, ix(avg[i - RUN_IN]) if span[i] >= 0 else None] + [ix(p[i]) for p in path] for i in keep],
                      'span': [[date(span[i]), ix(lo[i - RUN_IN]), ix(hi[i - RUN_IN])] for i in keep if span[i] >= 0],
                      'band_names': [['Range of the cycles', 'gray']]}}
