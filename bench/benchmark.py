"""De-duplication benchmark on synthetic listings (offline, no credentials).

Run from the repository root:
    python bench/benchmark.py                      # 1k, 10k, 100k
    python bench/benchmark.py --sizes 1000 5000    # custom sizes

Each size N generates N unique synthetic listings plus N/5 duplicates that
differ only in URL noise (scheme, www., trailing slash, utm_* parameters).
Half of the listings carry a cohort, half do not. Three scenarios are timed:

  ingest   plan() on an empty sheet: must produce exactly N new rows
  replay   plan() again on the sheet after writing: must produce 0 new rows
  sqlite   replay with the SQLite alias store (as the live pipeline runs)
"""
import argparse
import os
from pathlib import Path
import platform
import random
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
os.environ['CAREER_RADAR_PROFILE_ID'] = 'synthetic-demo'
sys.path.insert(0, str(ROOT))

from career_radar.radar_data import MATCH, OP, AliasStore, plan  # noqa: E402


def listings(n, seed=17):
    rng = random.Random(seed)
    items = []
    for i in range(n):
        items.append({
            'title': f'Data Engineer {i}', 'employer': f'Company {i % 997} (fictional)', 'category': 'job',
            'canonical_url': f'https://jobs{i % 13}.example.org/postings/{i}',
            'listing_id': str(i), 'employer_req_no': f'REQ-{i}' if i % 3 == 0 else None,
            'cohort': '2027' if i % 2 == 0 else None,
            'status': 'open', 'eligibility': 'eligible', 'dedupe': 'new',
        })
    for i in rng.sample(range(n), n // 5):
        noisy = dict(items[i])
        noisy['canonical_url'] = (noisy['canonical_url'].replace('https://', 'http://www.')
                                  + f'/?utm_source=feed{i % 7}&utm_medium=email')
        items.append(noisy)
    rng.shuffle(items)
    return items


def timed(fn):
    start = time.perf_counter()
    result = fn()
    return time.perf_counter() - start, result


def run(n):
    batch = listings(n)
    t_ingest, first = timed(lambda: plan('job-listing-research', batch, {}, []))
    assert len(first['Opportunities']) == n, (n, len(first['Opportunities']))
    sheet = {'Opportunities': [list(OP)] + first['Opportunities'], 'Matches': [list(MATCH)] + first['Matches']}
    t_replay, second = timed(lambda: plan('job-listing-research', batch, sheet, []))
    assert not (second['Opportunities'] or second['Matches']), 'replay created rows'
    with TemporaryDirectory() as tmp, AliasStore(Path(tmp) / 'aliases.sqlite3') as store:
        t_sqlite, third = timed(lambda: plan('job-listing-research', batch, sheet, [], store))
    assert not (third['Opportunities'] or third['Matches']), 'sqlite replay created rows'
    return len(batch), t_ingest, t_replay, t_sqlite


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--sizes', type=int, nargs='+', default=[1000, 10000, 100000])
    args = p.parse_args()
    print(f'Python {platform.python_version()} on {platform.system()} {platform.machine()}\n')
    print('| unique listings | input rows (with duplicates) | ingest | new rows | replay | new rows on replay | replay + SQLite |')
    print('|---:|---:|---:|---:|---:|---:|---:|')
    for n in args.sizes:
        total, ingest, replay, sqlite = run(n)
        print(f'| {n:,} | {total:,} | {ingest:.2f} s | {n:,} | {replay:.2f} s | 0 | {sqlite:.2f} s |', flush=True)


if __name__ == '__main__':
    main()
