#!/usr/bin/env python3
"""Seed fictional demo notifications for ntfy screenshots.

usage: seed-ntfy-demo.py <vars.json> <url>  (vars.json = `stackblaze variables list --reveal -o json`)
Publishes with NTFY_ADMIN_TOKEN; prints status codes only."""
import json, sys, time, requests
v = json.load(open(sys.argv[1]))
v = v.get('vars', v) if isinstance(v, dict) else v
if isinstance(v, list):
    v = {x.get('name') or x.get('key'): x.get('value') for x in v}
url = sys.argv[2].rstrip('/')
h = {'Authorization': 'Bearer ' + v['NTFY_ADMIN_TOKEN']}
msgs = [
    ('home-alerts', 'Front door opened', 'Motion sensor: hallway', '3', 'door'),
    ('home-alerts', 'Washing machine finished', 'Cycle took 1h 12m', '2', 'basket'),
    ('deploys', 'web-api v4.12.0 rolled out', 'All 3 replicas healthy in 41s', '3', 'rocket,production'),
    ('deploys', 'Build failed: billing-worker', 'Unit tests: 2 failed, 184 passed on main', '4', 'x,ci'),
    ('deploys', 'web-api v4.12.1 rolled out', 'Hotfix for invoice rounding, 3 replicas healthy', '3', 'white_check_mark,production'),
    ('backups', 'Nightly database backup started', 'orders-db, 14.2 GB', '2', 'floppy_disk'),
    ('backups', 'Disk usage above 85%', 'backup-01:/srv at 87% (412 GB free)', '4', 'warning'),
    ('backups', 'Nightly database backup done', 'orders-db: 14.2 GB in 6m 18s, checksum verified', '3', 'white_check_mark'),
    ('backups', 'Offsite sync complete', '2,481 files uploaded, 0 errors', '3', 'cloud'),
]
for topic, title, body, prio, tags in msgs:
    r = requests.post(f'{url}/{topic}', data=body.encode(), headers={**h, 'Title': title, 'Priority': prio, 'Tags': tags}, timeout=15)
    print(topic, r.status_code)
    time.sleep(1.2)
r = requests.post(f'{url}/backups', data=b'id,status\norders-db,ok\nusers-db,ok\n',
                  headers={**h, 'Filename': 'backup-report.csv', 'Title': 'Backup report attached', 'Tags': 'page_facing_up'}, timeout=15)
print('attachment', r.status_code)
