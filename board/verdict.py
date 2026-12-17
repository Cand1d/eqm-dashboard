"""The sentence at the top of the page. It follows from three readings only:

  zone       Price-to-Volatility rank: under 25 bottom zone, 25 to 75 middle, 75 and over top zone (the chart's own lines)
  direction  last Friday close above or below BTC's 20-week average
  clock      whether the halving clock's window says the same

Financial conditions add a remark, they never change the zone. The wave, the low line and EQM do not enter.
"""
import pandas as pd

from .common import day, month, usd

HEAD = {('low', False): 'In the bottom zone.', ('low', True): 'Turning up from the bottom zone.',
        ('mid', True): 'In the middle, heading up.', ('mid', False): 'In the middle, heading down.',
        ('high', True): 'In the top zone.', ('high', False): 'Turning down from the top zone.'}
NAME = {'low': 'Bottom zone', 'mid': 'Middle', 'high': 'Top zone'}


def zone(rank):
    return 'low' if rank < 25 else 'high' if rank >= 75 else 'mid'


def verdict(rank, up, trend_line, price, high, high_date, low, low_date, windows, tight, now):
    """windows: {'low': [from, to], 'top': [from, to]} of the halving clock. low: lowest close since the high."""
    z, now = zone(rank), pd.Timestamp(now)
    fall = 1 - price / high
    s = []
    if fall < 0.005:
        s.append(f'BTC is at {usd(price)}, its highest close so far.' if price >= high else f'BTC is at {usd(price)}, right at its high.')
    else:
        s.append(f'BTC is at {usd(price)}, {fall:.0%} below its high of {month(high_date)}.')
    if 1 - low / high >= 0.40 and (z == 'low' or not up):    # only a fall of cycle size has a low worth naming
        s.append(f'The low of {usd(low)} on {day(low_date)} ' + ('has held, and BTC is back above its 20-week average.' if up else 'is not confirmed yet.'))
    opened = [k for k in ('low', 'top') if pd.Timestamp(windows[k][0]) <= now <= pd.Timestamp(windows[k][1])]
    k = opened[0] if opened else min(('low', 'top'), key=lambda q: windows[q][0])
    if opened:
        fits = (k == 'low' and z == 'low') or (k == 'top' and z == 'high')
        s.append(f"The halving clock {'agrees' if fits else 'is ahead of the price' if z == 'mid' else 'says otherwise'}: its {k} window is open until {month(windows[k][1])}.")
    else:
        s.append(f"The halving clock has its next {k} window from {month(windows[k][0])}.")
    check = f"Next check: a weekly close {'below' if up else 'above'} the 20-week average, now {usd(trend_line)}."
    if tight is not None and tight < 50:
        check += ' Financial conditions are loose, a poor time to add.'
    elif tight is not None:
        check += ' Financial conditions are no reason to hold back.'
    return {'zone': z, 'name': NAME[z], 'up': up, 'head': HEAD[(z, up)], 'text': ' '.join(s), 'check': check}
