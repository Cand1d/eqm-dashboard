"""Refreshes narratives.csv, the maintained file behind the Narratives chart. Run by hand, about once a month:

    pip install pytrends
    python tools/update_narratives.py            # fetches into tools/.narratives_cache, then writes narratives.csv
    python tools/update_narratives.py --no-fetch # only recompute from the cache

Not part of the daily build: Google Trends and GDELT lock out keyless clients for hours after a handful of requests.
Delete the cache to fetch everything again; otherwise only missing files are fetched. Measure and test: BT0133.
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import sys
import time

import numpy as np
import pandas as pd
import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# The ten story types and their words were fixed on 2026-12-18, before any of these series was fetched. Do not tune them.
WORDS = {'store': ['"store of value"', '"digital gold"', '"safe haven"'], 'pay': ['payment', 'payments', 'merchants', '"lightning network"'],
         'infl': ['inflation', '"money printing"', 'stimulus', 'debasement', '"federal reserve"'], 'inst': ['etf', 'institutional', '"wall street"', 'futures'],
         'state': ['"legal tender"', '"bitcoin reserve"', '"strategic reserve"', '"national reserve"', '"sovereign wealth"'],
         'reg': ['ban', 'crackdown', 'regulation', 'regulators', 'lawsuit'], 'fraud': ['fraud', 'scam', 'hack', 'bankruptcy', 'collapse', 'ponzi'],
         'halv': ['halving', 'halvening', 'scarcity', '"21 million"', '"stock-to-flow"'], 'alt': ['ethereum', 'altcoin', 'altcoins', 'ico', 'nft', 'defi', 'memecoin', 'dogecoin'],
         'energy': ['energy', 'electricity', 'carbon', 'emissions', 'climate']}
TRENDS = {'store': 'bitcoin store of value + bitcoin digital gold + bitcoin safe haven', 'pay': 'pay with bitcoin + bitcoin payment + accept bitcoin',
          'infl': 'bitcoin inflation + bitcoin money printing + bitcoin fed', 'inst': 'bitcoin etf + bitcoin futures + bitcoin institutional',
          'state': 'bitcoin legal tender + bitcoin reserve + bitcoin country', 'reg': 'bitcoin ban + bitcoin regulation + bitcoin illegal',
          'fraud': 'bitcoin scam + bitcoin hack + bitcoin fraud', 'halv': 'bitcoin halving + bitcoin halvening + bitcoin supply',
          'alt': 'bitcoin ethereum + bitcoin altcoin + bitcoin dogecoin', 'energy': 'bitcoin energy + bitcoin electricity + bitcoin environment'}
JOINT = (['store', 'pay', 'infl', 'inst'], ['state', 'reg', 'fraud', 'halv'], ['alt', 'energy', 'inst', 'reg'])     # each with 'fraud' as the common anchor
K = list(WORDS)


class Cache:
    def __init__(self, path):
        self.path = path
        os.makedirs(path, exist_ok=True)

    def has(self, name):
        return os.path.exists(f'{self.path}/{name}.json')

    def load(self, name):
        with open(f'{self.path}/{name}.json', encoding='utf-8') as f:
            return json.load(f)

    def save(self, name, obj):
        with open(f'{self.path}/{name}.json', 'w', encoding='utf-8') as f:
            json.dump(obj, f)


def get(url, params, tries=12, wait=45):
    for i in range(tries):
        try:
            r = requests.get(url, params=params, timeout=90, headers={'User-Agent': 'bitcoin-cycle-board/1.0 (research script)'})
            if r.ok and r.text.strip().startswith(('{', '[')):
                return r.json()
            print('   retry', r.status_code, r.text[:70].replace('\n', ' '))
        except Exception as e:
            print('   retry', e)
        time.sleep(wait * (i + 1))
    raise RuntimeError(f'no answer from {url}')


def fetch(c, end):
    """GDELT: English online news that mention bitcoin and one of a type's words. Trends: each query alone, plus three joint pulls for scale.
    Hacker News: every story with bitcoin in its title."""
    for k, q in [('all', 'bitcoin')] + [(k, 'bitcoin (' + ' OR '.join(w) + ')') for k, w in WORDS.items()]:
        if not c.has(f'gdelt_{k}'):
            c.save(f'gdelt_{k}', get('https://api.gdeltproject.org/api/v2/doc/doc', dict(query=q + ' sourcelang:english', mode='timelinevolraw', format='json',
                                                                                          startdatetime='20170101000000', enddatetime=end.replace('-', '') + '000000')))
            print('gdelt', k)
            time.sleep(12)
    from pytrends.request import TrendReq
    pulls = [(f'trends_solo_{k}', [TRENDS[k]]) for k in K] + [(f'trends_joint_{i}', [TRENDS[k] for k in dict.fromkeys(g + ['fraud'])]) for i, g in enumerate(JOINT)]
    for name, terms in pulls:
        if c.has(name):
            continue
        for i in range(5):
            try:
                p = TrendReq(hl='en-US', tz=0, timeout=(10, 40))
                p.build_payload(terms, timeframe=f'2010-01-01 {end}', geo='')
                d = p.interest_over_time()
                c.save(name, {'terms': terms, 'fetched': dt.datetime.utcnow().isoformat(), 'index': [str(x.date()) for x in d.index], 'data': {t: [int(v) for v in d[t]] for t in terms}})
                print(name)
                time.sleep(45)
                break
            except Exception as e:
                print('   retry', name, str(e)[:70])
                time.sleep(150 * (i + 1))
        else:
            raise RuntimeError(f'Google Trends did not answer for {name}')
    for y in range(2009, int(end[:4]) + 1):
        if c.has(f'hn_{y}') and y < int(end[:4]):
            continue
        out = []

        def pull(q, a, b):
            j = get('https://hn.algolia.com/api/v1/search_by_date', dict(query=q, tags='story', restrictSearchableAttributes='title', typoTolerance='false', hitsPerPage=1000,
                                                                         numericFilters=f'created_at_i>={a},created_at_i<{b}'), wait=3)
            if j['nbHits'] > len(j['hits']) and b - a > 86400:
                pull(q, a, (a + b) // 2)
                pull(q, (a + b) // 2, b)
            else:
                out.extend([h['objectID'], h['created_at'][:10], h.get('title') or '', h.get('points') or 0] for h in j['hits'])
        for m in range(1, 13):
            a = int(dt.datetime(y, m, 1, tzinfo=dt.timezone.utc).timestamp())
            b = int(dt.datetime(y + (m == 12), m % 12 + 1, 1, tzinfo=dt.timezone.utc).timestamp())
            for q in ('bitcoin', 'btc'):
                pull(q, a, b)
        c.save(f'hn_{y}', list({r[0]: r for r in out}.values()))
        print('hn', y)


def counts(c):
    """Monthly hits per type and source."""
    g = pd.DataFrame({k: pd.Series({pd.Timestamp(x['date'][:8]): x['value'] for x in c.load(f'gdelt_{k}')['timeline'][0]['data']}) for k in K}).fillna(0)
    gdelt = g.groupby(g.index.to_period('M')).sum()
    rows = [r for f in sorted(glob.glob(f'{c.path}/hn_*.json')) for r in c.load(os.path.basename(f)[:-5])]
    t = pd.DataFrame(rows, columns=['id', 'date', 'title', 'points']).drop_duplicates('id')
    t = t[t.title.str.contains(r'\b(?:bitcoins?|btc)\b', case=False, regex=True)]
    month = pd.to_datetime(t.date).dt.to_period('M')
    words = lambda w: re.compile(r'\b(?:' + '|'.join(re.escape(x.strip('"')).replace(r'\ ', r'[\s-]+') for x in w) + r')\b', re.I)
    hn = pd.DataFrame({k: t.title.str.contains(words(w)).astype(int) for k, w in WORDS.items()}).groupby(month.values).sum()
    solo = {}
    for k in K:
        j = c.load(f'trends_solo_{k}')
        s = pd.Series(j['data'][TRENDS[k]], index=pd.PeriodIndex(j['index'], freq='M')).astype(float)
        total, n = pd.Series(0.0, index=s.index), pd.Series(0.0, index=s.index)
        # optional finer pulls over five-year windows (BT0133 has them for 2014 to 2018), rescaled to the full series; used only when all types have them
        for f in sorted(f for f in glob.glob(f'{c.path}/trends_win_{k}_*.json') if all(os.path.exists(f.replace(f'_{k}_', f'_{q}_')) for q in K)):
            w = c.load(os.path.basename(f)[:-5])
            x = pd.Series(w['data'][TRENDS[k]], index=pd.to_datetime(w['index'])).astype(float)
            x = x.groupby(x.index.to_period('M')).mean()
            i = x.index.intersection(s.index)
            if x[i].sum() > 0 and s[i].sum() > 0:
                total[i] += x[i] * s[i].sum() / x[i].sum()
                n[i] += 1
        solo[k] = (total / n).where(n > 0, s)
    scale = {}
    for i in range(len(JOINT)):
        j = c.load(f'trends_joint_{i}')
        peak = {k: max(j['data'][TRENDS[k]]) for k in K if TRENDS[k] in j['data']}
        for k, v in peak.items():
            if k not in scale or k == 'fraud':
                scale.setdefault(k, []).append(v / max(peak['fraud'], 1))
    trends = pd.DataFrame({k: solo[k] / max(solo[k].max(), 1) * np.mean(scale[k]) * 100 for k in K})
    return {'trends': (trends, 10), 'hn': (hn, 30), 'gdelt': (gdelt, 30)}


def measure(c, last):
    """Share = a type's hits over the hits of all ten types, per source, for months with enough hits; then the mean over sources.
    Lift = share over its own mean of the 36 months before (at least 24), per source; then the geometric mean over sources."""
    idx = pd.period_range('2010-01', last, freq='M')
    share = {n: (x.loc[:last].div(x.loc[:last].sum(axis=1), axis=0).where(x.loc[:last].sum(axis=1) >= least)).reindex(idx) for n, (x, least) in counts(c).items()}
    have = sum(s.notna().any(axis=1).astype(int) for s in share.values())
    mean = sum(s.fillna(0) for s in share.values()).div(have.replace(0, np.nan), axis=0)
    logs = [np.log((s / s.shift(1).rolling(36, min_periods=24).mean()).where(lambda v: v > 0)) for s in share.values()]
    n = sum(x.notna().astype(int) for x in logs)
    lift = np.exp(sum(x.fillna(0) for x in logs) / n.replace(0, np.nan))
    out = mean.round(4).add_prefix('share_').join(lift.round(3).add_prefix('lift_'))
    out['sources'] = have
    return out.loc['2013-01':]


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--cache', default=os.path.join(ROOT, 'tools', '.narratives_cache'))
    ap.add_argument('--no-fetch', action='store_true')
    ap.add_argument('--end', default=str(dt.date.today() - dt.timedelta(days=1)))
    a = ap.parse_args()
    cache = Cache(a.cache)
    if not a.no_fetch:
        fetch(cache, a.end)
    last = pd.Period(a.end, 'M') - (0 if (pd.Timestamp(a.end) + pd.Timedelta(days=1)).day == 1 else 1)     # the last full month
    table = measure(cache, last)
    table.to_csv(os.path.join(ROOT, 'narratives.csv'))
    print(f'narratives.csv: {len(table)} months to {last}')
