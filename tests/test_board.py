"""Offline tests: the sentence at the top for every phase, the clock after a new cycle, the fallback. python -m unittest"""
import hashlib
import json
import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build                                             # noqa: E402
from board import clock, path, valuation                 # noqa: E402
from board.common import iso, read_json, sig             # noqa: E402
from board.conditions import trend                       # noqa: E402
from board.sources import Sources                        # noqa: E402
from board.verdict import verdict                        # noqa: E402

BASE = dict(trend_line=71500, high=124753, high_date='2025-10-06', low=43018, low_date='2026-12-05', now='2026-12-17')
# phase: (changed inputs, headline, words that must appear, words that must not)
PHASES = {
    'bottom': (dict(rank=0.9, up=False, price=46106), 'In the bottom zone.', ['63% below its Oct 2025 high', 'Low so far $43,000', 'Turns up', 'above $71,500'], ['has held']),
    'confirmed': (dict(rank=14, up=True, price=72900, trend_line=64000, now='2027-03-05'), 'Turning up from the bottom zone.', ['has held', 'Turns down', 'below $64,000'], ['so far']),
    'middle_up': (dict(rank=48, up=True, price=118000, trend_line=97000, now='2028-05-19'), 'In the middle, heading up.', ['5% below'], ['low of', 'Low so far']),
    'top': (dict(rank=97, up=True, price=243000, high=243000, high_date='2029-08-10', low=243000, low_date='2029-08-10', trend_line=196000, now='2029-08-10'), 'In the top zone.', ['highest close so far', 'Turns down'], ['below its', 'Low so far']),
    'top_breaks': (dict(rank=83, up=False, price=188000, high=251000, high_date='2029-09-14', low=182000, low_date='2029-11-20', trend_line=214000, now='2029-11-30'), 'Turning down from the top zone.', ['25% below its Sep 2029 high', 'Turns up'], ['Low so far']),
    'middle_down': (dict(rank=41, up=False, price=141000, high=251000, high_date='2029-09-14', low=139000, low_date='2030-03-02', trend_line=170000, now='2030-03-08'), 'In the middle, heading down.', ['Low so far $139,000'], ['has held']),
}


def phase(name):
    return verdict(**{**BASE, **PHASES[name][0]})


def synthetic(end='2031-06-30'):
    """BTC-like path: true cycle turns up to Dec 2026, then a made-up top in Sep 2029 and low in Dec 2030."""
    knots = [('2010-07-18', .08), ('2011-06-08', 29), ('2011-11-18', 2.11), ('2013-12-04', 1135), ('2015-01-14', 176), ('2017-12-16', 19497),
             ('2018-12-15', 3185), ('2021-11-08', 67567), ('2022-11-09', 15758), ('2025-10-06', 124753), ('2026-12-05', 43018), ('2029-09-14', 251000),
             ('2030-12-20', 92000), ('2033-01-01', 300000)]
    s = pd.Series({pd.Timestamp(d): np.log(p) for d, p in knots})
    d = pd.date_range(s.index[0], s.index[-1], freq='D')
    px = np.exp(s.reindex(d).interpolate('time')).loc[:end]
    h = pd.Series({pd.Timestamp(a): float(b) for a, b in [('2009-01-03', 0), ('2012-11-28', 210000), ('2016-07-09', 420000), ('2020-05-11', 630000), ('2024-04-20', 840000), ('2026-12-17', 980638)]})
    g = pd.date_range(h.index[0], h.index[-1], freq='D')
    return px, h.reindex(g).interpolate('time')


class Sentence(unittest.TestCase):
    def test_phases(self):
        for name, (_, head, yes, no) in PHASES.items():
            v = phase(name)
            with self.subTest(name):
                self.assertEqual(v['head'], head)
                self.assertLess(len(v['text']), 95)
                self.assertLess(len(v['check']), 55)
                whole = v['text'] + v['check']
                for w in yes:
                    self.assertIn(w, whole)
                for w in no:
                    self.assertNotIn(w, whole)


class Clock(unittest.TestCase):
    def test_rolls_over_by_itself(self):
        px, h = synthetic('2028-12-31')
        c = clock.Clock(px, h)
        self.assertEqual(str(c.lows[-1]['date'].date()), '2026-12-05')
        self.assertEqual(c.next('top')['from'].year, 2029)
        self.assertEqual(c.next('low')['from'].year, 2030)
        px, h = synthetic('2031-06-30')
        c = clock.Clock(px, h)
        self.assertEqual([str(x['date'].date()) for x in (c.lows[-2], c.lows[-1], c.tops[-1])], ['2026-12-05', '2030-12-20', '2029-09-14'])
        self.assertEqual(c.next('top')['from'].year, 2033)
        for m in (clock.windows_model(c), clock.years_model(c), clock.rule_model(c)):
            self.assertTrue(m['facts'])

    def test_windows_are_500_days_give_or_take_ten_percent(self):
        c = clock.Clock(*synthetic('2026-12-17'))
        for h in c.halvings[:5]:
            self.assertIn((h - pd.Timedelta(days=550), h - pd.Timedelta(days=450)), [(w['from'], w['to']) for w in c.windows if w['kind'] == 'low'])
            self.assertIn((h + pd.Timedelta(days=450), h + pd.Timedelta(days=550)), [(w['from'], w['to']) for w in c.windows if w['kind'] == 'top'])
        self.assertTrue(clock.rule_model(c)['state']['in'])

    def test_forecast_log_scores_itself(self):
        rows = path.forecast_log(clock.Clock(*synthetic('2031-06-30')))['table']['rows']
        self.assertTrue(all(r[3] != 'Open' for r in rows))
        self.assertIn('Inside', rows[2][3])


class Models(unittest.TestCase):
    def test_wave_finds_a_known_wave(self):
        d = pd.date_range('2010-07-18', '2026-12-16', freq='D')
        t = (d - path.GENESIS).days.values.astype(float)
        y = -13 + 4.7 * np.log10(t - 330) + .29 * np.sin(2 * np.pi * t / 1300)
        w = path.Wave(pd.Series(10 ** y, index=d))
        self.assertEqual((w.t0, w.T), (330.0, 1300.0))

    def test_rank_and_trend(self):
        px, h = synthetic('2026-12-17')
        v = valuation.p2v_series(px, h)['v'].loc['2011-11-18':]
        self.assertLess((v <= v.iloc[-1]).mean(), .1)
        self.assertFalse(trend(px)['up'])


class Narratives(unittest.TestCase):
    def test_strongest_now_is_read_off_the_file(self):
        from board import narratives
        m = narratives.narratives_model()
        rows = m['heat']['rows']
        self.assertEqual(len(rows), 10)
        self.assertTrue(all(len(lift) == len(m['heat']['months']) == len(share) for _, lift, share in rows))
        last3 = {name: sum(lift[-3:]) / 3 for name, lift, _ in rows}
        self.assertEqual(max(last3, key=last3.get), m['state']['top_name'])
        self.assertAlmostEqual(max(last3.values()), m['state']['lift'], places=2)

    def test_lift_uses_only_the_past(self):
        sys.path.insert(0, os.path.join(ROOT, 'tools'))
        import update_narratives as u
        idx = pd.period_range('2015-01', '2020-12', freq='M')
        flat = pd.DataFrame(100.0, index=idx, columns=u.K)
        bump = flat.copy()
        bump.loc['2019-06', 'energy'] = 400
        u.counts = lambda c: {'trends': (bump, 10)}
        t = u.measure(None, pd.Period('2020-12', 'M'))
        self.assertGreater(t.loc['2019-06', 'lift_energy'], 2.5)
        self.assertAlmostEqual(t.loc['2019-05', 'lift_energy'], 1.0, places=3)
        self.assertTrue(pd.isna(t.loc['2016-06', 'lift_energy']))


class Dial(unittest.TestCase):
    def test_tops_and_lows_sit_by_days(self):
        px, h = synthetic('2026-12-17')
        c = clock.Clock(px, h)
        d = clock.dial(c)
        self.assertEqual([t['after'] for t in d['tops']], [371, 525, 546, 534])
        (_, a, b), (_, la, lb) = d['windows']
        inside = [a <= t['pos'] % 1 <= b for t in d['tops']]
        self.assertEqual(inside, [False, True, True, True])                # the 2013 top came before the window
        self.assertTrue(all(la <= l['pos'] % 1 <= lb for l in d['lows']))  # every low 450 to 550 days before the next halving
        self.assertTrue(all(450 <= l['before'] <= 550 for l in d['lows']))
        pos = [p[1] for p in d['path']]
        self.assertTrue(all(y >= x for x, y in zip(pos, pos[1:])))         # the line never runs backwards
        self.assertEqual(d['path'][-1][0], '2026-12-17')
        self.assertAlmostEqual(d['path'][0][1], 1.0, places=3)


class Ahead(unittest.TestCase):
    def test_the_day_is_the_clock_read_backwards(self):
        c = clock.Clock(*synthetic('2026-12-17'))
        for d in ('2021-03-03', '2022-06-15', '2024-09-01', '2025-12-01', '2026-12-17'):      # after a halving, in the stretch, before the next
            d = pd.Timestamp(d)
            turn, _, _ = clock.dial_position(c, d)
            k = int(turn) - 1
            self.assertEqual(clock.dial_day(turn % 1, c.halvings[k], c.halvings[k + 1]), d)

    def test_earlier_cycles_start_on_the_same_day_and_count_less_with_age(self):
        c = clock.Clock(*synthetic('2026-12-17'))
        m = clock.ahead_fresh(c)
        s, rows, series = m['state'], m['chart']['rows'], m['chart']['series']
        self.assertEqual(s['cycles'], 4)
        self.assertEqual([round(w * 15) for w in s['weights']], [8, 4, 2, 1])
        self.assertLessEqual(s['before'], 550)                             # close to the next halving the day counts back from it
        self.assertEqual(s['days'], [iso(h - pd.Timedelta(days=s['before'])) for h in reversed(c.halvings[:4])])
        p0 = float(f"{s['price']:.4g}")
        today = next(r for r in rows if r[0] == m['asof'])
        self.assertEqual(today[1:], [p0] * len(series))                    # every line starts at today's price
        self.assertEqual((m['chart']['unit'], m['chart']['line']), ('usd', p0))
        last = rows[-1]
        self.assertIsNone(last[1])                                         # BTC itself is not drawn into the future
        self.assertAlmostEqual(np.log(last[2] / p0), sum(w * np.log(v / p0) for w, v in zip(s['weights'], last[3:])), places=3)
        lo, hi = m['chart']['span'][-1][1:]
        self.assertEqual((lo, hi), (min(last[3:]), max(last[3:])))
        self.assertAlmostEqual(s['end'], last[2] / p0 - 1, places=2)

    def test_after_a_halving_the_day_counts_forward(self):
        c = clock.Clock(*synthetic('2028-12-31'))
        s = clock.ahead_fresh(c)['state']
        self.assertLessEqual(s['after'], 550)
        past = [h for h in c.halvings if h <= c.now]
        self.assertEqual(s['days'], [iso(h + pd.Timedelta(days=s['after'])) for h in reversed(past[:-1])])

    def test_four_years_are_one_turn_of_the_dial(self):
        c = clock.Clock(*synthetic('2026-12-17'))
        m = clock.ahead_fresh(c)
        s, ch = m['state'], m['chart']
        end, gap = pd.Timestamp(s['end_date']), pd.Timedelta(days=3)
        self.assertTrue(1440 <= (end - c.now).days <= 1470)
        self.assertLessEqual(clock.same_day(c, end, 1), c.now - gap)                          # the latest earlier cycle ends today
        self.assertGreater(clock.same_day(c, end + pd.Timedelta(days=1), 1), c.now - gap)
        nxt = next(h for h in c.halvings if h > c.now)
        self.assertEqual(ch['marks'], [iso(nxt)])
        self.assertEqual([clock.same_day(c, nxt, n) for n in (1, 2, 3)], list(reversed(c.halvings[1:4])))   # every halving on the same day of the chart
        self.assertEqual(ch['rows'][-1][0], s['end_date'])
        self.assertTrue(s['top'] >= s['end'] and s['top_date'] <= s['dip_date'] <= s['end_date'])

    def test_the_card_says_how_thin_it_is_and_that_it_is_the_past(self):
        m = clock.ahead_fresh(clock.Clock(*synthetic('2026-12-17')))
        s, last = m['state'], m['chart']['rows'][-1]
        self.assertEqual((s['cycles'], len(s['over_top']), len(s['over_end'])), (4, 3, 3))
        p0 = float(f"{s['price']:.4g}")
        said = sum(w * np.log(v / p0) for w, v in zip((4 / 7, 2 / 7, 1 / 7), last[4:]))       # the three older cycles on the latest one
        self.assertAlmostEqual(np.log(s['over_end'][0]), said - np.log(last[3] / p0), places=2)
        st = clock.ahead_status(s)
        self.assertRegex(st, r': average highest at \$[\d,]+ in \w{3} \d{4} \([+\u2212]\d+%\), \$[\d,]+ at the end in \w{3} \d{4} \([+\u2212]\d+%\)\. Such averages ran [\d.]+ to [\d.]+ times too high before\.')
        self.assertTrue(st.startswith('4 earlier cycles') and st.endswith('The past, not a forecast.'))
        facts = dict(m['facts'])
        self.assertIn('Only 4 cycles', facts['Own test'])
        self.assertIn('After 12 months', facts['What followed'])
        self.assertIn('not a forecast', facts['Good to know'])
        self.assertEqual([k for k, _ in build.CARDS].count('ahead'), 1)


class Fixed(unittest.TestCase):
    """The average is fixed once; a build only draws BTC since that day over it."""

    def fixed(self):
        return json.loads(json.dumps(clock.ahead_fresh(clock.Clock(*synthetic('2026-12-17'))), default=float))

    def test_the_average_stays_as_it_was_fixed(self):
        f = self.fixed()
        for end in ('2026-12-17', '2027-03-01', '2028-08-15'):
            m = clock.ahead_since(clock.Clock(*synthetic(end)), f)
            kept = {r[0]: r[2:] for r in m['chart']['rows']}
            for r in f['chart']['rows']:
                self.assertEqual(kept[r[0]], r[2:])                            # the average and every cycle, on every drawn day
            self.assertEqual(m['chart']['span'], f['chart']['span'])
            self.assertEqual({k: m['state'][k] for k in f['state']}, f['state'])
            self.assertEqual((m['state']['fixed'], m['asof'], m['chart']['line']), ('2026-12-17', end, f['chart']['line']))

    def test_btc_since_that_day_is_drawn_over_it(self):
        f = self.fixed()
        px, h = synthetic('2027-03-01')
        m = clock.ahead_since(clock.Clock(px, h), f)
        old, rows = {r[0]: r for r in f['chart']['rows']}, {r[0]: r for r in m['chart']['rows']}
        for d, r in rows.items():
            if d <= '2026-12-17':
                self.assertEqual(r, old[d])                                    # up to the day: as fixed
            elif d <= '2027-03-01':
                self.assertEqual(r[1], sig(px[pd.Timestamp(d)]))               # since then: the close of the day
            else:
                self.assertIsNone(r[1])                                        # BTC is not drawn into the future
        self.assertEqual(len(rows), len(old) + 1)                              # the latest day is not a drawn day: one row more
        a, today, b = old['2027-02-25'], rows['2027-03-01'], old['2027-03-04']
        for u, x, v in zip(a[2:], today[2:], b[2:]):
            self.assertAlmostEqual(np.log(x), np.log(u) + 4 / 7 * np.log(v / u), places=3)
        s = m['state']
        self.assertEqual((s['since'], s['now'], s['path']), (74, float(px.iloc[-1]), today[2]))
        self.assertAlmostEqual(s['gap'], px.iloc[-1] / today[2] - 1, places=9)
        c0 = clock.Clock(*synthetic('2026-12-17'))                             # read off between two drawn days, against the average of that very day
        exact = f['state']['price'] * np.exp(clock.earlier(c0, pd.Timestamp(f['state']['end_date']))['avg'][74])
        self.assertLess(abs(today[2] / exact - 1), .01)

    def test_on_the_day_itself_btc_is_at_the_average(self):
        f = self.fixed()
        m = clock.ahead_since(clock.Clock(*synthetic('2026-12-17')), f)
        self.assertEqual((m['state']['gap'], m['state']['since'], m['chart']['rows']), (0, 0, f['chart']['rows']))
        self.assertIn('BTC is now at it.', clock.ahead_status(m['state']))
        self.assertNotIn('Since then', dict(m['facts']))

    def test_the_card_names_the_day_and_the_distance(self):
        m = clock.ahead_since(clock.Clock(*synthetic('2027-03-01')), self.fixed())
        self.assertRegex(clock.ahead_status(m['state']), r'^Average of 4 earlier cycles, fixed on Dec\u00a017, 2026 at \$[\d,]+\. BTC is now \d+% (above|below) it\. '
                                                         r'It peaks at \$[\d,]+ in \w{3} \d{4}; such averages ran [\d.]+ to [\d.]+ times too high before\.$')
        facts = dict(m['facts'])
        self.assertIn('not recalculated', facts['Fixed'])
        self.assertIn('74 days on', facts['Since then'])
        self.assertTrue(facts['Dec\u00a017, 2026'].startswith('BTC was '))
        self.assertNotIn('today', ' '.join(v for _, v in m['facts']).lower())  # the kept texts speak of that day
        self.assertIn('Dec\u00a017, 2026', m['question'])

    def test_before_the_day_the_build_keeps_its_last_version(self):
        with self.assertRaises(RuntimeError):
            clock.ahead_since(clock.Clock(*synthetic('2026-11-30')), self.fixed())

    def test_past_the_end_of_the_chart_nothing_is_added(self):
        f = self.fixed()
        px, h = synthetic('2031-06-30')
        m = clock.ahead_since(clock.Clock(px, h), f)
        last = m['chart']['rows'][-1]
        self.assertEqual((len(m['chart']['rows']), last[1], m['asof']), (len(f['chart']['rows']), sig(px[pd.Timestamp(last[0])]), '2031-06-30'))

    def test_the_file_in_the_repo_is_the_version_of_the_first_day(self):
        with open(clock.FIXED, 'rb') as fh:
            raw = fh.read()
        self.assertEqual(hashlib.sha256(raw).hexdigest(), '32cf6e12e2a73faa77ee2a12b16b302214525a3ed48cdbb4bc16db4f4003a2d9')   # replaced only on purpose: tools/fix_ahead.py
        f = json.loads(raw)
        self.assertEqual((f['asof'], round(f['state']['price'])), ('2026-12-25', 50200))
        self.assertEqual(set(next(r for r in f['chart']['rows'] if r[0] == f['asof'])[1:]), {50200.0})

    def test_a_build_reads_the_file_and_leaves_it_alone(self):
        with open(clock.FIXED, 'rb') as fh:
            before = fh.read()
        c = clock.Clock(*synthetic('2027-03-01'))
        m = clock.ahead_model(c)
        self.assertEqual((m['state']['fixed'], m['state']['since']), ('2026-12-25', 66))
        with open(clock.FIXED, 'rb') as fh:
            self.assertEqual(fh.read(), before)
        self.assertNotIn('fixed', clock.ahead_model(c, fixed=None)['state'])   # without a file: the average taken from today


class Band(unittest.TestCase):
    def test_average_and_days_follow_the_price(self):
        from board import band
        px, _ = synthetic('2026-12-17')
        e = band.ema100(px)
        w = px.resample('W-SUN').last()
        self.assertAlmostEqual(float(e.loc['2026-12-13']), float(w.ewm(span=100, adjust=False).mean().loc['2026-12-13']), places=6)   # a Sunday: the weekly EMA itself
        m = band.band(Sources({'BTC': px}))
        r = (px / e - 1).loc[band.START:]
        self.assertAlmostEqual(m['state']['vs_avg'], float(r.iloc[-1]), places=9)
        self.assertLessEqual(sum(b['days'][0] for b in m['state']['bears']), int((r < -.2).sum()))
        self.assertTrue(all(b['days'][0] >= b['days'][1] >= b['days'][2] for b in m['state']['bears']))
        self.assertEqual(m['state']['days'], m['state']['bears'][-1]['days'][0] if r.iloc[-1] < -.2 else 0)
        self.assertIn('100-week average', build.band_status(m['state']))
        self.assertTrue(all(a <= b for a, b, _ in m['chart']['bands']))
        self.assertEqual(sum(u['days'] for u in m['state']['bulls']), int((r > 1).sum()))
        self.assertTrue(all(u['highest'] > 1 for u in m['state']['bulls']))
        self.assertEqual({c for _, _, c in m['chart']['bands']} <= {'low', 'high'}, True)


class Belief(unittest.TestCase):
    def test_counts_and_verdict_are_read_off_the_file(self):
        from board import belief
        m = belief.belief_model()
        meta = read_json(f'{ROOT}/cycle_belief.json')
        last, s = meta['votes'][-1], m['state']
        self.assertEqual((s['same'], s['better'], s['open'], s['worse']), tuple(last))
        self.assertEqual(s['different'], sum(last[1:]))
        self.assertEqual(s['verdict'], 'as before' if last[0] > sum(last[1:]) else 'different' if sum(last[1:]) > last[0] else 'split')
        th = m['theses']
        self.assertEqual(th['same'], [v[0] for v in meta['votes']])
        self.assertEqual(len(th['cols']), len(meta['periods']))
        self.assertTrue(all(len(cells) == len(th['cols']) and all(len(c) == 3 for c in cells) for _, cells in th['rows']))
        self.assertTrue(all(sum(sum(c) for c in cells) > 0 for _, cells in th['rows']))         # empty reasons are not drawn

    def test_the_file_holds_counts_only(self):
        from board import belief
        meta = read_json(f'{ROOT}/cycle_belief.json')
        self.assertEqual(set(meta), {'asof', 'people', 'periods', 'votes', 'theses', 'facts'})
        n, k = meta['people'], len(meta['periods'])
        self.assertTrue(len(meta['votes']) == k and all(len(v) == 4 and all(isinstance(x, int) and x >= 0 for x in v) and sum(v) <= n for v in meta['votes']))
        self.assertEqual(set(meta['theses']), {key for key, _ in belief.REASONS})
        self.assertTrue(all(len(cells) == k and all(len(c) == 3 and all(isinstance(x, int) and 0 <= x <= n for x in c) for c in cells) for cells in meta['theses'].values()))
        self.assertTrue(all(set(p) == {'name', 'short', 'from', 'to'} for p in meta['periods']))

    def test_closed_periods_stay_as_published(self):
        meta = read_json(f'{ROOT}/cycle_belief.json')                      # the quarterly run may only move the last period
        self.assertEqual(meta['votes'][:3], [[5, 3, 4, 1], [4, 4, 2, 1], [3, 5, 3, 3]])
        self.assertEqual([meta['theses']['liquidity_macro'][i] for i in range(3)], [[3, 2, 0], [5, 3, 0], [4, 4, 2]])


class OlderLayout(unittest.TestCase):
    def test_a_published_version_in_the_old_layout_is_passed_over(self):
        import unittest.mock as mock
        old = {'asof': '2026-12-16', 'state': {'alive': 5, 'dead': 4, 'silent': 20, 'people': 29}, 'split': {}}
        with mock.patch('build.requests.get', return_value=mock.Mock(ok=True, json=lambda: old)):
            kept, where = build.previous('belief')
        self.assertEqual(where, 'seed')
        self.assertIn('theses', kept)
        self.assertIn('same', kept['state'])


class Fallback(unittest.TestCase):
    def test_all_feeds_down_keeps_the_last_version(self):
        build.LIVE = 'http://127.0.0.1:9/'
        m, kept = build.models(Sources(fail='yahoo,coinmetrics,blockchain,fred,fed'))
        s = build.summary(m, kept)
        self.assertEqual(set(m) - set(kept), {'narratives', 'belief'})  # the two models that need no feed
        self.assertEqual(s['date'], read_json(f'{ROOT}/seed/trend.json')['asof'])
        self.assertIn('p2v', s['late'])
        self.assertTrue(all(title and status for _, title, status in s['cards']))


if __name__ == '__main__':
    unittest.main()
