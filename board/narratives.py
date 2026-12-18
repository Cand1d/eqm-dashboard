"""Narratives: which stories about Bitcoin get unusual attention, measured and not picked.

The measure and its test are BT0133. narratives.csv is a maintained file (tools/update_narratives.py): Google Trends and
GDELT throttle keyless clients for minutes at a time, so the daily build does not call them.
"""
import os

import numpy as np
import pandas as pd

from .common import iso, read_json

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NAMES = {'store': 'Store of value', 'pay': 'Payments', 'infl': 'Inflation', 'inst': 'Institutions, ETF', 'state': 'States, reserves',
         'reg': 'Regulation, bans', 'fraud': 'Fraud, collapse', 'halv': 'Halving, scarcity', 'alt': 'Altcoins', 'energy': 'Energy'}


def narratives_model(clock=None):
    d = pd.read_csv(os.path.join(HERE, 'narratives.csv'), index_col=0)
    meta = read_json(os.path.join(HERE, 'narratives.json'))
    lift = d[[f'lift_{k}' for k in NAMES]].dropna(how='all')
    share = d[[f'share_{k}' for k in NAMES]].loc[lift.index]
    now = lift.iloc[-3:].mean().sort_values(ascending=False)          # the last three full months
    first, second = (k[5:] for k in now.index[:2])
    months = list(lift.index)
    end = pd.Period(months[-1], 'M').to_timestamp('M')
    cell = lambda v, n: None if pd.isna(v) else round(float(v), n)
    return {'title': 'Narratives', 'asof': iso(end),
            'state': {'top': first, 'top_name': NAMES[first], 'lift': float(now.iloc[0]), 'second': second, 'second_name': NAMES[second],
                      'second_lift': float(now.iloc[1]), 'months': months[-3:]},
            'question': 'Which stories about Bitcoin get more attention than usual?',
            'facts': [[k, v] for k, v in meta['facts']],
            'heat': {'months': months, 'rows': [[NAMES[k], [cell(v, 2) for v in lift[f'lift_{k}']], [cell(v, 3) for v in share[f'share_{k}']]] for k in NAMES],
                     'sources': [int(v) for v in d['sources'].loc[lift.index]],
                     'turns': [] if clock is None else [[iso(dd), 'low' if k == 'low' else 'high'] for k, dd in clock.turns() if iso(dd)[:7] >= months[0]],
                     'windows': [] if clock is None else [[iso(w['from']), iso(w['to']), 'low' if w['kind'] == 'low' else 'high'] for w in clock.windows
                                                         if iso(w['to'])[:7] >= months[0] and w['from'] <= end]}}
