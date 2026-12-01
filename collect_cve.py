import hashlib
import json
import os
import re
import time
from pathlib import Path

import requests
import psycopg

ROOT = Path('/app/data')
API = 'https://rdb.altlinux.org/api/errata/packages_updates'
PU = re.compile(r'(ALT-PU-(\d{4})-\d+)(?:-\d+)?')
CVE = re.compile(r'CVE-\d{4}-\d{4,}')
LEVELS = {'LOW', 'MEDIUM', 'HIGH', 'CRITICAL'}


def base_id(value):
    m = PU.fullmatch(value)
    if not m:
        raise ValueError(f'Unexpected package bulletin: {value!r}')
    return m.group(1)


def parse_batch(doc, requested):
    wanted = {base_id(i): i for i in requested}
    found = {}
    links = set()
    for item in doc['packages_updates']:
        base = base_id(item['id'])
        if base not in wanted:
            raise ValueError(f'Unrequested bulletin: {base}')
        package = item['pkg_name']
        year = int(PU.fullmatch(base).group(2))
        row = (base, year, package)
        if base in found and found[base] != row:
            raise ValueError(f'Conflicting package: {base}')
        found[base] = row
        for v in item['vulns']:
            vid = v['id'].strip().upper()
            if not CVE.fullmatch(vid):
                continue
            valid = v['is_valid'] is True
            severity = str(v['severity']).strip().upper()
            if not valid or severity not in LEVELS:
                severity = 'UNKNOWN'
            links.add((base, vid, severity, valid))
    return list(found.values()), list(links)


def main():
    sample = os.getenv('CVE_SAMPLE', '0') == '1'
    with psycopg.connect(os.environ['DATABASE_URL']) as conn:
        ids = [r[0] for r in conn.execute('''
            SELECT full_id FROM alt_bulletins
            WHERE kind = 'PU' ORDER BY id_year, serial
        ''')]
    if not ids:
        raise RuntimeError('No PU records in alt_bulletins')
    if sample:
        ids = ids[-5:]
    batch_size = 200
    cache = ROOT / 'cve_cache'
    cache.mkdir(parents=True, exist_ok=True)
    all_packages = []
    all_links = []
    n = (len(ids) + batch_size - 1) // batch_size
    with requests.Session() as session:
        session.headers['User-Agent'] = 'ALT-OSINT-educational-dashboard'
        for start in range(0, len(ids), batch_size):
            batch = ids[start:start + batch_size]
            key = hashlib.sha256('\n'.join(batch).encode()).hexdigest()
            path = cache / f'{key}.json'
            if path.exists():
                raw = path.read_bytes()
            else:
                response = session.post(
                    API, params={'exclude_json': 'true'},
                    json={'errata_ids': batch}, timeout=(20, 180)
                )
                if response.status_code == 429:
                    raise RuntimeError('API rate limit; stop and resume later; Retry-After: ' + str(response.headers.get('Retry-After')))
                response.raise_for_status()
                raw = response.content
                time.sleep(2)
            packages, links = parse_batch(json.loads(raw), batch)
            if not path.exists():
                tmp = path.with_suffix('.tmp')
                tmp.write_bytes(raw)
                tmp.replace(path)
            all_packages.extend(packages)
            all_links.extend(links)
            print(f'Batch {start // batch_size + 1}/{n}: {len(packages)}/{len(batch)} bulletins, {len(links)} CVE records', flush=True)
    all_links = sorted(set(all_links))
    received = {p[0] for p in all_packages}
    missing = sorted({base_id(i) for i in ids} - received)
    report = {
        'requested': len(ids), 'received': len(received),
        'missing': len(missing), 'missing_ids': missing,
        'unique_cve': len({r[1] for r in all_links if r[3]}),
        'valid_cve_links': len({(r[0], r[1]) for r in all_links if r[3]}),
        'invalid_cve_links': len({(r[0], r[1]) for r in all_links if not r[3]}),
        'source': API, 'sample': sample,
    }
    (ROOT / ('cve_sample_report.json' if sample else 'cve_report.json')).write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k != 'missing_ids'}, indent=2), flush=True)
    if sample:
        return
    if not received:
        raise RuntimeError('No package data received; database not changed')
    with psycopg.connect(os.environ['DATABASE_URL']) as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS alt_cve_packages (
            bulletin_id text PRIMARY KEY, id_year integer NOT NULL,
            package_name text NOT NULL)''')
        conn.execute('''CREATE TABLE IF NOT EXISTS alt_cve_links (
            bulletin_id text NOT NULL, cve text NOT NULL,
            severity text NOT NULL, is_valid boolean NOT NULL,
            PRIMARY KEY (bulletin_id, cve, severity, is_valid))''')
        conn.execute('TRUNCATE alt_cve_links, alt_cve_packages')
        with conn.cursor() as cur:
            with cur.copy('COPY alt_cve_packages FROM STDIN') as cp:
                for row in all_packages:
                    cp.write_row(row)
            with cur.copy('COPY alt_cve_links FROM STDIN') as cp:
                for row in all_links:
                    cp.write_row(row)
        conn.execute('CREATE INDEX IF NOT EXISTS alt_cve_links_cve_idx ON alt_cve_links(cve)')
    print('CVE tables loaded successfully', flush=True)


if __name__ == '__main__':
    main()
