"""Anonymise a partner's bill and workload log before analysis.

    py -3 data_request_kit/anonymise.py --partner P01 --bill raw_bill.csv --log raw_log.csv
        [--out research_data/private/P01]

- Output goes only under research_data/private/ (gitignored). The script refuses other paths.
- Identifiers (object_id, client_id, provider account names in notes) are replaced by keyed
  HMAC-SHA256 pseudonyms. The key is generated per partner and stored next to the output
  (key.txt); delete it to make the mapping irreversible.
- Free-text 'notes' columns are dropped. Timestamps are kept (needed for slack and peak
  analysis) but shifted by a random whole number of days per partner, so absolute dates
  are hidden while weekday and hour are kept.
- client_region is coarsened to the continent prefix (e.g. 'eu-west' -> 'eu').
- Nothing is uploaded anywhere.
"""
import argparse, csv, datetime as dt, hashlib, hmac, os, secrets, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = (ROOT / 'research_data' / 'private').resolve()
PSEUDO = ('object_id', 'client_id')
DROP = ('notes',)

def pseudonym(key, prefix, v):
    return v if v == '' else prefix + hmac.new(key, v.encode(), hashlib.sha256).hexdigest()[:12]

def shift(ts, days):
    if not ts: return ts
    t = dt.datetime.fromisoformat(ts.replace('Z', '+00:00')) + dt.timedelta(days=days)
    return t.strftime('%Y-%m-%dT%H:%M:%SZ')

def process(src, dst, key, days, kind):
    with open(src, newline='', encoding='utf-8-sig') as fi:
        rd = csv.DictReader(fi); cols = [c for c in rd.fieldnames if c not in DROP]
        with open(dst, 'w', newline='', encoding='utf-8') as fo:
            wr = csv.DictWriter(fo, fieldnames=cols); wr.writeheader(); n = 0
            for r in rd:
                if 'EXAMPLE ROW' in (r.get('notes') or ''): continue
                o = {c: r[c] for c in cols}
                for c in PSEUDO:
                    if c in o: o[c] = pseudonym(key, c[0], o[c])
                if 'timestamp_utc' in o: o['timestamp_utc'] = shift(o['timestamp_utc'], days)
                if 'client_region' in o and o['client_region']: o['client_region'] = o['client_region'].split('-')[0]
                wr.writerow(o); n += 1
    return n

def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--partner', required=True); p.add_argument('--bill'); p.add_argument('--log'); p.add_argument('--out')
    a = p.parse_args()
    out = Path(a.out or PRIVATE / a.partner).resolve()
    if PRIVATE not in out.parents and out != PRIVATE: sys.exit(f'refusing to write outside {PRIVATE}')
    out.mkdir(parents=True, exist_ok=True)
    kf = out / 'key.txt'
    if kf.exists(): key = bytes.fromhex(kf.read_text().split()[0]); days = int(kf.read_text().split()[1])
    else:
        key = secrets.token_bytes(32); days = -secrets.randbelow(3650) // 7 * 7     # whole weeks: weekday kept
        kf.write_text(f'{key.hex()} {days}\n')
    if a.bill: print('bill rows', process(a.bill, out / 'bill.csv', key, days, 'bill'))
    if a.log: print('log rows', process(a.log, out / 'log.csv', key, days, 'log'))
    print('wrote', out)

if __name__ == '__main__': main()
