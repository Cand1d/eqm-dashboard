"""Small helpers shared by the models: formatting, weekly thinning, HTTP."""
import json
import time

import pandas as pd
import requests

LOW, HIGH, INK, GRAY = 'low', 'high', 'ink', 'gray'          # colour roles, resolved in web/app.js


def read_json(path):
    with open(path, encoding='utf-8') as f:
        return json.load(f)


def get(url, timeout=60, tries=3):
    """GET with retries. Plain requests defaults on purpose: FRED drops clients that claim to be a browser."""
    for i in range(tries):
        try:
            r = requests.get(url, timeout=timeout)
            r.raise_for_status()
            return r
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(3 * (i + 1))


def coinmetrics(asset, metrics, start='2009-01-03'):
    """Daily metrics from the Coin Metrics community API, as a frame of floats."""
    url = ('https://community-api.coinmetrics.io/v4/timeseries/asset-metrics'
           f'?assets={asset}&metrics={metrics}&frequency=1d&start_time={start}&page_size=10000')
    rows = []
    while url:
        j = get(url).json()
        rows += j['data']
        url = j.get('next_page_url')
    df = pd.DataFrame(rows)
    df.index = pd.to_datetime(df['time']).dt.tz_localize(None).dt.normalize()
    return df[metrics.split(',')].apply(pd.to_numeric, errors='coerce')


def iso(d):
    return pd.Timestamp(d).strftime('%Y-%m-%d')


def day(d):
    d = pd.Timestamp(d)
    return f'{d:%b}\u00a0{d.day}, {d.year}'


def month(d):
    return f'{pd.Timestamp(d):%b %Y}'


def usd(v):
    if v >= 1e4:
        return f'${round(v / 100) * 100:,.0f}'
    return f'${v:,.0f}' if v >= 100 else f'${v:,.2f}'


def pct(v):
    return '0%' if abs(v) < .005 else f'{v:+.0%}'.replace('-', '\u2212')


def off(v):
    """12% above / 12% below."""
    return f"{abs(v):.0%} {'above' if v >= 0 else 'below'}"


def sig(v, n=4):
    return None if v is None or pd.isna(v) else float(f'{float(v):.{n}g}')


def weekly(index, keep=()):
    """Every seventh day counted back from the last one, plus the dates in keep: what the charts draw."""
    n, keep = len(index), {pd.Timestamp(k) for k in keep}
    return [d for i, d in enumerate(index) if (n - 1 - i) % 7 == 0 or d in keep]


def rows(dates, *series, n=4):
    return [[iso(d)] + [sig(s.get(d), n) for s in series] for d in dates]
