"""Offline tests: the sentence at the top for every phase, the clock after a new cycle, the fallback. python -m unittest"""
import os
import sys
import unittest

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import build                                             # noqa: E402
from board import clock, path, valuation                 # noqa: E402
from board.common import read_json                       # noqa: E402
from board.conditions import trend                       # noqa: E402
from board.sources import Sources                        # noqa: E402
from board.verdict import verdict                        # noqa: E402

LOW27 = {'low': ['2026-09-28', '2027-03-19'], 'top': ['2029-06-28', '2029-10-22']}
LOW30 = {'low': ['2030-10-01', '2031-03-24'], 'top': ['2029-06-28', '2029-10-22']}
BASE = dict(trend_line=71500, high=124753, high_date='2025-10-06', low=43018, low_date='2026-12-05', windows=LOW27, tight=100, now='2026-12-17')
# phase: (changed inputs, headline, words that must appear, words that must not)
PHASES = {
    'bottom': (dict(rank=0.9, up=False, price=46106), 'In the bottom zone.', ['not confirmed yet', 'clock agrees', 'close above'], ['has held']),
    'confirmed': (dict(rank=14, up=True, price=72900, trend_line=64000, tight=81, now='2027-03-05'), 'Turning up from the bottom zone.', ['has held', 'clock agrees', 'close below'], ['not confirmed']),
    'middle_up': (dict(rank=48, up=True, price=118000, trend_line=97000, tight=58, windows=LOW30, now='2028-05-19'), 'In the middle, heading up.', ['next top window from Jun 2029', '5% below'], ['The low of', 'agrees']),
    'top': (dict(rank=97, up=True, price=243000, high=243000, high_date='2029-08-10', low=243000, low_date='2029-08-10', trend_line=196000, tight=22, windows=LOW30, now='2029-08-10'), 'In the top zone.', ['highest close so far', 'clock agrees', 'loose'], ['The low of']),
    'top_breaks': (dict(rank=83, up=False, price=188000, high=251000, high_date='2029-09-14', low=182000, low_date='2029-11-20', trend_line=214000, tight=15, windows={'low': LOW30['low'], 'top': ['2033-07-03', '2033-10-27']}, now='2029-11-30'), 'Turning down from the top zone.', ['25% below its high of Sep 2029', 'next low window from Oct 2030'], ['The low of']),
    'middle_down': (dict(rank=41, up=False, price=141000, high=251000, high_date='2029-09-14', low=139000, low_date='2030-03-02', trend_line=170000, tight=35, windows={'low': LOW30['low'], 'top': ['2033-07-03', '2033-10-27']}, now='2030-03-08'), 'In the middle, heading down.', ['not confirmed yet', 'poor time to add'], ['agrees']),
    'clock_disagrees': (dict(rank=80, up=True, price=119000, trend_line=98000, now='2027-02-12'), 'In the top zone.', ['says otherwise'], ['agrees']),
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


class Fallback(unittest.TestCase):
    def test_all_feeds_down_keeps_the_last_version(self):
        build.LIVE = 'http://127.0.0.1:9/'
        m, kept = build.models(Sources(fail='yahoo,coinmetrics,blockchain,fred,fed'))
        s = build.summary(m, kept)
        self.assertEqual(len(kept), len(m))
        self.assertEqual(s['date'], read_json(f'{ROOT}/seed/trend.json')['asof'])
        self.assertIn('p2v', s['late'])


if __name__ == '__main__':
    unittest.main()
