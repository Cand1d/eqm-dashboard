"""Says whether a calibrated coin's EQM risk is at 90 or above; the workflow sends the mail if its secrets are set."""
import glob
import os

from board.common import read_json

LIMIT = 90
here = os.path.dirname(os.path.abspath(__file__))
hits = []
for p in sorted(glob.glob(os.path.join(here, 'site', 'data', 'eqm-*.json'))):
    m, coin = read_json(p), os.path.basename(p)[4:-5].upper()
    s = m['state']
    print(f"{coin}: EQM risk {s['risk']:.1f}" + ('' if s['calibrated'] else ', not calibrated, ignored'))
    if s['calibrated'] and s['risk'] >= LIMIT:
        hits.append(f"{coin}: EQM risk {s['risk']:.0f} of 100, price ${s['price']:,.2f}, data of {m['asof']}")
if os.environ.get('GITHUB_OUTPUT'):
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as f:
        f.write(f"alert={'true' if hits else 'false'}\nbody<<END_OF_BODY\n" + '\n'.join(hits) + '\nEND_OF_BODY\n')
