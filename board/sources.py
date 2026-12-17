"""All outside data. Each source is fetched once per build; a failure is remembered and raised to every model that
needs it, so one dead feed never takes down the models that can do without it."""
import io
import os

import numpy as np
import pandas as pd

from .common import coinmetrics, get

COINS = {
    'BTC': {'symbol': 'BTC-USD', 'genesis': '2009-01-03', 'min_window': 365, 'rolling': 730, 'from': '2014-01-01'},
    'SOL': {'symbol': 'SOL-USD', 'genesis': '2020-03-16', 'min_window': 180, 'rolling': 365, 'from': '2021-01-01'},
    'SUI': {'symbol': 'SUI20947-USD', 'genesis': '2023-05-03', 'min_window': 90, 'rolling': 180, 'from': '2023-09-01'},
}
EARLY = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'btc_early.csv')
# (date, block height at that day's close): last resort when both height feeds are down
BLOCK_ANCHORS = [('2009-01-03', 0), ('2011-11-18', 153884), ('2012-11-28', 210000), ('2015-01-14', 338981),
                 ('2016-07-09', 420000), ('2018-12-15', 554002), ('2020-05-11', 630000), ('2022-11-09', 762494),
                 ('2024-04-20', 840000), ('2026-06-30', 956140)]


def yahoo(symbol, start='2010-01-01'):
    import yfinance as yf
    raw = yf.download(symbol, start=start, progress=False)
    if raw is None or not len(raw):
        raise RuntimeError(f'yfinance returned nothing for {symbol}')
    if isinstance(raw.columns, pd.MultiIndex):
        raw.columns = raw.columns.get_level_values(0)
    raw.index = raw.index.tz_localize(None)
    return raw['Close'].dropna().astype(float).sort_index()


def supply_to_height(s):
    """Block height from coins issued, through the subsidy schedule (50 BTC halving every 210,000 blocks)."""
    s = np.asarray(s, float)
    h = np.zeros_like(s)
    lo = 0.0
    for e in range(8):
        sub = 50.0 / 2 ** e
        hi = lo + sub * 210000
        m = (s <= hi) & ((s > lo) if e else True)
        h[m] = e * 210000 + (s[m] - lo) / sub - 1
        lo = hi
    return h


def heights_blockchain():
    """Block height at the close (24:00 UTC) of each day, from blockchain.com's coin-supply series."""
    v = get('https://api.blockchain.info/charts/total-bitcoins?timespan=all&sampled=false&format=json').json()['values']
    ts = pd.to_datetime([p['x'] for p in v], unit='s')
    h = pd.Series(supply_to_height([p['y'] for p in v]), index=ts).groupby(level=0).last()
    d = pd.date_range(h.index.min().normalize(), h.index.max().normalize(), freq='D')
    # a day's value is the height at 00:00 UTC, so the close of day d is the value of d + 1
    return h.reindex(h.index.union(d)).interpolate('time').reindex(d).shift(-1).dropna().cummax()


def heights_coinmetrics():
    n = coinmetrics('btc', 'BlkCnt')['BlkCnt'].dropna()
    return n.cumsum() - 1


def heights_anchors():
    a = pd.Series({pd.Timestamp(d): float(h) for d, h in BLOCK_ANCHORS}).sort_index()
    d = pd.date_range(a.index.min(), a.index.max(), freq='D')
    return a.reindex(a.index.union(d)).interpolate('time').reindex(d)


class Sources:
    """Lazy, cached access. BOARD_FAIL=yahoo,fred,... makes the named feeds fail, to rehearse an outage."""

    def __init__(self, fixed=None, fail=None):
        self._got = dict(fixed or {})
        self._err = {}
        self.fail = set(filter(None, (fail if fail is not None else os.environ.get('BOARD_FAIL', '')).split(',')))
        self.log = []

    def _load(self, key, feed, fn):
        if key in self._got:
            return self._got[key]
        if key in self._err:
            raise self._err[key]
        try:
            if feed in self.fail:
                raise RuntimeError(f'{feed} switched off for this run')
            self._got[key] = fn()
            return self._got[key]
        except Exception as e:
            self._err[key] = RuntimeError(f'{key}: {e}')
            self.log.append(f'{key} ({feed}) failed: {e}')
            raise self._err[key]

    def onchain(self):
        """Daily BTC price, realized cap (market cap / MVRV) and coins issued, from July 2010."""
        def fn():
            d = coinmetrics('btc', 'PriceUSD,CapMrktCurUSD,CapMVRVCur,SplyCur', '2010-07-01').dropna()
            d = d[(d.PriceUSD > 0) & (d.CapMVRVCur > 0)]
            if len(d) < 1000:
                raise RuntimeError('too few rows')
            return pd.DataFrame({'price': d.PriceUSD, 'rc': d.CapMrktCurUSD / d.CapMVRVCur, 'supply': d.SplyCur})
        return self._load('onchain', 'coinmetrics', fn)

    def price(self, coin):
        """Daily closes. BTC: Coin Metrics before yfinance starts, and on its own when yfinance is down."""
        def live():
            s = yahoo(COINS[coin]['symbol'])
            if pd.Timestamp.now(tz='UTC').tz_localize(None) - s.index[-1] > pd.Timedelta(days=5):
                raise RuntimeError(f'last close is from {s.index[-1]:%Y-%m-%d}')
            return s
        if coin != 'BTC':
            return self._load(coin, 'yahoo', live)
        if 'BTC' in self._got:
            return self._got['BTC']
        try:
            early = self.onchain()['price']
        except RuntimeError:                                          # the years before yfinance starts never change
            early = pd.read_csv(EARLY, index_col=0, parse_dates=True)['price']
        try:
            s = self._load('BTC yfinance', 'yahoo', live)
            s = pd.concat([early[early.index < s.index[0]], s])
        except RuntimeError:
            if len(early) < 3000:
                raise
            s = early
        self._got['BTC'] = s[~s.index.duplicated(keep='last')].sort_index()
        return self._got['BTC']

    def heights(self):
        for key, feed, fn in (('heights', 'blockchain', heights_blockchain),
                              ('heights Coin Metrics', 'coinmetrics', heights_coinmetrics),
                              ('heights anchors', 'anchors', heights_anchors)):
            try:
                return self._load(key, feed, fn)
            except RuntimeError:
                continue
        raise RuntimeError('no block heights')

    def real2y(self):
        def fn():
            lines = get('https://www.federalreserve.gov/data/yield-curve-tables/feds200805.csv', 120).text.splitlines()
            hdr = next(i for i, l in enumerate(lines) if l.startswith('Date,'))
            t = pd.read_csv(io.StringIO('\n'.join(lines[hdr:])), index_col=0, parse_dates=True)
            return pd.to_numeric(t['TIPSY02'], errors='coerce').dropna().sort_index()
        return self._load('real2y', 'fed', fn)

    def dxy(self):
        return self._load('dxy', 'yahoo', lambda: yahoo('DX-Y.NYB', '2009-01-01'))

    def hy(self):
        def fn():
            t = get('https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2').text
            h = pd.read_csv(io.StringIO(t), index_col=0, parse_dates=True).iloc[:, 0]
            return pd.to_numeric(h, errors='coerce').dropna().sort_index()
        return self._load('hy', 'fred', fn)
