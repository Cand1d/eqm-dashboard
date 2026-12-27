"""Fixes the average of earlier cycles anew: builds it from today's prices and writes ahead_fixed.json. Run by hand, on purpose:

    python tools/fix_ahead.py            # shows the day, the price and the top it would fix; writes nothing
    python tools/fix_ahead.py --write    # replaces ahead_fixed.json

The daily build only reads ahead_fixed.json and draws BTC since that day over it. The file in the repo is the model as it
was committed with the card on its first day, 2026-12-25 (seed/ahead.json at commit 0b379e6), copied unchanged. A test
holds its checksum, so a new version has to be entered in tests/test_board.py as well.
"""
import argparse
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from board import clock                                   # noqa: E402
from board.common import day, month, usd                  # noqa: E402
from board.sources import Sources                         # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    src = Sources()
    m = clock.ahead_fresh(clock.Clock(src.price('BTC'), src.heights()))
    s = m['state']
    text = json.dumps(m, ensure_ascii=False, separators=(',', ':'), default=float)
    print(f"{day(m['asof'])}: from {usd(s['price'])}, average highest at {usd(s['price'] * (1 + s['top']))} in {month(s['top_date'])}, sha256 {hashlib.sha256(text.encode()).hexdigest()}")
    if a.write:
        with open(clock.FIXED, 'w', encoding='utf-8') as f:
            f.write(text)
        print(f'written to {clock.FIXED}; enter the checksum in tests/test_board.py')
    else:
        print('nothing written (use --write)')


if __name__ == '__main__':
    sys.exit(main())
