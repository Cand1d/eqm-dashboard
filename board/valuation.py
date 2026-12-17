"""Valuation: Price-to-Volatility (formula by Plan C) and the realized floor (ERFM)."""
import numpy as np
import pandas as pd

from .common import GRAY, HIGH, INK, LOW, iso, off, rows, sig, usd, weekly

# V = [m ln(P/A) + ln(P/ATH)] / sigma, published by Plan C on X on 2026-12-17, own rebuild (BT0130).
# A: EMA of the log price, one step per 144 blocks, smoothing 2 / (half the chain's age in steps + 1). m: weighted share
# of steps priced above the all-time high of 365 steps earlier, half-life 365 steps. sigma: volatility of daily log
# returns, half-life 730 days. Not stated in the post, found by matching the five readings published with it: the
# smoothing above, the first 365 steps count as "above", sigma starts from the variance of the first 730 returns.
P2V = {'age_share': 0.5, 'ath_lag': 365, 'maturity_halflife': 365, 'vol_halflife': 730, 'vol_seed': 730,
       'display_start': '2011-11-18'}


def p2v_series(px, heights, cfg=P2V):
    lp = np.log(px)
    ath = lp.cummax()
    h = heights.reindex(heights.index.union(px.index)).interpolate('time').reindex(px.index)
    last = heights.index[-1]
    late = px.index > last                                          # feed behind or down: 144 blocks a day
    h[late] = float(heights.iloc[-1]) + 144.0 * (px.index[late] - last).days
    step = (h // 144).astype(int).values
    lag, d = cfg['ath_lag'], 0.5 ** (1 / cfg['maturity_halflife'])
    avg, num, den = lp.iloc[0], 0.0, 0.0
    ath_at = []                                                     # the all-time high as it stood at each step
    A, M = np.empty(len(px)), np.empty(len(px))
    k = step[0] - 1
    for i in range(len(px)):
        y, top = lp.iat[i], ath.iat[i]
        while k < step[i]:                                          # usually one step a day, at times none or two
            k += 1
            avg += min(1.0, 2 / (cfg['age_share'] * k + 1)) * (y - avg)
            ath_at.append(top)
            above = 1.0 if len(ath_at) <= lag else float(y > ath_at[-1 - lag])
            num, den = num * d + above, den * d + 1
        A[i], M[i] = avg, num / den if den else 1.0
    r = lp.diff().dropna()
    n = cfg['vol_seed']
    s0 = float(r.iloc[:n].var())
    var = pd.concat([pd.Series([s0], index=[r.index[n - 1]]), r.iloc[n:] ** 2]).ewm(halflife=cfg['vol_halflife'], adjust=False).mean()
    sigma = np.sqrt(var).reindex(px.index).fillna(s0 ** 0.5)
    return pd.DataFrame({'v': (M * (lp - A) + (lp - ath)) / sigma, 'avg': np.exp(A)})


def p2v(src, turns=()):
    px = src.price('BTC')
    px = px.reindex(pd.date_range(px.index[0], px.index[-1], freq='D')).ffill()
    v = p2v_series(px, src.heights())
    z = v['v'].loc[P2V['display_start']:]
    rank = z.rank(pct=True) * 100                                   # as in the original: a rank with hindsight
    now, avg = float(rank.iloc[-1]), float(v['avg'].iloc[-1])
    turns = [(k, d) for k, d in turns if pd.Timestamp(d) in rank.index]
    return {'title': 'Price-to-Volatility', 'asof': iso(px.index[-1]), 'state': {'pct': now, 'avg': avg},
            'question': 'How far is BTC from its long average and its high, measured in its own volatility?',
            'facts': [['Today', f"{now:.1f} of 100. Lower on {int((z < z.iloc[-1]).sum())} of {len(z):,} days since Nov 2011."],
                      ['Own test', 'Above 99 at all four cycle tops and below 1 at every low, on hourly prices. The formula was settled after those turns, so the next top is its first real test (BT0130).'],
                      ['Source', 'Formula by Plan C, published on X on Dec 17, 2026; own rebuild.']],
            'chart': {'unit': 'pts', 'min': 0, 'max': 100, 'ticks': [0, 25, 50, 75, 100], 'series': [['Rank, 0 to 100', INK]],
                      'rows': rows(weekly(rank.index, [d for _, d in turns]), rank, n=3),
                      'dots': [[iso(d), round(float(rank.loc[d]), 1), LOW if k == 'low' else HIGH] for k, d in turns],
                      'dot_names': [['Cycle low', LOW], ['Cycle top', HIGH]]}}


def floor(src, lows=()):
    """ERFM as drawn in the X post of 2026-12-05: 0.85 * realized cap / 21M. The post also subtracts cumulative transfer
    volume; taken literally that makes the line negative since 2010 (BT0123)."""
    cm, feed = src.onchain(), src.price('BTC')
    px = cm['price'].copy()
    line, paid = 0.85 * cm['rc'] / 21e6, cm['rc'] / cm['supply']
    for d in feed.index[feed.index > px.index[-1]]:                 # the price feed runs a day ahead
        px.loc[d], line.loc[d], paid.loc[d] = float(feed.loc[d]), float(line.iloc[-1]), float(paid.iloc[-1])
    start = pd.Timestamp('2011-06-01')                              # before, realized cap is near zero
    px, line, paid = (s.loc[start:] for s in (px, line, paid))
    vs, vp = float(px.iloc[-1] / line.iloc[-1] - 1), float(px.iloc[-1] / paid.iloc[-1] - 1)
    lows = [d for d in lows if pd.Timestamp(d) in px.index]
    return {'title': 'Realized floor', 'asof': iso(cm.index[-1]),
            'state': {'floor': float(line.iloc[-1]), 'paid': float(paid.iloc[-1]), 'vs_floor': vs},
            'question': 'What did holders pay on average, and how far below that was the bottom so far?',
            'facts': [['Today', f"Floor line {usd(line.iloc[-1])}, BTC {off(vs)}. Average cost {usd(paid.iloc[-1])}, BTC {off(vp)}."],
                      ['Own test', 'The lows of 2015, 2018 and 2022 came within 3% of the line. The 2011 low was 36% above it (BT0123).']],
            'chart': {'log': True, 'unit': 'usd', 'series': [['BTC', INK], ['Floor line', LOW], ['Average cost', GRAY]],
                      'rows': rows(weekly(px.index, lows), px, line, paid),
                      'dots': [[iso(d), sig(px.loc[d]), LOW] for d in lows], 'dot_names': [['Cycle low', LOW]]}}

