"""The answer at the top of the page. It follows from two readings only:

  zone       Price-to-Volatility rank: under 25 bottom zone, 25 to 75 middle, 75 and over top zone (the chart's own lines)
  direction  last Friday close above or below BTC's 20-week average

The halving clock, financial conditions, the wave, the low line and EQM do not enter; they stand next to it as charts.
"""
import pandas as pd

from .common import month, usd

HEAD = {('low', False): 'In the bottom zone.', ('low', True): 'Turning up from the bottom zone.',
        ('mid', True): 'In the middle, heading up.', ('mid', False): 'In the middle, heading down.',
        ('high', True): 'In the top zone.', ('high', False): 'Turning down from the top zone.'}
NAME = {'low': 'Bottom zone', 'mid': 'Middle', 'high': 'Top zone'}


def zone(rank):
    return 'low' if rank < 25 else 'high' if rank >= 75 else 'mid'


def verdict(rank, up, trend_line, price, high, high_date, low, low_date, now):
    """low: lowest close since the high. Returns the headline, one line on the price and the next check."""
    z, now, low_date = zone(rank), pd.Timestamp(now), pd.Timestamp(low_date)
    if price >= high * 0.995:
        text = f'BTC {usd(price)}, ' + ('its highest close so far.' if price >= high else 'right at its high.')
    else:
        text = f'BTC {usd(price)}, {1 - price / high:.0%} below its {month(high_date)} high.'
    if 1 - low / high >= 0.40 and (z == 'low' or not up):    # only a fall of cycle size has a low worth naming
        when = f'{low_date:%b}\u00a0{low_date.day}' + (f', {low_date.year}' if (now - low_date).days > 300 else '')
        text += f' The low of {usd(low)} on {when} has held.' if up else f' Low so far {usd(low)} on {when}.'
    check = f"Turns {'down' if up else 'up'} on a weekly close {'below' if up else 'above'} {usd(trend_line)}."
    return {'zone': z, 'name': NAME[z], 'up': up, 'head': HEAD[(z, up)], 'text': text, 'check': check}
