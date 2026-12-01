import csv
import datetime as dt
import hashlib
import json
import os
import re
from collections import Counter
from pathlib import Path

API = 'https://rdb.altlinux.org/api/errata/ids'
ROOT = Path('/app/data')
PATTERN = re.compile(r'ALT-(PU|BU|SA)-(\d{4})-(\d+)-(\d+)')


def clean(doc):
    ids = doc['errata_ids']
    if not isinstance(ids, list) or not ids:
        raise ValueError('errata_ids must be a nonempty list')
    rows = {}
    exact = set()
    for value in ids:
        match = PATTERN.fullmatch(value) if isinstance(value, str) else None
        if match is None:
            raise ValueError(f'Unexpected identifier: {value!r}')
        kind, year, number, revision = match.groups()
        base = value.rsplit('-', 1)[0]
        row = (base, value, kind, int(year), int(number), int(revision))
        if row[-1] < 1:
            raise ValueError(f'Invalid revision: {value}')
        exact.add(value)
        if base not in rows or row[-1] > rows[base][-1]:
            rows[base] = row
    result = sorted(rows.values())
    report = {
        'raw_count': len(ids),
        'exact_duplicates': len(ids) - len(exact),
        'extra_revisions': len(exact) - len(result),
        'unique_count': len(result),
        'revised_count': sum(r[-1] > 1 for r in result),
        'max_revision': max(r[-1] for r in result),
        'by_kind': dict(sorted(Counter(r[2] for r in result).items())),
        'by_year': dict(sorted(Counter(r[3] for r in result).items())),
    }
    return result, report


def main():
    import requests
    import psycopg

    ROOT.mkdir(parents=True, exist_ok=True)
    snapshot = os.getenv('SNAPSHOT')
    if snapshot:
        raw = Path(snapshot).read_bytes()
        source = f'local snapshot: {Path(snapshot).name}'
    else:
        response = requests.get(API, timeout=(15, 120),
            headers={'User-Agent': 'ALT-OSINT-educational-dashboard'})
        response.raise_for_status()
        raw = response.content
        source = response.url

    rows, report = clean(json.loads(raw.decode('utf-8-sig')))
    now = dt.datetime.now(dt.timezone.utc)
    stamp = now.strftime('%Y%m%dT%H%M%S%fZ')
    report.update(source=source, api=API, processed_at=now.isoformat(),
                  sha256=hashlib.sha256(raw).hexdigest())
    (ROOT / f'alt_ids_{stamp}.json').write_bytes(raw)
    with (ROOT / f'alt_bulletins_{stamp}.csv').open('w', encoding='utf-8', newline='') as f:
        writer = csv.writer(f)
        writer.writerow(['base_id', 'full_id', 'kind', 'id_year', 'serial', 'revision'])
        writer.writerows(rows)

    # Only the bulletin and collection metadata tables are updated.
    with psycopg.connect(os.environ['DATABASE_URL']) as conn:
        with conn.cursor() as cur:
            cur.execute('''CREATE TABLE IF NOT EXISTS alt_bulletins (
                base_id text PRIMARY KEY, full_id text NOT NULL UNIQUE,
                kind text NOT NULL, id_year integer NOT NULL,
                serial integer NOT NULL, revision integer NOT NULL CHECK (revision > 0)
            )''')
            cur.execute('''CREATE TABLE IF NOT EXISTS alt_collection_info (
                singleton integer PRIMARY KEY CHECK (singleton = 1),
                processed_at timestamptz NOT NULL, source text NOT NULL,
                sha256 text NOT NULL, raw_count integer NOT NULL,
                exact_duplicates integer NOT NULL, extra_revisions integer NOT NULL,
                unique_count integer NOT NULL
            )''')
            cur.execute('TRUNCATE alt_bulletins, alt_collection_info')
            with cur.copy('COPY alt_bulletins (base_id, full_id, kind, id_year, serial, revision) FROM STDIN') as copy:
                for row in rows:
                    copy.write_row(row)
            cur.execute('''INSERT INTO alt_collection_info VALUES
                (1, %s, %s, %s, %s, %s, %s, %s)''',
                (now, source, report['sha256'], report['raw_count'],
                 report['exact_duplicates'], report['extra_revisions'], report['unique_count']))
            cur.execute('SELECT count(*) FROM alt_bulletins')
            if cur.fetchone()[0] != len(rows):
                raise RuntimeError('Database count mismatch')
    (ROOT / f'alt_report_{stamp}.json').write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(report, ensure_ascii=False, indent=2))
    print(f'Loaded {len(rows)} ALT bulletins into PostgreSQL.')


if __name__ == '__main__':
    main()
