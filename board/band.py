"""100-week band: the price against its 100-week average, the line 50% below it and the line 100% above it.

The chart came to us without a source; own rebuild (BT0141). The average is an EMA over 100 weekly closes (Sunday);
inside the running week the day's close stands in for the week's. Matched to the published figure within 0.1%.
The upper line is our addition: double the average, the mirror image of half the average on a log scale.
"""
import pandas as pd

from .common import GRAY, HIGH, INK, LOW, iso, off, rows, usd, weekly

START = '2012-07-01'                                                 # from here the average has its 100 weeks
DEEP = (0.2, 0.3, 0.4)                                               # "more than 20% below" and so on
HIGH_UP = 1.0                                                        # "more than 100% above": the outliers to the upside
GAP = 180                                                            # days without a deep day that separate two bear markets


def ema100(px):
    w = px.resample('W-SUN').last().dropna()
    e = w.ewm(span=100, adjust=False).mean()
    a = 2 / 101
    return a * px + (1 - a) * e.shift(1).reindex(px.index, method='bfill')


def stretches(r, level=DEEP[0], above=False, gap=GAP):
    """Bear markets: groups of days more than `level` below the average, split where half a year passes without one.
    With above=True the same for days more than `level` above it."""
    days = r.index[r > level] if above else r.index[r < -level]
    out = []
    for d in days:
        if out and (d - out[-1][-1]).days <= gap:
            out[-1].append(d)
        else:
            out.append([d])
    return out


def band(src, lows=()):
    px = src.price('BTC')
    px = px.reindex(pd.date_range(px.index[0], px.index[-1], freq='D')).ffill()
    e = ema100(px)
    r = (px / e - 1).loc[START:]
    px, e = px.loc[START:], e.loc[START:]
    bears = [{'low': iso(r.loc[g[0]:g[-1]].idxmin()), 'deepest': float(r.loc[g[0]:g[-1]].min()),
              'days': [int((r.loc[g[0]:g[-1]] < -t).sum()) for t in DEEP], 'open': g[-1] == r.index[-1]} for g in stretches(r)]
    big = [b for b in bears if b['days'][0] >= 30]                   # March 2020 was eight days
    ups = [{'top': iso(r.loc[g[0]:g[-1]].idxmax()), 'highest': float(r.loc[g[0]:g[-1]].max()), 'days': int((r.loc[g[0]:g[-1]] > HIGH_UP).sum())}
           for g in stretches(r, HIGH_UP, above=True, gap=365)]            # a bull market pauses longer than a bear market
    runs = []
    for flag, colour in ((r < -DEEP[0], LOW), (r > HIGH_UP, HIGH)):
        start, prev = None, None
        for d, on in flag.items():
            if on and start is None:
                start = d
            if not on and start is not None:
                runs.append([iso(start), iso(prev), colour])
                start = None
            prev = d
        if start is not None:
            runs.append([iso(start), iso(prev), colour])
    runs.sort()
    now, line = float(r.iloc[-1]), float(e.iloc[-1] / 2)
    up_now = ups[-1]['days'] if ups and now > HIGH_UP else 0
    cur = big[-1] if big and big[-1]['open'] else None
    past = [b for b in big if b is not cur]
    year = lambda b: b['low'][:4]
    lows = [d for d in lows if pd.Timestamp(d) in px.index]
    return {'title': '100-week band', 'asof': iso(px.index[-1]),
            'state': {'vs_avg': now, 'avg': float(e.iloc[-1]), 'line': line, 'upper': float(e.iloc[-1] * 2), 'days': cur['days'][0] if cur else 0,
                      'past': [b['days'][0] for b in past], 'bears': big, 'days_above': up_now, 'bulls': ups},
            'question': 'How far below its 100-week average is BTC, and for how long?',
            'facts': [['Today', f"Average {usd(e.iloc[-1])}, BTC {off(now)}. The line 50% below is at {usd(line)}, the line 100% above at {usd(e.iloc[-1] * 2)}."],
                      ['Days this deep', 'More than 20%, 30% and 40% below the average: ' + '; '.join(f"{'now' if b is cur else year(b)} {b['days'][0]}, {b['days'][1]} and {b['days'][2]} days" for b in big) + '.'],
                      ['Days this high', 'More than 100% above the average: ' + ', '.join(f"{u['top'][:4]} {u['days']} days" for u in ups) + '. The outliers shrink from cycle to cycle: the tops of 2013 and 2017 stood at six to nine times the average, the top of 2021 at twice, the top of 2025 only 49% above.'],
                      ['Own test', 'The upper line is no ceiling and no signal to sell: after the first close above it the price kept rising for months in four of five cases. The 50% line was drawn with hindsight. On daily closes it broke by one day in January 2015 and has held since, by 4 to 11%. Forty percent below was broken in every bear market. The distance to the average says almost the same as the realized floor (rank correlation 0.98), so it adds a count of days, not a new signal (BT0141).'],
                      ['Source', 'A chart sent to us without author; own rebuild.']],
            'chart': {'log': True, 'unit': 'usd', 'ranges': True, 'series': [['BTC', INK], ['100-week average', GRAY], ['50% below', LOW], ['100% above', HIGH]],
                      'rows': rows(weekly(px.index, lows), px, e, e / 2, e * 2), 'bands': runs, 'band_names': [['More than 20% below', LOW], ['More than 100% above', HIGH]],
                      'dots': [[iso(pd.Timestamp(d)), float(px.loc[d]), LOW] for d in lows], 'dot_names': [['Cycle low', LOW]]}}
