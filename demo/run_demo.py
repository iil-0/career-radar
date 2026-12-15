"""Offline Career Radar demo: no network, no credentials, synthetic data only.

Run from the repository root:  python demo/run_demo.py
It plays three scan days through the same planner the live pipeline uses
(radar_data.plan) and simulates the spreadsheet with an in-memory snapshot.
"""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).resolve().parent / 'data'
os.environ['CAREER_RADAR_PROFILE_ID'] = 'synthetic-demo'
sys.path.insert(0, str(ROOT))

from career_radar.ats import estimate  # noqa: E402
from career_radar.radar_data import LOG, MATCH, OP, AliasStore, days_left, plan  # noqa: E402

TODAY = datetime(2027, 1, 10, 9, tzinfo=timezone.utc)  # fixed clock: output is reproducible


def load(name):
    return json.loads((DATA / name).read_text(encoding='utf-8'))


def write(snapshot, result):
    """Simulate the designated writer: append planned rows under the header."""
    for tab, header in (('Opportunities', OP), ('Matches', MATCH), ('Scan Logs', LOG)):
        if result[tab]:
            snapshot.setdefault(tab, [list(header)]).extend(result[tab])


def report(title, payload, result):
    items = payload['items'] if isinstance(payload, dict) else payload
    print(f'\n=== {title} ===')
    print(f'input listings: {len(items)}  ->  new opportunities: {len(result["Opportunities"])}, '
          f'new matches: {len(result["Matches"])}, scan logs: {len(result["Scan Logs"])}, '
          f'held for review: {len(result["Review"])}')
    for row in result['Opportunities']:
        rec = dict(zip(OP, row))
        left = days_left(rec['Deadline'], TODAY)
        due = f', {left} days left' if left is not None else ''
        print(f'  + {rec["Opportunity ID"]}  {rec["Title"]} @ {rec["Provider / Company"]}{due}')
        print(f'      source: {rec["Source URL"]}')
    for row in result['Matches']:
        rec = dict(zip(MATCH, row))
        print(f'  ~ match {rec["Opportunity ID"]}: eligibility={rec["Eligibility"]!r}, '
              f'notification={rec["Notification status"]!r}')
    for item in result['Review']:
        reason = item['reason'] if isinstance(item['reason'], str) else '; '.join(item['reason'])
        print(f'  ! review: {item.get("title", "(batch)")}: {reason}')


def main():
    snapshot = {}
    with TemporaryDirectory() as tmp, AliasStore(Path(tmp) / 'aliases.sqlite3') as aliases:
        day1 = load('day1_scan.json')
        r1 = plan('job-listing-research', day1, snapshot, [], aliases)
        report('Day 1: first scan (duplicate URL, ineligible and closed listings)', day1, r1)
        write(snapshot, r1)
        first_id = r1['Opportunities'][0][0]

        r1b = plan('job-listing-research', day1, snapshot, [], aliases)
        report('Day 1 replay: same batch processed again (idempotency)', day1, r1b)
        assert not (r1b['Opportunities'] or r1b['Matches'] or r1b['Scan Logs']), 'replay must not create rows'

        day2 = load('day2_rescan.json')
        r2 = plan('job-listing-research', day2, snapshot, [], aliases)
        report('Day 2: re-scan adds a requisition number to a known listing', day2, r2)
        write(snapshot, r2)

        day3 = load('day3_moved_posting.json')
        r3 = plan('job-listing-research', day3, snapshot, [], aliases)
        report('Day 3: employer moved the posting to a new ATS URL', day3, r3)
        assert not r3['Opportunities'], 'moved posting must keep its original ID'
        print(f'  = same opportunity, original ID kept: {first_id}')

    rows = [('must', True), ('must', True), ('must', False), ('nice', True), ('nice', False), ('gate', True)]
    print('\n=== ATS estimate (weights must=3, nice=1, gate=0) ===')
    print(f'  reviewed requirements: {rows}')
    print(f'  estimate: {estimate("eligible", rows)}/100; unverified eligibility -> {estimate("unverified", rows)}')

    total = len(snapshot.get('Opportunities', [])) - 1
    print(f'\nSheet after 3 days: {total} opportunity rows from {len(load("day1_scan.json")["items"])}'
          f' + {len(day2["items"])} + {len(day3["items"])} listings. No network calls were made.')


if __name__ == '__main__':
    main()
