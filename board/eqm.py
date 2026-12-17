"""EQM risk: where the price sits between expanding expectile-regression bands of its own history (0 = lower band)."""
import numpy as np
import pandas as pd

from .common import GRAY, HIGH, INK, LOW, iso, rows, usd, weekly
from .sources import COINS


def expectile_regression(X, y, tau, max_iter=200, tol=1e-6):
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    for _ in range(max_iter):
        r = y - X @ beta
        w = np.where(r >= 0, tau, 1 - tau)
        Xw = X * w[:, None]
        beta_new = np.linalg.solve(Xw.T @ X, Xw.T @ y)
        if np.max(np.abs(beta_new - beta)) < tol:
            break
        beta = beta_new
    return beta


def compute(price, cfg):
    """Bands, risk (14-day EMA) and the drift of the upper band's coefficients. Every day uses data up to that day."""
    n0, y = cfg['min_window'], np.log(price.values)
    d = np.log((price.index - pd.Timestamp(cfg['genesis'])).days.values.astype(float) + 1)
    X, idx = np.column_stack([np.ones(len(y)), d, d ** 2]), price.index[n0:]
    band, beta = {}, []
    for name, tau in (('lower', 0.0001), ('median', 0.5), ('upper', 0.9999)):
        p = np.empty(len(idx))
        for i in range(n0, len(y)):
            b = expectile_regression(X[:i + 1], y[:i + 1], tau)
            p[i - n0] = X[i] @ b
            if name == 'upper':
                beta.append(b)
        band[name] = pd.Series(np.exp(p), index=idx)
    lo, hi = np.log(band['lower'].values), np.log(band['upper'].values)
    with np.errstate(divide='ignore', invalid='ignore'):
        raw = np.where(hi > lo, np.clip((y[n0:] - lo) / (hi - lo), 0, 1), np.nan)
    risk = pd.Series(raw, index=idx).dropna().ewm(span=14, adjust=False).mean()

    # calibrated = the coefficients' smoothed daily change stayed under 0.1% for 180 days in a row
    B = np.array(beta)
    change = pd.Series(np.max(np.abs(np.diff(B, axis=0)) / (np.abs(B[:-1]) + 1e-10), axis=1), index=idx[1:])
    drift = change.rolling(max(30, min(cfg['rolling'] // 4, len(change) // 4)), min_periods=10).mean()
    cal = None
    for i in np.where(drift.values < 0.001)[0]:
        w = drift.iloc[i:i + 180]
        if len(w) >= 180 and w.max() < 0.001:
            cal = drift.index[i]
            break
    return {**band, 'risk': risk, 'drift': drift, 'cal': cal}


def build(coin, src):
    price, cfg = src.price(coin), COINS[coin]
    e = compute(price, cfg)
    last, ok = price.index[-1], bool(e['cal'] is not None and e['drift'].iloc[-1] < 0.001)
    top_d = price.idxmax()
    risk = float(e['risk'].iloc[-1]) * 100
    view = price.loc[cfg['from']:]
    state = {'price': float(price.iloc[-1]), 'high': float(price.max()), 'high_date': iso(top_d),
             'from_high': float(price.iloc[-1] / price.max() - 1), 'risk': risk, 'calibrated': ok,
             'lower': float(e['lower'].iloc[-1]), 'median': float(e['median'].iloc[-1]), 'upper': float(e['upper'].iloc[-1])}
    ago = e['lower'].loc[:last - pd.Timedelta(days=45)]
    now = (f"EQM risk {risk:.1f} of 100. Lower band {usd(state['lower'])}, upper band {usd(state['upper'])}." if ok else
           f"No reliable reading: the history since {view.index[0]:%b %Y} is too short and the bands still move too much.")
    limit = f"The lower band is not a floor, it follows the price: {usd(ago.iloc[-1])} six weeks ago, {usd(state['lower'])} today."
    if coin == 'SOL':
        limit += ' SOL has seen one full cycle so far.'
    return {'title': 'EQM risk', 'asof': iso(last), 'state': state,
            'question': f"Where does {coin} sit between the lower and the upper band of its own history?",
            'facts': [['Today', now],
                      ['Own test', 'Shows how cheap or expensive a coin is against its own past. As a trading rule it made one BTC trade since 2010, too few to judge (Aug 2026 review).'],
                      ['Good to know', limit]],
            'chart': {'log': True, 'unit': 'usd', 'ranges': True,
                      'series': [[coin, INK], ['Lower band', LOW], ['Middle', GRAY], ['Upper band', HIGH]],
                      'rows': rows(weekly(view.index, [top_d]), view, e['lower'], e['median'], e['upper'])}}
