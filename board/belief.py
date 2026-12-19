"""Four-year cycle, alive or dead: what well-known people on X say, counted by person.

cycle_belief.json is a maintained file: posts were read and sorted by hand (BT0139). It holds counts per month only,
no posts and no names. A month's count covers the three months up to its end.
"""
import os

import pandas as pd

from .common import iso, read_json

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIN = 5                                                               # people with a view needed for a share


def belief_model(src, path=None):
    meta = read_json(path or os.path.join(HERE, 'cycle_belief.json'))
    rows = []
    for m, alive, dead in meta['months']:
        end = pd.Period(m, 'M').to_timestamp('M')
        rows.append([iso(end), alive, dead, round(alive / (alive + dead), 3) if alive + dead >= MIN else None])
    _, alive, dead, _ = rows[-1]
    px = src.price('BTC')
    start = pd.Period(meta['months'][0][0], 'M').to_timestamp()
    w = px.loc[start:].resample('W-SUN').last().dropna()
    price = [[iso(d), round(float(v))] for d, v in w.items() if d <= px.index[-1]] + [[iso(px.index[-1]), round(float(px.iloc[-1]))]]
    return {'title': 'Four-year cycle: alive or dead?', 'asof': meta['asof'],
            'state': {'alive': alive, 'dead': dead, 'silent': meta['people'] - alive - dead, 'people': meta['people'],
                      'verdict': 'alive' if alive > dead else 'dead' if dead > alive else 'split'},
            'question': "Do the big names say Bitcoin's four-year cycle still holds?",
            'facts': [[k, v] for k, v in meta['facts']],
            'split': {'price': price, 'rows': rows, 'top': meta.get('top')}}
