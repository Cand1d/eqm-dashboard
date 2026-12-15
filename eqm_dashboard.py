"""EQM Dashboard — Interactive ECharts visualization for BTC, SOL, SUI."""
import pandas as pd
import numpy as np
import requests
import io
import os
import json
import warnings
warnings.filterwarnings('ignore')

DIR = os.path.dirname(os.path.abspath(__file__))

# ─── ASSET CONFIG ────────────────────────────────────────────────────────────

ASSETS = {
    'BTC': {
        'symbol': 'BTC-USD', 'genesis': pd.Timestamp('2009-01-03'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2014-01-01', 'cc_early': True, 'cc_to_ts': 1410912000,
    },
    'ETH': {
        'symbol': 'ETH-USD', 'genesis': pd.Timestamp('2015-08-07'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2017-01-01', 'cc_early': False,
    },
    'SOL': {
        'symbol': 'SOL-USD', 'genesis': pd.Timestamp('2020-03-16'),
        'min_window': 180, 'rolling_window': 365,
        'display_start': '2021-01-01', 'cc_early': False,
    },
    'SUI': {
        'symbol': 'SUI20947-USD', 'genesis': pd.Timestamp('2023-05-03'),
        'min_window': 90, 'rolling_window': 180,
        'display_start': '2023-09-01', 'cc_early': False,
    },
    'DOGE': {
        'symbol': 'DOGE-USD', 'genesis': pd.Timestamp('2013-12-06'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2018-01-01', 'cc_early': False,
    },
    'TSLA': {
        'symbol': 'TSLA', 'genesis': pd.Timestamp('2010-06-29'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2013-01-01', 'cc_early': False,
    },
    'NVDA': {
        'symbol': 'NVDA', 'genesis': pd.Timestamp('1999-01-22'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2005-01-01', 'cc_early': False,
    },
    'AMZN': {
        'symbol': 'AMZN', 'genesis': pd.Timestamp('1997-05-15'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2005-01-01', 'cc_early': False,
    },
    'MSFT': {
        'symbol': 'MSFT', 'genesis': pd.Timestamp('1986-03-13'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2005-01-01', 'cc_early': False,
    },
    'GOOG': {
        'symbol': 'GOOG', 'genesis': pd.Timestamp('2004-08-19'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2007-01-01', 'cc_early': False,
    },
    'META': {
        'symbol': 'META', 'genesis': pd.Timestamp('2012-05-18'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2014-01-01', 'cc_early': False,
    },
    'MSTR': {
        'symbol': 'MSTR', 'genesis': pd.Timestamp('1998-06-11'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2005-01-01', 'cc_early': False,
    },
    'TSM': {
        'symbol': 'TSM', 'genesis': pd.Timestamp('1997-10-09'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2005-01-01', 'cc_early': False,
    },
    'GOLD': {
        'symbol': 'GC=F', 'genesis': pd.Timestamp('2000-08-30'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2005-01-01', 'cc_early': False,
    },
    'SILVER': {
        'symbol': 'SI=F', 'genesis': pd.Timestamp('2000-08-30'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2005-01-01', 'cc_early': False,
    },
    'PLATINUM': {
        'symbol': 'PL=F', 'genesis': pd.Timestamp('1997-10-29'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2005-01-01', 'cc_early': False,
    },
    'COPPER': {
        'symbol': 'HG=F', 'genesis': pd.Timestamp('2000-08-30'),
        'min_window': 365, 'rolling_window': 730,
        'display_start': '2005-01-01', 'cc_early': False,
    },
    'PLTR': {
        'symbol': 'PLTR', 'genesis': pd.Timestamp('2020-09-30'),
        'min_window': 180, 'rolling_window': 365,
        'display_start': '2021-06-01', 'cc_early': False,
    },
}

# ─── DATA FETCHING ───────────────────────────────────────────────────────────

def fetch_prices(name, cfg):
    cache = os.path.join(DIR, f"{name.lower()}_prices.csv")
    if os.path.exists(cache):
        df = pd.read_csv(cache, index_col=0, parse_dates=True)
        df = df[df['price'] > 0]  # filter negative/zero prices (e.g. oil 2020)
        print(f"  {name}: {len(df)} cached prices")
        return df
    import yfinance as yf
    frames = []
    if cfg.get('cc_early'):
        # CryptoCompare keyless API died mid-2026; Coin Metrics community API covers 2010+
        print(f"  {name}: fetching early data from Coin Metrics...")
        url = ("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
               f"?assets={name.lower()}&metrics=PriceUSD&frequency=1d&page_size=10000")
        rows = []
        while url:
            j = requests.get(url, timeout=60).json()
            rows += j["data"]
            url = j.get("next_page_url")
        early = pd.DataFrame([{'date': pd.Timestamp(r['time']).tz_localize(None).normalize(),
                               'price': float(r['PriceUSD'])}
                              for r in rows if r.get('PriceUSD') and float(r['PriceUSD']) > 0]).set_index('date')
        frames.append(early)
    print(f"  {name}: fetching from yfinance ({cfg['symbol']})...")
    btc = yf.download(cfg['symbol'], start="2010-01-01", progress=False)
    if isinstance(btc.columns, pd.MultiIndex):
        btc.columns = btc.columns.get_level_values(0)
    recent = pd.DataFrame({"price": btc["Close"].values}, index=btc.index)
    recent.index.name = "date"
    recent.index = recent.index.tz_localize(None)
    if frames:
        df = pd.concat([frames[0][frames[0].index < recent.index[0]], recent]).dropna()
    else:
        df = recent.dropna()
    df.to_csv(cache)
    print(f"  {name}: {len(df)} prices")
    return df

# ─── MODEL ───────────────────────────────────────────────────────────────────

def expectile_regression(X, y, tau, max_iter=200, tol=1e-6):
    beta = np.linalg.lstsq(X, y, rcond=None)[0]
    for _ in range(max_iter):
        r = y - X @ beta
        w = np.where(r >= 0, tau, 1 - tau)
        Xw = X * w[:, None]  # element-wise weighting, avoids O(n^2) diag matrix
        beta_new = np.linalg.solve(Xw.T @ X, Xw.T @ y)
        if np.max(np.abs(beta_new - beta)) < tol:
            break
        beta = beta_new
    return beta

def compute_calibration(X_all, y_all, min_window, df_index, rolling_window=730, tau=0.9999):
    """Track expectile regression coefficient stability. Returns (calibration_date, smoothed_drift_series).
    Uses rolling_window-day p95 of daily beta changes. Calibrated when < 0.1% sustained."""
    prev_beta = None
    changes = []
    dates = []
    for i in range(min_window, len(y_all)):
        beta = expectile_regression(X_all[:i+1], y_all[:i+1], tau)
        if prev_beta is not None:
            rel_change = np.max(np.abs(beta - prev_beta) / (np.abs(prev_beta) + 1e-10))
            changes.append(rel_change)
            dates.append(df_index[i])
        prev_beta = beta.copy()
    if not changes:
        return None, pd.Series(dtype=float)
    s = pd.Series(changes, index=dates)
    # Smooth with adaptive rolling mean — longer history = longer window = stricter
    smooth_win = max(30, min(rolling_window // 4, len(s) // 4))
    smooth = s.rolling(smooth_win, min_periods=10).mean()
    # Calibrated: drift < 0.1% for 6 consecutive months (180 days)
    cal_date = None
    threshold = 0.001
    sustained_days = 180
    for i in range(len(smooth)):
        if pd.notna(smooth.iloc[i]) and smooth.iloc[i] < threshold:
            remaining = smooth.iloc[i:i+sustained_days]
            if len(remaining) >= sustained_days and remaining.max() < threshold:
                cal_date = smooth.index[i]
                break
    return cal_date, smooth

def compute_eqm(df, genesis_date, min_window=365, rolling_window=730, signal_start=None):
    log_prices = np.log(df["price"])
    eqm = {q: pd.Series(index=df.index, dtype=float) for q in ['001', '50', '999']}
    for i in range(min_window, len(df)):
        s = max(0, i + 1 - rolling_window)
        w = log_prices.iloc[s:i+1]
        eqm['001'].iloc[i] = np.quantile(w, 0.001)
        eqm['50'].iloc[i] = np.quantile(w, 0.5)
        eqm['999'].iloc[i] = np.quantile(w, 0.999)
    for k in eqm:
        eqm[k] = np.exp(eqm[k])

    valid_idx = df.index[min_window:]
    days = (df.index - genesis_date).days.values.astype(float) + 1
    log_d = np.log(days)
    X_all = np.column_stack([np.ones(len(df)), log_d, log_d**2])
    X_v = X_all[min_window:]

    # Find calibration date (when coefficients stabilize)
    cal_date, beta_drift = compute_calibration(X_all, log_prices.values, min_window, df.index, rolling_window)
    if signal_start is not None:
        sig_start_ts = pd.Timestamp(signal_start)
        if cal_date is not None:
            sig_start_ts = max(sig_start_ts, cal_date)
    else:
        sig_start_ts = cal_date if cal_date is not None else df.index[-1]
    print(f"  Calibrated: {cal_date.date() if cal_date else 'NOT YET'} | Signals from: {sig_start_ts.date()}")

    er = {}
    for label, tau in [('lower', 0.0001), ('median', 0.5), ('upper', 0.9999)]:
        predictions = np.empty(len(valid_idx))
        for i in range(min_window, len(df)):
            beta = expectile_regression(X_all[:i+1], log_prices.values[:i+1], tau)
            predictions[i - min_window] = X_all[i] @ beta
        er[label] = pd.Series(np.exp(predictions), index=valid_idx)

    score = pd.Series(index=df.index, dtype=float)
    for i in range(min_window, len(df)):
        w = log_prices.iloc[:i+1]
        score.iloc[i] = (w < log_prices.iloc[i]).sum() / len(w)

    risk = pd.Series(index=valid_idx, dtype=float)
    for i, date in enumerate(valid_idx):
        p = log_prices.loc[date]
        lo, hi = np.log(er['lower'].loc[date]), np.log(er['upper'].loc[date])
        if hi > lo:
            risk.loc[date] = np.clip((p - lo) / (hi - lo), 0, 1)

    phase = pd.Series("neutral", index=valid_idx)
    pvm = df["price"].loc[valid_idx] / eqm['50'].loc[valid_idx]
    for date in valid_idx:
        try:
            p, r = float(pvm.at[date]), float(risk.at[date])
        except (KeyError, ValueError):
            continue
        if pd.isna(p) or pd.isna(r):
            continue
        if r > 0.7:
            phase.loc[date] = "bull"
        elif r < 0.3 and p < 0.8:
            phase.loc[date] = "bear"

    # Smooth score and risk with 14-day EMA
    score_smooth = score.dropna().ewm(span=14, adjust=False).mean()
    score.update(score_smooth)
    risk_smooth = risk.dropna().ewm(span=14, adjust=False).mean()
    risk.update(risk_smooth)

    # ─── RISK MACD ─────────────────────────────────────────────────────────
    risk_clean = risk.dropna()
    macd_fast = risk_clean.ewm(span=50, adjust=False).mean()
    macd_slow = risk_clean.ewm(span=150, adjust=False).mean()
    macd_line = macd_fast - macd_slow
    macd_signal = macd_line.ewm(span=40, adjust=False).mean()
    macd_hist = macd_line - macd_signal

    # ─── BUY/SELL SIGNALS from absolute Risk thresholds ────────────────────
    # Buy:  Risk drops to <= 10% (extreme undervaluation)
    # Sell: Risk rises to >= 90% (extreme overvaluation)
    # Only valid when model is calibrated AND current drift < 0.1%
    signals = []
    last_signal_type = None
    for date in risk_clean.index:
        if cal_date is None or date < cal_date:
            continue  # before calibration
        r = float(risk_clean.loc[date])
        price_val = float(df["price"].loc[date])
        drift_val = beta_drift.get(date)
        if drift_val is None or pd.isna(drift_val) or drift_val >= 0.001:
            continue  # model drift too high
        if r <= 0.10 and last_signal_type != 'buy':
            signals.append({'date': date, 'type': 'buy', 'price': price_val, 'risk': r})
            last_signal_type = 'buy'
        elif r >= 0.90 and last_signal_type != 'sell':
            signals.append({'date': date, 'type': 'sell', 'price': price_val, 'risk': r})
            last_signal_type = 'sell'

    # ─── FLOOR TREND: annual change of ER lower band ──────────────────────
    er_lower = er['lower']
    if len(er_lower) > 365:
        floor_now = float(er_lower.iloc[-1])
        floor_1y = float(er_lower.iloc[-366])
        floor_trend = (floor_now / floor_1y - 1) if floor_1y > 0 else 0
    else:
        floor_trend = 0

    return {'prices': df["price"], 'eqm': eqm, 'er': er, 'score': score, 'risk': risk,
            'phase': phase, 'signals': signals,
            'macd_line': macd_line, 'macd_signal': macd_signal, 'macd_hist': macd_hist,
            'beta_drift': beta_drift, 'cal_date': cal_date, 'floor_trend': floor_trend}

# ─── HTML GENERATION ─────────────────────────────────────────────────────────

# ─── TRADING IDEAS ───────────────────────────────────────────────────────────
# Idea 1: BTC cycle plan. Zones are fixed (transcribed from a shared chart, 2026-11-09);
# weekly candles, 200-week MA, weekly RSI and the "where are we" status refresh daily.

IDEA_CYCLE_PLAN = {
    'title': 'BTC Cycle Plan',
    'source': 'transcribed from a shared chart, 2026-11-09',
    'display_start': '2020-07-01',
    'display_end': '2029-07-01',
    'plans': [
        {'name': 'PREVIOUS CYCLE PLAN', 'start': '2022-06-13', 'end': '2025-10-13', 'active': False,
         'zones': [
             {'kind': 'buy',  'label': 'buy bitcoin',  'lo': 15500, 'hi': 31000},
             {'kind': 'hold', 'label': 'do nothing',   'lo': 31000, 'hi': 72000},
             {'kind': 'sell', 'label': 'sell bitcoin', 'lo': 72000, 'hi': 150000},
         ]},
        {'name': 'NEW CYCLE PLAN', 'start': '2026-06-01', 'end': '2029-06-25', 'active': True,
         'zones': [
             {'kind': 'buy',  'label': 'BUY BITCOIN', 'lo': 50000, 'hi': 94000},
             {'kind': 'hold', 'label': 'do nothing',  'lo': 94000, 'hi': 150000},
             {'kind': 'sell', 'label': 'probably dca out in this region', 'lo': 150000, 'hi': 260000},
         ]},
    ],
    'boxes': [
        {'label': 'aggressive bidding next higher low', 'start': '2026-10-19', 'end': '2029-06-25',
         'lo': 58000, 'hi': 94000},
    ],
    'notes': [
        {'date': '2022-11-21', 'price': 15500,  'text': 'DCA Start', 'pos': 'bottom'},
        {'date': '2024-03-11', 'price': 73000,  'text': 'First TPs', 'pos': 'top'},
        {'date': '2025-10-06', 'price': 126000, 'text': '85% TP reached, moonbag left', 'pos': 'top'},
        {'date': '2026-06-08', 'price': 59000,  'text': 'DCA Start', 'pos': 'bottom'},
    ],
}

# Idea 2: BTC log channel. A straight channel in log price; a "Turbo Bull" runs from the floor to the
# top band, a "Muted Bull" only to the midline. Channel and boxes are fixed (transcribed from a shared
# chart, 2026-11-19); weekly candles and the "where are we" status refresh daily.

IDEA_LOG_CHANNEL = {
    'title': 'BTC Log Channel',
    'source': 'transcribed from a shared chart, 2026-11-19',
    'display_start': '2017-05-01',
    'display_end': '2028-03-01',
    # floor(t) = floor_at_anchor * exp(growth * years since anchor)
    'anchor': '2018-01-01', 'floor_at_anchor': 2249.0,
    'growth': 0.3822,   # ln per year, x1.466 a year
    'width': 2.1452,    # ln(top / floor), top = 8.54 x floor; the midline is the log midpoint
    'band': 0.0917,     # shaded band just inside floor and top, ln units (about 9.6%)
    'line_start': '2017-06-12', 'line_end': '2027-11-15',
    # lo/hi None = taken from the channel: floor at the start, top at the end
    'cycles': [
        {'name': 'Turbo Bull',  'kind': 'turbo',      'start': '2017-07-10', 'end': '2017-12-11', 'lo': 1900,  'hi': 20000},
        {'name': 'Muted Bull',  'kind': 'muted',      'start': '2018-12-17', 'end': '2019-07-01', 'lo': 3200,  'hi': 11500},
        {'name': 'Turbo Bull',  'kind': 'turbo',      'start': '2020-03-16', 'end': '2021-04-05', 'lo': 5300,  'hi': 61300},
        {'name': 'Muted Bull',  'kind': 'muted',      'start': '2022-11-21', 'end': '2025-10-06', 'lo': 15400, 'hi': 126800},
        {'name': 'Turbo Bull?', 'kind': 'projection', 'start': '2026-06-29', 'end': '2027-08-16', 'lo': None,  'hi': None},
    ],
}


def fetch_btc_weekly_ohlc(close_fallback=None):
    """Weekly (Mon-Sun) BTC OHLC. Real daily OHLC from yfinance; falls back to daily closes."""
    daily = None
    try:
        import yfinance as yf
        raw = yf.download('BTC-USD', start='2014-01-01', progress=False)
        if isinstance(raw.columns, pd.MultiIndex):
            raw.columns = raw.columns.get_level_values(0)
        raw.index = raw.index.tz_localize(None)
        raw = raw[['Open', 'High', 'Low', 'Close']].dropna()
        if len(raw) > 1500:
            daily = raw
    except Exception as e:
        print(f"  idea: BTC OHLC fetch failed ({e})")
    if daily is None:
        if close_fallback is None or len(close_fallback) < 1500:
            return None
        c = close_fallback.astype(float)
        daily = pd.DataFrame({'Open': c.shift(1).fillna(c), 'High': c, 'Low': c, 'Close': c})
        daily['High'] = daily[['Open', 'Close']].max(axis=1)
        daily['Low'] = daily[['Open', 'Close']].min(axis=1)
        print("  idea: using close-only fallback candles")
    wk = daily.resample('W-SUN').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    wk.index = wk.index - pd.Timedelta(days=6)  # label each bar by its Monday
    return wk


def build_idea_cycle_plan(close_fallback=None, cfg=IDEA_CYCLE_PLAN, wk=None):
    if wk is None:
        wk = fetch_btc_weekly_ohlc(close_fallback)
    if wk is None or len(wk) < 220:
        return None
    close = wk['Close']
    ma200 = close.rolling(200).mean()
    delta = close.diff()
    gain = delta.clip(lower=0).ewm(alpha=1/14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1/14, adjust=False).mean()
    rsi = 100 - 100 / (1 + gain / loss)

    start = pd.Timestamp(cfg['display_start'])
    view = wk.loc[start:]
    future = pd.date_range(view.index[-1] + pd.Timedelta(days=7), pd.Timestamp(cfg['display_end']), freq='7D')
    all_weeks = view.index.append(future)
    labels = [d.strftime('%Y-%m-%d') for d in all_weeks]

    def snap(date):
        i = int(np.searchsorted(all_weeks.values, np.datetime64(pd.Timestamp(date)), side='right')) - 1
        return labels[min(max(i, 0), len(labels) - 1)]

    def series(s, dec):
        return [None if pd.isna(v) else round(float(v), dec) for v in s.loc[view.index]] + [None] * len(future)

    candles = [[round(float(r.Open), 1), round(float(r.Close), 1), round(float(r.Low), 1), round(float(r.High), 1)]
               for r in view.itertuples()] + [['-', '-', '-', '-']] * len(future)

    plans = [{'name': p['name'], 'active': p['active'], 'x0': snap(p['start']), 'x1': snap(p['end']),
              'zones': p['zones']} for p in cfg['plans']]
    boxes = [{'label': b['label'], 'x0': snap(b['start']), 'x1': snap(b['end']), 'lo': b['lo'], 'hi': b['hi']}
             for b in cfg['boxes']]
    notes = [{'x': snap(n['date']), 'price': n['price'], 'text': n['text'], 'pos': n['pos']} for n in cfg['notes']]

    price = float(close.iloc[-1])
    active = next(p for p in cfg['plans'] if p['active'])
    zone = next((z for z in active['zones'] if z['lo'] <= price < z['hi']), None)
    if zone is None:
        below = price < active['zones'][0]['lo']
        zone = {'kind': 'out', 'label': 'below the plan' if below else 'above the plan',
                'lo': None, 'hi': None}
    status = {
        'price': round(price, 0),
        'date': str(wk.index[-1].date()),
        'plan': active['name'],
        'zone_kind': zone['kind'], 'zone_label': zone['label'], 'zone_lo': zone['lo'], 'zone_hi': zone['hi'],
        'rsi': round(float(rsi.iloc[-1]), 1),
        'ma200': round(float(ma200.iloc[-1]), 0),
        'vs_ma200': round(price / float(ma200.iloc[-1]) - 1, 4),
    }
    note = (f"Fixed plan zones ({cfg['source']}) &mdash; weekly candles, 200W MA, weekly RSI and status "
            "refresh daily &mdash; an idea, not a validated signal")
    return {'kind': 'plan', 'title': cfg['title'], 'source': cfg['source'], 'note': note, 'weeks': labels,
            'candles': candles, 'ma200': series(ma200, 1), 'rsi': series(rsi, 2), 'plans': plans, 'boxes': boxes,
            'notes': notes, 'status': status, 'last_bar': labels[len(view) - 1]}


def build_idea_log_channel(close_fallback=None, cfg=IDEA_LOG_CHANNEL, wk=None):
    if wk is None:
        wk = fetch_btc_weekly_ohlc(close_fallback)
    if wk is None or len(wk) < 220:
        return None
    view = wk.loc[pd.Timestamp(cfg['display_start']):]
    future = pd.date_range(view.index[-1] + pd.Timedelta(days=7), pd.Timestamp(cfg['display_end']), freq='7D')
    all_weeks = view.index.append(future)
    labels = [d.strftime('%Y-%m-%d') for d in all_weeks]

    def snap(date):
        i = int(np.searchsorted(all_weeks.values, np.datetime64(pd.Timestamp(date)), side='right')) - 1
        return labels[min(max(i, 0), len(labels) - 1)]

    anchor = pd.Timestamp(cfg['anchor'])

    def floor_at(date):
        years = (pd.Timestamp(date) - anchor).days / 365.25
        return cfg['floor_at_anchor'] * float(np.exp(cfg['growth'] * years))

    to_top, to_mid, band = (float(np.exp(cfg[k] * m)) for k, m in (('width', 1), ('width', 0.5), ('band', 1)))
    l0, l1 = pd.Timestamp(cfg['line_start']), pd.Timestamp(cfg['line_end'])
    floor = [round(floor_at(d), 1) if l0 <= d <= l1 else None for d in all_weeks]
    candles = [[round(float(r.Open), 1), round(float(r.Close), 1), round(float(r.Low), 1), round(float(r.High), 1)]
               for r in view.itertuples()] + [['-', '-', '-', '-']] * len(future)

    cycles = [{'name': c['name'], 'kind': c['kind'], 'x0': snap(c['start']), 'x1': snap(c['end']),
               'lo': c['lo'] if c['lo'] is not None else round(floor_at(c['start']), 0),
               'hi': c['hi'] if c['hi'] is not None else round(floor_at(c['end']) * to_top, 0)}
              for c in cfg['cycles']]

    price, now = float(view['Close'].iloc[-1]), view.index[-1]
    fl = floor_at(now)
    pos = float(np.log(price / fl)) / cfg['width']   # 0 = floor, 0.5 = midline, 1 = top
    if price < fl:
        zone = ('break', 'below channel floor')
    elif price <= fl * band:
        zone = ('floor', 'floor band')
    elif pos < 0.5:
        zone = ('lower', 'lower half')
    elif price < fl * to_top / band:
        zone = ('upper', 'upper half')
    elif price <= fl * to_top:
        zone = ('top', 'top band')
    else:
        zone = ('above', 'above channel top')
    status = {'price': round(price, 0), 'date': str(now.date()), 'zone_kind': zone[0], 'zone_label': zone[1],
              'pos': round(pos, 4), 'vs_floor': round(price / fl - 1, 4),
              'floor': round(fl, 0), 'mid': round(fl * to_mid, 0), 'top': round(fl * to_top, 0)}
    proj = next((c for c in cfg['cycles'] if c['kind'] == 'projection'), None)
    if proj:
        fe = floor_at(proj['end'])
        status.update({'target_date': proj['end'], 'target_turbo': round(fe * to_top, 0),
                       'target_muted': round(fe * to_mid, 0)})
    note = (f"Fixed channel and cycle boxes ({cfg['source']}) &mdash; Turbo Bull = floor to top band, "
            "Muted Bull = floor to midline &mdash; weekly candles and status refresh daily &mdash; "
            "an idea, not a validated signal")
    return {'kind': 'channel', 'title': cfg['title'], 'source': cfg['source'], 'note': note, 'weeks': labels,
            'candles': candles, 'floor': floor, 'width': cfg['width'], 'band': cfg['band'], 'cycles': cycles,
            'status': status}


# Idea 3: BTC halving cycles. A four-year wave anchored on the first halving (2012-11-28): it peaks on
# Nov 28 of 2012/16/20/24/28, bottoms on Nov 28 of 2014/18/22/26 and crosses zero on Nov 28 of the odd
# years, which splits every cycle into four one-year phases. Phases, pivot dots and projected dots are
# fixed (transcribed from a shared chart, 2026-11-20); weekly candles, the current phase, the
# bottom-window dot and the status refresh daily.

IDEA_HALVING_CYCLES = {
    'title': 'BTC Halving Cycles',
    'source': 'transcribed from a shared chart, 2026-11-20',
    'display_start': '2010-10-04',
    'display_end': '2030-06-03',
    'anchor': '2012-11-28',   # first halving = a wave peak
    # the four one-year phases, in order from a wave peak
    'phases': [
        {'kind': 'red',    'name': 'bull market & new peak'},      # peak -> zero
        {'kind': 'orange', 'name': 'bear market'},                 # zero -> trough
        {'kind': 'green',  'name': 'accumulation'},                # trough -> zero
        {'kind': 'blue',   'name': 'fair value & preparation'},    # zero -> peak
    ],
    # where the chart expects this cycle's bottom; its green dot sits on the lowest weekly low inside
    'bottom_window': {'start': '2026-11-01', 'end': '2027-01-31', 'label': 'November 2026 – January 2027'},
    # dates are read off the chart to about a week, so each dot sits on the weekly high/low nearest to it
    'snap_days': 14,
    # (date, colour, pale, label). Green and orange dots mark lows, the other colours highs.
    'dots': [
        ('2010-12-19', 'green',  False, None),
        ('2011-02-12', 'yellow', True,  None),
        ('2011-06-08', 'yellow', False, None),
        ('2012-01-08', 'purple', True,  None),
        ('2012-08-17', 'purple', False, None),
        ('2012-12-21', 'blue',   True,  None),
        ('2013-04-10', 'blue',   False, None),
        ('2013-09-05', 'red',    True,  None),
        ('2013-11-30', 'red',    False, None),

        ('2014-02-19', 'orange', True,  None),
        ('2014-09-25', 'orange', False, None),
        ('2015-01-14', 'green',  False, 'January 2015'),
        ('2015-03-19', 'yellow', True,  None),
        ('2015-07-02', 'yellow', False, None),
        ('2015-12-31', 'purple', True,  None),
        ('2016-06-09', 'purple', False, None),
        ('2016-12-21', 'blue',   True,  None),
        ('2017-06-08', 'blue',   False, None),
        ('2017-08-23', 'red',    True,  None),
        ('2017-12-17', 'red',    False, None),

        ('2018-01-31', 'orange', True,  None),
        ('2018-09-06', 'orange', False, None),
        ('2018-12-15', 'green',  False, 'December 2018'),
        ('2019-02-25', 'yellow', True,  None),
        ('2019-06-16', 'yellow', False, None),
        ('2020-02-08', 'purple', True,  None),
        ('2020-08-16', 'purple', False, None),
        ('2020-12-28', 'blue',   True,  None),
        ('2021-04-08', 'blue',   False, None),
        ('2021-09-05', 'red',    True,  None),
        ('2021-11-10', 'red',    False, None),

        ('2022-01-21', 'orange', True,  None),
        ('2022-09-15', 'orange', False, None),
        ('2022-11-21', 'green',  False, 'November 2022'),
        ('2023-02-12', 'yellow', True,  None),
        ('2023-06-28', 'yellow', False, None),
        ('2023-12-27', 'purple', True,  None),
        ('2024-05-29', 'purple', False, None),
        ('2025-01-09', 'blue',   True,  None),
        ('2025-07-03', 'blue',   False, None),
        ('2025-08-21', 'red',    True,  None),
        ('2025-10-06', 'red',    False, None),

        ('2026-02-04', 'orange', True,  None),
        ('2026-07-01', 'orange', False, None),
    ],
    # (date, colour, pale, price level as drawn). The timing is the idea; the levels are schematic.
    'projected': [
        ('2027-03-02', 'yellow', True,  93000),
        ('2027-06-22', 'yellow', False, 82000),
        ('2028-01-30', 'purple', True,  97000),
        ('2028-06-12', 'purple', False, 117000),
        ('2028-12-21', 'blue',   True,  130000),
        ('2029-05-30', 'blue',   False, 166000),
        ('2029-08-21', 'red',    True,  171000),
        ('2029-11-05', 'red',    False, 186000),
    ],
}


def build_idea_halving_cycles(close_fallback=None, cfg=IDEA_HALVING_CYCLES, wk=None):
    if wk is None:
        wk = fetch_btc_weekly_ohlc(close_fallback)
    if wk is None or len(wk) < 220:
        return None
    # the chart starts in 2010: close-only weekly candles for the years before real OHLC begins
    if close_fallback is not None:
        early = close_fallback.astype(float)
        early = early[early.index < wk.index[0]]
        if len(early) > 7:
            ew = early.resample('W-SUN').agg(['first', 'max', 'min', 'last']).dropna()
            ew.columns = ['Open', 'High', 'Low', 'Close']
            ew.index = ew.index - pd.Timedelta(days=6)
            wk = pd.concat([ew[ew.index < wk.index[0]], wk])

    view = wk.loc[pd.Timestamp(cfg['display_start']):]
    future = pd.date_range(view.index[-1] + pd.Timedelta(days=7), pd.Timestamp(cfg['display_end']), freq='7D')
    all_weeks = view.index.append(future)
    labels = [d.strftime('%Y-%m-%d') for d in all_weeks]

    def week_idx(date):
        i = int(np.searchsorted(all_weeks.values, np.datetime64(pd.Timestamp(date)), side='right')) - 1
        return min(max(i, 0), len(labels) - 1)

    def snap(date):
        return labels[week_idx(date)]

    def px(v):
        return round(float(v), 1 if v >= 100 else 4)

    anchor, phases = pd.Timestamp(cfg['anchor']), cfg['phases']
    period = len(phases)

    def anniversary(k):
        return anchor + pd.DateOffset(years=k)

    def cycle_at(date):   # (whole years since the anchor, fraction of the running year)
        date = pd.Timestamp(date)
        k = date.year - anchor.year - (1 if (date.month, date.day) < (anchor.month, anchor.day) else 0)
        a0, a1 = anniversary(k), anniversary(k + 1)
        return k, (date - a0) / (a1 - a0)

    def wave_at(date):
        k, frac = cycle_at(date)
        return float(np.cos(2 * np.pi * ((k % period) + frac) / period))

    wave = [round(wave_at(d), 4) for d in all_weeks]
    candles = [[px(r.Open), px(r.Close), px(r.Low), px(r.High)] for r in view.itertuples()] \
        + [['-', '-', '-', '-']] * len(future)

    # one band per phase year (neighbours share the boundary week: mark areas run between week centres),
    # and the Nov 28 turning points of the wave
    k_first, k_last = cycle_at(all_weeks[0])[0], cycle_at(all_weeks[-1])[0]
    bands, anchors = [], []
    turn = [('peak', 1), ('down', 0), ('trough', -1), ('up', 0)]
    for k in range(k_first, k_last + 1):
        i0 = week_idx(max(anniversary(k), all_weeks[0]))
        i1 = week_idx(anniversary(k + 1)) if anniversary(k + 1) <= all_weeks[-1] else len(labels) - 1
        if i1 > i0:
            bands.append({'kind': phases[k % period]['kind'], 'name': phases[k % period]['name'],
                          'x0': labels[i0], 'x1': labels[i1]})
        a = anniversary(k)
        if all_weeks[0] + pd.Timedelta(weeks=26) <= a <= all_weeks[-1]:
            kind, y = turn[k % period]
            anchors.append({'x': snap(a), 'y': y, 'type': kind, 'label': a.strftime('%b %d, %Y')})

    half = pd.Timedelta(days=cfg['snap_days'])
    dots = []
    for date, color, pale, label in cfg['dots']:
        d = pd.Timestamp(date)
        near = view.loc[d - half:d + half]
        if not len(near):
            continue
        side = 'low' if color in ('green', 'orange') else 'high'
        w = near['Low'].idxmin() if side == 'low' else near['High'].idxmax()
        if color == 'green':
            desc = 'cycle bottom'
        elif color == 'red' and not pale:
            desc = 'cycle top'
        else:
            desc = f"{'pale ' if pale else ''}{color} dot, local {side}"
        dots.append({'x': w.strftime('%Y-%m-%d'), 'price': px(view.loc[w, 'Low' if side == 'low' else 'High']),
                     'wave': round(wave_at(w), 4), 'color': color, 'pale': pale, 'side': side, 'label': label,
                     'desc': desc, 'projected': False, 'float': True})

    today = pd.Timestamp.now(tz='UTC').tz_localize(None).normalize()
    bw = cfg['bottom_window']
    w0, w1 = pd.Timestamp(bw['start']), pd.Timestamp(bw['end'])
    state = 'ahead' if today < w0 else ('open' if today <= w1 else 'closed')
    in_window = view.loc[w0:w1]
    cand = in_window if len(in_window) else view.iloc[-1:]
    bw_week, bw_low = cand['Low'].idxmin(), float(cand['Low'].min())
    dots.append({'x': bw_week.strftime('%Y-%m-%d'), 'price': px(bw_low), 'wave': round(wave_at(bw_week), 4),
                 'color': 'green', 'pale': False, 'side': 'low',
                 'label': bw['label'] + {'ahead': ' (soon)', 'open': ' (now)', 'closed': ''}[state],
                 'desc': 'cycle bottom window' + ('' if state == 'closed' else ', low so far'),
                 'projected': state != 'closed', 'float': True})
    for date, color, pale, level in cfg['projected']:
        what = 'cycle top' if color == 'red' and not pale else f"{'pale ' if pale else ''}{color} dot"
        dots.append({'x': snap(date), 'price': level, 'wave': round(wave_at(date), 4), 'color': color, 'pale': pale,
                     'side': 'high', 'label': None, 'desc': f'projected {what} (timing; level schematic)',
                     'projected': True, 'float': False})

    price = float(view['Close'].iloc[-1])
    k, _ = cycle_at(today)
    a0, a1 = anniversary(k), anniversary(k + 1)
    phase, nxt = phases[k % period], phases[(k + 1) % period]
    status = {
        'price': round(price, 0), 'date': str(view.index[-1].date()),
        'zone_kind': phase['kind'], 'zone_label': phase['name'],
        'phase_day': (today - a0).days + 1, 'phase_len': (a1 - a0).days,
        'next_kind': nxt['kind'], 'next_label': nxt['name'], 'next_start': str(a1.date()), 'next_in': (a1 - today).days,
        'window_label': f"{w0:%b %Y} – {w1:%b %Y}", 'window_state': state, 'window_in': max((w0 - today).days, 0),
        'window_low': round(bw_low, 0), 'window_low_week': bw_week.strftime('%Y-%m-%d'),
    }
    tops = [d for d in dots if d['desc'] == 'cycle top']
    if tops:
        status.update({'top': round(tops[-1]['price'], 0), 'top_week': tops[-1]['x'],
                       'from_top': round(price / tops[-1]['price'] - 1, 4)})
    proj_top = next((p for p in cfg['projected'] if p[1] == 'red' and not p[2]), None)
    if proj_top:
        status['proj_top'] = pd.Timestamp(proj_top[0]).strftime('%b %Y')

    swatch = {'green': '#00e676', 'blue': '#4a9eff', 'red': '#ff5252', 'orange': '#ffb74d'}
    legend = ' '.join(f"<span style=\"color:{swatch[p['kind']]}\">&#9632;</span> {p['name']}"
                      for p in (phases[2], phases[3], phases[0], phases[1]))
    note = (f"Four-year wave anchored on the first halving (Nov 28, 2012) &mdash; {legend} &mdash; phases and "
            f"dots fixed ({cfg['source']}), projected price levels schematic &mdash; weekly candles, phase and "
            "bottom-window dot refresh daily &mdash; an idea, not a validated signal")
    return {'kind': 'halving', 'title': cfg['title'], 'source': cfg['source'], 'note': note, 'weeks': labels,
            'candles': candles, 'wave': wave, 'bands': bands, 'anchors': anchors, 'dots': dots,
            'window': {'x0': snap(w0), 'x1': snap(w1)}, 'status': status}


# Idea 4: Bitcoin Conditions Index, tightness. Real 2y yield (Fed GSW TIPS curve, TIPSY02), dollar index (DXY,
# in log points) and ICE BofA US high-yield OAS, equal weights, each divided by the standard deviation of its
# 26-week changes in 2010-13 (weekly Friday closes). Tightness = where that composite sits in its trailing
# 156-week range, 100 = tightest. Zones from the shared chart (2026-11-30): >= 72 tight, the buy-back zone;
# below 50 loose, where a trend break is a sell.
# FRED carries the HY spread for the last three years only, and the full ICE history may not be republished,
# so only the derived composite up to 2026-11-27 is stored (bci_composite_history.csv). It was built from two
# archived FRED copies of the HY history that agree exactly with each other (2000-2021) and with FRED's own
# window (2023-2026). Live data takes over wherever all three inputs reach. Against the shared chart,
# digitized weekly 2014-2026: correlation 0.996, mean absolute gap 2 points.
# Tested in backtests/BT0113 and BT0114 (2026-12-01): the 72 'buy-back' line did no better than 50-72; the lead is on
# the loose side. Buys below 50 did badly over the next 6-12 months, worst with BTC also under its 20-week average.
# Pausing a weekly DCA there and buying once it cleared added only a few % of BTC. So the chart reads as a
# 'when not to add' gauge, and the evidence box recomputes those numbers on every build.

IDEA_BCI = {
    'title': 'BTC Conditions Tightness',
    'source': 'rebuilt from a shared chart, 2026-11-30',
    'display_start': '2014-01-03',
    'history_file': os.path.join(DIR, 'bci_composite_history.csv'),
    'window_weeks': 156,
    'scales': {'real2y': 0.634134, 'dxy': 4.481029, 'hy': 1.311951},
    # an input still counts for a week this many days after its last print (the Fed posts the TIPS curve weekly)
    'max_lag_days': {'real2y': 21, 'dxy': 4, 'hy': 5},
    'tight': 72, 'loose': 50,
    'trend_weeks': 20,   # trend break = BTC Friday close under its 20-week average
    # BTC cycle extremes, each the lowest or highest daily close inside its window. The chart reads the
    # tightness in the week of each one (no hindsight on the index side) and how far it had gone in the
    # 13 weeks before.
    'events': [
        ('low', '2014-10-01', '2015-09-30'), ('top', '2017-11-01', '2018-01-31'),
        ('low', '2018-11-01', '2019-01-31'), ('low', '2020-03-01', '2020-03-31'),
        ('top', '2021-10-01', '2021-12-31'), ('low', '2022-11-01', '2022-12-31'),
        ('top', '2025-09-01', '2025-12-31'),
    ],
    'lookback_weeks': 13,
    'low_so_far_after_weeks': 8,   # after the last top, the lowest close since is marked as the low so far
}


def fetch_bci_inputs():
    """Daily real 2y yield (Fed GSW TIPS curve), DXY (yfinance) and HY OAS (FRED, last three years only).
    Plain requests defaults on purpose: FRED drops connections that claim to be a browser."""
    out = {}
    try:
        r = requests.get('https://www.federalreserve.gov/data/yield-curve-tables/feds200805.csv', timeout=120)
        r.raise_for_status()
        lines = r.text.splitlines()
        hdr = next(i for i, l in enumerate(lines) if l.startswith('Date,'))
        t = pd.read_csv(io.StringIO('\n'.join(lines[hdr:])), index_col=0, parse_dates=True)
        out['real2y'] = pd.to_numeric(t['TIPSY02'], errors='coerce').dropna().sort_index()
    except Exception as e:
        print(f"  idea: real 2y (Fed GSW) fetch failed ({e})")
    try:
        import yfinance as yf
        raw = yf.download('DX-Y.NYB', start='2009-01-01', progress=False)
        if isinstance(raw.columns, pd.MultiIndex):
            raw.columns = raw.columns.get_level_values(0)
        raw.index = raw.index.tz_localize(None)
        out['dxy'] = raw['Close'].dropna().astype(float).sort_index()
    except Exception as e:
        print(f"  idea: DXY fetch failed ({e})")
    try:
        r = requests.get('https://fred.stlouisfed.org/graph/fredgraph.csv?id=BAMLH0A0HYM2', timeout=60)
        r.raise_for_status()
        h = pd.read_csv(io.StringIO(r.text), index_col=0, parse_dates=True).iloc[:, 0]
        out['hy'] = pd.to_numeric(h, errors='coerce').dropna().sort_index()
    except Exception as e:
        print(f"  idea: HY OAS (FRED) fetch failed ({e})")
    return out


def build_idea_bci(close_fallback=None, cfg=IDEA_BCI, wk=None, inputs=None, today=None):
    if inputs is None:
        inputs = fetch_bci_inputs()
    today = today or pd.Timestamp.now(tz='UTC').tz_localize(None).normalize()
    hist = pd.read_csv(cfg['history_file'], index_col=0, parse_dates=True)['composite']
    keys = ('real2y', 'dxy', 'hy')

    # weekly (Friday) input levels; a week counts once its Friday has passed and while each input is fresh
    levels = pd.DataFrame({k: inputs[k] for k in keys if k in inputs and len(inputs[k])})
    if len(levels):
        levels = levels.loc['2009':].ffill().resample('W-FRI').last()
        for k in levels.columns:
            last = inputs[k].index.max()
            levels.loc[levels.index > last + pd.Timedelta(days=cfg['max_lag_days'][k]), k] = np.nan
        levels = levels[levels.index < today]
    live = pd.Series(dtype=float)
    if all(k in levels.columns for k in keys):
        scaled = pd.DataFrame({k: (100 * np.log(levels[k]) if k == 'dxy' else levels[k]) / cfg['scales'][k]
                               for k in keys})
        live = scaled.dropna().mean(axis=1)
        both = pd.concat([live, hist], axis=1, join='inner').dropna()
        if len(both):
            print(f"  idea: BCI live vs stored composite, {len(both)} weeks overlap, "
                  f"max gap {float((both.iloc[:, 0] - both.iloc[:, 1]).abs().max()):.4f}")
    comp = live.combine_first(hist).sort_index()
    win = cfg['window_weeks']
    lo, hi = comp.rolling(win).min(), comp.rolling(win).max()
    tight = ((comp - lo) / (hi - lo) * 100).dropna()
    view = tight.loc[pd.Timestamp(cfg['display_start']):]
    if len(view) < 52:
        return None
    weeks = view.index
    labels = [d.strftime('%Y-%m-%d') for d in weeks]

    # BTC daily close on each Friday (or the weekly bar's close when daily closes are missing)
    if close_fallback is not None and len(close_fallback):
        btc_daily = close_fallback.astype(float).sort_index()
    elif wk is not None:
        btc_daily = wk['Close'].set_axis(wk.index + pd.Timedelta(days=6))
    else:
        btc_daily = pd.Series(dtype=float)
    btc_fri = btc_daily.reindex(weeks, method='ffill') if len(btc_daily) else pd.Series(np.nan, index=weeks)

    def arr(s, dec):
        s = s.reindex(weeks)
        return [None if pd.isna(v) else round(float(v), dec) for v in s]

    def week_of(date):   # the Friday that closes the week holding this date
        i = int(np.searchsorted(weeks.values, np.datetime64(pd.Timestamp(date)), side='left'))
        return min(i, len(weeks) - 1)

    def event(kind, closes, provisional=False):
        d = closes.idxmin() if kind == 'low' else closes.idxmax()
        if not weeks[0] <= d <= weeks[-1] + pd.Timedelta(days=6):
            return None
        i = week_of(d)
        prior = view.iloc[max(0, i - cfg['lookback_weeks']):i + 1]
        j = prior.idxmax() if kind == 'low' else prior.idxmin()
        return {'kind': kind, 'x': labels[i], 'date': str(d.date()), 'price': round(float(closes.loc[d]), 0),
                't': round(float(view.iloc[i]), 1), 'ext': round(float(prior.loc[j]), 1),
                'ext_weeks': int(i - weeks.get_loc(j)), 'provisional': provisional}

    events = []
    for kind, a, z in cfg['events']:
        closes = btc_daily.loc[a:z]
        e = event(kind, closes) if len(closes) else None
        if e:
            events.append(e)
    if events and events[-1]['kind'] == 'top':
        after = btc_daily.loc[pd.Timestamp(events[-1]['date']) + pd.Timedelta(days=1):]
        if len(after) and after.index[-1] - after.index[0] >= pd.Timedelta(weeks=cfg['low_so_far_after_weeks']):
            e = event('low', after, provisional=True)
            if e:
                events.append(e)

    # trend: BTC Friday close against its 20-week average of Friday closes
    fri = pd.date_range(weeks[0] - pd.Timedelta(weeks=cfg['trend_weeks'] + 4), weeks[-1], freq='W-FRI')
    if len(btc_daily):
        bf = btc_daily.reindex(btc_daily.index.union(fri)).ffill().reindex(fri)
        sma = bf.rolling(cfg['trend_weeks']).mean().reindex(weeks)
    else:
        sma = pd.Series(np.nan, index=weeks)
    below = (btc_fri < sma) & sma.notna()
    loose = view < cfg['loose']

    def zone_of(v, brk):
        if v < cfg['loose']:
            return ('worst', 'no add · loose + trend break') if brk else ('noadd', 'no add · loose')
        return 'ok', 'buy ok · tight' if v >= cfg['tight'] else 'buy ok'

    kinds = [zone_of(v, b)[0] for v, b in zip(view.values, below.values)]
    now, t_now = weeks[-1], float(view.iloc[-1])
    kind, label = zone_of(t_now, bool(below.iloc[-1]))
    run = view[[k != kind for k in kinds]]
    since = view.index[view.index > run.index[-1]][0] if len(run) else weeks[0]
    status = {'t': round(t_now, 1), 'date': str(now.date()), 'zone_kind': kind, 'zone_label': label,
              'since': str(since.date()), 'weeks_in_zone': int((weeks >= since).sum()),
              'chg_4w': round(t_now - float(view.iloc[-5]), 1) if len(view) > 4 else None,
              'price': round(float(btc_daily.iloc[-1]), 0) if len(btc_daily) else None,
              'sma20': round(float(sma.iloc[-1]), 0) if pd.notna(sma.iloc[-1]) else None,
              'below': bool(below.iloc[-1])}
    for k in keys:
        if k in levels.columns and len(levels[k].loc[:now].dropna()):
            s = levels[k].loc[:now].dropna()
            prev = s.loc[:now - pd.Timedelta(weeks=26)]
            status[k] = round(float(s.iloc[-1]), 2)
            status[k + '_asof'] = str(inputs[k].index.max().date())
            if len(prev):
                status[k + '_chg26'] = round(float((s.iloc[-1] / prev.iloc[-1] - 1) * 100 if k == 'dxy'
                                                   else s.iloc[-1] - prev.iloc[-1]), 2)
    if not len(live) or live.index.max() < now:
        status['stale'] = True   # live inputs missing: the stored composite carries the series

    # evidence (BT0113/BT0114 on live data): signal at week w, buy at the close of w+1 because the real 2y prints
    # late; mean BTC log return over the next 13/26/52 weeks, by zone. And a weekly DCA that parks its cash in
    # loose weeks and spends it all in the next week that is not: BTC gained against buying every week, with the
    # 95th percentile of the same pause shifted to random dates (rotated by 52 weeks or more).
    evidence = None
    if len(btc_daily) and btc_fri.notna().all():
        lp = np.log(btc_fri)
        rows = {}
        for g, m in (('ok', ~loose), ('noadd', loose), ('worst', loose & below)):
            row = {'share': round(float(m.mean()), 3)}
            for h in (13, 26, 52):
                f = lp.shift(-(1 + h)) - lp.shift(-1)
                sel = f[m & f.notna()]
                row[f'h{h}'] = round(float(sel.mean()), 3) if len(sel) else None
            rows[g] = row
        px = btc_fri.values

        def dca_gain(avoid):
            cash, btc = 0.0, 0.0
            for price, skip in zip(px, avoid):
                cash += 1.0
                if not skip:
                    btc += cash / price
                    cash = 0.0
            return (btc + cash / px[-1]) / (1.0 / px).sum() - 1

        pause = loose.shift(1, fill_value=False).values.astype(bool)
        rng = np.random.default_rng(114)
        null = [dca_gain(np.roll(pause, k)) for k in rng.integers(52, len(pause) - 52, 500)]
        evidence = {'rows': rows, 'dca_gain': round(dca_gain(pause), 4),
                    'dca_null_q95': round(float(np.percentile(null, 95)), 4), 'from': labels[0][:4]}

    def span(kind):
        v = [e['t'] for e in events if e['kind'] == kind and not e['provisional']]
        return f"{len(v)} {kind}s read {min(v):.0f}&ndash;{max(v):.0f}%" if v else ''
    read = ', '.join(s for s in (span('low'), span('top')) if s)
    note = ("Real 2y yield (Fed GSW), dollar (DXY) and HY spreads (ICE BofA OAS), equal weights, each scaled by its "
            "26-week swings in 2010-13; tightness = % of the trailing 3-year range, 100 = tightest &mdash; read as a "
            "<b>when-not-to-add</b> gauge: <span style=\"color:#ff5252\">below the dashed 50 (red) buys have done badly "
            "over the next 6&ndash;12 months</span>, <span style=\"color:#ff1744\">worst with BTC also under its 20-week "
            "average (dark red behind BTC)</span>; <span style=\"color:#00e676\">above 50 buying has been fine</span>, and "
            "the shared chart's 72 buy-back line (dotted) did no better than 50&ndash;72. Pausing a weekly DCA in red and "
            "buying once it clears has added only a few % of BTC (box): hold back extra size and leverage in red, don't "
            "try to time the bottom &mdash; lower panel BTC (log); dashed verticals at the BTC "
            "<span style=\"color:#00e676\">lows</span> and <span style=\"color:#ff5252\">tops</span>, labelled with that "
            f"week's tightness ({read}) &mdash; {cfg['source']}, matches it at correlation 0.996; tests BT0113/BT0114 "
            "&mdash; refreshes daily &mdash; an idea, not a validated signal")
    return {'kind': 'bci', 'title': cfg['title'], 'source': cfg['source'], 'note': note, 'weeks': labels,
            't': arr(view, 1), 'btc': arr(btc_fri, 0), 'below': [int(b) for b in below.values],
            'real2y': arr(levels['real2y'], 2) if 'real2y' in levels.columns else [None] * len(weeks),
            'dxy': arr(levels['dxy'], 2) if 'dxy' in levels.columns else [None] * len(weeks),
            'hy': arr(levels['hy'], 2) if 'hy' in levels.columns else [None] * len(weeks),
            'events': events, 'tight': cfg['tight'], 'loose': cfg['loose'], 'status': status,
            'evidence': evidence}


# Power law of cycle lows (shared chart 2026-12-02): median regression of log close on log block height through
# the bear-market lows; next low = last low + the mean low-to-low gap in blocks. Replicated: the median (least
# absolute deviation) line runs through the 2011 and 2026 lows, slope 5.60, $170,024 at block 1,156,704 (chart
# $170,066, rounding of its closes). BT0116 (backtests/): called from the lows before it, the next low came out
# -37% / +18% / +6% (2018 / 2022 / 2026); BTC closed under the line on ~12% of days since 2015, for most of
# 2015-16 and as deep as -28%.
IDEA_CYCLE_LOWS = {
    'title': 'BTC Power Law of Cycle Lows',
    'source': 'transcribed from a shared chart, 2026-12-02',
    # (date, block height at that day's close, close) as given in the chart
    'lows': [('2011-11-18', 153884, 2.11), ('2015-01-14', 338981, 176.0),
             ('2018-12-15', 554002, 3185.0), ('2022-11-09', 762494, 15758.0)],
    # the running cycle: its low is the chart's, until BTC closes under it after this top; then the lowest close
    # since the top takes its place. When a new cycle top is in, move the low into 'lows' and set the new top here.
    'cycle_top': '2025-10-06',
    'chart_low': ('2026-06-30', 956140, 58525.0),
    'x_range': (120000, 1500000),
    'floor_from': '2015-01-15',   # first day with a line through two lows
}
# fallback when the supply series cannot be fetched: (date, height at that day's close)
BLOCK_ANCHORS = [('2009-01-03', 0), ('2012-11-28', 210000), ('2016-07-09', 420000), ('2020-05-11', 630000),
                 ('2024-04-20', 840000)] + [(d, h) for d, h, _ in IDEA_CYCLE_LOWS['lows']] + [IDEA_CYCLE_LOWS['chart_low'][:2]]


def _supply_to_height(s):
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


def fetch_block_heights():
    """Block height at the close (24:00 UTC) of each day, from blockchain.com's coin-supply series."""
    try:
        r = requests.get('https://api.blockchain.info/charts/total-bitcoins?timespan=all&sampled=false&format=json',
                         timeout=60)
        r.raise_for_status()
        v = r.json()['values']
        ts = pd.to_datetime([p['x'] for p in v], unit='s')
        h = pd.Series(_supply_to_height([p['y'] for p in v]), index=ts).groupby(level=0).last()
        day = pd.date_range(h.index.min().normalize(), h.index.max().normalize(), freq='D')
        # a day's value is the height at 00:00 UTC, so the close of day d is the value of d + 1
        return h.reindex(h.index.union(day)).interpolate('time').reindex(day).shift(-1).dropna().cummax()
    except Exception as e:
        print(f"  idea: block heights (blockchain.com) failed ({e}), using halving anchors")
        a = pd.Series({pd.Timestamp(d): float(h) for d, h in BLOCK_ANCHORS}).sort_index()
        day = pd.date_range(a.index.min(), a.index.max(), freq='D')
        return a.reindex(a.index.union(day)).interpolate('time').reindex(day)


def _lad_line(x, y):
    """Median (least absolute deviation) line; with one regressor an optimum runs through two of the points."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    if len(x) == 2:
        s = (y[1] - y[0]) / (x[1] - x[0])
        return y[0] - s * x[0], s
    best = None
    for i in range(len(x)):
        for j in range(i + 1, len(x)):
            s = (y[j] - y[i]) / (x[j] - x[i])
            a = y[i] - s * x[i]
            e = np.abs(y - a - s * x).sum()
            if best is None or e < best[0] - 1e-12:
                best = (e, a, s)
    return best[1], best[2]


def build_idea_cycle_lows(close_fallback=None, cfg=IDEA_CYCLE_LOWS, wk=None, heights=None):
    if close_fallback is None or not len(close_fallback):
        return None
    px = close_fallback.astype(float).sort_index()
    hd = heights if heights is not None else fetch_block_heights()
    if hd is None or len(hd) < 400:
        return None
    rate = float((hd.iloc[-1] - hd.iloc[-366]) / 365)
    last_d, last_h = hd.index[-1], float(hd.iloc[-1])

    def h_at(dates):
        dates = pd.DatetimeIndex(dates)
        out = hd.reindex(dates).values.astype(float)
        late = dates > last_d
        out[late] = last_h + rate * (dates[late] - last_d).days
        return out

    def date_at(h):
        if h <= last_h:
            return hd.index[min(int(np.searchsorted(hd.values, h)), len(hd) - 1)]
        return last_d + pd.Timedelta(days=(h - last_h) / rate)

    lows = [{'date': d, 'h': float(h), 'price': float(p), 'provisional': False} for d, h, p in cfg['lows']]
    cd, ch, cp = cfg['chart_low']
    since = px.loc[pd.Timestamp(cfg['cycle_top']):]
    if len(since) and since.min() < cp:
        d = since.idxmin()
        lows.append({'date': d.strftime('%Y-%m-%d'), 'h': float(h_at([d])[0]), 'price': float(since.min()),
                     'provisional': True})
    else:
        lows.append({'date': cd, 'h': float(ch), 'price': float(cp), 'provisional': True})
    for lw in lows:
        lw['label'] = pd.Timestamp(lw['date']).strftime('%b %Y')

    def line_through(ls):
        a, s = _lad_line(np.log10([lw['h'] for lw in ls]), np.log10([lw['price'] for lw in ls]))
        nxt = ls[-1]['h'] + float(np.mean(np.diff([lw['h'] for lw in ls])))
        return a, s, nxt

    a, s, next_h = line_through(lows)
    line = lambda h: 10 ** (a + s * np.log10(h))
    proj_d = date_at(next_h)
    proj = {'h': round(next_h), 'price': round(float(line(next_h))), 'date': proj_d.strftime('%Y-%m-%d'),
            'label': proj_d.strftime('%b %Y')}

    # BTC weekly closes plus the last close, placed at their block height
    x0, x1 = cfg['x_range']
    wkc = px.resample('W-FRI').last().dropna()
    if wkc.index[-1] > px.index[-1]:   # the running week is labelled by its coming Friday
        wkc = pd.concat([wkc.iloc[:-1], px.iloc[-1:]])
    hh = h_at(wkc.index)
    keep = np.isfinite(hh) & (hh >= x0)
    price = [[round(float(h)), round(float(p), 2 if p < 100 else 0), d.strftime('%Y-%m-%d')]
             for h, p, d in zip(hh[keep], wkc.values[keep], wkc.index[keep])]

    now_d = px.index[-1]
    now_h = float(h_at([now_d])[0])
    now_p = float(px.iloc[-1])
    now_line = float(line(now_h))
    run = lows[-1]

    # BT0116 on live data: each low called from the lows before it (fit on those, projected at their mean gap)
    wf = []
    for k in range(2, len(lows)):
        ak, sk, nk = line_through(lows[:k])
        pk = 10 ** (ak + sk * np.log10(nk))
        wf.append({'label': lows[k]['label'] + (' so far' if lows[k]['provisional'] else ''),
                   'err': round(float(pk / lows[k]['price'] - 1), 3),
                   'days': int((date_at(nk) - pd.Timestamp(lows[k]['date'])).days)})
    fl = px.loc[pd.Timestamp(cfg['floor_from']):]
    fh = h_at(fl.index)
    ok = np.isfinite(fh)
    ratio = pd.Series(fl.values[ok] / line(fh[ok]) - 1, index=fl.index[ok])
    below = ratio < 0
    evidence = {'wf': wf, 'share_below': round(float(below.mean()), 3),
                'share_below_2017': round(float(below.loc['2017':].mean()), 3),
                'deepest': round(float(ratio.min()), 3), 'deepest_date': ratio.idxmin().strftime('%b %Y'),
                'from': cfg['floor_from'][:4]}

    # halving clock (BT0118): lows came 56-94k blocks before the next halving, tops 63-80k after the previous one.
    # Tops by rule = highest close before the first low and between consecutive lows. Each window is the halving
    # -/+ the range of offsets of all earlier events of its kind (>= 2), so past windows are walk-forward.
    HALV = 210000
    bounds = [px.index[0]] + [pd.Timestamp(lw['date']) for lw in lows]
    tops = []
    for t0, t1 in zip(bounds[:-1], bounds[1:]):
        w = px.loc[t0:t1]
        if len(w):
            d = w.idxmax()
            tops.append({'date': d.strftime('%Y-%m-%d'), 'h': float(h_at([d])[0]), 'price': float(w.max()),
                         'label': d.strftime('%b %Y')})
    tops = [t for t in tops if np.isfinite(t['h'])]

    def span(lo, hi):
        a_, b_ = date_at(lo), date_at(hi)
        return f"{a_:%b}&ndash;{b_:%b %Y}" if a_.year == b_.year else f"{a_:%b %Y}&ndash;{b_:%b %Y}"

    windows, offs_by = [], {}
    for kind, evs in (('low', lows), ('top', [t for t in tops if t['h'] >= HALV])):
        offs = [((e['h'] // HALV + 1) * HALV - e['h']) if kind == 'low' else (e['h'] - (e['h'] // HALV) * HALV)
                for e in evs]
        offs_by[kind] = offs
        for i in range(2, len(evs) + 1):
            prior = offs[:i]
            if i < len(evs):
                hv = (evs[i]['h'] // HALV + (1 if kind == 'low' else 0)) * HALV
            else:   # the next one: one halving period on from the last event
                hv = (evs[-1]['h'] // HALV + (2 if kind == 'low' else 1)) * HALV
            lo, hi = (hv - max(prior), hv - min(prior)) if kind == 'low' else (hv + min(prior), hv + max(prior))
            win = {'kind': kind, 'lo': round(lo), 'hi': round(hi), 'span': span(lo, hi), 'n_prior': i,
                   'event': None, 'hit': None, 'days_out': None, 'next': i == len(evs)}
            if i < len(evs):
                h = evs[i]['h']
                out = 0.0 if lo <= h <= hi else (h - lo if h < lo else h - hi)
                win.update({'event': evs[i]['label'] + (' so far' if evs[i].get('provisional') else ''),
                            'hit': out == 0, 'days_out': int(round(out / rate)),
                            'running': bool(evs[i].get('provisional'))})
            windows.append(win)
    halvings = [{'h': k * HALV, 'label': date_at(k * HALV).strftime('%b %Y'), 'est': k * HALV > last_h}
                for k in range(1, 10) if x0 <= k * HALV <= x1 / 1.08]
    run_win = next((w for w in windows if w['kind'] == 'low' and w.get('running')), None)
    top_next = next((w for w in windows if w['kind'] == 'top' and w['next']), None)
    low_next = next((w for w in windows if w['kind'] == 'low' and w['next']), None)
    evidence['clock'] = {k: [{'event': w['event'], 'hit': w['hit'], 'days_out': w['days_out']}
                             for w in windows if w['kind'] == k and not w['next']] for k in ('low', 'top')}

    # top band (BT0119): a top's multiple over the cycle-low line has shrunk about exponentially with block height,
    # log10(top / line) = c + d * h (median fit through the tops), band = fit -/+ the largest miss of a top.
    # Walk-forward: each top from the tops before it, against the line through the lows dated before it.
    def mult_fit(ts, ln):
        x = np.array([t['h'] for t in ts]) / 1e6
        y = np.log10([t['price'] / ln(t['h']) for t in ts])
        c, d = _lad_line(x, y)
        return (lambda h: ln(h) * 10 ** (c + d * np.asarray(h, float) / 1e6)), float(np.abs(y - c - d * x).max())
    band = None
    tb_wf = []
    if len(tops) >= 3:
        top_c, top_w = mult_fit(tops, line)
        b_end = top_next['hi'] if top_next else tops[-1]['h']
        hs = np.union1d(np.geomspace(max(x0, tops[0]['h']), b_end, 90), [tops[-1]['h']])   # the split is a vertex of both halves
        band = {'pts': [[round(float(h)), round(float(top_c(h) / 10 ** top_w), 2), round(float(top_c(h) * 10 ** top_w), 2)]
                        for h in hs],
                'split': round(tops[-1]['h']), 'half_width': round(10 ** top_w - 1, 3)}
        if top_next:
            ends = [top_c(top_next['lo']), top_c(top_next['hi'])]
            band['next'] = [round(min(ends) / 10 ** top_w), round(max(ends) * 10 ** top_w)]
        for k in range(2, len(tops)):
            prior_lows = [lw for lw in lows if pd.Timestamp(lw['date']) < pd.Timestamp(tops[k]['date'])]
            if len(prior_lows) < 2:
                continue
            ak, sk, _ = line_through(prior_lows)
            fk, wk_ = mult_fit(tops[:k], lambda h, ak=ak, sk=sk: 10 ** (ak + sk * np.log10(h)))
            pk = float(fk(tops[k]['h']))
            tb_wf.append({'label': tops[k]['label'][-4:], 'err': round(pk / tops[k]['price'] - 1, 3),
                          'inside': bool(abs(np.log10(tops[k]['price'] / pk)) <= wk_) if k >= 3 else None})

    years = []
    for yr in range(2012, 2032, 2):
        h = float(h_at([pd.Timestamp(f'{yr}-01-01')])[0])
        if np.isfinite(h) and x0 <= h <= x1:
            years.append([yr, round(h)])
    resid = [round(float(np.log10(lw['price'] / line(lw['h']))), 3) for lw in lows]
    status = {'price': now_p, 'date': now_d.strftime('%Y-%m-%d'), 'height': round(now_h), 'line': round(now_line),
              'vs_line': round(now_p / now_line - 1, 3), 'run_low': run['price'], 'run_label': run['label'],
              'vs_low': round(now_p / run['price'] - 1, 3), 'cycle_top': cfg['cycle_top'][:7],
              'zone_kind': 'under' if now_p < now_line else 'over',
              'zone_label': f"{'under' if now_p < now_line else 'over'} the cycle-low line ({now_p / now_line - 1:+.0%})",
              'low_window': run_win['span'] if run_win else None,
              'in_low_window': bool(run_win and run_win['lo'] <= now_h <= run_win['hi']),
              'top_window': top_next['span'] if top_next else None,
              'top_band': band.get('next') if band else None,
              'low_window_next': low_next['span'] if low_next else None}
    clock = lambda k: ', '.join(c['event'] + (' inside' if c['hit'] else f" {abs(c['days_out'])} d {'early' if c['days_out'] < 0 else 'late'}")
                                for c in evidence['clock'][k])
    mults = ' &rarr; '.join(f'{m:.0f}&times;' if m >= 10 else f'{m:.1f}&times;' for m in (t['price'] / line(t['h']) for t in tops))
    band_txt = '' if not band else (
        "<span style=\"color:#ffb74d\">Amber band, tops</span> (highest close between two lows): their multiple over "
        f"the blue line, {mults}, has shrunk about exponentially with block height; the band is that fit "
        f"&plusmn;{band['half_width']:.0%}, the largest miss of a top (BT0119). Each top from the tops before it: "
        + ', '.join(f"{w['label']} {w['err']:+.0%}" + ('' if w['inside'] is None else ' (inside)' if w['inside'] else ' (above the band)' if w['err'] > 0 else ' (below the band)')
                    for w in tb_wf)
        + "; a straight power law through the tops missed by +13/+56/+193% (BT0117). ")
    note = ("<span style=\"color:#4a9eff\">Blue line</span>: median (least-absolute) regression of log close on log "
            "block height (&ldquo;protocol time&rdquo;) through the bear-market lows; it runs through "
            f"{', '.join(lw['label'] for lw, r in zip(lows, resid) if abs(r) < 1e-4)}; "
            f"{', '.join(lw['label'] + f' sits {10 ** r - 1:+.0%} off it' for lw, r in zip(lows, resid) if abs(r) >= 1e-4)}"
            ". Next low = last low + the "
            f"mean gap between lows ({np.mean(np.diff([lw['h'] for lw in lows])):,.0f} blocks, about "
            f"{np.mean(np.diff([lw['h'] for lw in lows])) / rate / 365.25:.1f} years at today's "
            f"{rate:.0f} blocks a day). The {run['label']} low is the lowest close since the {cfg['cycle_top'][:7]} top, "
            "not final: a lower close moves the low, the line and the projection. Each low from the lows before it "
            "(BT0116): " + ', '.join(f"{w['label']} {w['err']:+.0%} / {abs(w['days'])} d {'early' if w['days'] < 0 else 'late'}" for w in wf)
            + f"; BTC closed under the line on {evidence['share_below']:.0%} of days since {evidence['from']} "
            f"({evidence['share_below_2017']:.0%} since 2017), at worst {evidence['deepest']:+.0%} in {evidence['deepest_date']}. "
            + band_txt
            + "Dotted lines: halvings. Strips: halving-clock windows, each from the cycles before it (BT0118): red, lows "
            f"{min(offs_by['low']) / 1e3:.0f}&ndash;{max(offs_by['low']) / 1e3:.0f}k blocks before a halving "
            f"({clock('low')}); amber, tops {min(offs_by['top']) / 1e3:.0f}&ndash;{max(offs_by['top']) / 1e3:.0f}k "
            f"after one ({clock('top')}) &mdash; block heights from blockchain.com's coin supply "
            f"&mdash; {cfg['source']} &mdash; refreshes daily &mdash; an idea, not a validated signal")
    return {'kind': 'cyclelows', 'title': cfg['title'], 'source': cfg['source'], 'note': note,
            'price': price, 'lows': lows, 'fit': {'a': a, 's': s}, 'proj': proj, 'x_range': [x0, x1],
            'years': years, 'evidence': evidence, 'status': status, 'tops': tops, 'windows': windows,
            'halvings': halvings, 'top_band': band}


# Idea 6: the four-year cycle as calendar years, one row per cycle (transcribed from a shared chart, 2026-12-04).
# Bear = the year after a cycle top, then Pre-Bull, 1st Bull (the halving year), 2nd Bull (the top year).
# Weekly candles and each year's return refresh daily; BT0121 checked the phases on daily closes.

IDEA_CYCLE_YEARS = {
    'title': 'BTC Four-Year Cycle',
    'source': 'transcribed from a shared chart, 2026-12-04',
    'phases': [('bear', 'Bear'), ('pre', 'Pre-Bull'), ('bull1', '1st Bull'), ('bull2', '2nd Bull')],
    'cycles': [2014, 2018, 2022, 2026],    # each row by its Bear year
}


def build_idea_cycle_years(close_fallback=None, cfg=IDEA_CYCLE_YEARS, wk=None, today=None):
    if close_fallback is None or not len(close_fallback):
        return None
    px = close_fallback.astype(float).sort_index()
    px = px[~px.index.duplicated(keep='last')]
    if wk is None:
        wk = fetch_btc_weekly_ohlc(px)
    # weeks before the OHLC history starts (yfinance BTC-USD begins Sep 2014): candles from daily closes
    d = pd.DataFrame({'Open': px.shift(1).fillna(px), 'Close': px})
    d['High'] = d[['Open', 'Close']].max(axis=1)
    d['Low'] = d[['Open', 'Close']].min(axis=1)
    cw = d.resample('W-SUN').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    cw.index = cw.index - pd.Timedelta(days=6)
    weeks = cw if wk is None or not len(wk) else pd.concat([cw[cw.index < wk.index[0]], wk])
    today = pd.Timestamp(today) if today is not None else px.index[-1]
    names = [n for _, n in cfg['phases']]
    r2 = lambda v: round(float(v), 2 if v < 100 else 0)

    def year_ret(y):
        prev, cur = px.loc[:f'{y - 1}-12-31'], px.loc[f'{y}-01-01':f'{y}-12-31']
        if not len(prev) or not len(cur):
            return None
        return {'ret': round(float(cur.iloc[-1] / prev.iloc[-1] - 1), 4), 'full': cur.index[-1] >= pd.Timestamp(f'{y}-12-31'),
                'to': cur.index[-1].strftime('%Y-%m-%d')}

    rows = []
    for y0 in cfg['cycles']:
        w = weeks[(weeks.index >= pd.Timestamp(f'{y0}-01-01') - pd.Timedelta(days=6)) & (weeks.index < pd.Timestamp(f'{y0 + 4}-01-01'))]
        x = [min(max(((m + pd.Timedelta(days=3)) - pd.Timestamp(f'{y0}-01-01')).days / 365.25, 0.0), 4.0) for m in w.index]
        span = px.loc[f'{y0}-01-01':f'{y0 + 3}-12-31']
        cells = []
        for k in range(4):
            r = year_ret(y0 + k)
            cells.append({'year': y0 + k, 'ret': r['ret'] if r else None, 'full': bool(r and r['full'])})
        rows.append({
            'y0': y0, 'cells': cells,
            'candles': [[round(xx, 4), r2(o), r2(c), r2(l), r2(h)] for xx, o, c, l, h in
                        zip(x, w['Open'], w['Close'], w['Low'], w['High'])],
            'dates': [m.strftime('%Y-%m-%d') for m in w.index],
            'top': None if not len(span) else {'date': span.idxmax().strftime('%Y-%m-%d'), 'price': float(span.max())},
            'low': None if not len(span) else {'date': span.idxmin().strftime('%Y-%m-%d'), 'price': float(span.min())},
        })

    k_now = (today.year - cfg['cycles'][0]) % 4
    ph_now, ph_next = names[k_now], names[(k_now + 1) % 4]
    ytd = year_ret(today.year)
    past = lambda k: [c for row in rows for c in [row['cells'][k]] if c['full']]
    nxt = past((k_now + 1) % 4)
    done = [row for row in rows if all(c['full'] for c in row['cells'])]
    pct = lambda v: f"{v:+.0%}".replace('-', '&minus;')
    frac = lambda s: (pd.Timestamp(s).dayofyear - 1) / (366 if pd.Timestamp(s).is_leap_year else 365)
    status = {'price': float(px.iloc[-1]), 'date': px.index[-1].strftime('%Y-%m-%d'), 'year': int(today.year),
              'phase': ph_now, 'phase_kind': cfg['phases'][k_now][0], 'ytd': ytd['ret'] if ytd else None,
              'next_phase': ph_next, 'next_year': int(today.year) + 1,
              'next_past': [{'year': c['year'], 'ret': c['ret']} for c in nxt],
              'zone_label': f"{ph_now} year {today.year}" + (f" ({ytd['ret']:+.0%} so far)" if ytd else '')}
    phase_txt = '; '.join(f"{n} {', '.join(pct(c['ret']) for c in past(k))}" for k, n in enumerate(names))
    note = ("Weekly candles, one row per four-year cycle, one column per calendar year: Bear is the year after a "
            "cycle top, 1st Bull the halving year, 2nd Bull the year of the next top. Each label is that year's "
            f"return, last close to last close. Complete years so far (BT0121): {phase_txt}. "
            "Every complete row topped in its 2nd Bull year (" + ', '.join(pd.Timestamp(r['top']['date']).strftime('%b %Y') for r in done)
            + ") but earlier each time, " + ', '.join(f"{frac(r['top']['date']):.0%}" for r in done)
            + " of the way through the year, so the 2nd Bull year itself ended "
            + ', '.join(pct(r['cells'][3]['ret']) for r in done)
            + ". The lows fell late in the Bear year (" + ', '.join(pd.Timestamp(r['low']['date']).strftime('%b %Y') for r in rows[1:])
            + f", the last one not final) or just after it ({pd.Timestamp(rows[0]['low']['date']):%b %Y}). "
            "The cycle before the first row does not fit the labels: 2011, a &ldquo;Pre-Bull&rdquo; year, rose about "
            "fifteenfold and crashed. Three complete cycles, and the columns are the halving clock in calendar years "
            f"(see the Halving Cycles and Cycle Lows ideas) &mdash; 2014 to Sep 2014 from daily closes &mdash; {cfg['source']} "
            "&mdash; refreshes daily &mdash; an idea, not a validated signal")
    return {'kind': 'cycleyears', 'title': cfg['title'], 'source': cfg['source'], 'note': note,
            'phases': [{'kind': k, 'name': n} for k, n in cfg['phases']], 'rows': rows, 'status': status}


# Idea 7: Empirical Realized Floor Model (ERFM), from an X post, 2026-12-05.
# As posted: 0.85 * (realized cap - cumulative USD transfer volume) / 21M. Taken literally, the volume sum (~$15T,
# blockchain.com estimate) is 14x realized cap and the line has been negative since 2010. The posted "~$40k" matches
# the line without that term, 0.85 * realized cap / 21M, which is what is drawn. Test: BT0123.

IDEA_ERFM = {
    'title': 'BTC Empirical Realized Floor',
    'source': 'from an X post (ERFM), 2026-12-05',
    'k': 0.85, 'max_supply': 21e6, 'zone': 1.10,
    # cycle tops and the lowest close after each (as in the Cycle Lows idea); the Mar 2020 crash is shown, not fitted
    'tops': ['2011-06-08', '2013-12-04', '2017-12-16', '2021-11-08'],
    'lows': ['2011-11-18', '2015-01-14', '2018-12-15', '2022-11-09'],
    'crash': '2020-03-12',
    # the running cycle: its low is the lowest close since this top. After a new cycle top, move that low into
    # 'lows' (and the old top into 'tops') and set the new top here.
    'cycle_top': '2025-10-06',
    'from': '2011-06-01',   # realized cap is near zero before (coins mined at ~$0): the line dives off the chart
}


def fetch_realized_cap():
    """Daily BTC price, realized cap (market cap / MVRV) and coins issued, Coin Metrics community API."""
    url = ("https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?assets=btc"
           "&metrics=PriceUSD,CapMrktCurUSD,CapMVRVCur,SplyCur&frequency=1d&start_time=2010-07-01&page_size=10000")
    rows = []
    while url:
        j = requests.get(url, timeout=60).json()
        rows += j['data']
        url = j.get('next_page_url')
    df = pd.DataFrame(rows)
    df.index = pd.to_datetime(df['time']).dt.tz_localize(None).dt.normalize()
    df = df[['PriceUSD', 'CapMrktCurUSD', 'CapMVRVCur', 'SplyCur']].apply(pd.to_numeric, errors='coerce').dropna()
    df = df[(df.PriceUSD > 0) & (df.CapMVRVCur > 0)]
    return pd.DataFrame({'price': df.PriceUSD, 'rc': df.CapMrktCurUSD / df.CapMVRVCur, 'supply': df.SplyCur})


def build_idea_erfm(close_fallback=None, cfg=IDEA_ERFM, wk=None, cm=None):
    cm = fetch_realized_cap() if cm is None else cm
    if cm is None or len(cm) < 1000:
        return None
    px = cm['price']
    base = cm['rc'] / cfg['max_supply']               # realized cap per eventual coin
    E = cfg['k'] * base
    RP = cm['rc'] / cm['supply']
    sig = lambda v: float(f"{v:.4g}")
    usd = lambda v: f"${v / 1e3:,.1f}K" if v >= 1e4 else f"${v:,.0f}" if v >= 100 else f"${v:,.2f}"
    pct = lambda v: f"{v:+.0%}".replace('-', '&minus;')

    def wick(t):
        if wk is None or not len(wk):
            return None
        w = wk[(wk.index <= t) & (wk.index > t - pd.Timedelta(days=7))]
        return None if not len(w) else float(w['Low'].iloc[-1])

    def low_row(date, kind):
        t = pd.Timestamp(date)
        r = {'date': t.strftime('%Y-%m-%d'), 'label': t.strftime('%b %Y'), 'price': float(px.loc[t]),
             'floor': float(E.loc[t]), 'ratio': float(px.loc[t] / E.loc[t]), 'k': float(px.loc[t] / base.loc[t]),
             'mvrv': float(px.loc[t] / RP.loc[t]), 'sply': float(cm['supply'].loc[t] / cfg['max_supply']), 'kind': kind}
        wl = wick(t)
        r['wick_ratio'] = None if wl is None else float(min(wl, r['price']) / r['floor'])
        return r

    lows = [low_row(d, 'low') for d in cfg['lows']]
    crash = low_row(cfg['crash'], 'crash')
    run = px.loc[cfg['cycle_top']:]
    run_low = low_row(run.idxmin(), 'running')
    # closes newer than Coin Metrics (the dashboard feed runs a day ahead) count for the running low
    newer = close_fallback[close_fallback.index > px.index[-1]] if close_fallback is not None else pd.Series(dtype=float)
    if len(newer) and float(newer.min()) < run_low['price']:
        t = newer.idxmin()
        run_low.update({'date': t.strftime('%Y-%m-%d'), 'label': t.strftime('%b %Y'), 'price': float(newer.min()),
                        'ratio': float(newer.min()) / float(E.iloc[-1]), 'wick_ratio': None})

    # walk-forward from 2015 (2011 misses by a third): k = geometric mean of the earlier lows' k
    cyc = lows[1:]
    wf = []
    for i in range(1, len(cyc)):
        for key, scale, nm in [('k', base, 'ERFM'), ('mvrv', RP, 'RP')]:
            k_prev = float(np.exp(np.mean(np.log([r[key] for r in cyc[:i]]))))
            wf.append({'low': cyc[i]['label'], 'model': nm,
                       'err': cyc[i]['price'] / (k_prev * float(scale.loc[cyc[i]['date']])) - 1})

    # zone episodes since 'from': close under zone * floor, gaps <= 90 days merged
    since = px.index >= pd.Timestamp(cfg['from'])
    inzone = (px < cfg['zone'] * E) & since
    days = inzone[inzone].index
    eps = []
    if len(days):
        a = p = days[0]
        for t in days[1:]:
            if (t - p).days > 90:
                eps.append((a, p)); a = t
            p = t
        eps.append((a, p))
    low_ts = [pd.Timestamp(r['date']) for r in lows + [crash]]
    ep = []
    for a, b in eps:
        nxt = px.loc[a:].iloc[:365]
        ep.append({'start': a.strftime('%b %Y'), 'low': any(a <= t <= b for t in low_ts), 'live': b == px.index[-1],
                   'days': int(inzone.loc[a:b].sum()), 'min': float((px.loc[a:b] / E.loc[a:b]).min()),
                   'after': float(nxt.min() / px.loc[a] - 1)})

    # the floor sinks in a bear: peak -> low, and from the first close under realized price to the low (2015-2022)
    drift = []
    for top, r in zip(cfg['tops'][1:], cyc):
        seg = slice(pd.Timestamp(top), pd.Timestamp(r['date']))
        below = (px < RP).loc[seg]
        fb = below[below].index[0] if below.any() else None
        drift.append({'peak': float(E.loc[seg].iloc[-1] / E.loc[seg].max() - 1),
                      'after': None if fb is None else float(E.loc[seg].iloc[-1] / E.loc[fb] - 1)})
    d_after = [x['after'] for x in drift if x['after'] is not None]
    below_now = (px < RP).loc[cfg['cycle_top']:]
    fb_now = below_now[below_now].index[0] if below_now.any() else None
    box = None
    if fb_now is not None and d_after:
        e0 = float(E.loc[fb_now])
        box = {'from': fb_now.strftime('%Y-%m-%d'), 'lo': e0 * (1 + min(d_after)), 'hi': e0 * (1 + max(d_after))}

    # today: a fresher close from the dashboard's price feed, against the latest floor
    last_t, price_now = px.index[-1], float(px.iloc[-1])
    if close_fallback is not None and len(close_fallback) and close_fallback.index[-1] > last_t:
        last_t, price_now = close_fallback.index[-1], float(close_fallback.iloc[-1])
    e_now, rp_now = float(E.iloc[-1]), float(RP.iloc[-1])
    status = {'price': price_now, 'date': last_t.strftime('%Y-%m-%d'), 'floor': e_now, 'rp': rp_now,
              'vs_floor': price_now / e_now - 1, 'vs_rp': price_now / rp_now - 1, 'zone_hi': cfg['zone'] * e_now,
              'in_zone': price_now < cfg['zone'] * e_now, 'run_low': run_low, 'cycle_top': cfg['cycle_top'][:7],
              'box': box, 'cm_date': px.index[-1].strftime('%Y-%m-%d'),
              'zone_label': f"floor {usd(e_now)}, BTC {price_now / e_now:.2f}x"}

    s = px.index >= pd.Timestamp(cfg['from'])
    data = [[t.strftime('%Y-%m-%d'), sig(p), sig(e), sig(r)] for t, p, e, r in zip(px.index[s], px[s], E[s], RP[s])]
    if last_t > px.index[-1]:
        data.append([last_t.strftime('%Y-%m-%d'), sig(price_now), sig(e_now), sig(rp_now)])

    rat = lambda r: f"{r['label'][-4:]} {r['ratio']:.2f}&times;"
    wfs = lambda nm: ', '.join(f"{w['low'][-4:]} {pct(w['err'])}" for w in wf if w['model'] == nm)
    done = [e for e in ep if not e['live']]
    false = [e for e in done if not e['low']]
    k_now = cfg['k'] * float(cm['supply'].iloc[-1]) / cfg['max_supply']
    note = (f"Blue line: {cfg['k']} &times; realized cap &divide; 21 million, shaded up to "
            f"{cfg['zone'] - 1:.0%} above it (realized cap = market cap &divide; MVRV, Coin Metrics). Dashed: realized "
            "price, realized cap &divide; coins issued. The post defines ERFM as 0.85 &times; (realized cap &minus; "
            "cumulative USD transfer volume) &divide; 21M; taken literally the volume sum (about $15T on blockchain.com's "
            "estimate) is 14&times; realized cap and the line has been negative since 2010. The post's ~$40k today "
            "matches the line without that term, so that is what is drawn (BT0123). Dividing by 21M rather than by the "
            "coins issued makes the line a rising share of realized price: "
            + ', '.join(f"{r['label'][-4:]} {cfg['k'] * r['sply']:.2f}" for r in lows[1:])
            + f", today {k_now:.2f}. Closes at the cycle lows: " + ', '.join(rat(r) for r in lows[1:])
            + f"; the Mar 2020 crash {crash['ratio']:.2f}&times;"
            + (f" (wick {crash['wick_ratio']:.2f}&times;)" if crash['wick_ratio'] else '')
            + f"; but {rat(lows[0])}. Realized price at the same lows: "
            + ', '.join(f"{r['label'][-4:]} {r['mvrv']:.2f}&times;" for r in lows[1:])
            + f". Fitted only on the lows before it (from 2015), the line missed the next low by {wfs('ERFM')} (low vs "
            f"line); a realized-price floor fitted the same way by {wfs('RP')}. BTC closed inside the shaded zone on "
            f"{inzone.sum() / since.sum():.1%} of days since {cfg['from'][:4]}, in {len(ep)} episodes: "
            f"{sum(e['low'] for e in done)} at cycle lows"
            + (', ' + ', '.join(f"{e['start']} ({e['days']} d, {e['min']:.2f}&times;, then {pct(e['after'])})" for e in false) if false else '')
            + (', and now' if any(e['live'] for e in ep) else '')
            + ". The floor itself sinks in a bear as coins re-price lower: "
            f"{pct(max(x['peak'] for x in drift))} to {pct(min(x['peak'] for x in drift))} from its peak to the low"
            + (f", {pct(max(d_after))} to {pct(min(d_after))} after the first close under realized price (2015&ndash;2022)" if d_after else '')
            + ("; the box right of today applies that to the floor on " + pd.Timestamp(box['from']).strftime('%d %b %Y') if box else '')
            + ". Three cycle lows, one fitted constant and the 21M choice, which is what makes 2015 fit: in-sample. "
            f"The running cycle is the first test &mdash; {cfg['source']} &mdash; refreshes daily &mdash; an idea, not a "
            "validated signal")
    return {'kind': 'erfm', 'title': cfg['title'], 'source': cfg['source'], 'note': note, 'data': data,
            'lows': lows + [crash, run_low], 'zone': cfg['zone'], 'from': cfg['from'], 'status': status,
            'zoom_from': (pd.Timestamp(cfg['cycle_top']) - pd.Timedelta(days=90)).strftime('%Y-%m-%d')}


# Idea: a "Price-to-Volatility" percentile (rebuilt from a shared chart without source or formula, 2026-12-12).
# The chart's gridlines are in-sample quantiles of a raw number, and its line is matched about equally well by two
# builds (BT0126): the log gap of price to its 2,000-day average over the standard deviation of the log price in
# that window (drawn here: trailing data only, no fit), and the gap to an expanding log-log trend over two-year
# return volatility. Rank correlation with the digitized chart 0.94, mean gap 7.6 percentile points, same colour
# band on 72% of days. Bands are ranks over the whole chart, as in the original; the note scores what followed
# with the rank as it stood on each day. BT0126: a cycle gauge that moves with the EQM risk (rank corr 0.85), red
# months before the tops, the long window does the work and the volatility term adds nothing.

IDEA_PRICE_VOL = {
    'title': 'BTC Price-to-Volatility',
    'source': 'rebuilt from a shared chart, 2026-12-12',
    'window': 2000,                    # days, for both the average and the standard deviation of the log close
    'min_history': 200,
    'display_start': '2011-11-11',     # where the chart starts
    'real_time_from': '2015-01-01',    # forward returns are scored from here, on the rank as seen at the time
    'bands': [(25, 'blue'), (50, 'green'), (75, 'yellow'), (95, 'orange'), (100, 'red')],
    'extreme': (5, 95),                # episodes under / over these real-time percentiles
}


def _late_ideas(close, wk, builders):
    """Ideas registered below the main list in __main__, one line each, built with the same guard."""
    out = []
    for builder in builders:
        try:
            idea = builder(close, wk=wk)
            if idea:
                out.append(idea)
                print(f"  Idea '{idea['title']}': ${idea['status']['price']:,.0f} | {idea['status']['zone_label']}")
        except Exception as e:
            print(f"  idea build failed ({builder.__name__}: {e}) — idea omitted")
    return out


def build_idea_price_vol(close_fallback=None, cfg=IDEA_PRICE_VOL, wk=None):
    if close_fallback is None or not len(close_fallback):
        return None
    px = close_fallback.astype(float).sort_index()
    px = px[~px.index.duplicated(keep='last')]
    px = px.reindex(pd.date_range(px.index[0], px.index[-1], freq='D')).ffill()
    n, mp = cfg['window'], cfg['min_history']
    lp = np.log(px)
    z_all = ((lp - np.log(px.rolling(n, min_periods=mp).mean())) / lp.rolling(n, min_periods=mp).std()).dropna()
    z = z_all.loc[pd.Timestamp(cfg['display_start']):]
    if len(z) < 1500:
        return None
    cuts = [b for b, _ in cfg['bands']]
    names = [c for _, c in cfg['bands']]
    q = [float(z.quantile(c / 100)) for c in cuts[:-1]]             # the gridlines: quantiles over the whole chart
    pct = z.rank(pct=True) * 100                                    # as in the chart: a rank with hindsight
    band_of = lambda p: int(np.searchsorted(cuts[:-1], p, side='right'))
    band = pct.map(band_of)
    a = z_all.values                                                # the rank as it stood on each day
    rt = pd.Series([float(np.mean(a[:i + 1] <= a[i])) * 100 for i in range(len(a))], index=z_all.index)

    # what followed, by band, on the real-time rank (BT0126 B1)
    rts = rt.loc[pd.Timestamp(cfg['real_time_from']):]
    f365 = (lp.shift(-365) - lp).reindex(rts.index)
    rb = rts.map(band_of)
    after = []
    for i in range(len(cuts)):
        x = f365[(rb == i) & f365.notna()]
        after.append({'band': names[i], 'mean': float(np.expm1(x.mean())) if len(x) else None,
                      'up': float((x > 0).mean()) if len(x) else None, 'n': int(len(x))})

    # episodes under / over the extremes on the real-time rank, days less than 180 apart merged (BT0126 B2)
    def episodes(flag, low):
        eps = []
        for d in flag.index[flag.values]:
            if eps and (d - eps[-1][-1]).days < 180:
                eps[-1].append(d)
            else:
                eps.append([d])
        out = []
        for ep in eps:
            d0 = ep[0]
            w = px.loc[d0:d0 + pd.Timedelta(days=365)]
            ext = w.idxmin() if low else w.idxmax()
            out.append({'first': d0.strftime('%Y-%m-%d'), 'price': float(px.loc[d0]), 'days': len(ep),
                        'move': float(w.loc[ext] / px.loc[d0] - 1), 'move_days': int((ext - d0).days),
                        'done': bool(d0 + pd.Timedelta(days=365) <= px.index[-1])})
        return out
    lo_thr, hi_thr = cfg['extreme']
    ep_lo, ep_hi = episodes(rts < lo_thr, True), episodes(rts > hi_thr, False)

    today = z.index[-1]
    b_now = int(band.iloc[-1])
    same = (band == b_now).values[::-1]
    streak = int(np.argmin(same)) if not same.all() else len(same)
    since = z.index[len(z) - streak]
    lower = z.iloc[:-1][z.iloc[:-1] <= z.iloc[-1]]
    labels = ['under 25', '25 to 50', '50 to 75', '75 to 95', 'over 95']
    status = {'price': float(px.iloc[-1]), 'date': today.strftime('%Y-%m-%d'), 'pct': float(pct.iloc[-1]),
              'pct_rt': float(rt.iloc[-1]), 'z': float(z.iloc[-1]), 'band': names[b_now], 'band_label': labels[b_now],
              'since': since.strftime('%Y-%m-%d'), 'days_in_band': streak,
              'last_as_low': lower.index[-1].strftime('%Y-%m-%d') if len(lower) else None,
              'days_lower': int(len(lower)), 'days_total': int(len(z)),
              'zone_label': f"{pct.iloc[-1]:.1f}th percentile ({labels[b_now]})"}

    pc = lambda v: f"{v:+.0%}".replace('-', '&minus;')
    sw = {'blue': '#4a9eff', 'green': '#00e676', 'yellow': '#ffd54f', 'orange': '#ff9800', 'red': '#ff5252'}
    after_txt = ', '.join(f"<span style=\"color:{sw[r['band']]}\">{lb}</span> {pc(r['mean'])} / {r['up']:.0%}"
                          for r, lb in zip(after, labels) if r['n'])
    hi_txt = '; '.join(f"{e['first'][:7]} at ${e['price']:,.0f}, then {pc(e['move'])} to the highest close {e['move_days']} days later"
                       for e in ep_hi)
    lo_txt = '; '.join(f"{e['first'][:7]} at ${e['price']:,.0f}, then {pc(e['move'])} to the lowest close "
                       + (f"{e['move_days']} days later" if e['done'] else 'so far') for e in ep_lo)
    note = ("The chart came without a formula, so this is a rebuild: the log of BTC's close over its "
            f"{n:,}-day average, divided by the standard deviation of the log close over the same {n:,} days. "
            "Lines and colours are that number's 25/50/75/95% quantiles over the whole chart, as in the original, so a "
            f"percentile here is a rank with hindsight; ranked only against its own past, today reads {rt.iloc[-1]:.1f}. "
            "Against the original (BT0126): rank correlation 0.94, mean gap 7.6 percentile points, same colour on 72% of "
            "days, same highest (Dec 2017) and lowest (Dec 2026) reading; a second build, the gap to a fitted trend over "
            "two-year volatility, fits as well, and the picture cannot tell them apart. What followed, by the colour "
            f"seen at the time (from {cfg['real_time_from'][:4]}; mean 365-day return / share of days that ended higher): "
            f"{after_txt}. It marks a zone, not the turn. Over {hi_thr}, first days: {hi_txt or 'none'}. Under {lo_thr}: "
            f"{lo_txt or 'none'}; the 2018 low only reached 20. Three cycles: a signal shifted by a year or more does "
            "as well in about one try in five. The long window does the work (with one or two years the sorting is "
            "gone) and the volatility term adds nothing over the plain gap to trend. It moves with the EQM risk (rank "
            f"correlation 0.85) and against Conditions Tightness (&minus;0.57) &mdash; {cfg['source']} &mdash; "
            "refreshes daily &mdash; an idea, not a validated signal")
    r3 = lambda v: round(float(v), 3)
    data = [[d.strftime('%Y-%m-%d'), r3(zv), round(float(p), 1), round(float(pr), 2 if pr < 100 else 0), int(b)]
            for d, zv, p, pr, b in zip(z.index, z.values, pct.values, px.reindex(z.index).values, band.values)]
    return {'kind': 'pricevol', 'title': cfg['title'], 'source': cfg['source'], 'note': note, 'data': data,
            'lines': [{'pct': c, 'z': r3(v)} for c, v in zip(cuts[:-1], q)], 'bands': names,
            'z_range': [r3(z.min()), r3(z.max())], 'after': after, 'episodes': {'low': ep_lo, 'high': ep_hi},
            'status': status}


# Idea 8: a "macro cycle roadmap" in two-year blocks to 2042 (transcribed from a shared chart, 2026-12-06), set
# against what happened and against the halving clock of the Cycle Lows idea. Test: BT0124. The chart's own price
# axis is not a log scale and its plotted path does not match its labels, so only the blocks and targets are used.

IDEA_ROADMAP = {
    'title': 'BTC Macro Cycle Roadmap',
    'source': 'transcribed from a shared chart, 2026-12-06',
    # (first year, last year, kind, label, price target) as given in the chart
    'blocks': [(2019, 2020, 'acc', 'Accumulation', None), (2021, 2022, 'up', 'Uptrend', None),
               (2023, 2024, 'peak', 'Peak', (100e3, 100e3)), (2025, 2026, 'bear', 'Bear', None),
               (2027, 2028, 'acc', 'Accumulation', None), (2029, 2030, 'up', 'Uptrend', None),
               (2031, 2032, 'peak', 'Peak', (300e3, 500e3)), (2033, 2034, 'bear', 'Bear', None),
               (2035, 2037, 'acc', 'Accumulation', None), (2038, 2039, 'up', 'Uptrend', None),
               (2040, 2042, 'peak', 'Peak', (1e6, 1e6))],
}


def build_idea_roadmap(close_fallback=None, cfg=IDEA_ROADMAP, wk=None, heights=None):
    if close_fallback is None or not len(close_fallback):
        return None
    px = close_fallback.astype(float).sort_index()
    px = px[~px.index.duplicated(keep='last')]
    hd = heights if heights is not None else fetch_block_heights()
    cl = build_idea_cycle_lows(px, heights=hd)
    if not cl:
        return None
    HALV = 210000
    rate = float((hd.iloc[-1] - hd.iloc[-366]) / 365)
    last_d, last_h = hd.index[-1], float(hd.iloc[-1])
    d_at = lambda h: (hd.index[min(int(np.searchsorted(hd.values, h)), len(hd) - 1)] if h <= last_h
                      else last_d + pd.Timedelta(days=(h - last_h) / rate))
    h_at = lambda d: float(hd.asof(d)) if d <= last_d else last_h + rate * (d - last_d).days
    line = lambda h: 10 ** (cl['fit']['a'] + cl['fit']['s'] * np.log10(h))
    blocks = cfg['blocks']
    t0, t_end = pd.Timestamp(f"{blocks[0][0]}-01-01"), pd.Timestamp(f"{blocks[-1][1] + 1}-01-01")
    block_of = lambda y: next((b for b in blocks if b[0] <= y <= b[1]), None)
    phase = lambda y: ['Bear', 'Pre-Bull', '1st Bull', '2nd Bull'][(y - 2014) % 4]
    today = px.index[-1]
    fmt = lambda d: pd.Timestamp(d).strftime('%Y-%m-%d')
    usd = lambda v: f"${v / 1e6:g}M" if v >= 1e6 else f"${v / 1e3:,.0f}K" if v >= 1e4 else f"${v:,.0f}"
    pct = lambda v: f"{v:+.0%}".replace('-', '&minus;')
    tname = lambda b: f"{b[0]}&ndash;{str(b[1])[2:]}"

    # what happened: calendar-year signs, turning points, the targets of past peak blocks (BT0124)
    years = []
    for y in range(blocks[0][0], today.year + 1):
        prev, cur = px.loc[:f'{y - 1}-12-31'], px.loc[f'{y}-01-01':f'{y}-12-31']
        r = float(cur.iloc[-1] / prev.iloc[-1] - 1)
        b = block_of(y)
        years.append({'year': y, 'ret': r, 'rm': bool(r < 0 if b[2] == 'bear' else r > 0),
                      'ck': bool(r < 0 if phase(y) == 'Bear' else r > 0), 'label': b[3], 'phase': phase(y)})
    events = []
    for kind, lst in (('top', cl['tops']), ('low', cl['lows'])):
        for e in lst:
            d = pd.Timestamp(e['date'])
            if d < t0:
                continue
            b = block_of(d.year)
            events.append({'kind': kind, 'date': fmt(d), 'price': float(e['price']), 'label': d.strftime('%b %Y'),
                           'provisional': bool(e.get('provisional')), 'block': tname(b) + ' ' + b[3],
                           'rm': (b[2] == 'peak') if kind == 'top' else (b[2] in ('bear', 'acc')),
                           'ck': (phase(d.year) == '2nd Bull') if kind == 'top' else (phase(d.year) in ('Bear', 'Pre-Bull'))})
    events.sort(key=lambda e: e['date'])
    reached = []
    for b in blocks:
        if b[4] and b[0] <= today.year:
            seg = px.loc[f'{b[0]}-01-01':f'{b[1]}-12-31']
            hit = seg[seg >= b[4][0]]
            reached.append({'block': tname(b), 'target': b[4][0], 'first': fmt(hit.index[0]) if len(hit) else None,
                            'left': int((pd.Timestamp(f'{b[1]}-12-31') - hit.index[0]).days) if len(hit) else None,
                            'max': float(seg.max()), 'max_date': fmt(seg.idxmax())})
    in_block = lambda e, kinds: [x for x in events if x['kind'] == e and block_of(pd.Timestamp(x['date']).year)[2] in kinds]
    up_dd = {}
    for b in blocks:
        if b[2] == 'up' and b[1] <= today.year:
            seg = px.loc[f'{b[0]}-01-01':f'{b[1]}-12-31']
            up_dd[tname(b)] = float((seg / seg.cummax() - 1).min())

    # halving clock: the Cycle Lows idea's windows (past ones walk-forward), then later halvings from all offsets
    win = []
    for w in cl['windows']:
        a_, b_ = d_at(w['lo']), d_at(w['hi'])
        if b_ >= t0:
            win.append({'kind': w['kind'], 'from': fmt(a_), 'to': fmt(b_), 'future': bool(w['next'] or w.get('running'))})
    offs_top = [t['h'] - (t['h'] // HALV) * HALV for t in cl['tops'] if t['h'] >= HALV]
    offs_low = [((lw['h'] // HALV + 1) * HALV - lw['h']) for lw in cl['lows']]
    k_top = int(cl['tops'][-1]['h'] // HALV) + 2
    k_low = int(cl['lows'][-1]['h'] // HALV) + 3
    for k in range(k_top, 12):
        a_, b_ = d_at(k * HALV + min(offs_top)), d_at(k * HALV + max(offs_top))
        if a_ < t_end:
            win.append({'kind': 'top', 'from': fmt(a_), 'to': fmt(b_), 'future': True})
    for k in range(k_low, 12):
        a_, b_ = d_at(k * HALV - max(offs_low)), d_at(k * HALV - min(offs_low))
        if a_ < t_end:
            win.append({'kind': 'low', 'from': fmt(a_), 'to': fmt(b_), 'future': True})
    halvings = [fmt(d_at(k * HALV)) for k in range(3, 12) if t0 <= d_at(k * HALV) < t_end]
    fut_tops = [w for w in win if w['kind'] == 'top' and pd.Timestamp(w['from']) > today]
    fut_lows = [w for w in win if w['kind'] == 'low' and pd.Timestamp(w['to']) > today]

    def clock_in(b, kind):
        b0, b1 = pd.Timestamp(f'{b[0]}-01-01'), pd.Timestamp(f'{b[1]}-12-31')
        return [w for w in win if w['kind'] == kind and pd.Timestamp(w['from']) <= b1 and pd.Timestamp(w['to']) >= b0]
    # where the clock contradicts a future block: a top or low inside an uptrend, a top inside accumulation, a peak
    # without a clock top (then its low windows); agreements: a peak block holding a clock top
    clash = lambda b: ([] if b[2] == 'peak' and clock_in(b, 'top') else
                       [(k, clock_in(b, k)) for k in {'up': ('top', 'low'), 'acc': ('top',), 'peak': ('low',)}.get(b[2], ())
                        if clock_in(b, k)])
    agree = lambda b: b[2] == 'peak' and clock_in(b, 'top')
    span = lambda w: (f"{pd.Timestamp(w['from']):%b}&ndash;{pd.Timestamp(w['to']):%b %Y}"
                      if pd.Timestamp(w['from']).year == pd.Timestamp(w['to']).year
                      else f"{pd.Timestamp(w['from']):%b %Y}&ndash;{pd.Timestamp(w['to']):%b %Y}")
    targets = []
    for b in blocks:
        if b[4]:
            mid = pd.Timestamp(f'{b[0]}-01-01') + (pd.Timestamp(f'{b[1]}-12-31') - pd.Timestamp(f'{b[0]}-01-01')) / 2
            ln = float(line(h_at(mid)))
            targets.append({'block': tname(b), 'lo': b[4][0], 'hi': b[4][1], 'line': ln, 'm_lo': b[4][0] / ln, 'm_hi': b[4][1] / ln,
                            'future': b[0] > today.year})
    mults = [t['price'] / line(t['h']) for t in cl['tops']]

    # series: daily closes from the first block, the cycle-low line monthly to the end
    s = px.loc[t0:]
    price = [[fmt(d), round(float(p), 0)] for d, p in s.items()]
    lpts = [[fmt(d), round(float(line(h_at(d))))] for d in pd.date_range(t0, t_end, freq='MS')]
    b_now = block_of(today.year)
    b_next = blocks[blocks.index(b_now) + 1] if blocks.index(b_now) + 1 < len(blocks) else None
    pk_next = next((b for b in blocks if b[2] == 'peak' and b[0] > today.year), None)
    top_band = cl['status'].get('top_band')
    clk = cl['status']
    status = {'price': float(px.iloc[-1]), 'date': fmt(today),
              'rm_now': f"{b_now[3]} {tname(b_now)}", 'rm_kind': b_now[2],
              'rm_next': None if not b_next else f"{b_next[3]} {tname(b_next)}",
              'rm_peak': None if not pk_next else f"{tname(pk_next)} &middot; {usd(pk_next[4][0])}" + ('' if pk_next[4][0] == pk_next[4][1] else f"&ndash;{usd(pk_next[4][1])}"),
              'ck_now': f"{phase(today.year)} year", 'low_window': clk.get('low_window'),
              'in_low_window': clk.get('in_low_window'), 'top_window': clk.get('top_window'), 'top_band': top_band,
              'zone_label': f"roadmap {b_now[3]} / clock {phase(today.year)}"}

    yr_miss = lambda key: ', '.join(f"{y['year']} {pct(y['ret'])} as {y['label'] if key == 'rm' else y['phase']}" for y in years if not y[key])
    ev_txt = lambda key: f"{sum(e[key] for e in events)}/{len(events)}"
    tops_off = in_block('top', ('up', 'bear', 'acc'))
    lows_off = in_block('low', ('up', 'peak'))
    t_past = [r for r in reached if r['first']]
    peak_fut = [b for b in blocks if b[2] == 'peak' and b[0] > today.year]
    note = ("Background: the chart's blocks (green accumulation, blue uptrend, violet peak with its price target, red "
            "bear). Orange: BTC daily close; triangles and dots: cycle tops and lows (highest close between lows, as in "
            "the Cycle Lows idea). Strip below: the halving clock (BT0118), amber top windows "
            f"{min(offs_top) / 1e3:.0f}&ndash;{max(offs_top) / 1e3:.0f}k blocks after a halving, red low windows "
            f"{min(offs_low) / 1e3:.0f}&ndash;{max(offs_low) / 1e3:.0f}k blocks before the next (past ones walk-forward, "
            f"later ones at today's {rate:.0f} blocks a day); dotted: halvings. Blue dashed: the cycle-low line. "
            f"So far (BT0124): calendar years by sign, the roadmap {sum(y['rm'] for y in years)}/{len(years)} "
            f"(miss: {yr_miss('rm') or 'none'}), the halving clock {sum(y['ck'] for y in years)}/{len(years)} "
            f"(miss: {yr_miss('ck') or 'none'}). Turning points in a block of the right kind: roadmap {ev_txt('rm')}, "
            f"clock {ev_txt('ck')}"
            + (": " + '; '.join([f"the {e['label']} top ({usd(e['price'])}) falls in its {e['block']} block" for e in tops_off]
                               + [f"the {e['label']} low in its {e['block']} block" for e in lows_off]) if tops_off or lows_off else '')
            + (''.join(f"; the {k} uptrend held a {pct(v)} drawdown" for k, v in up_dd.items() if v < -0.5))
            + '. ' + ' '.join(f"The {usd(r['target'])} target was first closed above on {r['first']}, "
                              f"{r['left']} days before its block ended." for r in t_past)
            + " Ahead, the peaks come every eight to nine years (" + ', '.join(tname(b) for b in blocks if b[2] == 'peak')
            + ") although the chart says four: "
            + '; '.join(f"the {tname(b)} {b[3].lower()} holds the clock's " + ' and '.join(f"{k} window {span(w)}" for k, ws in clash(b) for w in ws)
                        for b in blocks if b[0] > today.year and clash(b))
            + ''.join(f"; they agree on the {tname(b)} peak (clock top {span(clock_in(b, 'top')[0])})"
                      for b in blocks if b[0] > today.year and agree(b))
            + (f". Next clock top {span(fut_tops[0])}" + (f", top band {usd(top_band[0])}&ndash;{usd(top_band[1])} (BT0119)" if top_band else '') if fut_tops else '')
            + ". Levels against the cycle-low line at mid-block: "
            + ', '.join(f"{t['block']} {usd(t['lo'])}" + ('' if t['lo'] == t['hi'] else f"&ndash;{usd(t['hi'])}")
                        + f" = {t['m_lo']:.1f}" + ('' if t['lo'] == t['hi'] else f"&ndash;{t['m_hi']:.1f}") + "&times; the line"
                        for t in targets)
            + " (past tops: " + ' &rarr; '.join(f'{x:.0f}&times;' if x >= 10 else f'{x:.1f}&times;' for x in mults)
            + "): the roadmap assumes slower growth than the line, which BT0120 found probably too steep long-run. "
            "The chart's own price axis is not a log scale (74 to 149 pixels per decade) and its peak markers sit at about "
            "$30K, $120K and $480K on it, so only its labels are used here. Its date is unknown: drawn after Oct 2025, the "
            f"past half is hindsight &mdash; {cfg['source']} &mdash; refreshes daily &mdash; an idea, not a validated signal")
    return {'kind': 'roadmap', 'title': cfg['title'], 'source': cfg['source'], 'note': note, 'price': price,
            'line': lpts, 'blocks': [{'y0': b[0], 'y1': b[1], 'kind': b[2], 'label': b[3],
                                      'target': list(b[4]) if b[4] else None} for b in blocks],
            'events': events, 'windows': win, 'halvings': halvings, 'targets': targets,
            'top_band': None if not (top_band and fut_tops) else {'from': fut_tops[0]['from'], 'to': fut_tops[0]['to'],
                                                                  'lo': top_band[0], 'hi': top_band[1]},
            'x_range': [fmt(t0), fmt(t_end)], 'status': status}


# Idea 9: the halving window as a trading rule (rebuilt from a shared chart, 2026-12-12). Three lines from the same
# start: buy & hold; BTC held only from the month-end close 6 months before each halving to the month-end close 18
# months after it; and the complement. In x out = buy & hold, so "the window beats buy & hold" says no more than
# "BTC lost money outside the windows". BT0125 rebuilt the chart to ~2% and tested it: the rule was posted on
# 2023-11-12 (three cycles known), the gain sits in the exit (18 months = the halving clock's top offset, BT0118),
# and it is the same clock as the Halving Cycles and Four-Year Cycle ideas.

IDEA_HALVING_WINDOW = {
    'title': 'BTC Halving Window',
    'source': 'rebuilt from a shared chart, 2026-12-12',
    'before': 6, 'after': 18,           # months before / after each halving; switches on month-end closes
    'published': '2023-11-12',          # first post of the rule: only the windows after it are out of sample
    'bear_years': (2014, 2018, 2022, 2026, 2030, 2034),   # the Four-Year Cycle idea's Bear years
    'anchor': '2012-11-28',             # the Halving Cycles idea's wave anchor (first halving)
}


def build_idea_halving_window(close_fallback=None, cfg=IDEA_HALVING_WINDOW, wk=None, heights=None):
    if close_fallback is None or not len(close_fallback):
        return None
    px = close_fallback.astype(float).sort_index()
    px = px[~px.index.duplicated(keep='last')]
    px = px.reindex(pd.date_range(px.index[0], px.index[-1], freq='D')).ffill()
    hd = heights if heights is not None else fetch_block_heights()
    if hd is None or len(hd) < 400:
        return None
    HALV = 210000
    rate = float((hd.iloc[-1] - hd.iloc[-366]) / 365)
    last_d, last_h = hd.index[-1], float(hd.iloc[-1])
    today = px.index[-1]

    def h_at(dates):
        dates = pd.DatetimeIndex(dates)
        out = hd.reindex(dates).values.astype(float)
        late = dates > last_d
        out[late] = last_h + rate * (dates[late] - last_d).days
        return out

    def d_at(h):
        if h <= last_h:
            return hd.index[min(int(np.searchsorted(hd.values, h)), len(hd) - 1)]
        return last_d + pd.Timedelta(days=(h - last_h) / rate)

    now_h = float(h_at([today])[0])
    n_done = int(now_h // HALV)
    hv = [d_at(k * HALV).normalize() for k in range(1, n_done + 2)]       # the last one is an estimate
    a, b = cfg['before'], cfg['after']
    mend = lambda ts, k: (pd.Timestamp(ts).to_period('M') + k).to_timestamp(how='end').normalize()
    wins_for = lambda a_, b_: [(mend(h, -a_), mend(h, b_)) for h in hv]
    wins = wins_for(a, b)
    S0 = wins[0][0]
    span = px.loc[S0:]
    if len(span) < 400:
        return None
    idx, r = span.index[1:], np.diff(np.log(span.values))
    prev = idx - pd.Timedelta(days=1)                    # the close a day's position is set on

    def position(ws):   # day t earns close(t-1) -> close(t): bought at the entry close, sold at the exit close
        p = np.zeros(len(idx), bool)
        for e, x in ws:
            p |= (idx > e) & (idx <= x)
        return p

    def perf(mask=None):
        rr = r if mask is None else np.where(mask, r, 0.0)
        eq = np.exp(np.cumsum(rr))
        s = np.expm1(rr)
        return {'mult': float(eq[-1]), 'sharpe': float(s.mean() / s.std(ddof=1) * np.sqrt(365)),
                'dd': float((eq / np.maximum.accumulate(np.r_[1.0, eq])[1:] - 1).min())}

    ratio = lambda mask: float(np.exp(-r[~mask].sum()))   # rule / buy & hold = 1 / what the complement made
    pos = position(wins)
    start = float(span.iloc[0])
    e_bh = start * np.exp(np.cumsum(r))
    e_in = start * np.exp(np.cumsum(np.where(pos, r, 0.0)))
    e_out = start * np.exp(np.cumsum(np.where(~pos, r, 0.0)))
    p_bh, p_in, p_out = perf(), perf(pos), perf(~pos)

    # per cycle: the window, the stretch after it, the last cycle low before the entry and the top inside (BT0125)
    cl = build_idea_cycle_lows(px, heights=hd)
    lows = cl['lows'] if cl else []
    tops = cl['tops'] if cl else []
    cycles = []
    for k, (e, x) in enumerate(wins):
        if e > today:
            break
        seg = px.loc[e:min(x, today)]
        c = {'halving': hv[k].strftime('%Y-%m-%d'), 'entry': e.strftime('%Y-%m-%d'), 'exit': x.strftime('%Y-%m-%d'),
             'in_mult': float(seg.iloc[-1] / seg.iloc[0]), 'in_dd': float((seg / seg.cummax() - 1).min()),
             'in_done': bool(x <= today), 'out_mult': None, 'out_done': False, 'low_up': None, 'top_days': None,
             'top_off': None, 'top_blocks': None}
        if x < today:
            nxt = wins[k + 1][0]
            so = px.loc[x:min(nxt, today)]
            c.update({'out_mult': float(so.iloc[-1] / so.iloc[0]), 'out_done': bool(nxt <= today)})
        lw = [l for l in lows if pd.Timestamp(l['date']) < e]
        if lw:
            c['low_up'] = float(px.loc[e] / lw[-1]['price'] - 1)
        tp = [t for t in tops if e <= pd.Timestamp(t['date']) <= x]
        if tp and c['in_done']:
            c.update({'top_days': int((x - pd.Timestamp(tp[-1]['date'])).days), 'top_off': float(px.loc[x] / tp[-1]['price'] - 1),
                      'top_blocks': float(tp[-1]['h'] - (tp[-1]['h'] // HALV) * HALV)})
        cycles.append(c)

    # how fragile: other exits, other phases of a 24-month window in block time, the time since the rule was posted
    by_exit = {b_: ratio(position(wins_for(a, b_))) for b_ in (12, 15, 18, 21, 24)}
    hprev = h_at(prev)
    shifts = np.arange(0, HALV, 2000)
    ph = np.array([ratio(((hprev + HALV / 8 - s) % HALV) < HALV / 2) for s in shifts])
    pub = pd.Timestamp(cfg['published'])
    after = idx > pub
    since = None
    if after.sum() > 30:
        since = {'bh': float(np.exp(r[after].sum())), 'rule': float(np.exp(r[after & pos].sum()))}
    # the same clock elsewhere on the board, and a rule that only looks at price
    anc = pd.Timestamp(cfg['anchor'])
    kk = np.array([d.year - anc.year - (1 if (d.month, d.day) < (anc.month, anc.day) else 0) for d in prev])
    pos_hc = np.isin(kk % 4, (3, 0))                      # Halving Cycles: blue and red phase years
    pos_fy = ~np.isin(prev.year, cfg['bear_years'])       # Four-Year Cycle: every year but the Bear year
    pos_tr = (px > px.rolling(200).mean()).reindex(prev).values.astype(bool)
    others = {'hc': {'ratio': ratio(pos_hc), 'agree': float(np.mean(pos_hc == pos))},
              'fy': {'ratio': ratio(pos_fy), 'agree': float(np.mean(pos_fy == pos))},
              'trend': {'ratio': ratio(pos_tr), 'sharpe': perf(pos_tr)['sharpe']}}
    evidence = {'cycles': cycles, 'by_exit': by_exit, 'phase_share': float(np.mean(ph > 1)), 'phase_best': bool(ph.argmax() == 0),
                'since': since, 'others': others, 'bh': p_bh, 'in': p_in, 'out': p_out, 'ratio': ratio(pos)}

    # series over block height: weekly closes plus every switch day and the last close
    keep = pd.DatetimeIndex(sorted(set(pd.date_range(idx[0], idx[-1], freq='W-FRI')) | {idx[-1]}
                                   | {d for w in wins for d in w if idx[0] <= d <= idx[-1]}))
    at = idx.get_indexer(keep)
    hh = h_at(keep)
    r2 = lambda v: round(float(v), 2 if v < 100 else 0)
    data = [[round(float(h_at([S0])[0])), r2(start), r2(start), r2(start), S0.strftime('%Y-%m-%d'), 0]]
    data += [[round(float(h)), r2(e_bh[i]), r2(e_in[i]), r2(e_out[i]), d.strftime('%Y-%m-%d'), int(pos[i])]
             for h, i, d in zip(hh, at, keep) if np.isfinite(h)]
    win_js = [{'h0': round(float(h_at([e])[0])), 'h1': round(float(h_at([x])[0])), 'entry': e.strftime('%Y-%m-%d'),
               'exit': x.strftime('%Y-%m-%d'), 'future': bool(e > today)} for e, x in wins]
    halvings = [{'h': k * HALV, 'label': d_at(k * HALV).strftime('%b %Y'), 'est': k * HALV > last_h}
                for k in range(1, n_done + 2)]
    x_range = [round(float(h_at([S0])[0])) - 15000, win_js[-1]['h1'] + 25000]
    years = [[yr, round(float(h))] for yr in range(2012, 2034, 2)
             for h in h_at([pd.Timestamp(f'{yr}-01-01')]) if np.isfinite(h) and x_range[0] <= h <= x_range[1]]

    cur = next((w for w in wins if w[0] <= today < w[1]), None)
    nxt_w = next((w for w in wins if w[0] > today), None)
    last_done = [w for w in wins if w[1] <= today]
    since_d = cur[0] if cur else (last_done[-1][1] if last_done else S0)
    switch_d = cur[1] if cur else (nxt_w[0] if nxt_w else None)
    fmt = lambda d: pd.Timestamp(d).strftime('%Y-%m-%d')
    status = {'price': float(px.iloc[-1]), 'date': fmt(today), 'height': round(now_h),
              'state': 'in' if cur else 'out', 'since': fmt(since_d), 'btc_since': float(px.iloc[-1] / px.loc[since_d] - 1),
              'switch': None if switch_d is None else fmt(switch_d), 'switch_est': bool(not cur),
              'switch_days': None if switch_d is None else int((switch_d - today).days),
              'next_halving': halvings[-1]['label'], 'start': start, 'start_date': fmt(S0),
              'in': float(e_in[-1]), 'out': float(e_out[-1]), 'ratio': evidence['ratio'],
              'zone_label': f"{'inside' if cur else 'outside'} the halving window since {since_d:%b %Y}, "
                            f"rule {evidence['ratio']:.1f}x buy & hold"}

    usd = lambda v: f"${v / 1e3:,.0f}K" if v >= 1e4 else f"${v:,.0f}" if v >= 100 else f"${v:.2f}"
    pct = lambda v: f"{v:+.0%}".replace('-', '&minus;')
    mx = lambda v: f"&times;{v:,.0f}" if v >= 10 else f"&times;{v:.1f}" if v >= 2 else f"&times;{v:.2f}"
    done_in = [c for c in cycles if c['in_done']]
    outs = [c for c in cycles if c['out_mult'] is not None]
    sold = [c for c in done_in if c['top_days'] is not None]
    note = (f"All three lines start at BTC's close on {fmt(S0)} ({usd(start)}). "
            "<span style=\"color:#00e676\">Green</span> holds BTC only from the month-end close "
            f"{a} months before each halving to the month-end close {b} months after it (shaded), "
            "<span style=\"color:#ff5252\">red</span> only outside those windows, "
            "<span style=\"color:#f7931a\">orange</span> is buy and hold. Green &times; red = buy and hold, so "
            "&ldquo;the window beats buy and hold&rdquo; says no more than &ldquo;BTC lost money outside the windows&rdquo;: "
            + ', '.join(mx(c['out_mult']) + ('' if c['out_done'] else ' so far') for c in outs) + " outside, "
            + ', '.join(mx(c['in_mult']) + ('' if c['in_done'] else ' so far') for c in cycles) + " inside. "
            f"Green stands at {evidence['ratio']:.1f}&times; buy and hold (Sharpe {p_in['sharpe']:.2f} against {p_bh['sharpe']:.2f}) "
            "but is no smooth ride: the worst drawdown inside the windows was "
            + '/'.join(pct(c['in_dd']) for c in cycles) + ". How much to trust it (BT0125): the rule was posted on "
            f"{cfg['published']}, fitted to three cycles"
            + ('' if not since else f"; since then buy and hold made {mx(since['bh'])}, the rule {mx(since['rule'])}, with one exit")
            + ". The gain sits in the exit: with the entry fixed, selling "
            + '/'.join(str(k) for k in by_exit) + " months after a halving gives "
            + '/'.join(f"{v:.1f}" for v in by_exit.values()) + "&times; buy and hold, and a 24-month window in block time "
            f"beats buy and hold from only {evidence['phase_share']:.0%} of its possible starting points"
            + (", the chart's being the best of them" if evidence['phase_best'] else '')
            + ". Those 18 months are the halving clock's top offset (Cycle Lows idea, BT0118)"
            + ('' if not sold else ": the exits came " + '/'.join(str(c['top_days']) for c in sold) + " days after the cycle top, "
               + '/'.join(f"{-c['top_off']:.0%}" for c in sold) + " below it")
            + "; the entries came "
            + '/'.join(pct(c['low_up']) for c in cycles if c['low_up'] is not None) + " above the last cycle low. "
            f"It is the same clock as the other cycle ideas: its in/out state matches the blue and red phase years of "
            f"Halving Cycles on {others['hc']['agree']:.0%} of days, and skipping only the Four-Year Cycle's Bear years "
            f"gives {others['fy']['ratio']:.0f}&times; buy and hold (labels as much hindsight as this rule's); a price-only rule (close above the 200-day average) "
            f"{others['trend']['ratio']:.1f}&times;. Next halving about {halvings[-1]['label']} at today's {rate:.0f} blocks a day"
            + (f", next entry {fmt(nxt_w[0])}" if nxt_w else '')
            + f" &mdash; no costs (two switches per cycle), cash earns nothing &mdash; block heights from blockchain.com "
            f"&mdash; {cfg['source']} &mdash; refreshes daily &mdash; an idea, not a validated signal")
    return {'kind': 'halvingwindow', 'title': cfg['title'], 'source': cfg['source'], 'note': note, 'data': data,
            'windows': win_js, 'halvings': halvings, 'years': years, 'x_range': x_range, 'evidence': evidence,
            'status': status}


# Idea: "Livermore's speculative chart" on BTC (transcribed from a shared chart, 2026-12-15): monthly swings numbered
# 1-7 between two straight lines on a LINEAR price axis, and the sketch's points 8-10 as a scenario. Test: BT0128.

IDEA_LIVERMORE = {
    'title': 'BTC Livermore Cylinder',
    'source': 'transcribed from a shared chart, 2026-12-15',
    'from': 2016, 'to': 2034,
    'upper': (2017.00, 7.1e3, 2028.74, 167.0e3),     # x0, y0, x1, y1 as drawn
    'lower': (2018.16, -5.4e3, 2031.07, 61.8e3),
    'points': [('2', '2017-12-17', 'high'), ('3', '2018-12-15', 'low'), ('4', '2021-04-14', 'high'),
               ('5', '2022-11-21', 'low'), ('6', '2025-10-06', 'high')],     # 7 = lowest low since 6, live
    'scenario': [('7', 2026.91, 40.6e3), ('8', 2029.09, 211.3e3), ('9', 2031.24, 329.4e3), ('10', 2032.75, 366.6e3)],
}


def build_idea_livermore(close_fallback=None, cfg=IDEA_LIVERMORE, wk=None):
    daily = None
    try:
        import yfinance as yf
        raw = yf.download('BTC-USD', start=f"{cfg['from']}-01-01", progress=False)
        if isinstance(raw.columns, pd.MultiIndex):
            raw.columns = raw.columns.get_level_values(0)
        raw.index = pd.to_datetime(raw.index).tz_localize(None)
        raw = raw[['Open', 'High', 'Low', 'Close']].dropna()
        daily = raw if len(raw) > 3000 else None
    except Exception as e:
        print(f"  idea: BTC OHLC fetch failed ({e})")
    if daily is None:
        if close_fallback is None or not len(close_fallback):
            return None
        c = close_fallback.astype(float).sort_index().loc[f"{cfg['from']}-01-01":]
        o = c.shift(1).fillna(c)
        daily = pd.DataFrame({'Open': o, 'High': np.maximum(o, c), 'Low': np.minimum(o, c), 'Close': c})
    dec = lambda d: d.year + (d.dayofyear - 1) / 365.25
    day = lambda t: (pd.Timestamp(f'{int(t)}-01-01') + pd.Timedelta(days=(t - int(t)) * 365.25)).strftime('%Y-%m-%d')
    fmt = lambda d: pd.Timestamp(d).strftime('%Y-%m-%d')
    line = lambda k: (lambda t, p=cfg[k]: p[1] + (p[3] - p[1]) * (t - p[0]) / (p[2] - p[0]))
    up, lo = line('upper'), line('lower')
    m = daily.resample('MS').agg({'Open': 'first', 'High': 'max', 'Low': 'min', 'Close': 'last'}).dropna()
    r0 = lambda v: round(float(v), 0)
    candles = [[fmt(d + pd.Timedelta(days=14)), r0(q.Open), r0(q.Close), r0(q.Low), r0(q.High)] for d, q in m.iterrows()]
    points = []
    for n, d, kind in cfg['points']:
        s = daily.loc[pd.Timestamp(d) - pd.Timedelta(days=20):pd.Timestamp(d) + pd.Timedelta(days=20)]
        s = s['High'] if kind == 'high' else s['Low']
        i = s.idxmax() if kind == 'high' else s.idxmin()
        points.append({'n': n, 'date': fmt(i), 'price': r0(s[i]), 'kind': kind})
    since = daily.loc[pd.Timestamp(points[-1]['date']) + pd.Timedelta(days=1):]
    i7 = since['Low'].idxmin()
    points.append({'n': '7', 'date': fmt(i7), 'price': r0(since['Low'].min()), 'kind': 'low'})
    today, price = daily.index[-1], float(daily['Close'].iloc[-1])
    t = dec(today)
    sc = [{'n': n, 'date': day(x), 'price': v} for n, x, v in cfg['scenario']]
    xs, ys = [q[1] for q in cfg['scenario']], [q[2] for q in cfg['scenario']]
    floor = float(lo(t))
    under = daily['Close'].loc[pd.Timestamp(points[-2]['date']):]
    broken = [d for d, c in under.items() if c < lo(dec(d))]
    n8 = next((q for q in sc[1:] if pd.Timestamp(q['date']) > today), None)
    status = {'price': price, 'date': fmt(today), 'floor': floor, 'vs_floor': price / floor - 1, 'low7': points[-1]['price'],
              'low7_date': points[-1]['date'], 'broken': fmt(broken[0]) if broken else None,
              'path': float(np.interp(t, xs, ys)) if t <= xs[-1] else None, 'next': n8,
              'zone_label': f"{'under' if price < floor else 'over'} the cylinder's lower line ({price / floor - 1:+.0%})"}
    pr = {q['n']: q['price'] for q in points}
    pc = lambda v: f"{v:+.0%}".replace('-', '&minus;')
    k = lambda v: f"${v / 1e3:,.0f}K"
    note = ("White dashes: the shared chart's scenario, points 8 to 10 of a hand-drawn sketch attributed to Jesse Livermore "
            "(original source not found). The sketch goes on: its points 11 to 15 are the fall back, which the shared chart leaves "
            "out. <b>The widening is the linear axis</b>: in dollars the falls grow (" + ', '.join(k(pr[a] - pr[b]) for a, b in (('2', '3'), ('4', '5'), ('6', '7')))
            + "), in percent they shrink (" + ', '.join(pc(pr[b] / pr[a] - 1) for a, b in (('2', '3'), ('4', '5'), ('6', '7')))
            + "); switch to log and the cylinder narrows. The lower line fits point 7 only: it is below zero at "
            "point 3 and runs about $4K above the low at point 5. The 2019 high and 2020 low are skipped. Test (BT0128): series "
            "shuffled from BTC's own returns show rising swings that widen in dollars in 84% of the cases where highs and lows "
            "rise, and the full pattern in 11%. In about 210 other markets, 90 such structures did no better than 213 rising "
            "ones without the widening (after a year +14% against +10% log return, p 0.51; point 8 reached before a new low 52% "
            "against 53%). Earlier calls from the same sketch: on 9 Oct 2025, three days after the top, another analyst had point 7 done and BTC "
            "entering point 8, with $450&ndash;500K ahead; it has since fallen by more than half. On the board, the halving clock has its next top "
            "in Jun&ndash;Oct 2029 ($204&ndash;319K) and a low between points 8 and 9 (Jul 2030 to Mar 2031), where this scenario "
            f"rises without a pause &mdash; {cfg['source']} &mdash; lines and scenario fixed, candles and point 7 refresh daily &mdash; "
            "an idea, not a validated signal")
    seg = lambda f, a, b: [[day(x), r0(f(x))] for x in np.arange(a, b + 0.001, (b - a) / 160)]
    return {'kind': 'livermore', 'title': cfg['title'], 'source': cfg['source'], 'note': note, 'candles': candles,
            'upper': seg(up, cfg['upper'][0], cfg['upper'][2]), 'lower': seg(lo, cfg['lower'][0], cfg['lower'][2]),
            'points': points, 'scenario': sc, 'range': [f"{cfg['from']}-01-01", f"{cfg['to']}-01-01"], 'status': status}


IDEA_JS = r"""
let ideaChart = null;
let showingIdeas = false;
let ideaIdx = 0;
function hideIdeas() {
  showingIdeas = false;
  document.getElementById('ideas').style.display = 'none';
}
function showIdeas() {
  showingOverview = false;
  showingCycle = false;
  showingIdeas = true;
  ['overview', 'cycle', 'chart', 'info-bar', 'range-btns'].forEach(id => document.getElementById(id).style.display = 'none');
  document.getElementById('ideas').style.display = 'block';
  buildTabs();
  renderIdea();
}
function renderIdea() {
  if (!IDEAS.length) return;
  const idea = IDEAS[ideaIdx];
  const nav = document.getElementById('idea-nav');
  nav.innerHTML = '';
  if (IDEAS.length > 1) IDEAS.forEach((d, i) => {
    const b = document.createElement('div');
    b.className = 'range-btn' + (i === ideaIdx ? ' active' : '');
    b.textContent = d.title;
    b.onclick = () => { ideaIdx = i; renderIdea(); };
    nav.appendChild(b);
  });
  document.getElementById('idea-note').innerHTML = idea.note;
  if (!ideaChart) ideaChart = echarts.init(document.getElementById('idea-chart'), null, {renderer: 'canvas'});
  if (idea.kind === 'channel') renderChannelIdea(idea);
  else if (idea.kind === 'halving') renderHalvingIdea(idea);
  else if (idea.kind === 'bci') renderBciIdea(idea);
  else if (idea.kind === 'cyclelows') renderCycleLowsIdea(idea);
  else if (idea.kind === 'cycleyears') renderCycleYearsIdea(idea);
  else if (idea.kind === 'erfm') renderErfmIdea(idea);
  else if (idea.kind === 'pricevol') renderPriceVolIdea(idea);
  else if (idea.kind === 'livermore') renderLivermoreIdea(idea);
  else if (idea.kind === 'roadmap') renderRoadmapIdea(idea);
  else if (idea.kind === 'halvingwindow') renderHalvingWindowIdea(idea);
  else renderPlanIdea(idea);
  ideaChart.resize();
}
function renderCycleLowsIdea(IDEA) {
  const st = IDEA.status, P = IDEA.proj;
  const narrow = ideaChart.getWidth() < 900;
  const RED = '#ff5252', BLUE = '#4a9eff', BTC = '#f7931a', UP = '#00e676';
  const usd = v => v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M'
    : v >= 1e3 ? '$' + (v / 1e3).toFixed(v >= 1e5 ? 0 : 1) + 'K' : '$' + (v >= 100 ? v.toFixed(0) : v.toFixed(2));
  const pct = v => (v >= 0 ? '+' : '−') + Math.abs(v * 100).toFixed(Math.abs(v) < 0.095 ? 1 : 0) + '%';
  const blocks = v => Math.round(v).toLocaleString('en-US');
  const line = h => Math.pow(10, IDEA.fit.a + IDEA.fit.s * Math.log10(h));
  const vsColor = v => v >= 0 ? UP : RED;
  const [x0, x1] = IDEA.x_range;
  const lows = IDEA.lows, run = lows[lows.length - 1];
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${usd(st.price)}</span></div>
    <div class="info-item"><span class="info-label">Cycle-low line today </span><span class="info-value">${usd(st.line)}</span> <span style="color:${vsColor(st.vs_line)}">BTC ${pct(st.vs_line)}</span></div>
    <div class="info-item"><span class="info-label">Low so far (since the ${st.cycle_top} top) </span><span class="info-value">${usd(st.run_low)}</span><span class="info-label"> ${st.run_label}</span> <span style="color:${vsColor(st.vs_low)}">BTC ${pct(st.vs_low)}</span></div>
    <div class="info-item"><span class="info-label">Next low, projected </span><span class="info-value">${P.label} &middot; ${usd(P.price)}</span><span class="info-label"> at block ${blocks(P.h)}</span></div>${st.low_window ? `
    <div class="info-item"><span class="info-label">Low window (halving clock) </span><span class="info-value" style="color:#ff8a80">${st.low_window}</span>${st.in_low_window ? ' <span style="color:#ffcc80">now inside</span>' : ''}</div>` : ''}${st.top_window ? `
    <div class="info-item"><span class="info-label">Next top window </span><span class="info-value" style="color:#ffcc80">${st.top_window}${st.top_band ? ' &middot; ' + usd(st.top_band[0]) + '–' + usd(st.top_band[1]) : ''}</span></div>` : ''}
    <div class="info-item"><span class="info-label">block ${blocks(st.height)} &middot; ${st.date}</span></div>`;

  const yTicks = [1, 10, 100, 1e3, 1e4, 1e5, 1e6];
  const yLab = v => v >= 1e6 ? '$' + v / 1e6 + 'M' : v >= 1e3 ? '$' + v / 1e3 + 'k' : '$' + v;
  const xTicks = [200000, 300000, 500000, 1000000];
  const xLab = v => v >= 1e6 ? v / 1e6 + 'M' : v / 1e3 + 'k';
  const yearOf = {};
  IDEA.years.forEach(([y, h]) => { yearOf[h] = y; });
  const yearTicks = IDEA.years.filter(y => !narrow || y[0] % 4 === 0).map(y => y[1]);
  const fs = narrow ? 10 : 13, lh = narrow ? 13 : 17;
  // the running low sits next to today's close: its label goes left, today's goes right
  const lowData = lows.map(l => ({
    value: [l.h, l.price],
    label: {formatter: l.label + '\n' + usd(l.price) + (l.provisional ? '\nlow so far' : ''),
            align: l.provisional ? 'right' : 'left', offset: [l.provisional ? 6 : -6, 0]}
  }));
  const left = narrow ? 52 : 74;
  // halvings (dotted) and the halving-clock windows: red = lows, amber = tops; past ones faint, running/next outlined.
  // No text in the plot beyond prices and dates: the evidence is in the note (Chris 2026-12-02)
  const halvLines = IDEA.halvings.map(hv => ({xAxis: hv.h, label: {formatter: 'halving ' + hv.label.slice(-4)}}));
  const winAreas = IDEA.windows.map(w => {
    const low = w.kind === 'low', strong = w.next || w.running;
    return [{xAxis: w.lo,
             itemStyle: {color: low ? `rgba(255,82,82,${strong ? 0.14 : 0.07})` : `rgba(255,183,77,${strong ? 0.16 : 0.08})`,
                         borderColor: strong ? (low ? 'rgba(255,82,82,0.55)' : 'rgba(255,183,77,0.6)') : 'rgba(0,0,0,0)',
                         borderWidth: strong ? 1 : 0, borderType: 'dashed'}},
            {xAxis: w.hi}];
  });
  const topData = IDEA.tops.filter(t => t.h >= x0).map(t => ({
    value: [t.h, t.price],
    label: {formatter: usd(t.price)}
  }));

  // top band (BT0119): solid up to the last top, dashed where it is projected, its range written at the end
  const TB = IDEA.top_band;
  const bandPoly = (pts, fill, dashed) => ({
    type: 'custom', silent: true, z: 1, data: [[pts[0][0], pts[0][1]]],
    renderItem: (params, api) => params.dataIndex ? null : {
      type: 'polygon',
      shape: {points: pts.map(p => api.coord([p[0], p[2]])).concat(pts.slice().reverse().map(p => api.coord([p[0], p[1]])))},
      style: {fill: fill, stroke: dashed ? 'rgba(255,183,77,0.55)' : 'rgba(255,183,77,0.25)', lineWidth: 1, lineDash: dashed ? [5, 4] : null}}
  });
  const bandSeries = !TB ? [] : [
    bandPoly(TB.pts.filter(p => p[0] <= TB.split), 'rgba(255,183,77,0.13)', false),
    bandPoly(TB.pts.filter(p => p[0] >= TB.split), 'rgba(255,183,77,0.09)', true)];
  if (TB && TB.pts.length && TB.pts[TB.pts.length - 1][0] > TB.split) {
    const e = TB.pts[TB.pts.length - 1];
    bandSeries.push({type: 'scatter', silent: true, z: 4, symbolSize: 0, data: [[e[0], e[2]]],
      label: {show: true, position: 'top', distance: 4, color: '#ffcc80', fontSize: narrow ? 9 : 11,
              formatter: usd(st.top_band ? st.top_band[0] : e[1]) + '–' + usd(st.top_band ? st.top_band[1] : e[2])}});
  }

  ideaChart.setOption({
    backgroundColor: 'transparent',
    animation: false,
    graphic: [],
    tooltip: {
      trigger: 'axis',
      axisPointer: {type: 'cross', label: {formatter: p => p.axisDimension === 'x' ? blocks(p.value) : usd(p.value)}},
      backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: params => {
        const p = params.find(q => q.seriesName === 'BTC');
        if (!p) return '';
        const [h, v, d] = p.data, l = line(h);
        return `${d} &middot; block ${blocks(h)}<br>BTC ${usd(v)}<br>Cycle-low line ${usd(l)} (BTC ${pct(v / l - 1)})`;
      }
    },
    grid: [{left: left, right: narrow ? 14 : 40, top: 40, bottom: narrow ? 44 : 52}],
    xAxis: [
      {type: 'log', min: x0, max: x1, position: 'bottom', name: 'block height (protocol time)', nameLocation: 'middle',
       nameGap: 26, nameTextStyle: {color: '#666'}, axisLine: {lineStyle: {color: '#333'}}, splitLine: {show: false},
       axisTick: {customValues: xTicks}, axisLabel: {color: '#888', customValues: xTicks, formatter: xLab}},
      {type: 'log', min: x0, max: x1, position: 'top', axisLine: {show: false}, splitLine: {show: false},
       axisTick: {customValues: yearTicks, lineStyle: {color: '#333'}},
       axisLabel: {color: '#666', customValues: yearTicks, formatter: v => String(yearOf[Math.round(v)] || '')}}
    ],
    yAxis: [{type: 'log', min: 0.3, max: 3e6, position: 'left',
             axisTick: {customValues: yTicks}, axisLabel: {color: '#888', customValues: yTicks, formatter: yLab},
             splitLine: {lineStyle: {color: '#1a1a2e'}}}],
    series: [
      ...bandSeries,
      {name: 'BTC', type: 'line', data: IDEA.price, showSymbol: false, z: 2, encode: {x: 0, y: 1},
       lineStyle: {color: BTC, width: 1.2, opacity: 0.7}},
      {name: 'Cycle-low line', type: 'line', data: [[x0, line(x0)], [run.h, line(run.h)]], showSymbol: false,
       silent: true, z: 3, lineStyle: {color: BLUE, width: 3},
       markLine: {silent: true, symbol: 'none', data: halvLines,
                  lineStyle: {color: '#5a5a6e', type: 'dotted', width: 1},
                  label: {show: !narrow, position: 'insideEndTop', color: '#8a8a9a', fontSize: 10, distance: 4}}},
      {name: 'Projection', type: 'line', data: [[run.h, line(run.h)], [x1, line(x1)]], showSymbol: false,
       silent: true, z: 3, lineStyle: {color: BLUE, width: 3, type: 'dashed'},
       markArea: {silent: true, data: winAreas}},
      {name: 'Tops', type: 'scatter', z: 5, symbol: 'triangle', symbolSize: narrow ? 9 : 12, silent: true, data: topData,
       itemStyle: {color: '#ffb74d', borderColor: '#0a0a0f', borderWidth: 1},
       label: {show: true, position: 'top', distance: 6, color: '#ffcc80', fontSize: narrow ? 9 : 11, lineHeight: narrow ? 11 : 14}},
      {name: 'Lows', type: 'scatter', z: 5, symbolSize: narrow ? 11 : 16, silent: true, data: lowData,
       itemStyle: {color: RED, borderColor: '#fff', borderWidth: 2},
       label: {show: true, position: 'bottom', distance: 8, color: '#e0e0e0', fontSize: fs, lineHeight: lh}},
      {name: 'Projected low', type: 'scatter', z: 6, symbolSize: narrow ? 13 : 20, silent: true, data: [[P.h, P.price]],
       itemStyle: {color: '#0a0a0f', borderColor: RED, borderWidth: 3},
       label: {show: true, position: 'bottom', align: 'left', offset: [-6, 0], distance: 10, color: '#e0e0e0',
               fontSize: fs, lineHeight: lh, formatter: 'Projected\n' + P.label + ' · ' + usd(P.price)}},
      {name: 'Now', type: 'scatter', z: 7, symbolSize: narrow ? 7 : 9, silent: true, data: [[st.height, st.price]],
       itemStyle: {color: '#fff'},
       label: {show: true, position: 'right', distance: 8, color: '#fff', fontSize: fs, lineHeight: lh,
               formatter: 'now ' + usd(st.price) + '\n' + pct(st.vs_line) + ' vs line'},
       markLine: {silent: true, symbol: 'none', label: {show: false},
                  lineStyle: {color: vsColor(st.vs_line), type: 'dotted', width: 1.5},
                  data: [[{coord: [st.height, st.price]}, {coord: [st.height, st.line]}]]}}
    ]
  }, true);
}
function renderPriceVolIdea(IDEA) {
  // top: the rebuilt price-to-volatility number, coloured by its percentile band, with the quantile lines of the
  // shared chart; bottom: BTC in the same colours. Text in the plot: the line labels and today's reading only
  // (Chris 2026-12-02); the evidence is in the note
  const st = IDEA.status, D = IDEA.data;
  const narrow = ideaChart.getWidth() < 900;
  const COL = {blue: '#4a9eff', green: '#00e676', yellow: '#ffd54f', orange: '#ff9800', red: '#ff5252'};
  const usd = v => v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M'
    : v >= 1e3 ? '$' + (v / 1e3).toFixed(v >= 1e5 ? 0 : 1) + 'K' : '$' + (v >= 100 ? v.toFixed(0) : v.toFixed(2));
  const ms = s => new Date(s + 'T00:00:00Z').getTime();
  const ord = v => v.toFixed(1) + 'th percentile';
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${usd(st.price)}</span></div>
    <div class="info-item"><span class="info-label">Now </span><span class="info-value" style="color:${COL[st.band]}">${ord(st.pct)}</span><span class="info-label"> &middot; ${st.band_label} since ${st.since}</span></div>
    <div class="info-item"><span class="info-label">Ranked against its own past </span><span class="info-value">${st.pct_rt.toFixed(1)}</span></div>
    <div class="info-item"><span class="info-label">${st.days_lower ? 'Lower on ' + st.days_lower + ' of ' + st.days_total.toLocaleString('en-US') + ' days, last ' + st.last_as_low : 'Lowest reading of the chart'}</span></div>
    <div class="info-item"><span class="info-label">${st.date}</span></div>`;

  const fs = narrow ? 10 : 12;
  const T = D.map(p => ms(p[0]));
  const t0 = T[0], tNow = T[T.length - 1], t1 = tNow + 150 * 864e5;
  const [zLo, zHi] = IDEA.z_range;
  const pad = (zHi - zLo) * 0.04;
  const zPieces = IDEA.bands.map((b, i) => {
    const p = {color: COL[b]};
    if (i > 0) p.gte = IDEA.lines[i - 1].z;
    if (i < IDEA.lines.length) p.lt = IDEA.lines[i].z;
    return p;
  });
  // BTC in the band colours: one line per band, each running one point into the next band so the pieces join
  const btcLines = IDEA.bands.map((b, i) => ({
    name: 'BTC', type: 'line', xAxisIndex: 1, yAxisIndex: 1, showSymbol: false, z: 3, silent: true,
    lineStyle: {width: 1.4, color: COL[b]}, itemStyle: {color: COL[b]},
    data: D.map((p, k) => [T[k], p[4] === i || (k > 0 && D[k - 1][4] === i) ? p[3] : null])}));
  const edge = {lineStyle: {color: '#3a3a4a', type: 'dotted', width: 1}};
  const qLines = IDEA.lines.map(l => ({yAxis: l.z, label: {formatter: String(l.pct)}}))
    .concat([Object.assign({yAxis: zLo, label: {formatter: '0'}}, edge), Object.assign({yAxis: zHi, label: {formatter: '100'}}, edge)]);
  const yTicks = [1, 10, 100, 1e3, 1e4, 1e5];
  const yLab = v => v >= 1e3 ? '$' + v / 1e3 + 'k' : '$' + v;
  const left = narrow ? 48 : 70, right = narrow ? 30 : 56;
  ideaChart.setOption({
    backgroundColor: 'transparent',
    animation: false,
    graphic: [],
    visualMap: [{show: false, type: 'piecewise', seriesIndex: 0, dimension: 1, pieces: zPieces}],
    axisPointer: {link: [{xAxisIndex: 'all'}]},
    tooltip: {
      trigger: 'axis',
      axisPointer: {type: 'cross', label: {formatter: p => p.axisDimension === 'x' ? new Date(p.value).toISOString().slice(0, 10) : (p.value > 30 ? usd(p.value) : p.value.toFixed(2))}},
      backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: params => {
        const p = params.find(q => q.seriesName === 'Price-to-volatility');
        if (!p) return '';
        const r = D[p.dataIndex];
        return `${r[0]}<br>BTC ${usd(r[3])}<br><span style="color:${COL[IDEA.bands[r[4]]]}">${ord(r[2])}</span> &middot; reading ${r[1].toFixed(2)}`;
      }
    },
    grid: [{left: left, right: right, top: 20, height: '58%'},
           {left: left, right: right, top: '68%', bottom: narrow ? 28 : 34}],
    xAxis: [{type: 'time', gridIndex: 0, min: t0, max: t1, axisLabel: {show: false}, axisTick: {show: false},
             axisLine: {show: false}, splitLine: {show: false}},
            {type: 'time', gridIndex: 1, min: t0, max: t1, axisLine: {lineStyle: {color: '#333'}}, splitLine: {show: false},
             // ticks sit on local-time year starts, so the label is read in local time as well
             axisLabel: {color: '#888', hideOverlap: true, formatter: v => String(new Date(v).getFullYear())}}],
    yAxis: [{type: 'value', gridIndex: 0, min: zLo - pad, max: zHi + pad, axisLabel: {show: false}, axisTick: {show: false},
             axisLine: {show: false}, splitLine: {show: false}},
            {type: 'log', gridIndex: 1, min: 1, max: 3e5, axisTick: {customValues: yTicks},
             axisLabel: {color: '#888', customValues: yTicks, formatter: yLab}, splitLine: {lineStyle: {color: '#1a1a2e'}}}],
    series: [
      {name: 'Price-to-volatility', type: 'line', data: D.map((p, i) => [T[i], p[1]]), showSymbol: false, z: 3,
       lineStyle: {width: 1.6},
       markLine: {silent: true, symbol: 'none', data: qLines, lineStyle: {color: '#5a5a6e', type: 'solid', width: 1},
                  label: {show: true, position: 'end', color: '#aaa', fontSize: fs, distance: 6}}},
      ...btcLines,
      {name: 'Now', type: 'scatter', silent: true, z: 6, symbolSize: narrow ? 7 : 9, data: [[tNow, st.z]], itemStyle: {color: '#fff'},
       label: {show: true, position: 'right', distance: 8, color: '#fff', fontSize: fs, formatter: st.pct.toFixed(1)}},
      {name: 'Now', type: 'scatter', silent: true, z: 6, xAxisIndex: 1, yAxisIndex: 1, symbolSize: narrow ? 7 : 9,
       data: [[tNow, st.price]], itemStyle: {color: '#fff'},
       label: {show: true, position: 'right', distance: 8, color: '#fff', fontSize: fs, formatter: usd(st.price)}}
    ]
  }, true);
}
function renderErfmIdea(IDEA) {
  // top: full history, BTC, the floor line (0.85 x realized cap / 21M) with its zone, realized price dashed, lows as
  // dots with date and price only. Bottom: the running cycle, with the drifted-floor box right of today.
  // Numbers live in the note and the status bar (Chris 2026-12-02)
  const st = IDEA.status, D = IDEA.data, Z = IDEA.zone, rl = st.run_low, box = st.box;
  const narrow = ideaChart.getWidth() < 900;
  const RED = '#ff5252', BLUE = '#4a9eff', BTC = '#f7931a', UP = '#00e676';
  const usd = v => v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M'
    : v >= 1e3 ? '$' + (v / 1e3).toFixed(v >= 1e5 ? 0 : 1) + 'K' : '$' + (v >= 100 ? v.toFixed(0) : v.toFixed(2));
  const pct = v => (v >= 0 ? '+' : '−') + Math.abs(v * 100).toFixed(Math.abs(v) < 0.095 ? 1 : 0) + '%';
  const vsColor = v => v >= 0 ? UP : RED;
  const ms = s => new Date(s + 'T00:00:00Z').getTime();
  const tNow = ms(st.date), tEnd = tNow + 210 * 864e5, tZoom = ms(IDEA.zoom_from);
  const runIsNow = rl.date === st.date;
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${usd(st.price)}</span></div>
    <div class="info-item"><span class="info-label">Floor today </span><span class="info-value" style="color:#82b1ff">${usd(st.floor)}</span> <span style="color:${vsColor(st.vs_floor)}">BTC ${pct(st.vs_floor)}</span></div>
    <div class="info-item"><span class="info-label">Zone to ${usd(st.zone_hi)} </span><span class="info-value" style="color:${st.in_zone ? '#ffcc80' : '#888'}">${st.in_zone ? 'BTC inside' : 'BTC above'}</span></div>
    <div class="info-item"><span class="info-label">Realized price </span><span class="info-value">${usd(st.rp)}</span> <span style="color:${vsColor(st.vs_rp)}">BTC ${pct(st.vs_rp)}</span></div>${box ? `
    <div class="info-item"><span class="info-label">Floor after a typical bear drift </span><span class="info-value" style="color:#82b1ff">${usd(box.lo)}–${usd(box.hi)}</span></div>` : ''}
    <div class="info-item"><span class="info-label">Low so far (since the ${st.cycle_top} top) </span><span class="info-value">${usd(rl.price)}</span><span class="info-label"> ${rl.date} &middot; ${rl.ratio.toFixed(2)}&times; floor</span></div>
    <div class="info-item"><span class="info-label">${st.date}</span></div>`;

  const fs = narrow ? 10 : 12, lh = narrow ? 13 : 16;
  const DZ = D.filter(p => ms(p[0]) >= tZoom);
  const zLo = Math.min(...DZ.map(p => Math.min(p[1], p[2])), box ? box.lo : Infinity) * 0.9;
  const zHi = Math.max(...DZ.map(p => Math.max(p[1], p[3]))) * 1.1;
  const zoneSeries = (pts, ax) => ({
    type: 'custom', silent: true, z: 1, clip: true, xAxisIndex: ax, yAxisIndex: ax, data: [[pts[0][0], pts[0][1]]],
    renderItem: (params, api) => params.dataIndex ? null : {
      type: 'polygon',
      shape: {points: pts.map(p => api.coord([p[0], p[2]])).concat(pts.slice().reverse().map(p => api.coord([p[0], p[1]])))},
      style: {fill: 'rgba(74,158,255,0.16)', stroke: 'rgba(74,158,255,0.25)', lineWidth: 1}}
  });
  const zp = rows => rows.map(p => [ms(p[0]), p[2], p[2] * Z]);
  const lines = (data, ax) => [
    {name: 'Realized price', type: 'line', data: data, encode: {x: 0, y: 3}, showSymbol: false, silent: true, z: 2,
     xAxisIndex: ax, yAxisIndex: ax, lineStyle: {color: '#9e9e9e', width: 1, type: 'dashed', opacity: 0.8}},
    {name: 'BTC', type: 'line', data: data, encode: {x: 0, y: 1}, showSymbol: false, z: 3,
     xAxisIndex: ax, yAxisIndex: ax, lineStyle: {color: BTC, width: ax ? 1.6 : 1.2, opacity: 0.85}},
    {name: 'Floor', type: 'line', data: data, encode: {x: 0, y: 2}, showSymbol: false, silent: true, z: 4,
     xAxisIndex: ax, yAxisIndex: ax, lineStyle: {color: BLUE, width: 2.5}}];
  const lowData = IDEA.lows.filter(l => !(l.kind === 'running' && runIsNow)).map(l => ({
    value: [ms(l.date), l.price], symbolSize: l.kind === 'crash' ? (narrow ? 8 : 11) : (narrow ? 10 : 14),
    itemStyle: l.kind === 'crash' ? {color: '#0a0a0f', borderColor: RED, borderWidth: 2} : {color: RED, borderColor: '#fff', borderWidth: 2},
    label: {show: l.kind !== 'running', formatter: l.label + '\n' + usd(l.price)}}));
  const nowLabel = (runIsNow ? 'low so far, ' : 'now ') + usd(st.price) + '\n' + (1 + st.vs_floor).toFixed(2) + '× floor';
  const yTop = [1, 10, 100, 1e3, 1e4, 1e5];
  const yZoom = [20e3, 30e3, 40e3, 50e3, 60e3, 80e3, 100e3, 120e3, 150e3].filter(v => v >= zLo && v <= zHi);
  const yLab = v => v >= 1e3 ? '$' + v / 1e3 + 'k' : '$' + v;
  // ticks sit on local-time year and month starts, so the labels are read in local time as well
  const xLab = v => String(new Date(v).getFullYear());
  const mLab = v => { const d = new Date(v); return d.toLocaleString('en-US', {month: 'short'}) + " '" + String(d.getFullYear()).slice(2); };
  ideaChart.setOption({
    backgroundColor: 'transparent',
    animation: false,
    graphic: [],
    tooltip: {
      trigger: 'axis',
      axisPointer: {type: 'cross', label: {formatter: p => p.axisDimension === 'x' ? new Date(p.value).toISOString().slice(0, 10) : usd(p.value)}},
      backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: params => {
        const p = params.find(q => q.seriesName === 'BTC');
        if (!p) return '';
        const [d, v, e, r] = p.data;
        return `${d}<br>BTC ${usd(v)}<br>Floor ${usd(e)} (BTC ${(v / e).toFixed(2)}&times;)<br>Realized price ${usd(r)}`;
      }
    },
    grid: [{left: narrow ? 48 : 70, right: narrow ? 14 : 40, top: 24, height: '56%'},
           {left: narrow ? 48 : 70, right: narrow ? 14 : 40, top: '66%', bottom: narrow ? 28 : 34}],
    xAxis: [{type: 'time', gridIndex: 0, min: ms(IDEA.from), max: tEnd, axisLine: {lineStyle: {color: '#333'}}, splitLine: {show: false},
             axisLabel: {color: '#888', formatter: xLab, hideOverlap: true}},
            {type: 'time', gridIndex: 1, min: tZoom, max: tEnd, axisLine: {lineStyle: {color: '#333'}}, splitLine: {show: false},
             axisLabel: {color: '#888', formatter: mLab, hideOverlap: true}}],
    yAxis: [{type: 'log', gridIndex: 0, min: 0.5, max: 3e5, axisTick: {customValues: yTop},
             axisLabel: {color: '#888', customValues: yTop, formatter: yLab}, splitLine: {lineStyle: {color: '#1a1a2e'}}},
            {type: 'log', gridIndex: 1, min: zLo, max: zHi, axisTick: {customValues: yZoom},
             axisLabel: {color: '#888', customValues: yZoom, formatter: yLab}, splitLine: {lineStyle: {color: '#1a1a2e'}}}],
    series: [
      zoneSeries(zp(D.filter((p, i) => i % 3 === 0 || i === D.length - 1)), 0),
      ...lines(D, 0),
      {name: 'Lows', type: 'scatter', z: 6, silent: true, data: lowData,
       label: {position: 'bottom', distance: 8, color: '#e0e0e0', fontSize: fs, lineHeight: lh}},
      {name: 'Now', type: 'scatter', z: 7, symbolSize: narrow ? 7 : 9, silent: true, data: [[tNow, st.price]],
       itemStyle: {color: '#fff'}},
      zoneSeries(zp(DZ), 1),
      ...lines(DZ, 1).map(s => s.name !== 'Floor' || !box ? s : Object.assign(s, {markArea: {silent: true,
        label: {show: true, position: 'bottom', distance: 6, color: '#82b1ff', fontSize: fs, formatter: usd(box.lo) + '–' + usd(box.hi)},
        data: [[{coord: [tNow + 12 * 864e5, box.lo], itemStyle: {color: 'rgba(74,158,255,0.14)', borderColor: 'rgba(130,177,255,0.8)', borderWidth: 1, borderType: 'dashed'}},
                {coord: [tEnd - 12 * 864e5, box.hi]}]]}})),
      {name: 'Low so far', type: 'scatter', z: 6, silent: true, xAxisIndex: 1, yAxisIndex: 1,
       data: runIsNow ? [] : [{value: [ms(rl.date), rl.price]}], symbolSize: narrow ? 10 : 14,
       itemStyle: {color: RED, borderColor: '#fff', borderWidth: 2},
       label: {show: true, position: 'bottom', distance: 8, color: '#e0e0e0', fontSize: fs, lineHeight: lh,
               formatter: 'low so far\n' + usd(rl.price)}},
      {name: 'Now', type: 'scatter', z: 7, silent: true, xAxisIndex: 1, yAxisIndex: 1, data: [[tNow, st.price]],
       symbolSize: runIsNow ? (narrow ? 10 : 14) : (narrow ? 7 : 9),
       itemStyle: runIsNow ? {color: RED, borderColor: '#fff', borderWidth: 2} : {color: '#fff'},
       label: {show: true, position: 'right', distance: 10, color: '#fff', fontSize: fs, lineHeight: lh, formatter: nowLabel}}
    ]
  }, true);
}
function renderRoadmapIdea(IDEA) {
  // the chart's blocks as background, BTC with its tops and lows, the targets, the cycle-low line; a strip below with
  // the halving clock's windows. Text in the plot: block names, prices and dates only (Chris 2026-12-02)
  const st = IDEA.status;
  const narrow = ideaChart.getWidth() < 900;
  const RED = '#ff5252', BLUE = '#4a9eff', BTC = '#f7931a', AMB = '#ffb74d', VIO = '#b388ff';
  const usd = v => v >= 1e6 ? '$' + +(v / 1e6).toFixed(2) + 'M'
    : v >= 1e3 ? '$' + (v / 1e3).toFixed(v >= 1e5 ? 0 : 1) + 'K' : '$' + v.toFixed(0);
  const ms = s => new Date(s + 'T00:00:00Z').getTime();
  const yms = y => ms(y + '-01-01');
  const [xs, xe] = IDEA.x_range.map(ms);
  const TINT = {acc: 'rgba(0,200,83,0.10)', up: 'rgba(74,158,255,0.10)', peak: 'rgba(179,136,255,0.14)', bear: 'rgba(255,82,82,0.12)'};
  const INK = {acc: '#69f0ae', up: '#82b1ff', peak: VIO, bear: '#ff8a80'};
  const SHORT = {Accumulation: 'Accum.', Uptrend: 'Up', Peak: 'Peak', Bear: 'Bear'};
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${usd(st.price)}</span></div>
    <div class="info-item"><span class="info-label">Roadmap now </span><span class="info-value" style="color:${INK[st.rm_kind]}">${st.rm_now}</span>${st.rm_next ? `<span class="info-label"> &middot; next ${st.rm_next}</span>` : ''}</div>${st.rm_peak ? `
    <div class="info-item"><span class="info-label">Roadmap next peak </span><span class="info-value" style="color:${VIO}">${st.rm_peak}</span></div>` : ''}
    <div class="info-item"><span class="info-label">Halving clock now </span><span class="info-value">${st.ck_now}</span>${st.low_window ? `<span class="info-label"> &middot; low window ${st.low_window}</span>${st.in_low_window ? ' <span style="color:#ffcc80">inside</span>' : ''}` : ''}</div>${st.top_window ? `
    <div class="info-item"><span class="info-label">Next clock top </span><span class="info-value" style="color:#ffcc80">${st.top_window}${st.top_band ? ' &middot; ' + usd(st.top_band[0]) + '–' + usd(st.top_band[1]) : ''}</span></div>` : ''}
    <div class="info-item"><span class="info-label">${st.date}</span></div>`;

  const fs = narrow ? 9 : 11, lh = narrow ? 12 : 15;
  const blockAreas = IDEA.blocks.map(b => [
    {xAxis: yms(b.y0), itemStyle: {color: TINT[b.kind], borderColor: 'rgba(255,255,255,0.06)', borderWidth: 1},
     label: {show: true, position: 'insideTop', distance: 6, color: INK[b.kind], fontSize: fs,
             formatter: narrow ? SHORT[b.label] : b.label}},
    {xAxis: yms(b.y1 + 1)}]);
  const tgt = IDEA.blocks.filter(b => b.target);
  const tgtLines = tgt.filter(b => b.target[0] === b.target[1]).map(b => [
    {coord: [yms(b.y0), b.target[0]], label: {formatter: usd(b.target[0])}}, {coord: [yms(b.y1 + 1), b.target[0]]}]);
  const tgtAreas = tgt.filter(b => b.target[0] !== b.target[1]).map(b => [
    {coord: [yms(b.y0), b.target[0]], itemStyle: {color: 'rgba(179,136,255,0.22)', borderColor: VIO, borderWidth: 1.5},
     label: {show: true, position: 'top', color: VIO, fontSize: fs, formatter: usd(b.target[0]) + '–' + usd(b.target[1])}},
    {coord: [yms(b.y1 + 1), b.target[1]]}]);
  const TB = IDEA.top_band;
  if (TB) tgtAreas.push([
    {coord: [ms(TB.from), TB.lo], itemStyle: {color: 'rgba(255,183,77,0.16)', borderColor: 'rgba(255,183,77,0.8)', borderWidth: 1, borderType: 'dashed'},
     label: {show: true, position: 'bottom', color: '#ffcc80', fontSize: fs, formatter: usd(TB.lo) + '–' + usd(TB.hi)}},
    {coord: [ms(TB.to), TB.hi]}]);
  const ev = k => IDEA.events.filter(e => e.kind === k).map(e => ({
    value: [ms(e.date), e.price],
    label: {formatter: e.label + '\n' + usd(e.price) + (e.provisional ? '\nlow so far' : '')}}));
  const winAreas = IDEA.windows.map(w => [
    {xAxis: ms(w.from), itemStyle: {color: w.kind === 'low' ? `rgba(255,82,82,${w.future ? 0.45 : 0.3})` : `rgba(255,183,77,${w.future ? 0.5 : 0.35})`,
                                    borderColor: w.future ? (w.kind === 'low' ? RED : AMB) : 'rgba(0,0,0,0)', borderWidth: w.future ? 1 : 0, borderType: 'dashed'}},
    {xAxis: ms(w.to) + 864e5}]);
  const halv = IDEA.halvings.map(d => ({xAxis: ms(d)}));
  const tNow = ms(st.date);
  const yTicks = [3e3, 1e4, 3e4, 1e5, 3e5, 1e6, 3e6];
  const left = narrow ? 46 : 64, right = narrow ? 12 : 36;
  ideaChart.setOption({
    backgroundColor: 'transparent',
    animation: false,
    graphic: [{type: 'text', left: 6, bottom: narrow ? 38 : 44, silent: true,
               style: {text: 'clock', fill: '#777', fontSize: 10}}],
    tooltip: {
      trigger: 'axis',
      axisPointer: {type: 'cross', label: {formatter: p => p.axisDimension === 'x' ? new Date(p.value).toISOString().slice(0, 10) : usd(p.value)}},
      backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: params => {
        const p = params.find(q => q.seriesName === 'BTC');
        const l = params.find(q => q.seriesName === 'Cycle-low line');
        if (!p && !l) return '';
        const d = (p || l).data[0];
        const y = +d.slice(0, 4), b = IDEA.blocks.find(b => b.y0 <= y && y <= b.y1);
        return `${d}${b ? ' &middot; roadmap ' + b.label + (b.target ? ' ' + usd(b.target[0]) + (b.target[1] !== b.target[0] ? '–' + usd(b.target[1]) : '') : '') : ''}`
          + (p ? `<br>BTC ${usd(p.data[1])}` : '') + (l ? `<br>Cycle-low line ${usd(l.data[1])}` : '');
      }
    },
    grid: [{left: left, right: right, top: 30, bottom: narrow ? 70 : 82},
           {left: left, right: right, height: narrow ? 14 : 18, bottom: narrow ? 34 : 40}],
    xAxis: [{type: 'time', gridIndex: 0, min: xs, max: xe, axisLabel: {show: false}, axisTick: {show: false},
             axisLine: {lineStyle: {color: '#333'}}, splitLine: {show: false}},
            {type: 'time', gridIndex: 1, min: xs, max: xe, axisLine: {lineStyle: {color: '#333'}}, splitLine: {show: false},
             // ticks sit on local-time year starts, so the label is read in local time as well
             axisLabel: {color: '#888', hideOverlap: true, formatter: v => String(new Date(v).getFullYear())}}],
    yAxis: [{type: 'log', gridIndex: 0, min: 2e3, max: 4e6, axisTick: {customValues: yTicks},
             axisLabel: {color: '#888', customValues: yTicks, formatter: v => usd(v).replace('.0K', 'K')},
             splitLine: {lineStyle: {color: '#1a1a2e'}}},
            {type: 'value', gridIndex: 1, min: 0, max: 1, show: false}],
    series: [
      {name: 'Cycle-low line', type: 'line', data: IDEA.line.map(p => [ms(p[0]), p[1]]), showSymbol: false, z: 2,
       lineStyle: {color: BLUE, width: 1.5, type: 'dashed', opacity: 0.8},
       markArea: {silent: true, data: blockAreas.concat(tgtAreas)},
       markLine: {silent: true, symbol: 'none',
                  data: tgtLines.concat(IDEA.halvings.map(d => ({xAxis: ms(d), label: {show: false},
                                                                 lineStyle: {color: '#5a5a6e', type: 'dotted', width: 1}}))),
                  lineStyle: {color: VIO, width: 2.5, type: 'solid'},
                  label: {show: true, position: 'insideEndTop', color: VIO, fontSize: fs}}},
      {name: 'BTC', type: 'line', data: IDEA.price.map(p => [ms(p[0]), p[1]]), showSymbol: false, z: 3,
       lineStyle: {color: BTC, width: 1.3}},
      {name: 'Tops', type: 'scatter', z: 5, silent: true, symbol: 'triangle', symbolSize: narrow ? 9 : 12, data: ev('top'),
       itemStyle: {color: AMB, borderColor: '#0a0a0f', borderWidth: 1},
       label: {show: true, position: 'top', distance: 6, color: '#ffcc80', fontSize: fs, lineHeight: lh}},
      {name: 'Lows', type: 'scatter', z: 5, silent: true, symbolSize: narrow ? 9 : 12, data: ev('low'),
       itemStyle: {color: RED, borderColor: '#fff', borderWidth: 2},
       label: {show: true, position: 'bottom', distance: 6, color: '#e0e0e0', fontSize: fs, lineHeight: lh}},
      {name: 'Now', type: 'scatter', z: 6, silent: true, symbolSize: narrow ? 6 : 8, data: [[tNow, st.price]], itemStyle: {color: '#fff'}},
      {name: 'Clock', type: 'line', xAxisIndex: 1, yAxisIndex: 1, data: [[xs, 0.5]], showSymbol: false, silent: true,
       lineStyle: {opacity: 0},
       markArea: {silent: true, data: winAreas},
       markLine: {silent: true, symbol: 'none', label: {show: false}, data: halv.concat([{xAxis: tNow, lineStyle: {color: '#fff', type: 'solid', width: 1}}]),
                  lineStyle: {color: '#8a8a9a', type: 'dotted', width: 1}}}
    ]
  }, true);
}
function renderHalvingWindowIdea(IDEA) {
  // the shared chart's three lines over block height: buy & hold, held only inside the halving windows, held only
  // outside them; windows shaded, halvings dotted. Text in the plot: end values and halving years only
  // (Chris 2026-12-02); the evidence is in the note
  const st = IDEA.status, D = IDEA.data;
  const narrow = ideaChart.getWidth() < 900;
  const RED = '#ff5252', BTC = '#f7931a', UP = '#00e676';
  const usd = v => v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M'
    : v >= 1e3 ? '$' + (v / 1e3).toFixed(v >= 1e5 ? 0 : 1) + 'K' : '$' + (v >= 100 ? v.toFixed(0) : v.toFixed(2));
  const pct = v => (v >= 0 ? '+' : '−') + Math.abs(v * 100).toFixed(Math.abs(v) < 0.095 ? 1 : 0) + '%';
  const blocks = v => Math.round(v).toLocaleString('en-US');
  const [x0, x1] = IDEA.x_range;
  const inside = st.state === 'in';
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${usd(st.price)}</span></div>
    <div class="info-item"><span class="info-label">Now </span><span class="info-value" style="color:${inside ? UP : RED}">${inside ? 'inside' : 'outside'} the window</span><span class="info-label"> since ${st.since}</span> <span style="color:${st.btc_since >= 0 ? UP : RED}">BTC ${pct(st.btc_since)}</span></div>${st.switch ? `
    <div class="info-item"><span class="info-label">${inside ? 'Exit ' : 'Next entry '}</span><span class="info-value">${st.switch}</span><span class="info-label"> in ${st.switch_days} days${inside ? '' : ' &middot; halving ~' + st.next_halving}</span></div>` : ''}
    <div class="info-item"><span class="info-label">${usd(st.start)} since ${st.start_date.slice(0, 7)} </span><span class="info-value" style="color:${UP}">${usd(st.in)}</span><span class="info-label"> in the windows &middot; </span><span class="info-value" style="color:${BTC}">${usd(st.price)}</span><span class="info-label"> held &middot; </span><span class="info-value" style="color:${RED}">${usd(st.out)}</span><span class="info-label"> outside</span></div>
    <div class="info-item"><span class="info-label">block ${blocks(st.height)} &middot; ${st.date}</span></div>`;

  const fs = narrow ? 10 : 12;
  const last = D[D.length - 1];
  const areas = IDEA.windows.map(w => [
    {xAxis: w.h0, itemStyle: {color: w.future ? 'rgba(0,230,118,0.04)' : 'rgba(0,230,118,0.09)',
                              borderColor: w.future ? 'rgba(0,230,118,0.5)' : 'rgba(0,0,0,0)', borderWidth: w.future ? 1 : 0, borderType: 'dashed'}},
    {xAxis: w.h1}]);
  const halv = IDEA.halvings.map(hv => ({xAxis: hv.h, label: {formatter: 'halving ' + (hv.est ? '~' : '') + hv.label.slice(-4)}}));
  const line = (name, col, color, width, z) => ({
    name: name, type: 'line', data: D, encode: {x: 0, y: col}, showSymbol: false, z: z, lineStyle: {color: color, width: width},
    itemStyle: {color: color}});
  const endDot = (v, color, position) => ({
    type: 'scatter', silent: true, z: 7, symbolSize: narrow ? 6 : 8, data: [[last[0], v]], itemStyle: {color: color},
    label: {show: true, position: position, distance: 6, color: color, fontSize: fs, formatter: usd(v)}});
  const yTicks = [1, 10, 100, 1e3, 1e4, 1e5, 1e6];
  const yLab = v => v >= 1e6 ? '$' + v / 1e6 + 'M' : v >= 1e3 ? '$' + v / 1e3 + 'k' : '$' + v;
  const xTicks = IDEA.halvings.map(hv => hv.h);
  const yearOf = {};
  IDEA.years.forEach(([y, h]) => { yearOf[h] = y; });
  const yearTicks = IDEA.years.filter(y => !narrow || y[0] % 4 === 0).map(y => y[1]);
  ideaChart.setOption({
    backgroundColor: 'transparent',
    animation: false,
    graphic: [],
    legend: {top: 2, left: 'center', selectedMode: false, itemWidth: 22, itemHeight: 3, icon: 'rect',
             textStyle: {color: '#aaa', fontSize: fs}, data: ['Buy & hold', 'Inside the windows', 'Outside the windows']},
    tooltip: {
      trigger: 'axis',
      axisPointer: {type: 'cross', label: {formatter: p => p.axisDimension === 'x' ? blocks(p.value) : usd(p.value)}},
      backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: params => {
        const p = params.find(q => q.seriesName === 'Buy & hold');
        if (!p) return '';
        const [h, bh, vin, vout, d, s] = p.data;
        return `${d} &middot; block ${blocks(h)} &middot; ${s ? 'inside' : 'outside'} the window<br>Buy &amp; hold ${usd(bh)}`
          + `<br>Inside the windows ${usd(vin)}<br>Outside the windows ${usd(vout)}`;
      }
    },
    grid: [{left: narrow ? 52 : 74, right: narrow ? 14 : 40, top: 52, bottom: narrow ? 44 : 52}],
    xAxis: [
      {type: 'value', min: x0, max: x1, position: 'bottom', name: 'block height', nameLocation: 'middle', nameGap: 26,
       nameTextStyle: {color: '#666'}, axisLine: {lineStyle: {color: '#333'}}, splitLine: {show: false},
       axisTick: {customValues: xTicks}, axisLabel: {color: '#888', customValues: xTicks, formatter: v => v / 1e3 + 'k'}},
      {type: 'value', min: x0, max: x1, position: 'top', axisLine: {show: false}, splitLine: {show: false},
       axisTick: {customValues: yearTicks, lineStyle: {color: '#333'}},
       axisLabel: {color: '#666', customValues: yearTicks, formatter: v => String(yearOf[Math.round(v)] || '')}}
    ],
    yAxis: [{type: 'log', min: 0.2, max: 3e6, position: 'left',
             axisTick: {customValues: yTicks}, axisLabel: {color: '#888', customValues: yTicks, formatter: yLab},
             splitLine: {lineStyle: {color: '#1a1a2e'}}}],
    series: [
      Object.assign(line('Buy & hold', 1, BTC, 1.3, 3), {
        markArea: {silent: true, data: areas},
        markLine: {silent: true, symbol: 'none', data: halv, lineStyle: {color: '#5a5a6e', type: 'dotted', width: 1},
                   label: {show: !narrow, position: 'insideEndTop', color: '#8a8a9a', fontSize: 10, distance: 4}}}),
      line('Inside the windows', 2, UP, 2, 4),
      line('Outside the windows', 3, RED, 2, 4),
      endDot(last[2], UP, 'right'), endDot(last[1], '#fff', 'right'), endDot(last[3], RED, 'right')
    ]
  }, true);
}
let livLog = false;   // price axis of the Livermore idea: linear as in the shared chart, or log
function renderLivermoreIdea(IDEA) {
  // monthly candles, the two drawn lines, the numbered swings and the scenario. Text in the plot: numbers and the
  // scenario's prices only (Chris 2026-12-02); the evidence is in the note
  const st = IDEA.status, narrow = ideaChart.getWidth() < 900;
  const RED = '#ff5252', UP = '#00e676', ORA = '#f7a046';
  const usd = v => v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M' : v >= 1e3 ? '$' + (v / 1e3).toFixed(v >= 1e5 ? 0 : 1) + 'K' : (v < 0 ? '−$' : '$') + Math.abs(v).toFixed(0);
  const pct = v => (v >= 0 ? '+' : '−') + Math.abs(v * 100).toFixed(0) + '%';
  const ms = s => new Date(s + 'T00:00:00Z').getTime();
  const mon = s => new Date(s + 'T00:00:00Z').toLocaleString('en-US', {month: 'short', year: 'numeric', timeZone: 'UTC'});
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${usd(st.price)}</span></div>
    <div class="info-item"><span class="info-label">Lower line </span><span class="info-value" style="color:${ORA}">${usd(st.floor)}</span> <span style="color:${st.vs_floor >= 0 ? UP : RED}">BTC ${pct(st.vs_floor)}</span></div>
    <div class="info-item"><span class="info-label">Point 7, low so far </span><span class="info-value">${usd(st.low7)}</span><span class="info-label"> ${st.low7_date}</span></div>${st.broken ? `
    <div class="info-item"><span style="color:${RED}">closed under the lower line on ${st.broken}</span></div>` : ''}${st.path ? `
    <div class="info-item"><span class="info-label">Scenario today </span><span class="info-value">${usd(st.path)}</span>${st.next ? `<span class="info-label"> &middot; point ${st.next.n} ${usd(st.next.price)} ${mon(st.next.date)}</span>` : ''}</div>` : ''}
    <div class="info-item"><span class="info-label">${st.date}</span></div>
    <div class="info-item" style="display:flex;gap:4px"><div class="range-btn${livLog ? '' : ' active'}" id="liv-lin" style="padding:2px 10px">linear</div><div class="range-btn${livLog ? ' active' : ''}" id="liv-log" style="padding:2px 10px">log</div></div>`;
  document.getElementById('liv-lin').onclick = () => { livLog = false; renderIdea(); };
  document.getElementById('liv-log').onclick = () => { livLog = true; renderIdea(); };
  const yMin = livLog ? 200 : -15e3, yMax = livLog ? 1e6 : 4e5;
  const pos = d => d.map(p => [ms(p[0]), p[1]]).filter(p => p[1] > (livLog ? yMin : -1e9));
  const [x0, x1] = IDEA.range.map(ms), left = narrow ? 48 : 70, right = narrow ? 14 : 40;
  const barW = Math.max(1, (ideaChart.getWidth() - left - right) / ((x1 - x0) / 864e5 / 30.44) * 0.65);
  const fs = narrow ? 10 : 12, yT = livLog ? [1e3, 1e4, 1e5, 1e6] : [0, 5e4, 1e5, 1.5e5, 2e5, 2.5e5, 3e5, 3.5e5, 4e5];
  const S = IDEA.scenario.map((p, i) => [i ? ms(p.date) : ms(IDEA.points[5].date), i ? p.price : IDEA.points[5].price, p.n]);
  const tag = {show: true, color: '#e0e0e0', fontSize: fs, fontWeight: 700, distance: narrow ? 4 : 8, formatter: p => p.value[2]};
  const pts = kind => ({name: kind, type: 'scatter', silent: true, z: 6, symbolSize: narrow ? 6 : 8, itemStyle: {color: '#0a0a0f', borderColor: '#e0e0e0', borderWidth: 1.5},
    label: Object.assign({position: kind === 'high' ? 'top' : 'bottom'}, tag), data: IDEA.points.filter(p => p.kind === kind).map(p => [ms(p.date), p.price, p.n])});
  const ln = (name, d) => ({name: name, type: 'line', data: pos(d), showSymbol: false, silent: true, z: 2, lineStyle: {color: ORA, width: 2}, itemStyle: {color: ORA}});
  ideaChart.setOption({
    backgroundColor: 'transparent', animation: false, graphic: [],
    tooltip: {trigger: 'item', backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: p => p.seriesType !== 'candlestick' ? '' : `${mon(IDEA.candles[p.dataIndex][0])}<br>open ${usd(p.data[1])} &middot; close ${usd(p.data[2])}<br>low ${usd(p.data[3])} &middot; high ${usd(p.data[4])}`},
    grid: [{left: left, right: right, top: 16, bottom: narrow ? 28 : 34}],
    xAxis: [{type: 'time', min: x0, max: x1, axisLine: {onZero: false, lineStyle: {color: '#333'}}, splitLine: {show: false},
             axisLabel: {color: '#888', hideOverlap: true, formatter: v => String(new Date(v).getFullYear())}}],   // ticks sit on local-time year starts
    yAxis: [{type: livLog ? 'log' : 'value', min: yMin, max: yMax, axisTick: {customValues: yT},
             axisLabel: {color: '#888', customValues: yT, formatter: v => v >= 1e6 ? '$1M' : v >= 1e3 ? '$' + v / 1e3 + 'K' : '$' + v}, splitLine: {show: livLog, lineStyle: {color: '#1a1a2e'}}}],
    series: [
      {name: 'BTC', type: 'candlestick', data: IDEA.candles.map(c => [ms(c[0])].concat(c.slice(1))), encode: {x: 0, y: [1, 2, 3, 4]}, barWidth: barW, z: 4,
       itemStyle: {color: '#e8eaf0', borderColor: '#e8eaf0', color0: '#7d8596', borderColor0: '#7d8596'},
       markLine: {silent: true, z: 0, symbol: 'none', label: {show: false}, lineStyle: {color: '#1a1a2e', type: 'solid', width: 1}, data: livLog ? [] : yT.map(v => ({yAxis: v}))}},
      ln('Upper line', IDEA.upper), ln('Lower line', IDEA.lower), pts('high'), pts('low'),
      {name: 'Scenario', type: 'line', silent: true, data: S, z: 5, symbol: 'circle', symbolSize: narrow ? 7 : 9, lineStyle: {color: '#fff', width: 2, type: 'dashed'},
       itemStyle: {color: '#0a0a0f', borderColor: ORA, borderWidth: 2},
       label: {show: true, position: livLog ? 'top' : 'left', distance: 10, color: '#e0e0e0', fontSize: fs, formatter: p => p.dataIndex ? p.value[2] + '  ' + usd(p.value[1]) : ''}}
    ]
  }, true);
}
function renderCycleYearsIdea(IDEA) {
  // one grid per cycle, stacked; columns = calendar years tinted by phase; the only text in the plot is
  // each year and its return (little text, Chris 2026-12-02)
  const st = IDEA.status, rows = IDEA.rows, n = rows.length;
  const narrow = ideaChart.getWidth() < 900;
  const usd = v => v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M'
    : v >= 1e3 ? '$' + (v / 1e3).toFixed(v >= 1e5 ? 0 : 1) + 'K' : '$' + (v >= 100 ? v.toFixed(0) : v.toFixed(2));
  const pct = v => (v >= 0 ? '+' : '−') + Math.abs(v * 100).toLocaleString('en-US', {maximumFractionDigits: 0}) + '%';
  const TINT = {bear: 'rgba(255,82,82,0.11)', pre: 'rgba(74,158,255,0.11)', bull1: 'rgba(38,166,154,0.13)', bull2: 'rgba(0,200,83,0.12)'};
  const INKC = {bear: '#ff8a80', pre: '#82b1ff', bull1: '#4db6ac', bull2: '#69f0ae'};
  const kindOf = IDEA.phases.map(p => p.kind);
  const nextPast = st.next_past.map(c => c.year + ' ' + pct(c.ret)).join(', ');
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${usd(st.price)}</span></div>
    <div class="info-item"><span class="info-label">Now </span><span class="info-value" style="color:${INKC[st.phase_kind]}">${st.phase} year ${st.year}</span>${st.ytd == null ? '' : ` <span style="color:${st.ytd >= 0 ? '#00e676' : '#ff5252'}">${pct(st.ytd)} so far</span>`}</div>
    <div class="info-item"><span class="info-label">Next </span><span class="info-value">${st.next_phase} ${st.next_year}</span><span class="info-label"> earlier: ${nextPast}</span></div>
    <div class="info-item"><span class="info-label">${st.date}</span></div>`;

  const H = ideaChart.getHeight(), W = ideaChart.getWidth();
  const top0 = 12, bottom0 = narrow ? 34 : 40, gap = narrow ? 6 : 10, left = narrow ? 8 : 16, right = narrow ? 8 : 16;
  const rowH = (H - top0 - bottom0 - gap * (n - 1)) / n;
  const candleW = Math.max(1, Math.floor((W - left - right) / (4 * 52) * 0.62));
  const grids = [], xAxes = [], yAxes = [], series = [];
  rows.forEach((row, i) => {
    grids.push({left: left, right: right, top: top0 + i * (rowH + gap), height: rowH});
    const last = i === n - 1;
    xAxes.push({type: 'value', gridIndex: i, min: 0, max: 4, splitLine: {show: false}, axisTick: {show: false},
                axisLine: {show: false},
                axisLabel: {show: last, customValues: [0.5, 1.5, 2.5, 3.5], margin: 12, color: '#e0e0e0',
                            fontSize: narrow ? 12 : 16, fontWeight: 700, formatter: v => IDEA.phases[Math.floor(v)].name}});
    // headroom above the candles for the year labels (log axis, so in ratio terms)
    const lo = Math.min(...row.candles.map(c => c[3])), hi = Math.max(...row.candles.map(c => c[4]));
    const r = Math.max(hi / lo, 1.5);
    yAxes.push({type: 'log', gridIndex: i, min: lo / Math.pow(r, 0.04), max: hi * Math.pow(r, 0.3), show: false});
    const areas = row.cells.map((c, k) => [{
      xAxis: k, itemStyle: {color: TINT[kindOf[k]]},
      label: {show: true, position: 'insideTop', distance: 4,
              formatter: '{y|' + c.year + '}' + (c.ret == null ? '' : '  {r|' + pct(c.ret) + (c.full ? '' : ' so far') + '}'),
              rich: {y: {color: INKC[kindOf[k]], fontSize: narrow ? 11 : 15, fontWeight: 700},
                     r: {color: '#c8ccd6', fontSize: narrow ? 10 : 13}}}}, {xAxis: k + 1}]);
    series.push({name: 'cycle ' + row.y0, type: 'candlestick', xAxisIndex: i, yAxisIndex: i, data: row.candles,
                 barWidth: candleW,
                 itemStyle: {color: '#0a0a0f', color0: '#9aa1b2', borderColor: '#d0d4de', borderColor0: '#9aa1b2', borderWidth: 1},
                 markArea: {silent: true, data: areas}});
  });

  ideaChart.setOption({
    backgroundColor: 'transparent',
    animation: false,
    grid: grids, xAxis: xAxes, yAxis: yAxes, series: series,
    tooltip: {
      trigger: 'item', backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: p => {
        const row = rows[p.seriesIndex], dt = row.dates[p.dataIndex], v = p.data;
        return `week of ${dt}<br>open ${usd(v[1])} &middot; close ${usd(v[2])}<br>low ${usd(v[3])} &middot; high ${usd(v[4])}`;
      }
    }
  }, true);
}
function renderBciIdea(IDEA) {
  const st = IDEA.status, ev = IDEA.evidence;
  const usd = v => v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M'
    : v >= 1e3 ? '$' + (v / 1e3).toFixed(v >= 1e5 ? 0 : 1) + 'K' : '$' + (+v).toFixed(0);
  // read as a when-not-to-add gauge (BT0113/BT0114): above 50 buying has been fine; below 50 do not add,
  // below 50 with BTC under its 20-week average has been the worst time to buy
  const OK = '#00e676', NOADD = '#ff5252', WORST = '#ff1744';
  const zoneColor = {ok: OK, noadd: NOADD, worst: WORST};
  const zoneName = {ok: 'buy ok', noadd: 'no add: loose', worst: 'no add: loose + trend break, worst time to buy'};
  const zoneAt = i => IDEA.t[i] == null ? null : IDEA.t[i] >= IDEA.loose ? 'ok' : IDEA.below[i] ? 'worst' : 'noadd';
  const sign = v => (v >= 0 ? '+' : '') + v;
  const pct = v => v == null ? '–' : (v >= 0 ? '+' : '−') + Math.abs(v * 100).toFixed(0) + '%';
  const chg = (v, unit) => v == null ? '' : ` <span class="info-label">${sign(v.toFixed(2))}${unit} 26w</span>`;
  const comp = (name, k, fmtv, unit) => st[k] == null ? '' : `
    <div class="info-item"><span class="info-label">${name} </span><span class="info-value">${fmtv(st[k])}</span>${chg(st[k + '_chg26'], unit)}</div>`;
  const stale = st.stale ? `
    <div class="info-item"><span class="info-value" style="color:#ff9100">live inputs incomplete: stored series</span></div>` : '';
  const chg4 = st.chg_4w == null ? '' : ` <span class="info-label">${sign(st.chg_4w.toFixed(0))} pts 4w</span>`;
  const trend = st.sma20 == null ? '' : ` <span class="info-label">${st.below ? 'under' : 'over'} 20w avg ${usd(st.sma20)}</span>`;
  const n = IDEA.weeks.length, last = IDEA.weeks[n - 1];
  const narrow = ideaChart.getWidth() < 900;
  const evLine = !narrow || !ev ? '' : `
    <div class="info-item"><span class="info-label">Bought, BTC 26w later: </span><span class="info-value" style="color:${OK}">&ge;50 ${pct(ev.rows.ok.h26)}</span> <span class="info-value" style="color:${NOADD}">&lt;50 ${pct(ev.rows.noadd.h26)}</span> <span class="info-value" style="color:${WORST}">&lt;50 + trend break ${pct(ev.rows.worst.h26)}</span><span class="info-label"> &middot; DCA paused in red ${pct(ev.dca_gain)} BTC</span></div>`;
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">Tightness </span><span class="info-value" style="color:${zoneColor[st.zone_kind]}">${st.t.toFixed(0)}% &middot; ${st.zone_label.toUpperCase()}</span>${chg4}</div>
    <div class="info-item"><span class="info-label">In zone since </span><span class="info-value">${st.since}</span><span class="info-label"> (${st.weeks_in_zone}w)</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${st.price ? usd(st.price) : '–'}</span>${trend}</div>${comp('Real 2y', 'real2y', v => v.toFixed(2) + '%', 'pp')}${comp('DXY', 'dxy', v => v.toFixed(1), '%')}${comp('HY OAS', 'hy', v => v.toFixed(2) + '%', 'pp')}${stale}${evLine}
    <div class="info-item"><span class="info-label">week to ${st.date}${st.real2y_asof && st.real2y_asof < st.date ? ' (real 2y as of ' + st.real2y_asof + ')' : ''}</span></div>`;

  const firstShown = ideaChart.getWidth() < 700 ? Math.max(0, IDEA.weeks.findIndex(w => w >= '2020-01-01')) : 0;
  const shown = {startValue: firstShown, endValue: n - 1};
  const small = ideaChart.getWidth() < 700;
  const font = '-apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif';
  const LOW = OK, TOP = NOADD;
  const evColor = e => e.kind === 'low' ? LOW : TOP;
  const mon = x => new Date(x + 'T00:00:00Z').toLocaleString('en', {month: 'short', timeZone: 'UTC'}) + " '" + x.slice(2, 4);
  const events = IDEA.events || [], done = events.filter(e => !e.provisional);
  const evAt = {};
  events.forEach(e => (evAt[e.x] = evAt[e.x] || []).push(e));

  // runs of no-add weeks, shaded behind BTC in the lower panel (light red loose, dark red loose + trend break)
  const runs = kind => {
    const out = [];
    let s = null;
    for (let i = 0; i < n; i++) {
      const on = zoneAt(i) === kind;
      if (on && s === null) s = i;
      if (!on && s !== null) { out.push([s, i]); s = null; }
    }
    if (s !== null) out.push([s, n - 1]);
    return out;
  };
  const shade = (kind, color) => runs(kind).map(([a, b]) => [{xAxis: IDEA.weeks[a], itemStyle: {color: color}}, {xAxis: IDEA.weeks[b]}]);
  // one dashed vertical per BTC low or top, through both panels
  const vline = e => ({xAxis: e.x, lineStyle: {color: evColor(e), type: [4, 4], width: 1, opacity: 0.65}});
  // column heads above the tightness panel: the tightness in the week of the low or top, the month, and where
  // it had already been in the 13 weeks before when that was further out (a peak before a low, a trough before a top)
  const lead = e => e.ext_weeks > 0 && Math.abs(e.ext - e.t) >= 3;
  const heads = done.map(e => ({
    coord: [e.x, 100], symbol: 'circle', symbolSize: 1, itemStyle: {color: 'rgba(0,0,0,0)'},
    label: {show: true, position: 'top', distance: 5, fontFamily: font,
            formatter: '{v|' + e.t.toFixed(0) + '%}' + (small ? '' : '\n{d|' + (e.kind === 'low' ? 'low ' : 'top ') + mon(e.x) + '}'
              + '\n{p|' + (lead(e) ? e.ext.toFixed(0) + '% ' + e.ext_weeks + 'w before' : ' ') + '}'),   // same height for every head
            rich: {v: {color: evColor(e), fontSize: small ? 11 : 15, fontWeight: 800, align: 'center', lineHeight: small ? 13 : 18, fontFamily: font},
                   d: {color: '#9aa1b2', fontSize: 11, align: 'center', lineHeight: 14, fontFamily: font},
                   p: {color: '#6f7688', fontSize: 10, align: 'center', lineHeight: 13, fontFamily: font}}}
  }));
  const tDots = done.map(e => ({coord: [e.x, e.t], symbol: 'circle', symbolSize: 8,
                                itemStyle: {color: evColor(e), borderColor: '#0a0a0f', borderWidth: 1.5}, label: {show: false}}));
  const priceMarks = events.map(e => ({
    coord: [e.x, e.price], symbol: 'triangle', symbolSize: 10, symbolRotate: e.kind === 'low' ? 0 : 180,
    symbolOffset: [0, e.kind === 'low' ? 8 : -8],
    itemStyle: e.provisional ? {color: 'rgba(0,0,0,0)', borderColor: LOW, borderWidth: 1.5} : {color: evColor(e)},
    label: {show: true, position: e.kind === 'low' ? 'bottom' : 'top', distance: 3, fontFamily: font,
            align: e.provisional ? 'right' : 'center', offset: [e.provisional ? 8 : 0, 0],
            color: evColor(e), fontSize: small ? 10 : 12, fontWeight: 700,
            formatter: (e.provisional ? 'low so far ' : '') + usd(e.price)}
  }));
  const endBadge = {coord: [last, st.t], symbol: 'circle', symbolSize: 10,
                    itemStyle: {color: '#2b3245', borderColor: '#fff', borderWidth: 1.5},
                    label: {show: true, formatter: st.t.toFixed(0) + '%', position: 'right', distance: 6,
                            color: st.zone_kind === 'ok' ? '#0a0a0f' : '#fff',
                            backgroundColor: zoneColor[st.zone_kind], borderRadius: 9, padding: [6, 9],
                            fontSize: small ? 13 : 17, fontWeight: 800}};
  // BUY OK and NO ADD written on the left axis, inside their bands
  const okAt = 86, noAt = 37.5;
  const yTicks = [0, 25, noAt, IDEA.loose, IDEA.tight, okAt, 100];
  const axisName = {color: '#7d8597', fontSize: 11, fontFamily: font};

  // evidence box, bottom right of the BTC panel, where BTC runs high: what buying in each zone has led to
  const box = [];
  if (ev && !narrow) {
    const cell = v => '{' + (v == null ? 'c' : v >= 0 ? 'cp' : 'cn') + '|' + pct(v) + '}';
    const row = (key, label, k) => '{' + key + '|■}{l|' + label + '}' + cell(ev.rows[k].h13) + cell(ev.rows[k].h26) + cell(ev.rows[k].h52)
      + '{s|' + (ev.rows[k].share * 100).toFixed(0) + '% of wks}';
    const text = [
      '{t|Bought when tightness was …   BTC after (avg log, ' + ev.from + '–now)}',
      '{ko| }{l| }{ch|13w}{ch|26w}{ch|52w}',
      row('ko', '≥ 50  buy ok', 'ok'),
      row('kn', '< 50  no add', 'noadd'),
      row('kw', '< 50 + trend break', 'worst'),
      '{f|Pausing a weekly DCA in red, buying all once it clears:}',
      '{fb|' + pct(ev.dca_gain) + ' more BTC}{f| — random pauses reach ' + pct(ev.dca_null_q95) + '}',
      '{f|→ in red: no extra size, no leverage; not a bottom-timing tool}'].join('\n');
    const base = {fontFamily: font, fontSize: 11, lineHeight: 16, fill: '#c8ccd6'};
    box.push({type: 'text', right: 96, bottom: 76, z: 10, silent: true,
              style: Object.assign({text: text, backgroundColor: 'rgba(10,10,15,0.88)', borderColor: '#2a3040', borderWidth: 1,
                                    borderRadius: 6, padding: [8, 10],
                                    rich: {t: Object.assign({}, base, {fill: '#9aa1b2', fontWeight: 700}),
                                           l: Object.assign({}, base, {width: 128}),
                                           ch: Object.assign({}, base, {width: 46, align: 'right', fill: '#7d8597'}),
                                           c: Object.assign({}, base, {width: 46, align: 'right'}),
                                           cp: Object.assign({}, base, {width: 46, align: 'right', fill: '#e8f5e9', fontWeight: 700}),
                                           cn: Object.assign({}, base, {width: 46, align: 'right', fill: '#ff8a80', fontWeight: 700}),
                                           s: Object.assign({}, base, {width: 74, align: 'right', fill: '#6f7688', fontSize: 10}),
                                           ko: Object.assign({}, base, {fill: OK, width: 14}),
                                           kn: Object.assign({}, base, {fill: NOADD, width: 14}),
                                           kw: Object.assign({}, base, {fill: WORST, width: 14}),
                                           f: Object.assign({}, base, {fill: '#9aa1b2'}),
                                           fb: Object.assign({}, base, {fill: '#fff', fontWeight: 700})}}, base)});
  }

  ideaChart.setOption({
    backgroundColor: 'transparent',
    animation: false,
    axisPointer: {link: [{xAxisIndex: 'all'}]},
    graphic: box,
    tooltip: {
      trigger: 'axis', axisPointer: {type: 'line', lineStyle: {color: '#555'}},
      backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: params => {
        const i = params[0].dataIndex, t = IDEA.t[i], z = zoneAt(i);
        let out = 'week to ' + IDEA.weeks[i];
        if (t != null) out += '<br>Tightness <b style="color:' + zoneColor[z] + '">' + t.toFixed(0) + '%</b> '
          + '<span style="color:' + zoneColor[z] + '">' + zoneName[z] + '</span>';
        const parts = [];
        if (IDEA.real2y[i] != null) parts.push('Real 2y ' + IDEA.real2y[i].toFixed(2) + '%');
        if (IDEA.dxy[i] != null) parts.push('DXY ' + IDEA.dxy[i].toFixed(1));
        if (IDEA.hy[i] != null) parts.push('HY OAS ' + IDEA.hy[i].toFixed(2) + '%');
        if (parts.length) out += '<br>' + parts.join(' &middot; ');
        if (IDEA.btc[i] != null) out += '<br>BTC ' + usd(IDEA.btc[i]) + (IDEA.below[i] ? ' (under its 20w avg)' : '');
        (evAt[IDEA.weeks[i]] || []).forEach(e => {
          out += '<br><span style="color:' + evColor(e) + '">' + (e.kind === 'low' ? '&#9650;' : '&#9660;') + ' BTC '
            + (e.provisional ? 'low so far' : e.kind) + ' ' + usd(e.price) + ' on ' + e.date + '</span>';
          if (lead(e))
            out += '<br>tightness ' + (e.kind === 'low' ? 'peaked' : 'bottomed') + ' at ' + e.ext.toFixed(0) + '% '
              + e.ext_weeks + 'w before';
        });
        return out;
      }
    },
    grid: [{left: 60, right: 84, top: small ? 30 : 64, height: '49%'},
           {left: 60, right: 84, top: '62%', bottom: 64}],
    xAxis: [
      {type: 'category', data: IDEA.weeks, gridIndex: 0, boundaryGap: false,
       axisLabel: {show: false}, axisTick: {show: false}, axisLine: {lineStyle: {color: '#3a4152'}}},
      {type: 'category', data: IDEA.weeks, gridIndex: 1, boundaryGap: false,
       axisLabel: {color: '#888', formatter: v => v.slice(0, 7)}, axisLine: {lineStyle: {color: '#8a93a6'}}}
    ],
    yAxis: [
      {type: 'value', gridIndex: 0, min: 0, max: 100, position: 'left',
       name: small ? '' : 'tightness %', nameLocation: 'end', nameGap: 12, nameTextStyle: axisName,
       axisTick: {show: false}, axisLine: {show: false},
       axisLabel: {color: '#888', fontSize: 12, customValues: yTicks,
                   formatter: v => v === okAt ? '{o|BUY OK}' : v === noAt ? '{x|NO ADD}' : String(v),
                   rich: {o: {color: OK, fontSize: 11, fontWeight: 800, fontFamily: font},
                          x: {color: NOADD, fontSize: 11, fontWeight: 800, fontFamily: font}}},
       splitLine: {show: false}},
      {type: 'log', gridIndex: 1, position: 'right', min: v => v.min * 0.3, max: v => v.max * 1.9,
       name: 'BTC, log', nameLocation: 'end', nameGap: 8, nameTextStyle: axisName,
       axisTick: {show: false},
       axisLabel: {color: '#7d8597', customValues: [100, 1e3, 1e4, 1e5, 1e6],
                   formatter: v => v >= 1e6 ? '$1M' : v >= 1e3 ? '$' + v / 1e3 + 'K' : '$' + v},
       axisLine: {show: false}, splitLine: {show: false}}
    ],
    dataZoom: [
      Object.assign({type: 'inside', xAxisIndex: [0, 1]}, shown),
      Object.assign({type: 'slider', xAxisIndex: [0, 1], bottom: 12, height: 22, borderColor: '#333',
                     textStyle: {color: '#888'}, fillerColor: 'rgba(74,158,255,0.12)'}, shown)
    ],
    series: [
      {name: 'Tightness', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: IDEA.t, showSymbol: false, z: 3,
       lineStyle: {color: '#fff', width: 2.2}, itemStyle: {color: '#fff'},
       markArea: {silent: true, label: {show: false}, data: [
         [{yAxis: IDEA.loose, itemStyle: {color: 'rgba(0,230,118,0.055)'}}, {yAxis: 100}],
         [{yAxis: 0, itemStyle: {color: 'rgba(255,82,82,0.085)'}}, {yAxis: IDEA.loose}]]},
       markLine: {silent: true, symbol: 'none', label: {show: false}, data: [
         {yAxis: IDEA.loose, lineStyle: {color: NOADD, type: [6, 5], width: 1.6}},
         {yAxis: IDEA.tight, lineStyle: {color: '#5d6475', type: 'dotted', width: 1.2}},
         {yAxis: 100, lineStyle: {color: '#3a4152', type: 'dotted', width: 1}},
         {yAxis: 25, lineStyle: {color: '#3a4152', type: 'dotted', width: 1}}].concat(done.map(vline))},
       markPoint: {silent: true, data: heads.concat(tDots, [endBadge])}},
      {name: 'BTC', type: 'line', xAxisIndex: 1, yAxisIndex: 1, data: IDEA.btc, showSymbol: false, z: 2,
       lineStyle: {color: '#f7931a', width: 1.5}, itemStyle: {color: '#f7931a'},
       markArea: {silent: true, label: {show: false},
                  data: shade('noadd', 'rgba(255,82,82,0.10)').concat(shade('worst', 'rgba(255,23,68,0.24)'))},
       markLine: {silent: true, symbol: 'none', label: {show: false}, data: done.map(vline)},
       markPoint: {silent: true, data: priceMarks}}
    ]
  }, true);
}
function renderHalvingIdea(IDEA) {
  const st = IDEA.status;
  const usd = v => v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M'
    : v >= 1e3 ? '$' + (v / 1e3).toFixed(v >= 1e5 ? 0 : 1) + 'K'
    : '$' + (+v).toFixed(v >= 10 ? 0 : 2);
  const phaseColor = {red: '#ff5252', orange: '#ffb74d', green: '#00e676', blue: '#4a9eff'};
  const phaseFill = {red: 'rgba(255,82,82,0.10)', orange: 'rgba(255,152,0,0.10)',
                     green: 'rgba(0,200,83,0.10)', blue: 'rgba(74,158,255,0.10)'};
  const dotColor = {green: '#4caf50', yellow: '#fbc02d', purple: '#ab47bc', blue: '#2979ff', red: '#ec407a', orange: '#f57c00'};
  const dotPale = {green: '#b9e3bb', yellow: '#f5e6a8', purple: '#dcc0e8', blue: '#bccdfb', red: '#f8c1ca', orange: '#fbd3a8'};

  const windowText = {ahead: 'opens in ' + st.window_in + 'd', open: 'open', closed: 'closed'}[st.window_state]
    + (st.window_state === 'ahead' ? '' : ', low ' + usd(st.window_low));
  const fromTop = st.top ? `
    <div class="info-item"><span class="info-label">Cycle top </span><span class="info-value">${usd(st.top)}</span> <span style="color:${st.from_top >= 0 ? '#00c853' : '#ff1744'}">${st.from_top >= 0 ? '+' : ''}${(st.from_top * 100).toFixed(0)}%</span></div>` : '';
  const projTop = st.proj_top ? `
    <div class="info-item"><span class="info-label">Projected top </span><span class="info-value">${st.proj_top}</span></div>` : '';
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${usd(st.price)}</span></div>
    <div class="info-item"><span class="info-label">Phase </span><span class="info-value" style="color:${phaseColor[st.zone_kind]}">${st.zone_label.toUpperCase()}</span><span class="info-label"> day ${st.phase_day}/${st.phase_len}</span></div>
    <div class="info-item"><span class="info-label">Next </span><span class="info-value" style="color:${phaseColor[st.next_kind]}">${st.next_label.toUpperCase()}</span><span class="info-label"> in ${st.next_in}d</span></div>
    <div class="info-item"><span class="info-label">Bottom window </span><span class="info-value">${st.window_label}</span><span class="info-label"> ${windowText}</span></div>${fromTop}${projTop}
    <div class="info-item"><span class="info-label">week of ${st.date}</span></div>`;

  const bandAreas = IDEA.bands.map(b => [{xAxis: b.x0, itemStyle: {color: phaseFill[b.kind]}}, {xAxis: b.x1}]);
  const windowArea = [{xAxis: IDEA.window.x0,
                       itemStyle: {color: 'rgba(0,230,118,0.05)', borderColor: '#00e676', borderWidth: 1, borderType: 'dashed'}},
                      {xAxis: IDEA.window.x1}];
  // dashed verticals where the wave falls through zero: the Nov 28 the cycle tops cluster around
  const topLines = IDEA.anchors.filter(a => a.type === 'down').map(a => (
    {xAxis: a.x, lineStyle: {color: '#8a93a6', type: 'dashed', width: 1}, label: {show: false}}));
  const dotItem = (d, y, offset) => ({
    value: [d.x, y], symbolOffset: [0, offset],
    itemStyle: d.pale ? {color: dotPale[d.color], borderColor: dotColor[d.color], borderWidth: 1.5}
                      : {color: dotColor[d.color], borderColor: 'rgba(0,0,0,0.4)', borderWidth: 0.5}
  });
  const priceDots = IDEA.dots.map(d => Object.assign(
    dotItem(d, d.price, d.float ? (d.side === 'high' ? -11 : 11) : 0),
    d.label ? {label: {show: true, formatter: d.label, position: 'bottom', distance: 5,
                       color: '#9be3bf', fontSize: 11, fontWeight: 700}} : {}));
  const waveDots = IDEA.dots.map(d => dotItem(d, d.wave, 0));
  const anchorLabels = IDEA.anchors.map(a => {
    const turn = a.type === 'peak' || a.type === 'trough';
    return {coord: [a.x, a.y], symbol: 'circle', symbolSize: 1, itemStyle: {color: 'rgba(0,0,0,0)'},
            label: {show: true, formatter: turn ? a.label : a.label.replace(',', ''),
                    position: a.type === 'peak' ? 'top' : 'bottom', distance: turn ? 9 : 7,
                    offset: [a.type === 'down' ? -34 : a.type === 'up' ? 34 : 0, 0],
                    color: turn ? '#e0e0e0' : '#888', fontSize: turn ? 11 : 9, fontWeight: turn ? 700 : 400}};
  });
  const ticks = [];
  for (let e = -1; e <= 6; e++) [1, 2, 5].forEach(m => ticks.push(+(m * Math.pow(10, e)).toPrecision(1)));
  const dotsAt = {};
  IDEA.dots.forEach(d => (dotsAt[d.x] = dotsAt[d.x] || []).push(d));
  const weekIdx = new Map(IDEA.weeks.map((w, i) => [w, i]));
  const firstShown = ideaChart.getWidth() < 700 ? Math.max(0, IDEA.weeks.findIndex(w => w >= '2021-11-01')) : 0;
  const shown = {startValue: firstShown, endValue: IDEA.weeks.length - 1};

  ideaChart.setOption({
    backgroundColor: 'transparent',
    animation: false,
    axisPointer: {link: [{xAxisIndex: 'all'}]},
    tooltip: {
      trigger: 'axis', axisPointer: {type: 'cross'},
      backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: params => {
        const w = params[0].axisValue, c = IDEA.candles[weekIdx.get(w)];
        let out = 'week of ' + w;
        if (c && c[0] !== '-') out += '<br>O ' + usd(c[0]) + '  H ' + usd(c[3]) + '  L ' + usd(c[2]) + '  C ' + usd(c[1]);
        const b = IDEA.bands.slice().reverse().find(x => w >= x.x0);
        if (b) out += '<br><span style="color:' + phaseColor[b.kind] + '">&#9632;</span> ' + b.name;
        (dotsAt[w] || []).forEach(d => {
          out += '<br><span style="color:' + dotColor[d.color] + '">&#9679;</span> ' + d.desc
            + (d.float ? ' ' + usd(d.price) : '');
        });
        return out;
      }
    },
    grid: [
      {left: 16, right: 84, top: 14, height: '60%'},
      {left: 16, right: 84, top: '68%', bottom: 64}
    ],
    xAxis: [
      {type: 'category', data: IDEA.weeks, gridIndex: 0, boundaryGap: true, axisLabel: {show: false},
       axisTick: {show: false}, axisLine: {lineStyle: {color: '#333'}}},
      {type: 'category', data: IDEA.weeks, gridIndex: 1, boundaryGap: true,
       axisLabel: {color: '#888', formatter: v => v.slice(0, 7)}, axisLine: {lineStyle: {color: '#333'}}}
    ],
    yAxis: [
      {type: 'log', gridIndex: 0, position: 'right',   // the range follows the zoomed window
       min: v => v.min > 0 ? v.min * 0.5 : 0.1, max: v => v.max > 0 ? v.max * 2 : 1e6,
       axisTick: {customValues: ticks},
       axisLabel: {color: '#888', customValues: ticks, hideOverlap: true,
                   formatter: v => '$' + (v >= 1e6 ? v / 1e6 + 'M' : v >= 1e3 ? v / 1e3 + 'K' : v)},
       axisPointer: {label: {formatter: p => usd(p.value)}},
       splitLine: {lineStyle: {color: '#1a1a2e'}}},
      {type: 'value', gridIndex: 1, min: -1.75, max: 1.75, show: false, axisPointer: {label: {show: false}}}
    ],
    dataZoom: [
      Object.assign({type: 'inside', xAxisIndex: [0, 1]}, shown),
      Object.assign({type: 'slider', xAxisIndex: [0, 1], bottom: 12, height: 22, borderColor: '#333',
                     textStyle: {color: '#888'}, fillerColor: 'rgba(74,158,255,0.12)'}, shown)
    ],
    series: [
      {name: 'BTC weekly', type: 'candlestick', xAxisIndex: 0, yAxisIndex: 0, data: IDEA.candles,
       itemStyle: {color: '#26a69a', color0: '#ef5350', borderColor: '#26a69a', borderColor0: '#ef5350'},
       markArea: {silent: true, label: {show: false}, data: bandAreas.concat([windowArea])},
       markLine: {silent: true, symbol: 'none', data: topLines.concat([
         {yAxis: st.price, lineStyle: {color: '#4a9eff', type: 'dotted'},
          label: {formatter: usd(st.price), color: '#4a9eff', position: 'end',
                  backgroundColor: '#0a0a0f', padding: [3, 2]}}])}},
      {name: 'Cycle dots', type: 'scatter', xAxisIndex: 0, yAxisIndex: 0, data: priceDots, symbolSize: 11, z: 5},
      {name: 'Cycle wave', type: 'line', xAxisIndex: 1, yAxisIndex: 1, data: IDEA.wave, showSymbol: false,
       lineStyle: {color: '#26a69a', width: 1.6},
       markArea: {silent: true, label: {show: false}, data: bandAreas},
       markLine: {silent: true, symbol: 'none', data: topLines.concat([
         {yAxis: 0, lineStyle: {color: '#ef5350', type: 'solid', width: 1.5}, label: {show: false}}])},
       markPoint: {silent: true, data: anchorLabels}},
      {name: 'Wave dots', type: 'scatter', xAxisIndex: 1, yAxisIndex: 1, data: waveDots, symbolSize: 11, z: 5}
    ]
  }, true);
}
function renderChannelIdea(IDEA) {
  const st = IDEA.status;
  const usd = v => v >= 1e6 ? '$' + (v / 1e6).toFixed(2) + 'M' : '$' + (v / 1e3).toFixed(v >= 1e5 ? 0 : 1) + 'K';
  const zoneColor = {break: '#ff5252', floor: '#00e676', lower: '#e0e0e0', upper: '#e0e0e0', top: '#ffb74d', above: '#ff5252'};
  const zc = zoneColor[st.zone_kind] || '#e0e0e0';
  const target = st.target_date ? `
    <div class="info-item"><span class="info-label">By ${st.target_date.slice(0, 7)} </span><span class="info-value">${usd(st.target_turbo)}</span><span class="info-label"> turbo (top) / </span><span class="info-value">${usd(st.target_muted)}</span><span class="info-label"> muted (mid)</span></div>` : '';
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${usd(st.price)}</span></div>
    <div class="info-item"><span class="info-label">Channel position </span><span class="info-value" style="color:${zc}">${(st.pos * 100).toFixed(0)}% &middot; ${st.zone_label.toUpperCase()}</span></div>
    <div class="info-item"><span class="info-label">Floor </span><span class="info-value">${usd(st.floor)}</span> <span style="color:${st.vs_floor >= 0 ? '#00c853' : '#ff1744'}">${st.vs_floor >= 0 ? '+' : ''}${(st.vs_floor * 100).toFixed(0)}%</span></div>
    <div class="info-item"><span class="info-label">Mid </span><span class="info-value">${usd(st.mid)}</span></div>
    <div class="info-item"><span class="info-label">Top </span><span class="info-value">${usd(st.top)}</span></div>${target}
    <div class="info-item"><span class="info-label">week of ${st.date}</span></div>`;

  const toTop = Math.exp(IDEA.width), toMid = Math.exp(IDEA.width / 2), band = Math.exp(IDEA.band);
  const scaled = k => IDEA.floor.map(v => v == null ? null : +(v * k).toFixed(1));
  const mid = scaled(toMid), top = scaled(toTop);
  const look = {
    turbo: {fill: 'rgba(255,183,77,0.13)', border: 'rgba(255,183,77,0.45)', text: '#ffcc80', type: 'solid'},
    muted: {fill: 'rgba(149,152,161,0.15)', border: 'rgba(149,152,161,0.45)', text: '#b8bcc8', type: 'solid'},
    projection: {fill: 'rgba(255,183,77,0.06)', border: 'rgba(255,183,77,0.75)', text: '#ffcc80', type: 'dashed'}
  };
  const areas = IDEA.cycles.map(c => {
    const s = look[c.kind] || look.muted;
    return [{name: c.name, xAxis: c.x0, yAxis: c.lo,
             itemStyle: {color: s.fill, borderColor: s.border, borderWidth: 1, borderType: s.type},
             label: {position: 'top', color: s.text, fontWeight: 700, fontSize: 13}},
            {xAxis: c.x1, yAxis: c.hi}];
  });
  const ticks = [2000, 5000, 10000, 20000, 50000, 100000, 200000, 500000, 1000000];
  // shaded bands: an invisible base line plus a stacked slice that carries the fill
  const base = {type: 'line', showSymbol: false, silent: true, lineStyle: {opacity: 0}};
  const slice = Object.assign({areaStyle: {color: 'rgba(239,83,80,0.24)'}}, base);
  const edge = {type: 'line', showSymbol: false, silent: true, lineStyle: {color: '#d8d8e0', width: 1.2, type: 'dashed'}};

  ideaChart.setOption({
    backgroundColor: 'transparent',
    animation: false,
    tooltip: {
      trigger: 'axis', axisPointer: {type: 'cross'},
      backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: params => {
        const i = params[0].dataIndex, c = IDEA.candles[i], f = IDEA.floor[i];
        const bar = c && c[0] !== '-';
        let out = 'week of ' + params[0].axisValue;
        if (bar) out += '<br>O ' + usd(c[0]) + '  H ' + usd(c[3]) + '  L ' + usd(c[2]) + '  C ' + usd(c[1]);
        if (f != null) out += '<br>Floor ' + usd(f) + '  Mid ' + usd(mid[i]) + '  Top ' + usd(top[i]);
        if (bar && f != null) out += '<br>Channel position ' + (Math.log(c[1] / f) / IDEA.width * 100).toFixed(0) + '%';
        return out;
      }
    },
    grid: [{left: 16, right: 84, top: 30, bottom: 64}],
    xAxis: [{type: 'category', data: IDEA.weeks, boundaryGap: true,
             axisLabel: {color: '#888', formatter: v => v.slice(0, 7)}, axisLine: {lineStyle: {color: '#333'}}}],
    yAxis: [{type: 'log', min: 1500, max: 1300000, position: 'right',
             axisTick: {customValues: ticks}, axisLabel: {color: '#888', formatter: v => fmt(v), customValues: ticks},
             splitLine: {lineStyle: {color: '#1a1a2e'}}}],
    dataZoom: [
      {type: 'inside', xAxisIndex: [0]},
      {type: 'slider', xAxisIndex: [0], bottom: 12, height: 22, borderColor: '#333',
       textStyle: {color: '#888'}, fillerColor: 'rgba(74,158,255,0.12)'}
    ],
    series: [
      Object.assign({name: 'floor band base', stack: 'floorBand', data: IDEA.floor}, base),
      Object.assign({name: 'floor band', stack: 'floorBand', data: scaled(band - 1)}, slice),
      Object.assign({name: 'top band base', stack: 'topBand', data: scaled(toTop / band)}, base),
      Object.assign({name: 'top band', stack: 'topBand', data: scaled(toTop - toTop / band)}, slice),
      Object.assign({name: 'Channel floor', data: IDEA.floor}, edge),
      Object.assign({name: 'Channel top', data: top}, edge),
      {name: 'Channel mid', type: 'line', data: mid, showSymbol: false, silent: true,
       lineStyle: {color: '#ef5350', width: 1, type: 'dashed'}},
      {name: 'BTC weekly', type: 'candlestick', data: IDEA.candles,
       itemStyle: {color: '#26a69a', color0: '#ef5350', borderColor: '#26a69a', borderColor0: '#ef5350'},
       markArea: {silent: true, data: areas},
       markLine: {silent: true, symbol: 'none', lineStyle: {color: '#4a9eff', type: 'dotted'},
                  label: {formatter: usd(st.price), color: '#4a9eff', position: 'end'}, data: [{yAxis: st.price}]}}
    ]
  }, true);
}
function renderPlanIdea(IDEA) {
  const st = IDEA.status;
  const kindColor = {buy: '#00e676', hold: '#ffb74d', sell: '#ff5252', out: '#9598a1'};
  const zc = kindColor[st.zone_kind] || '#9598a1';
  const range = st.zone_lo ? ' (' + fmt(st.zone_lo) + ' – ' + fmt(st.zone_hi) + ')' : '';
  const rsiColor = st.rsi >= 60 ? '#ff5252' : (st.rsi <= 40 ? '#00e676' : '#e0e0e0');
  const maColor = st.vs_ma200 >= 0 ? '#00c853' : '#ff1744';
  document.getElementById('idea-status').innerHTML = `
    <div class="info-item"><span class="info-label">Idea </span><span class="info-value">${IDEA.title}</span></div>
    <div class="info-item"><span class="info-label">BTC </span><span class="info-value">${fmt(st.price)}</span></div>
    <div class="info-item"><span class="info-label">Zone </span><span class="info-value" style="color:${zc}">${st.zone_label.toUpperCase()}${range}</span></div>
    <div class="info-item"><span class="info-label">Weekly RSI </span><span class="info-value" style="color:${rsiColor}">${st.rsi.toFixed(1)}</span></div>
    <div class="info-item"><span class="info-label">200W MA </span><span class="info-value">${fmt(st.ma200)}</span> <span style="color:${maColor}">${st.vs_ma200 >= 0 ? '+' : ''}${(st.vs_ma200 * 100).toFixed(0)}%</span></div>
    <div class="info-item"><span class="info-label">week of ${st.date}</span></div>`;

  const fill = {buy: 'rgba(0,200,83,0.16)', hold: 'rgba(255,183,77,0.13)', sell: 'rgba(255,82,82,0.16)'};
  const fillOld = {buy: 'rgba(0,200,83,0.09)', hold: 'rgba(255,183,77,0.07)', sell: 'rgba(255,82,82,0.09)'};
  const areas = [];
  IDEA.plans.forEach(p => {
    const lo = p.zones[0].lo, hi = p.zones[p.zones.length - 1].hi;
    areas.push([{name: p.name, xAxis: p.x0, yAxis: lo,
                 itemStyle: {color: 'rgba(0,0,0,0)', borderColor: p.active ? '#8a93a6' : '#4a5060', borderWidth: 1},
                 label: {position: 'top', color: p.active ? '#fff' : '#9598a1', fontWeight: 700, fontSize: 13}},
                {xAxis: p.x1, yAxis: hi}]);
    p.zones.forEach(z => {
      areas.push([{name: z.label, xAxis: p.x0, yAxis: z.lo,
                   itemStyle: {color: (p.active ? fill : fillOld)[z.kind]},
                   label: {position: p.active ? 'insideRight' : 'insideLeft', color: p.active ? '#e0e0e0' : '#9598a1', fontWeight: 600, fontSize: 12}},
                  {xAxis: p.x1, yAxis: z.hi}]);
    });
  });
  IDEA.boxes.forEach(b => {
    areas.push([{name: b.label, xAxis: b.x0, yAxis: b.lo,
                 itemStyle: {color: 'rgba(0,200,83,0.08)', borderColor: '#2ebd85', borderWidth: 1, borderType: 'dashed'},
                 label: {position: 'insideTopRight', color: '#9be3bf', fontSize: 11}},
                {xAxis: b.x1, yAxis: b.hi}]);
  });
  const notes = IDEA.notes.map(n => ({
    coord: [n.x, n.price], symbol: 'circle', symbolSize: 7, itemStyle: {color: '#ff8a80'},
    label: {show: true, formatter: n.text, position: n.pos, distance: 14, color: '#fff', fontWeight: 700, fontSize: 11,
            backgroundColor: 'rgba(183,80,80,0.85)', padding: [5, 8], borderRadius: 5}
  }));
  const priceTicks = [10000, 15000, 20000, 30000, 50000, 70000, 100000, 150000, 200000, 300000];

  ideaChart.setOption({
    backgroundColor: 'transparent',
    animation: false,
    axisPointer: {link: [{xAxisIndex: 'all'}]},
    tooltip: {
      trigger: 'axis', axisPointer: {type: 'cross'},
      backgroundColor: '#141420', borderColor: '#333', textStyle: {color: '#e0e0e0', fontSize: 12},
      formatter: params => {
        let out = 'week of ' + params[0].axisValue;
        params.forEach(p => {
          if (p.seriesName === 'BTC weekly' && Array.isArray(p.data) && p.data[1] !== '-') {
            out += '<br>O ' + fmt(p.data[1]) + '  H ' + fmt(p.data[4]) + '  L ' + fmt(p.data[3]) + '  C ' + fmt(p.data[2]);
          } else if (p.seriesName === '200W MA' && p.data != null) {
            out += '<br>200W MA ' + fmt(p.data);
          } else if (p.seriesName === 'Weekly RSI' && p.data != null) {
            out += '<br>RSI ' + p.data.toFixed(1);
          }
        });
        return out;
      }
    },
    grid: [
      {left: 16, right: 84, top: 12, height: '17%'},
      {left: 16, right: 84, top: '26%', bottom: 64}
    ],
    xAxis: [
      {type: 'category', data: IDEA.weeks, gridIndex: 0, boundaryGap: true, axisLabel: {show: false},
       axisTick: {show: false}, axisLine: {lineStyle: {color: '#333'}}},
      {type: 'category', data: IDEA.weeks, gridIndex: 1, boundaryGap: true,
       axisLabel: {color: '#888', formatter: v => v.slice(0, 7)}, axisLine: {lineStyle: {color: '#333'}}}
    ],
    yAxis: [
      {type: 'value', gridIndex: 0, min: 20, max: 100, interval: 20, position: 'right',
       axisLabel: {color: '#888'}, splitLine: {lineStyle: {color: '#1a1a2e'}}},
      {type: 'log', gridIndex: 1, min: 10000, max: 300000, position: 'right',
       axisLabel: {color: '#888', formatter: v => fmt(v)}, splitLine: {lineStyle: {color: '#1a1a2e'}}}
    ],
    dataZoom: [
      {type: 'inside', xAxisIndex: [0, 1]},
      {type: 'slider', xAxisIndex: [0, 1], bottom: 12, height: 22, borderColor: '#333',
       textStyle: {color: '#888'}, fillerColor: 'rgba(74,158,255,0.12)'}
    ],
    series: [
      {name: 'Weekly RSI', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: IDEA.rsi, showSymbol: false,
       lineStyle: {color: '#e0e0e0', width: 1.4},
       markLine: {silent: true, symbol: 'none', label: {show: false},
                  lineStyle: {color: '#666', type: 'dashed'}, data: [{yAxis: 50}]},
       markArea: {silent: true, itemStyle: {color: 'rgba(255,255,255,0.05)'}, data: [[{yAxis: 40}, {yAxis: 60}]]}},
      {name: 'BTC weekly', type: 'candlestick', xAxisIndex: 1, yAxisIndex: 1, data: IDEA.candles,
       itemStyle: {color: '#26a69a', color0: '#ef5350', borderColor: '#26a69a', borderColor0: '#ef5350'},
       markArea: {silent: true, data: areas},
       markPoint: {silent: true, data: notes},
       markLine: {silent: true, symbol: 'none', lineStyle: {color: '#4a9eff', type: 'dotted'},
                  label: {formatter: fmt(st.price), color: '#4a9eff', position: 'end'}, data: [{yAxis: st.price}]}},
      {name: '200W MA', type: 'line', xAxisIndex: 1, yAxisIndex: 1, data: IDEA.ma200, showSymbol: false,
       lineStyle: {color: '#c8c8c8', width: 1.2, type: 'dashed'}}
    ]
  }, true);
}
window.addEventListener('resize', () => { if (ideaChart && showingIdeas) ideaChart.resize(); });
"""

def to_js_data(series, start):
    """Convert pandas Series to [[timestamp_ms, value], ...] for ECharts."""
    s = series.loc[start:].dropna()
    return [[int(d.timestamp() * 1000), round(float(v), 6)] for d, v in zip(s.index, s.values)]

def build_html(all_results, pl_info=None, ideas=None):
    # BTC power-law cycle section (chart PNG + stats from btc_powerlaw_chart.py)
    if pl_info:
        dev = pl_info['deviation']
        trough = pl_info.get('next_trough') or {}
        top = pl_info.get('next_top') or {}

        # Banana zone: distance from the pure power-law trend (gold line).
        # Banana points up (smile) above trend, down (frown) below.
        banana_html = ''
        if 'trend_deviation' in pl_info:
            tdev = pl_info['trend_deviation']
            rpct = pl_info.get('resid_pct', 50)
            in_banana = pl_info.get('banana_zone', False)
            verdict = 'YES. &#127820;&#127820;&#127820;' if in_banana else 'no...'
            verdict_color = '#ffd34d' if in_banana else '#9598a1'
            banana_rot = 'rotate(0deg)' if tdev >= 0 else 'rotate(180deg)'
            tdev_color = '#00c853' if tdev >= 0 else '#f23645'
            thr = pl_info.get('banana_threshold')
            thr_part = f" &middot; banana zone starts at <span style='color:#ffd34d;font-weight:700;'>${thr:,}</span>" if thr else ""
            banana_html = f"""
  <div style="text-align:center;margin:14px 0 18px;">
    <div style="font-size:16px;color:#ccc;font-weight:600;letter-spacing:0.5px;">Are we in the banana zone yet?</div>
    <div style="font-size:30px;font-weight:800;color:{verdict_color};margin:4px 0 8px;">{verdict}</div>
    <svg width="140" height="92" viewBox="0 0 120 80" style="transform:{banana_rot};overflow:visible;">
      <path d="M12,16 C25,70 95,70 108,16 C85,46 35,46 12,16 Z" fill="#ffd34d" stroke="#b8860b" stroke-width="1.5"/>
      <circle cx="12" cy="16" r="3.2" fill="#6b4f1d"/>
      <circle cx="108" cy="16" r="3.2" fill="#6b4f1d"/>
    </svg>
    <div style="font-size:13px;color:#888;margin-top:6px;">BTC <span style="color:{tdev_color};font-weight:700;">{tdev:+.0%}</span> vs power-law trend{thr_part}</div>
  </div>"""

        # Halving ±500d rule phase line (buy 500d before, sell 500d after a halving)
        halv_html = ''
        hphase = pl_info.get('halving_phase')
        if hphase:
            hcolor = '#2ebd85' if hphase == 'HOLD' else '#f23645'
            nb, ns = pl_info.get('halving_next_buy'), pl_info.get('halving_next_sell')
            nxt = f"next buy {nb}" if hphase == 'CASH' and nb else (f"next sell {ns}" if ns else "")
            nxt_part = f" &middot; <span style='color:#888;'>{nxt}</span>" if nxt else ""
            halv_html = (f"<div style=\"font-size:13px;color:#888;text-align:center;margin-top:8px;\">"
                         f"Halving &plusmn;500d rule: <span style=\"color:{hcolor};font-weight:700;\">{hphase}</span>{nxt_part}</div>")

        cycle_section = f"""{banana_html}
  <img src="btc_powerlaw.png" alt="BTC Power-Law + Cycle" style="width:100%;max-width:1500px;display:block;margin:0 auto;border:1px solid #1a1a2e;border-radius:8px;">{halv_html}
  <div style="font-size:11px;color:#555;margin-top:10px;text-align:center;">refit daily &mdash; context model, not a trade signal &mdash; {pl_info['data_date']}</div>"""
    else:
        cycle_section = ''

    # Prepare data per asset
    assets_data = {}
    for name, r in all_results.items():
        cfg = ASSETS[name]
        start = cfg['display_start']
        p = r['prices']
        latest = p.iloc[-1]
        risk_val = r['risk'].dropna().iloc[-1] if len(r['risk'].dropna()) > 0 else 0
        score_val = r['score'].dropna().iloc[-1] if len(r['score'].dropna()) > 0 else 0

        # Phase blocks
        phase = r['phase'].loc[start:]
        blocks = []
        cur, bs = None, None
        for date, ph in phase.items():
            if ph != cur:
                if cur in ('bull', 'bear') and bs is not None:
                    blocks.append([int(bs.timestamp()*1000), int(date.timestamp()*1000), cur])
                cur, bs = ph, date
        if cur in ('bull', 'bear') and bs is not None:
            blocks.append([int(bs.timestamp()*1000), int(phase.index[-1].timestamp()*1000), cur])

        # Format signals for JS
        start_ts = pd.Timestamp(start)
        buy_signals_price = [[int(s['date'].timestamp()*1000), s['price']] for s in r['signals'] if s['type'] == 'buy' and s['date'] >= start_ts]
        sell_signals_price = [[int(s['date'].timestamp()*1000), s['price']] for s in r['signals'] if s['type'] == 'sell' and s['date'] >= start_ts]
        buy_signals_risk = [[int(s['date'].timestamp()*1000), s['risk']] for s in r['signals'] if s['type'] == 'buy' and s['date'] >= start_ts]
        sell_signals_risk = [[int(s['date'].timestamp()*1000), s['risk']] for s in r['signals'] if s['type'] == 'sell' and s['date'] >= start_ts]

        # MACD histogram
        macd_hist_data = to_js_data(r['macd_hist'], start)
        # Beta drift (convergence)
        beta_drift_data = to_js_data(r['beta_drift'], start)
        cal_date_ts = int(r['cal_date'].timestamp() * 1000) if r['cal_date'] else None

        assets_data[name] = {
            'price': to_js_data(p, start),
            'eqm_001': to_js_data(r['eqm']['001'], start),
            'eqm_50': to_js_data(r['eqm']['50'], start),
            'eqm_999': to_js_data(r['eqm']['999'], start),
            'er_lower': to_js_data(r['er']['lower'], start),
            'er_median': to_js_data(r['er']['median'], start),
            'er_upper': to_js_data(r['er']['upper'], start),
            'score': to_js_data(r['score'], start),
            'risk': to_js_data(r['risk'], start),
            'macd_line': to_js_data(r['macd_line'], start),
            'macd_signal': to_js_data(r['macd_signal'], start),
            'macd_hist': macd_hist_data,
            'beta_drift': beta_drift_data,
            'cal_date': cal_date_ts,
            'phases': blocks,
            'buy_price': buy_signals_price,
            'sell_price': sell_signals_price,
            'buy_risk': buy_signals_risk,
            'sell_risk': sell_signals_risk,
            'info': {
                'price': round(float(latest), 2),
                'er_lower': round(float(r['er']['lower'].iloc[-1]), 2),
                'er_median': round(float(r['er']['median'].iloc[-1]), 2),
                'er_upper': round(float(r['er']['upper'].iloc[-1]), 2),
                'risk': round(float(risk_val), 4),
                'score': round(float(score_val), 4),
                'floor_trend': round(r['floor_trend'], 4),
                'calibrated': r['cal_date'] is not None,
                'current_drift': round(float(r['beta_drift'].iloc[-1]), 6) if len(r['beta_drift'].dropna()) > 0 else 1.0,
                'date': str(p.index[-1].date()),
                'last_signal': r['signals'][-1]['type'] if r['signals'] else None,
                'last_signal_date': str(r['signals'][-1]['date'].date()) if r['signals'] else None,
                'last_signal_price': round(r['signals'][-1]['price'], 2) if r['signals'] else None,
                'total_buys': sum(1 for s in r['signals'] if s['type'] == 'buy'),
                'total_sells': sum(1 for s in r['signals'] if s['type'] == 'sell'),
            }
        }

    html = f"""<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>EQM Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/echarts@5/dist/echarts.min.js"></script>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ background: #0a0a0f; color: #e0e0e0; font-family: 'SF Mono', 'Fira Code', 'Consolas', monospace; }}
  .header {{ display: flex; align-items: center; justify-content: space-between; padding: 16px 24px 8px; }}
  .title {{ font-size: 18px; font-weight: 700; color: #fff; letter-spacing: 1px; }}
  .subtitle {{ font-size: 11px; color: #666; margin-top: 2px; }}
  .controls {{ display: flex; gap: 16px; align-items: center; }}
  .tabs {{ display: flex; gap: 4px; }}
  .tab, .range-btn {{ padding: 8px 20px; border: 1px solid #333; border-radius: 6px; background: #141420;
          color: #888; cursor: pointer; font-size: 13px; font-weight: 600; transition: all 0.2s; }}
  .tab:hover, .range-btn:hover {{ border-color: #555; color: #ccc; }}
  .tab.active {{ background: #1a1a2e; border-color: #4a9eff; color: #4a9eff; }}
  .range-btn.active {{ background: #1a1a2e; border-color: #666; color: #fff; }}
  .range-btns {{ display: flex; gap: 4px; }}
  .info-bar {{ display: flex; gap: 24px; padding: 8px 24px 4px; flex-wrap: wrap; }}
  .info-item {{ font-size: 12px; }}
  .info-label {{ color: #666; }}
  .info-value {{ color: #fff; font-weight: 600; }}
  .info-value.green {{ color: #00c853; }}
  .info-value.red {{ color: #ff1744; }}
  .info-value.orange {{ color: #ff9100; }}
  .info-value.yellow {{ color: #ffd600; }}
  #chart {{ width: 100%; height: calc(100vh - 100px); min-height: 600px; }}
  #idea-chart {{ width: 100%; height: calc(100vh - 195px); min-height: 620px; }}
  #overview {{ display: none; padding: 8px 24px; }}
  #overview table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  #overview th {{ text-align: left; padding: 10px 12px; color: #666; border-bottom: 1px solid #222; font-weight: 600; }}
  #overview td {{ padding: 10px 12px; border-bottom: 1px solid #1a1a2e; }}
  #overview tr {{ cursor: pointer; transition: background 0.15s; }}
  #overview tr:hover {{ background: #141420; }}
  .status-badge {{ padding: 3px 10px; border-radius: 4px; font-weight: 700; font-size: 11px; letter-spacing: 0.5px; }}
  .status-buy {{ background: rgba(0,200,83,0.15); color: #00e676; }}
  .status-sell {{ background: rgba(255,23,68,0.15); color: #ff1744; }}
  .status-hold {{ background: rgba(255,145,0,0.15); color: #ff9100; }}
  .status-nocal {{ background: rgba(136,136,136,0.15); color: #888; }}
  .footer {{ text-align: center; padding: 8px; font-size: 10px; color: #444; }}
</style>
</head>
<body>
<div class="header">
  <div>
    <div class="title">EQM Dashboard</div>
    <div class="subtitle">Empirical Quantile Model — Expectile Regression — NFA, DYOR</div>
  </div>
  <div class="controls">
    <div class="tabs" id="tabs"></div>
    <div class="range-btns" id="range-btns"></div>
    <div style="margin-left:16px;"><a href="http://56.228.14.122:8080/" style="color:#58a6ff;text-decoration:none;font-size:13px;" title="Login required">Trading &rsaquo;</a></div>
  </div>
</div>
<div id="overview"></div>
<div id="cycle" style="display:none; padding: 8px 24px;">{cycle_section}</div>
<div id="ideas" style="display:none;">
  <div class="range-btns" id="idea-nav" style="padding:6px 24px 0;"></div>
  <div class="info-bar" id="idea-status"></div>
  <div id="idea-chart"></div>
  <div id="idea-note" style="font-size:11px;color:#555;text-align:center;padding:2px 24px 6px;"></div>
</div>
<div class="info-bar" id="info-bar"></div>
<div id="chart"></div>
<div class="footer">Data: yfinance + CryptoCompare | Model: Expectile Regression (IRLS) | Updated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}<br>This is not financial advice. Do your own research. Past performance does not guarantee future results.</div>

<script>
const DATA = {json.dumps(assets_data)};
const ASSETS = {json.dumps(list(assets_data.keys()))};
const HAS_CYCLE = {json.dumps(pl_info is not None)};
const IDEAS = {json.dumps([i for i in (ideas or []) if i])};
let currentAsset = ASSETS[0];
const chart = echarts.init(document.getElementById('chart'), null, {{renderer: 'canvas'}});

function fmt(v, dec) {{
  if (v >= 1e6) return '$' + (v/1e6).toFixed(1) + 'M';
  if (v >= 1e3) return '$' + (v/1e3).toFixed(dec > 0 ? 0 : 0) + 'K';
  if (v >= 1) return '$' + v.toFixed(2);
  return '$' + v.toFixed(4);
}}

function riskColor(r) {{
  if (r < 0.3) return '#00c853';
  if (r < 0.5) return '#aeea00';
  if (r < 0.7) return '#ff9100';
  return '#ff1744';
}}

function getStatus(info) {{
  if (!info.calibrated || info.current_drift >= 0.001) return ['NOT CALIBRATED', 'nocal'];
  const r = info.risk;
  const rising = info.floor_trend > 0;
  if (r <= 0.10 && rising) return ['BUY', 'buy'];
  if (r <= 0.10 && !rising) return ['BUY (weak floor)', 'hold'];
  if (r >= 0.90) return ['SELL', 'sell'];
  if (r <= 0.30 && rising) return ['ACCUMULATE', 'buy'];
  if (r >= 0.70) return ['DISTRIBUTE', 'sell'];
  return ['HOLD', 'hold'];
}}

function statusRank(info) {{
  const [, cls] = getStatus(info);
  const order = {{'buy': 0, 'hold': 1, 'sell': 2, 'nocal': 3}};
  return (order[cls] ?? 1) + info.risk;
}}

function buildOverview() {{
  const el = document.getElementById('overview');
  const sorted = [...ASSETS].sort((a, b) => statusRank(DATA[a].info) - statusRank(DATA[b].info));
  let html = '<table><tr><th>Asset</th><th>Price</th><th>Risk</th><th>Floor</th><th>Status</th><th>Signal</th></tr>';
  sorted.forEach(a => {{
    const info = DATA[a].info;
    const rc = riskColor(info.risk);
    const [statusText, statusClass] = getStatus(info);
    const floorColor = info.floor_trend > 0 ? '#00c853' : '#ff1744';
    const signal = info.last_signal ? info.last_signal.toUpperCase() + ' @ ' + fmt(info.last_signal_price) + ' (' + info.last_signal_date + ')' : '—';
    html += `<tr onclick="currentAsset='${{a}}'; showDetail();">
      <td style="font-weight:700;color:#fff">${{a}}</td>
      <td>${{fmt(info.price)}}</td>
      <td style="color:${{rc}}">${{(info.risk*100).toFixed(1)}}%</td>
      <td style="color:${{floorColor}}">${{info.floor_trend >= 0 ? '+' : ''}}${{(info.floor_trend*100).toFixed(0)}}%/yr</td>
      <td><span class="status-badge status-${{statusClass}}">${{statusText}}</span></td>
      <td style="font-size:11px;color:#888">${{signal}}</td>
    </tr>`;
  }});
  html += '</table>';
  el.innerHTML = html;
}}

let showingOverview = true;
let showingCycle = false;
function showOverview() {{
  showingOverview = true;
  showingCycle = false;
  hideIdeas();
  document.getElementById('overview').style.display = 'block';
  document.getElementById('cycle').style.display = 'none';
  document.getElementById('chart').style.display = 'none';
  document.getElementById('info-bar').style.display = 'none';
  document.getElementById('range-btns').style.display = 'none';
  buildTabs();
  buildOverview();
}}
function showDetail() {{
  showingOverview = false;
  showingCycle = false;
  hideIdeas();
  document.getElementById('overview').style.display = 'none';
  document.getElementById('cycle').style.display = 'none';
  document.getElementById('chart').style.display = 'block';
  document.getElementById('info-bar').style.display = 'flex';
  document.getElementById('range-btns').style.display = 'flex';
  buildTabs();
  updateChart();
}}
function showCycle() {{
  showingOverview = false;
  showingCycle = true;
  hideIdeas();
  document.getElementById('overview').style.display = 'none';
  document.getElementById('cycle').style.display = 'block';
  document.getElementById('chart').style.display = 'none';
  document.getElementById('info-bar').style.display = 'none';
  document.getElementById('range-btns').style.display = 'none';
  buildTabs();
}}

function buildTabs() {{
  const el = document.getElementById('tabs');
  el.innerHTML = '';
  // Overview tab
  const ovTab = document.createElement('div');
  ovTab.className = 'tab' + (showingOverview ? ' active' : '');
  ovTab.textContent = 'Overview';
  ovTab.onclick = () => showOverview();
  el.appendChild(ovTab);
  // BTC power-law cycle tab
  if (HAS_CYCLE) {{
    const cyTab = document.createElement('div');
    cyTab.className = 'tab' + (showingCycle ? ' active' : '');
    cyTab.textContent = 'BTC CYCLE';
    cyTab.onclick = () => showCycle();
    el.appendChild(cyTab);
  }}
  // Trading ideas tab
  if (IDEAS.length) {{
    const idTab = document.createElement('div');
    idTab.className = 'tab' + (showingIdeas ? ' active' : '');
    idTab.textContent = 'IDEAS';
    idTab.onclick = () => showIdeas();
    el.appendChild(idTab);
  }}
  // Asset tabs
  ASSETS.forEach(a => {{
    const tab = document.createElement('div');
    tab.className = 'tab' + (!showingOverview && !showingCycle && !showingIdeas && a === currentAsset ? ' active' : '');
    tab.textContent = a;
    tab.onclick = () => {{ currentAsset = a; showDetail(); }};
    el.appendChild(tab);
  }});
}}

function updateInfoBar() {{
  const info = DATA[currentAsset].info;
  const rc = riskColor(info.risk);
  const el = document.getElementById('info-bar');
  el.innerHTML = `
    <div class="info-item"><span class="info-label">Price </span><span class="info-value">${{fmt(info.price)}}</span></div>
    <div class="info-item"><span class="info-label">ER Lower </span><span class="info-value green">${{fmt(info.er_lower)}}</span></div>
    <div class="info-item"><span class="info-label">ER Median </span><span class="info-value orange">${{fmt(info.er_median)}}</span></div>
    <div class="info-item"><span class="info-label">ER Upper </span><span class="info-value red">${{fmt(info.er_upper)}}</span></div>
    <div class="info-item"><span class="info-label">Risk </span><span class="info-value" style="color:${{rc}}">${{(info.risk*100).toFixed(1)}}%</span></div>
    <div class="info-item"><span class="info-label">Score </span><span class="info-value">${{(info.score*100).toFixed(1)}}%</span></div>
    <div class="info-item"><span class="info-label">Upside </span><span class="info-value green">+${{((info.er_upper/info.price - 1)*100).toFixed(0)}}%</span></div>
    <div class="info-item"><span class="info-label">Floor </span><span class="info-value" style="color:${{info.floor_trend > 0 ? '#00c853' : '#ff1744'}}">${{info.floor_trend >= 0 ? '+' : ''}}${{(info.floor_trend*100).toFixed(0)}}%/yr</span></div>
    <div class="info-item"><span class="info-label">Signal </span><span class="info-value" style="color:${{info.last_signal === 'buy' ? '#00e676' : '#ff1744'}}">${{info.last_signal ? info.last_signal.toUpperCase() + ' @ ' + fmt(info.last_signal_price) + ' (' + info.last_signal_date + ')' : '—'}}</span></div>
    <div class="info-item"><span class="info-label">Status </span><span class="status-badge status-${{getStatus(info)[1]}}">${{getStatus(info)[0]}}</span></div>
    <div class="info-item"><span class="info-label">${{info.date}}</span></div>
  `;
}}

function updateChart() {{
  updateInfoBar();
  const d = DATA[currentAsset];

  // Phase markAreas
  const phases = d.phases.map(p => ({{
    itemStyle: {{ color: p[2] === 'bull' ? 'rgba(0,200,83,0.06)' : 'rgba(255,23,68,0.06)' }},
    xAxis: p[0], yAxis: 0
  }})).reduce((acc, p, i, arr) => {{
    if (i % 1 === 0) {{
      const orig = d.phases[i];
      acc.push([
        {{ itemStyle: {{ color: orig[2] === 'bull' ? 'rgba(0,200,83,0.06)' : 'rgba(255,23,68,0.06)' }}, xAxis: orig[0] }},
        {{ xAxis: orig[1] }}
      ]);
    }}
    return acc;
  }}, []);

  // Risk colored segments
  const riskData = d.risk;
  const riskGreen = riskData.map(p => [p[0], p[1] <= 0.3 ? p[1] : null]);
  const riskYellow = riskData.map(p => [p[0], p[1] > 0.3 && p[1] <= 0.5 ? p[1] : null]);
  const riskOrange = riskData.map(p => [p[0], p[1] > 0.5 && p[1] <= 0.7 ? p[1] : null]);
  const riskRed = riskData.map(p => [p[0], p[1] > 0.7 ? p[1] : null]);

  const option = {{
    backgroundColor: '#0a0a0f',
    animation: true,
    animationDuration: 600,
    title: [
      {{ text: 'EQM Price Bands', subtext: 'Empirical quantiles (solid) & expectile regression bands (dashed) on log scale',
         left: 60, top: 4, textStyle: {{ color: '#ccc', fontSize: 13, fontWeight: 600 }},
         subtextStyle: {{ color: '#555', fontSize: 10 }} }},
      {{ text: 'EQM Risk', subtext: 'Position between lower/upper expectile bands (0–100%)',
         left: 60, top: '52%', textStyle: {{ color: '#ccc', fontSize: 12, fontWeight: 600 }},
         subtextStyle: {{ color: '#555', fontSize: 10 }} }},
      {{ text: 'Model Convergence', subtext: 'Coefficient drift — calibrated when < 0.1% for 6 months (green line)',
         left: 60, top: '72%', textStyle: {{ color: '#ccc', fontSize: 12, fontWeight: 600 }},
         subtextStyle: {{ color: '#555', fontSize: 10 }} }},
      {{ text: 'EQM Score', subtext: 'Percentile rank in expanding historical distribution',
         left: 60, top: '88%', textStyle: {{ color: '#ccc', fontSize: 12, fontWeight: 600 }},
         subtextStyle: {{ color: '#555', fontSize: 10 }} }}
    ],
    tooltip: {{
      trigger: 'axis',
      backgroundColor: 'rgba(20,20,32,0.95)',
      borderColor: '#333',
      textStyle: {{ color: '#e0e0e0', fontFamily: 'monospace', fontSize: 11 }},
      axisPointer: {{ type: 'cross', lineStyle: {{ color: '#555' }} }},
      formatter: function(params) {{
        if (!params.length) return '';
        const date = new Date(params[0].value[0]).toISOString().slice(0,10);
        let lines = ['<b>' + date + '</b>'];
        params.forEach(p => {{
          if (p.value[1] !== null && p.value[1] !== undefined) {{
            const v = p.value[1];
            const formatted = p.componentIndex < 7 ? fmt(v) : (v*100).toFixed(1) + '%';
            lines.push(p.marker + ' ' + p.seriesName + ': <b>' + formatted + '</b>');
          }}
        }});
        return lines.join('<br>');
      }}
    }},
    axisPointer: {{ link: [{{ xAxisIndex: 'all' }}] }},
    grid: [
      {{ left: 60, right: 20, top: 50, height: '38%' }},
      {{ left: 60, right: 20, top: '54%', height: '12%' }},
      {{ left: 60, right: 20, top: '74%', height: '10%' }},
      {{ left: 60, right: 20, top: '90%', height: '6%' }}
    ],
    xAxis: [
      {{ type: 'time', gridIndex: 0, axisLabel: {{ show: false }}, axisLine: {{ lineStyle: {{ color: '#333' }} }}, splitLine: {{ show: false }} }},
      {{ type: 'time', gridIndex: 1, axisLabel: {{ show: false }}, axisLine: {{ lineStyle: {{ color: '#333' }} }}, splitLine: {{ show: false }} }},
      {{ type: 'time', gridIndex: 2, axisLabel: {{ show: false }}, axisLine: {{ lineStyle: {{ color: '#333' }} }}, splitLine: {{ show: false }} }},
      {{ type: 'time', gridIndex: 3, axisLine: {{ lineStyle: {{ color: '#333' }} }}, axisLabel: {{ color: '#666', fontSize: 10 }}, splitLine: {{ show: false }} }}
    ],
    yAxis: [
      {{ type: 'log', gridIndex: 0, axisLabel: {{ color: '#888', fontSize: 10, formatter: v => fmt(v) }},
         splitLine: {{ lineStyle: {{ color: '#1a1a2e' }} }}, axisLine: {{ lineStyle: {{ color: '#333' }} }} }},
      {{ type: 'value', gridIndex: 1, min: 0, max: 1, axisLabel: {{ color: '#888', fontSize: 10, formatter: v => (v*100)+'%' }},
         splitLine: {{ lineStyle: {{ color: '#1a1a2e' }} }}, axisLine: {{ lineStyle: {{ color: '#333' }} }} }},
      {{ type: 'log', gridIndex: 2, axisLabel: {{ color: '#888', fontSize: 10, formatter: v => (v*100).toFixed(v>=0.01?0:1)+'%' }},
         splitLine: {{ lineStyle: {{ color: '#1a1a2e' }} }}, axisLine: {{ lineStyle: {{ color: '#333' }} }} }},
      {{ type: 'value', gridIndex: 3, min: 0, max: 1, axisLabel: {{ color: '#888', fontSize: 10, formatter: v => (v*100)+'%' }},
         splitLine: {{ lineStyle: {{ color: '#1a1a2e' }} }}, axisLine: {{ lineStyle: {{ color: '#333' }} }} }}
    ],
    dataZoom: [
      {{ type: 'inside', xAxisIndex: [0,1,2,3], start: 0, end: 100 }},
      {{ type: 'slider', xAxisIndex: [0,1,2,3], bottom: 5, height: 20, borderColor: '#333',
         backgroundColor: '#141420', fillerColor: 'rgba(74,158,255,0.1)',
         handleStyle: {{ color: '#4a9eff' }}, textStyle: {{ color: '#888', fontSize: 10 }} }}
    ],
    series: [
      // Panel 1: Price bands
      {{ name: 'Price', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: d.price,
         lineStyle: {{ color: '#fff', width: 2 }}, symbol: 'none', z: 10,
         markArea: {{ silent: true, data: phases }} }},
      // Empirical quantiles (subtle, thin)
      {{ name: 'EQM 0.1%', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: d.eqm_001,
         lineStyle: {{ color: '#00c853', width: 0.8, opacity: 0.5 }}, symbol: 'none', z: 2 }},
      {{ name: 'EQM 50%', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: d.eqm_50,
         lineStyle: {{ color: '#ff9100', width: 0.8, opacity: 0.5 }}, symbol: 'none', z: 2 }},
      {{ name: 'EQM 99.9%', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: d.eqm_999,
         lineStyle: {{ color: '#ff1744', width: 0.8, opacity: 0.5 }}, symbol: 'none', z: 2 }},
      // ER bands (prominent, with area fill between lower-median and median-upper)
      {{ name: 'ER 0.1%', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: d.er_lower,
         lineStyle: {{ color: '#00c853', width: 1.5, type: 'dashed' }}, symbol: 'none', z: 5,
         areaStyle: {{ color: 'rgba(0,200,83,0.08)' }} }},
      {{ name: 'ER 50%', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: d.er_median,
         lineStyle: {{ color: '#ff9100', width: 1.5, type: 'dashed' }}, symbol: 'none', z: 5,
         areaStyle: {{ color: 'rgba(255,145,0,0.06)' }} }},
      {{ name: 'ER 99.9%', type: 'line', xAxisIndex: 0, yAxisIndex: 0, data: d.er_upper,
         lineStyle: {{ color: '#ff1744', width: 1.5, type: 'dashed' }}, symbol: 'none', z: 5,
         areaStyle: {{ color: {{ type: 'linear', x: 0, y: 0, x2: 0, y2: 1,
           colorStops: [{{ offset: 0, color: 'rgba(255,23,68,0.08)' }}, {{ offset: 1, color: 'rgba(255,23,68,0)' }}] }} }} }},
      // Buy/Sell signals on price chart
      {{ name: 'Buy', type: 'scatter', xAxisIndex: 0, yAxisIndex: 0, data: d.buy_price,
         symbol: 'triangle', symbolSize: 14, z: 20,
         itemStyle: {{ color: '#00e676', borderColor: '#fff', borderWidth: 1 }},
         label: {{ show: true, position: 'bottom', formatter: 'B', fontSize: 10, fontWeight: 700, color: '#00e676' }} }},
      {{ name: 'Sell', type: 'scatter', xAxisIndex: 0, yAxisIndex: 0, data: d.sell_price,
         symbol: 'triangle', symbolSize: 14, symbolRotate: 180, z: 20,
         itemStyle: {{ color: '#ff1744', borderColor: '#fff', borderWidth: 1 }},
         label: {{ show: true, position: 'top', formatter: 'S', fontSize: 10, fontWeight: 700, color: '#ff1744' }} }},
      // Panel 2: Risk (colored) with absolute threshold zones
      {{ name: 'Risk', type: 'line', xAxisIndex: 1, yAxisIndex: 1, data: riskGreen,
         lineStyle: {{ color: '#00c853', width: 1.2 }}, symbol: 'none', connectNulls: false,
         markLine: {{ silent: true, lineStyle: {{ color: '#555', type: 'dashed', width: 1 }},
           data: [{{ yAxis: 0.1, label: {{ show: true, position: 'insideEndTop', formatter: 'BUY 10%', fontSize: 9, color: '#00c853' }} }},
                  {{ yAxis: 0.9, label: {{ show: true, position: 'insideEndTop', formatter: 'SELL 90%', fontSize: 9, color: '#ff1744' }} }}] }},
         markArea: {{ silent: true, data: [
           [{{ yAxis: 0, itemStyle: {{ color: 'rgba(0,200,83,0.08)' }} }}, {{ yAxis: 0.1 }}],
           [{{ yAxis: 0.9, itemStyle: {{ color: 'rgba(255,23,68,0.08)' }} }}, {{ yAxis: 1.0 }}]
         ] }} }},
      {{ name: 'Risk', type: 'line', xAxisIndex: 1, yAxisIndex: 1, data: riskYellow,
         lineStyle: {{ color: '#aeea00', width: 1.2 }}, symbol: 'none', connectNulls: false }},
      {{ name: 'Risk', type: 'line', xAxisIndex: 1, yAxisIndex: 1, data: riskOrange,
         lineStyle: {{ color: '#ff9100', width: 1.2 }}, symbol: 'none', connectNulls: false }},
      {{ name: 'Risk', type: 'line', xAxisIndex: 1, yAxisIndex: 1, data: riskRed,
         lineStyle: {{ color: '#ff1744', width: 1.2 }}, symbol: 'none', connectNulls: false }},
      // Buy/Sell signals on risk chart
      {{ name: 'Buy', type: 'scatter', xAxisIndex: 1, yAxisIndex: 1, data: d.buy_risk,
         symbol: 'triangle', symbolSize: 12, z: 20,
         itemStyle: {{ color: '#00e676', borderColor: '#fff', borderWidth: 1 }} }},
      {{ name: 'Sell', type: 'scatter', xAxisIndex: 1, yAxisIndex: 1, data: d.sell_risk,
         symbol: 'triangle', symbolSize: 12, symbolRotate: 180, z: 20,
         itemStyle: {{ color: '#ff1744', borderColor: '#fff', borderWidth: 1 }} }},
      // Panel 3: Model Convergence (beta drift)
      {{ name: 'Beta Drift', type: 'line', xAxisIndex: 2, yAxisIndex: 2, data: d.beta_drift,
         lineStyle: {{ width: 1.2 }}, symbol: 'none',
         itemStyle: {{ color: function(params) {{ return params.value[1] <= 0.01 ? '#00c853' : '#ff9100'; }} }},
         markLine: {{ silent: true, lineStyle: {{ color: '#00c853', type: 'dashed', width: 1 }},
           data: [{{ yAxis: 0.001, label: {{ show: true, position: 'insideEndTop', formatter: '0.1%', fontSize: 9, color: '#00c853' }} }}] }},
         markPoint: d.cal_date ? {{ data: [{{ coord: [d.cal_date, 0.001], symbol: 'pin', symbolSize: 30,
           itemStyle: {{ color: '#00c853' }}, label: {{ show: true, formatter: 'Calibrated', fontSize: 9, color: '#fff' }} }}] }} : {{}} }},
      // Panel 4: Score
      {{ name: 'Score', type: 'line', xAxisIndex: 3, yAxisIndex: 3, data: d.score,
         lineStyle: {{ color: '#4a9eff', width: 1 }}, symbol: 'none',
         markLine: {{ silent: true, lineStyle: {{ color: '#333' }}, data: [{{ yAxis: 0.5 }}], label: {{ show: false }} }} }}
    ]
  }};
  chart.setOption(option, true);
}}

let currentRange = 'ALL';
const RANGES = ['6M', '1Y', '2Y', '5Y', 'ALL'];

function buildRangeBtns() {{
  const el = document.getElementById('range-btns');
  el.innerHTML = '';
  RANGES.forEach(r => {{
    const btn = document.createElement('div');
    btn.className = 'range-btn' + (r === currentRange ? ' active' : '');
    btn.textContent = r;
    btn.onclick = () => {{ currentRange = r; buildRangeBtns(); applyRange(); }};
    el.appendChild(btn);
  }});
}}

function applyRange() {{
  const d = DATA[currentAsset];
  const lastTs = d.price[d.price.length - 1][0];
  const lastDate = new Date(lastTs);
  let startDate;
  if (currentRange === 'ALL') {{
    chart.dispatchAction({{ type: 'dataZoom', start: 0, end: 100 }});
    return;
  }}
  const months = {{ '6M': 6, '1Y': 12, '2Y': 24, '5Y': 60 }}[currentRange];
  startDate = new Date(lastDate);
  startDate.setMonth(startDate.getMonth() - months);
  const startTs = startDate.getTime();
  const firstTs = d.price[0][0];
  const totalRange = lastTs - firstTs;
  const startPct = Math.max(0, ((startTs - firstTs) / totalRange) * 100);
  chart.dispatchAction({{ type: 'dataZoom', start: startPct, end: 100 }});
}}

{IDEA_JS}
buildRangeBtns();
showOverview();
window.addEventListener('resize', () => chart.resize());
</script>
</body>
</html>"""
    return html

# ─── MAIN ────────────────────────────────────────────────────────────────────

if __name__ == '__main__':
    print("EQM Dashboard Generator")
    print("=" * 50)
    # Regenerate BTC power-law cycle chart; on failure the committed PNG/JSON serve as fallback
    try:
        import subprocess, sys
        subprocess.run([sys.executable, os.path.join(DIR, "btc_powerlaw_chart.py")],
                       check=True, timeout=1800)
    except Exception as e:
        print(f"  power-law chart generation failed ({e}) — using committed fallback")
    all_results = {}
    for name, cfg in ASSETS.items():
        print(f"\n[{name}]")
        df = fetch_prices(name, cfg)
        if len(df) < cfg['min_window'] + 30:
            print(f"  SKIP: not enough data")
            continue
        result = compute_eqm(df, cfg['genesis'], cfg['min_window'], cfg['rolling_window'])
        all_results[name] = result
        p = result['prices'].iloc[-1]
        risk = result['risk'].dropna()
        score = result['score'].dropna()
        print(f"  Price: ${p:,.2f} | ER: ${result['er']['lower'].iloc[-1]:,.0f} / ${result['er']['median'].iloc[-1]:,.0f} / ${result['er']['upper'].iloc[-1]:,.0f}")
        floor = result['floor_trend']
        floor_str = f"Floor: {floor:+.0%}/yr" if floor != 0 else "Floor: n/a"
        if len(risk) > 0: print(f"  Risk: {risk.iloc[-1]:.1%} | Score: {score.iloc[-1]:.1%} | {floor_str}")
        sigs = result['signals']
        if sigs:
            print(f"  Signals: {sum(1 for s in sigs if s['type']=='buy')} buys, {sum(1 for s in sigs if s['type']=='sell')} sells")
            for s in sigs:
                arrow = "BUY " if s['type'] == 'buy' else "SELL"
                print(f"    {arrow}  {s['date'].date()}  ${s['price']:>10,.2f}  Risk: {s['risk']:.1%}")
            print(f"  Last: {sigs[-1]['type'].upper()} @ ${sigs[-1]['price']:,.2f} ({sigs[-1]['date'].date()})")

    print(f"\nBuilding dashboard...")
    pl_info = None
    pl_path = os.path.join(DIR, "btc_powerlaw_info.json")
    if os.path.exists(pl_path):
        with open(pl_path) as f:
            pl_info = json.load(f)
        print(f"  BTC power-law cycle: fair ${pl_info['fair_value']:,} ({pl_info['deviation']:+.0%})")
    ideas = []
    btc_close = all_results['BTC']['prices'] if 'BTC' in all_results else None
    try:
        btc_weekly = fetch_btc_weekly_ohlc(btc_close)
    except Exception as e:
        btc_weekly = None
        print(f"  idea: weekly candles failed ({e})")
    for builder in (build_idea_cycle_plan, build_idea_log_channel, build_idea_halving_cycles, build_idea_bci,
                    build_idea_cycle_lows, build_idea_cycle_years, build_idea_erfm,
                    build_idea_roadmap, build_idea_halving_window):
        try:
            idea = builder(btc_close, wk=btc_weekly)
            if idea:
                ideas.append(idea)
                st = idea['status']
                print(f"  Idea '{idea['title']}': ${st['price']:,.0f} | {st['zone_label']}")
        except Exception as e:
            print(f"  idea build failed ({builder.__name__}: {e}) — idea omitted")
    ideas += _late_ideas(btc_close, btc_weekly, (build_idea_price_vol, build_idea_livermore))   # one line per later idea
    html = build_html(all_results, pl_info, ideas)
    out = os.path.join(DIR, "eqm_dashboard.html")
    with open(out, 'w') as f:
        f.write(html)
    print(f"Saved to {out}")
