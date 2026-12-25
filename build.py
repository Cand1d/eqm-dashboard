"""Builds the board into site/: python build.py [--single FILE] [--out DIR]

Every model is built on its own. If one fails, its last published version is taken over (from the live page, else from
seed/) with its own date, and the page says so. Only if there is no version at all does the build stop."""
import argparse
import base64
import hashlib
import html
import json
import os
import pathlib
import re
import shutil
import sys
import traceback
import warnings

import pandas as pd
import requests

from board import band, belief, clock, conditions, eqm, narratives, path, valuation
from board.common import day, iso, month, off, read_json
from board.sources import COINS, Sources
from board.verdict import verdict

warnings.filterwarnings('ignore', message='.*encountered in matmul')      # false alarm of numpy on Apple chips

ROOT = os.path.dirname(os.path.abspath(__file__))
LIVE = os.environ.get('BOARD_URL', 'https://cand1d.github.io/eqm-dashboard/')
# the charts on the page, in this order, then the smaller views behind buttons
CARDS = [('path', 'Power-law wave and line of cycle lows'), ('p2v', 'Volatility-adjusted price'),
         ('windows', 'Halving clock'), ('conditions', 'Financial conditions'),
         ('ahead', 'What did earlier cycles do from here?'), ('ahead4', 'And over the full four years?'), ('belief', 'Is this time different?'),
         ('band', '100-week band'), ('narratives', 'Narratives')]
MORE = [('floor', 'Realized floor'), ('eqm', 'EQM risk'), ('years', 'Years'), ('rule', 'Holding rule'), ('forecasts', 'Forecast log')]
LATE = {'conditions': 14, 'floor': 4, 'path': 4, 'narratives': 75, 'belief': 120}      # days a model may trail the price before the page says so


SHAPE = {'belief': 'theses'}                                           # a kept version must have this part, or the page could not draw it


def previous(name):
    """Last published version of a model, or the copy committed with the code. A published version in an older
    layout (from before a card was rebuilt) is passed over for the committed copy."""
    try:
        r = requests.get(f'{LIVE}data/{name}.json', timeout=30)
        if r.ok and SHAPE.get(name, 'asof') in r.json():
            return r.json(), 'live page'
    except Exception:
        pass
    p = os.path.join(ROOT, 'seed', f'{name}.json')
    if os.path.exists(p):
        return read_json(p), 'seed'
    return None, None


def models(src):
    """All models by name. A builder that raises is replaced by its previous version."""
    out, kept = {}, {}

    def add(name, fn):
        try:
            out[name] = fn()
            print(f"  {name}: ok, data to {out[name]['asof']}")
        except Exception as e:
            if not isinstance(e, RuntimeError):
                traceback.print_exc()
            old, where = previous(name)
            if old is None:
                raise SystemExit(f'{name} failed and there is no earlier version: {e}')
            out[name] = old
            kept[name] = str(e)
            print(f"  {name}: FAILED ({e}); kept the version of {old['asof']} from the {where}")

    c = None
    try:
        c = clock.Clock(src.price('BTC'), src.heights())
    except Exception as e:
        print(f'  clock: {e}')

    def ck():
        if c is None:
            raise RuntimeError('no BTC price or block heights')
        return c
    turns = c.turns() if c else [('low', pd.Timestamp(d)) for d, _, _ in clock.LOWS]
    lows = [d for k, d in turns if k == 'low']
    add('trend', lambda: {'asof': iso(src.price('BTC').index[-1]), **conditions.trend(src.price('BTC')), **since_high(src.price('BTC'))})
    add('p2v', lambda: valuation.p2v(src, turns))
    add('floor', lambda: valuation.floor(src, lows))
    add('band', lambda: band.band(src, lows))
    add('path', lambda: path.path_model(src, ck()))
    add('forecasts', lambda: path.forecast_log(ck()))
    add('windows', lambda: clock.windows_model(ck()))
    add('ahead', lambda: clock.ahead_model(ck()))
    add('ahead4', lambda: clock.ahead4_model(ck()))
    add('years', lambda: clock.years_model(ck()))
    add('rule', lambda: clock.rule_model(ck()))
    add('conditions', lambda: conditions.conditions_model(src, turns))
    add('narratives', lambda: narratives.narratives_model(c))
    add('belief', lambda: belief.belief_model())
    for coin in COINS:
        add(f'eqm-{coin.lower()}', lambda: eqm.build(coin, src))
    return out, kept


def band_status(b):
    """How deep and for how long, against the earlier bear markets: the count of days is what this view is for."""
    s = f"{off(b['vs_avg'])} the 100-week average"
    if b.get('days_above'):
        s += f", day {b['days_above']} more than 100% above"
    if b['days']:
        s += f", day {b['days']} more than 20% below" + (f"; earlier bear markets {', '.join(str(n) for n in b['past'][:-1])} and {b['past'][-1]} days" if len(b['past']) > 1 else '')
    return s


def since_high(px):
    hi = px.idxmax()
    after = px.loc[hi:]
    return {'price': float(px.iloc[-1]), 'high': float(px.max()), 'high_date': iso(hi), 'low': float(after.min()), 'low_date': iso(after.idxmin())}


def summary(m, kept):
    t, w, p, cond, v = (m[k] for k in ('trend', 'windows', 'path', 'conditions', 'p2v'))
    now = t['asof']
    ver = verdict(v['state']['pct'], t['up'], t['line'], t['price'], t['high'], t['high_date'], t['low'], t['low_date'], now)
    op = next((k for k in ('low', 'top') if w['state'][k][0] <= now <= w['state'][k][1]), None)
    nx = op or min(('low', 'top'), key=lambda k: w['state'][k][0])
    r, x, ps = v['state']['pct'], cond['state']['t'], p['state']
    cheap = 'Very cheap' if r < 5 else 'Cheap' if r < 25 else 'Very expensive' if r >= 99 else 'Expensive' if r >= 75 else 'Middling'
    near = lambda v, name: f'at the {name}' if abs(v) < 0.005 else f'{off(v)} the {name}'
    status = {'path': f"{near(ps['vs_wave'], 'wave')}, {near(ps['vs_line'], 'low line')}",
              'p2v': f'{cheap}, {r:.1f} of 100',
              'ahead': clock.ahead_status(m['ahead']['state']), 'ahead4': clock.ahead4_status(m['ahead4']['state']),
              'windows': f"{nx.capitalize()} window " + (f"open until {month(w['state'][nx][1])}" if op else f"from {month(w['state'][nx][0])}"),
              'belief': 'On X {same} say as before, {different} say different: {better} better, {worse} worse'.format(**m['belief']['state']),
              'narratives': f"Strongest now: {m['narratives']['state']['top_name'].lower()}, {m['narratives']['state']['lift']:.1f} times usual",
              'band': band_status(m['band']['state']),
              'conditions': f"{'Very tight' if x >= 72 else 'Tight' if x >= 50 else 'Loose, a poor time to add'}, {x:.0f} of 100"}
    # time line: from the last cycle high to the end of the next top window
    top = [k for k in m['windows']['chart']['dots'] if k[2] == 'high']
    start = max(d for d in [top[-1][0] if top else t['high_date'], t['high_date'] if t['high_date'] < now and t['low'] <= .6 * t['high'] else ''] if d)
    end = w['state']['top'][1]
    marks = [b for b in w['chart']['bands'] if b[1] > start and b[0] < end and not (b[2] == 'high' and b[0] <= start <= b[1])]
    strip = {'from': start, 'to': end, 'now': now, 'halving': w['state']['halving'] if w['state']['halving'] < end else None, 'windows': marks}
    late = {k: m[k]['asof'] for k in m if k in kept or (pd.Timestamp(now) - pd.Timestamp(m[k]['asof'])).days > LATE.get(k, 1)}
    late.pop('trend', None)
    coins = [{'name': c, 'model': f'eqm-{c.lower()}', **{k: m[f'eqm-{c.lower()}']['state'][k] for k in ('price', 'from_high', 'high_date', 'risk', 'calibrated')}} for c in COINS if c != 'BTC']
    return {'date': now, 'verdict': ver, 'strip': strip, 'coins': coins, 'late': late,
            'cards': [[k, n, status[k]] for k, n in CARDS], 'more': [[k, n, status.get(k, '')] for k, n in MORE],
            'built': pd.Timestamp.now(tz='UTC').strftime('%Y-%m-%d %H:%M UTC')}


def read(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def save(p, text):
    with open(p, 'w', encoding='utf-8') as f:
        f.write(text)


def write(m, s, out, single=None):
    """site/: index.html with the summary inside, one small JSON per model, the archive. --single: all in one file."""
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(f'{out}/data')
    dump = lambda o: json.dumps(o, ensure_ascii=False, separators=(',', ':'), default=float)
    for k, v in m.items():
        save(f'{out}/data/{k}.json', dump(v))
    shutil.copytree(f'{ROOT}/archive', f'{out}/archive')
    web = {n: read(f'{ROOT}/web/{n}') for n in ('index.html', 'style.css', 'app.js')}
    for n in ('style.css', 'app.js'):
        save(f'{out}/{n}', web[n])
    stamp = hashlib.sha1((web['app.js'] + web['style.css']).encode()).hexdigest()[:8]
    page = web['index.html']
    v = s['verdict']
    for a, b in (('{{head}}', v['head']), ('{{text}}', v['text']), ('{{check}}', v['check']), ('{{date}}', day(s['date']))):
        page = page.replace(a, html.escape(b, quote=False))
    js = lambda o: dump(o).replace('</', '<\\/')
    save(f'{out}/index.html', page.replace('{{stamp}}', stamp).replace('/*SUMMARY*/null', js(s)).replace('/*EMBED*/null', 'null'))
    if single:
        emb = {f'data/{k}.json': x for k, x in m.items()}
        for n in os.listdir(f'{ROOT}/archive'):
            if n.endswith('.json'):
                emb[f'archive/{n}'] = read_json(f'{ROOT}/archive/{n}')
        for a in emb['archive/index.json']['ideas']:
            if a.get('image'):
                a['image'] = 'data:image/jpeg;base64,' + base64.b64encode(pathlib.Path(ROOT, 'archive', a['image']).read_bytes()).decode()
        one = re.sub(r'<link rel="stylesheet"[^>]*>', lambda _: f"<style>{web['style.css']}</style>", page)
        one = re.sub(r'<script src="app.js[^>]*></script>', lambda _: f"<script>{web['app.js']}</script>", one)
        save(single, one.replace('/*SUMMARY*/null', js(s)).replace('/*EMBED*/null', js(emb)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', default=os.path.join(ROOT, 'site'))
    ap.add_argument('--single', help='also write the whole page into one file, for a local preview')
    a = ap.parse_args()
    src = Sources()
    m, kept = models(src)
    for line in src.log:
        print(f'  source: {line}')
    s = summary(m, kept)
    write(m, s, a.out, a.single)
    print(f"{s['verdict']['head']} {s['verdict']['text']}\n  data of {s['date']}, kept from earlier: {', '.join(kept) or 'nothing'}")
    if kept and os.environ.get('GITHUB_ACTIONS'):
        print(f"::warning::Kept the earlier version of: {', '.join(kept)}")


if __name__ == '__main__':
    sys.exit(main())
