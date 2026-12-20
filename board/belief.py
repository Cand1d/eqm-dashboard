"""Is this time different: what well-known people on X say about this Bitcoin cycle, and why, counted by person.

cycle_belief.json is a maintained file: posts were read in full and sorted by fixed written rules (BT0139, BT0145).
It holds counts only, no posts and no names. Per period: how many people say the cycle runs as before, and how many
say this time is different (better, no direction, worse); and per reason how many people gave it, by direction.
A person counts once in the votes, and once in every reason they gave.
"""
import os

from .common import read_json

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REASONS = [('cycle_clock', 'The four-year rhythm is over'), ('liquidity_macro', 'Liquidity and macro drive it'), ('institutions_etf', 'Institutions and ETFs'),
           ('maturity', 'A mature asset, calmer moves'), ('states_policy', 'States and policy'), ('other_assets', 'Other assets take over'),
           ('technical_risk', 'Technical risk (quantum)'), ('treasury_companies', 'Companies holding Bitcoin'), ('valuation_model', 'A valuation model'), ('other', 'Other reasons')]


def belief_model(path=None):
    meta = read_json(path or os.path.join(HERE, 'cycle_belief.json'))
    same, better, opened, worse = meta['votes'][-1]
    different = better + opened + worse
    rows = [[name, meta['theses'][key]] for key, name in REASONS if any(sum(c) for c in meta['theses'].get(key, []))]
    return {'title': 'Is this time different?', 'asof': meta['asof'],
            'state': {'same': same, 'different': different, 'better': better, 'open': opened, 'worse': worse, 'people': meta['people'],
                      'verdict': 'as before' if same > different else 'different' if different > same else 'split'},
            'question': 'Do the big names on X say this Bitcoin cycle is different, which way, and why?',
            'facts': [[k, v] for k, v in meta['facts']],
            'theses': {'cols': [p['name'] for p in meta['periods']], 'short': [p['short'] for p in meta['periods']],
                       'same': [v[0] for v in meta['votes']], 'rows': rows}}
