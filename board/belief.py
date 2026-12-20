"""Is this time different: what well-known people on X say about the four-year cycle, counted by person.

cycle_belief.json is a maintained file: posts were read in full and sorted (BT0139, BT0143). It holds counts per month only,
no posts and no names. A month's count covers the three months up to its end. A row is: month, people saying the cycle
holds as before, and people saying this time is different, split into better, no direction and worse.
"As before" and "different" are the earlier counts "alive" and "dead".
"""
import os

import pandas as pd

from .common import iso, read_json

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def belief_model(src, path=None):
    meta = read_json(path or os.path.join(HERE, 'cycle_belief.json'))
    rows = [[iso(pd.Period(m, 'M').to_timestamp('M')), same, better, neutral, worse] for m, same, better, neutral, worse in meta['months']]
    _, same, better, neutral, worse = rows[-1]
    different = better + neutral + worse
    px = src.price('BTC')
    start = pd.Period(meta['months'][0][0], 'M').to_timestamp()
    w = px.loc[start:].resample('W-SUN').last().dropna()
    price = [[iso(d), round(float(v))] for d, v in w.items() if d <= px.index[-1]] + [[iso(px.index[-1]), round(float(px.iloc[-1]))]]
    return {'title': 'Is this time different?', 'asof': meta['asof'],
            'state': {'same': same, 'different': different, 'better': better, 'neutral': neutral, 'worse': worse,
                      'silent': meta['people'] - same - different, 'people': meta['people'],
                      'verdict': 'as before' if same > different else 'different' if different > same else 'split'},
            'question': 'Do the big names on X say this Bitcoin cycle is different, and which way: better or worse?',
            'facts': [[k, v] for k, v in meta['facts']],
            'stack': {'price': price, 'rows': rows, 'top': meta.get('top')}}
