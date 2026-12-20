"""Is this time different? The running cycle against the three before it, on the board's own yardsticks.

"Better than before" is the supercycle claim, "worse than before" the claim that the power law is broken. A yardstick
counts as different when the running cycle lies outside the range of the earlier cycles by more than one point
(BT0142). Three earlier cycles are few, and the running one is not over: its values are "so far".
"""
import pandas as pd

from . import band, path
from .common import iso

SPAN = 760          # days after the top that the chart shows
STEP = 2
SAME, BETTER, WORSE = 'as before', 'better', 'worse'


def different(src, clock):
    px = clock.px.reindex(pd.date_range(clock.px.index[0], clock.px.index[-1], freq='D')).ffill()
    now, tops, lows = px.index[-1], clock.tops[-4:], clock.lows[-4:]
    halvings = [h for h in clock.halvings if h <= now]
    r = px / band.ema100(px) - 1
    cm = src.onchain()
    floor = (0.85 * cm['rc'] / 21e6).reindex(px.index).ffill()
    rows = []
    for i, (t, l) in enumerate(zip(tops, lows)):
        h = max(x for x in halvings if x <= t['date'])
        known = clock.lows[:len(clock.lows) - 4 + i]                  # the lows that were known before this one
        end = pd.Timestamp(f'{h.year + 1}-12-31')
        rows.append({'year': t['date'].year, 'top': t, 'low': l,
                     'halving_to_top': (t['date'] - h).days, 'fall': l['price'] / t['price'] - 1, 'top_to_low': (l['date'] - t['date']).days,
                     'vs_prev_top': l['price'] / clock.tops[-5 + i]['price'] - 1,
                     'vs_line': l['price'] / float(path.low_line(known)(l['h'])) - 1 if len(known) >= 2 else None,
                     'vs_floor': float(l['price'] / floor[l['date']] - 1), 'vs_avg': float(r.loc[t['date']:l['date']].min()),
                     'year_after': float(px[end] / px[end - pd.DateOffset(years=1)] - 1) if end <= now else None,
                     'high_before_halving': bool(px.loc[h - pd.Timedelta(days=365):h].max() >= px.loc[:h - pd.Timedelta(days=365)].max())})
    cur, old = rows[-1], rows[:-1]

    def judge(key, higher_is_better, slack):
        vals = [o[key] for o in old if o[key] is not None]
        v, lo, hi = cur[key], min(vals), max(vals)
        if v is None:
            return None
        verdict = SAME if lo - slack <= v <= hi + slack else (BETTER if (v > hi) == higher_is_better else WORSE)
        return {'key': key, 'now': v, 'lo': lo, 'hi': hi, 'verdict': verdict}
    checks = [c for c in (judge('halving_to_top', True, 10), judge('fall', True, .01), judge('top_to_low', False, 10), judge('vs_prev_top', True, .01),
                          judge('vs_line', True, .01), judge('vs_floor', True, .01), judge('vs_avg', True, .01), judge('year_after', True, .01)) if c]
    v = {c['key']: c for c in checks}
    count = {k: sum(c['verdict'] == k for c in checks) for k in (SAME, BETTER, WORSE)}
    pc = lambda x: f'{abs(x):.0%}'
    span = lambda c, f=pc: f"{f(c['lo'])} to {f(c['hi'])}" if c['key'] not in ('fall', 'vs_avg') else f"{f(c['hi'])} to {f(c['lo'])}"
    days = lambda c: f"{c['lo']:.0f} to {c['hi']:.0f}"
    supercycle = not (v['halving_to_top']['verdict'] == SAME and cur['fall'] <= -.5)
    line_broken = v['vs_line']['verdict'] == WORSE
    status = ('A supercycle so far' if supercycle else f"No supercycle: top on the clock, then a fall of {pc(cur['fall'])}") + '. ' + \
             (f"The line of cycle lows is broken by {pc(cur['vs_line'])}" if line_broken else 'The line of cycle lows holds')
    below = lambda x: f"{pc(x)} {'under' if x < 0 else 'above'}"
    facts = [['Supercycle?', ('Not ruled out yet. ' if supercycle else 'No. ') + f"The top came {cur['halving_to_top']} days after the halving (earlier {', '.join(str(o['halving_to_top']) for o in old)}). "
              f"The fall is {pc(cur['fall'])} so far, milder than before ({span(v['fall'])}), but a bear market."],
             ['Power law broken?', (f"The line through the earlier cycle lows, yes: the low so far is {below(cur['vs_line'])} it, and the two lows before missed it by {pc(max(abs(v['vs_line']['lo']), abs(v['vs_line']['hi'])))} at most. "
                                    if line_broken else f"No: the low so far is {below(cur['vs_line'])} the line through the earlier cycle lows, within earlier misses. ")
              + f"The realized floor (low {below(cur['vs_floor'])} it) and the 100-week average (deepest {pc(cur['vs_avg'])} below) {'held as in earlier cycles' if v['vs_floor']['verdict'] == SAME and v['vs_avg']['verdict'] == SAME else 'did not both hold as before'}."],
             ['Also different', f"The low came {'later' if cur['top_to_low'] > v['top_to_low']['hi'] else 'on time'}: {cur['top_to_low']} days after the top (earlier {days(v['top_to_low'])}). "
              f"It lies {below(cur['vs_prev_top'])} the top of the cycle before; {old[-1]['year'] + 1} was the first low under an earlier top. "
              + (f"{halvings[-1].year + 1} was the first year after a halving to end lower ({cur['year_after']:+.0%}). " if cur['year_after'] is not None and cur['year_after'] < 0 and all(o['year_after'] > 0 for o in old) else '')
              + ('And for the first time the price made a new high before the halving.' if cur['high_before_halving'] and not any(o['high_before_halving'] for o in old) else '')],
             ['Count', f"Of {len(checks)} yardsticks {count[SAME]} read as before, {count[BETTER]} better and {count[WORSE]} worse. Three earlier cycles are few, and this one is not over: its values are so far."]]
    paths = [[str(x['year']), [round(float(p / x['top']['price']), 4) for p in px.loc[x['top']['date']:x['top']['date'] + pd.Timedelta(days=SPAN)].iloc[::STEP]]] for x in rows]
    return {'title': 'Is this time different?', 'asof': iso(now),
            'state': {'status': status, 'count': count, 'supercycle': supercycle, 'line_broken': line_broken, 'day': (now - cur['top']['date']).days,
                      'checks': checks},
            'question': 'Does this cycle run outside the range of the three before it, for better or for worse?',
            'facts': facts,
            'overlay': {'step': STEP, 'span': SPAN, 'paths': paths, 'lows': [[str(x['year']), x['top_to_low'], round(x['low']['price'] / x['top']['price'], 4)] for x in rows]}}
