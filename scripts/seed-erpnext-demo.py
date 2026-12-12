#!/usr/bin/env python3
"""Seed an ERPNext deploy with demo data for screenshots and demos.

Usage: ADMIN_PASSWORD=... python3 seed-erpnext-demo.py <app url>

Completes the setup wizard if needed (company "Cedarline Furniture Co.", USD,
America/New_York), then creates items, customers, suppliers, quotations, sales
orders and about six months of submitted sales and purchase invoices, paying
most of them. All names are invented. Safe to rerun: it skips existing records
and only adds invoices when there are fewer than 20.
"""
import datetime as dt
import http.cookiejar
import json
import os
import random
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

BASE = sys.argv[1].rstrip('/')
PASSWORD = os.environ['ADMIN_PASSWORD']
COMPANY, ABBR = 'Cedarline Furniture Co.', 'CFC'
random.seed(7)

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def req(method, path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    r = urllib.request.Request(BASE + path, data=body, method=method,
                               headers={'Content-Type': 'application/json', 'Accept': 'application/json'})
    try:
        with opener.open(r, timeout=300) as resp:
            return json.loads(resp.read() or b'{}')
    except urllib.error.HTTPError as e:
        raise SystemExit(f'{method} {path} -> HTTP {e.code}: {e.read()[:400]!r}')


def call(method, **kw):
    return req('POST', '/api/method/' + method, kw).get('message')


def get_list(doctype, filters=None, fields=('name',), limit=500):
    q = urllib.parse.urlencode({'filters': json.dumps(filters or {}), 'fields': json.dumps(list(fields)),
                                'limit_page_length': limit})
    return req('GET', f'/api/resource/{urllib.parse.quote(doctype)}?{q}')['data']


def exists(doctype, name):
    return bool(get_list(doctype, {'name': name}))


def insert(doc):
    return req('POST', '/api/resource/' + urllib.parse.quote(doc['doctype']), doc)['data']


def setup_complete():
    rows = call('frappe.client.get_list', doctype='Installed Application', parent='Installed Applications',
                fields=['app_name', 'is_setup_complete'])
    return any(r['app_name'] == 'erpnext' and r['is_setup_complete'] for r in rows)


call('login', usr='Administrator', pwd=PASSWORD)
today = dt.date.today()

if not setup_complete():
    print('running the setup wizard')
    call('frappe.desk.page.setup_wizard.setup_wizard.setup_complete', args=json.dumps({
        'language': 'English', 'country': 'United States', 'timezone': 'America/New_York', 'currency': 'USD',
        'full_name': 'Dana Whitfield', 'email': 'dana@cedarline.example', 'company_name': COMPANY,
        'company_abbr': ABBR, 'chart_of_accounts': 'Standard', 'fy_start_date': f'{today.year}-01-01',
        'fy_end_date': f'{today.year}-12-31', 'setup_demo': 0}))
    for _ in range(120):
        if setup_complete():
            break
        time.sleep(5)
    else:
        raise SystemExit('setup wizard did not complete')
company = get_list('Company', fields=('name', 'abbr'))[0]
COMPANY, ABBR = company['name'], company['abbr']
print('company:', COMPANY)

ITEMS = [  # code, name, group, selling rate, buying rate
    ('OAK-DESK-140', 'Oak Writing Desk 140 cm', 'Desks', 649, 380),
    ('WAL-DESK-160', 'Walnut Executive Desk 160 cm', 'Desks', 1189, 720),
    ('SIT-STAND-120', 'Sit-Stand Desk Frame 120 cm', 'Desks', 529, 310),
    ('ERG-CHAIR-MESH', 'Ergonomic Mesh Task Chair', 'Seating', 389, 205),
    ('LOUNGE-CHAIR-FELT', 'Felt Lounge Chair', 'Seating', 459, 260),
    ('STOOL-ASH-65', 'Ash Counter Stool 65 cm', 'Seating', 149, 78),
    ('SHELF-BIRCH-5', 'Birch Bookshelf, 5 Shelves', 'Storage', 279, 150),
    ('CAB-LAT-3D', 'Lateral File Cabinet, 3 Drawers', 'Storage', 349, 190),
    ('TBL-CONF-240', 'Conference Table 240 cm', 'Tables', 1890, 1120),
    ('TBL-CAFE-80', 'Round Cafe Table 80 cm', 'Tables', 239, 125),
    ('LAMP-ARC-BRASS', 'Brass Arc Floor Lamp', 'Lighting', 219, 105),
    ('PANEL-ACOUSTIC', 'Acoustic Wall Panel Set', 'Accessories', 189, 92),
]
CUSTOMERS = [
    ('Brightwater Dental Group', 'Commercial'), ('Kestrel Analytics', 'Commercial'),
    ('Maple Row Co-working', 'Commercial'), ('Harbor Point Architects', 'Commercial'),
    ('Juniper Street Cafe', 'Commercial'), ('Northfield Public Library', 'Government'),
    ('Summit Ridge Realty', 'Commercial'), ('Bluebird Learning Center', 'Non Profit'),
    ('Ironwood Law Partners', 'Commercial'), ('Tidewater Clinic', 'Commercial'),
]
SUPPLIERS = [('Greenleaf Timber Mills', 'Raw Material'), ('Larkspur Upholstery', 'Raw Material'),
             ('Copperline Lighting Works', 'Hardware'), ('Quarry Hill Logistics', 'Services')]

for group in sorted({i[2] for i in ITEMS}):
    if not exists('Item Group', group):
        insert({'doctype': 'Item Group', 'item_group_name': group, 'parent_item_group': 'All Item Groups'})
for code, name, group, sell, buy in ITEMS:
    if not exists('Item', code):
        insert({'doctype': 'Item', 'item_code': code, 'item_name': name, 'item_group': group, 'stock_uom': 'Nos',
                'is_stock_item': 0, 'standard_rate': sell, 'valuation_rate': buy,
                'description': name})
for name, group in CUSTOMERS:
    if not exists('Customer', name):
        cg = group if exists('Customer Group', group) else 'Commercial'
        insert({'doctype': 'Customer', 'customer_name': name, 'customer_type': 'Company', 'customer_group': cg,
                'territory': 'United States' if exists('Territory', 'United States') else 'All Territories'})
for name, group in SUPPLIERS:
    if not exists('Supplier', name):
        sg = group if exists('Supplier Group', group) else 'All Supplier Groups'
        insert({'doctype': 'Supplier', 'supplier_name': name, 'supplier_group': sg})
print('masters ready')


def lines(n):
    picks = random.sample(ITEMS, n)
    return [{'item_code': c, 'qty': random.choice([1, 2, 2, 3, 4, 6, 8, 10, 12]), 'rate': s}
            for c, _, _, s, _ in picks]


fy_start = dt.date(today.year, 1, 1)
if len(get_list('Sales Invoice', {'docstatus': 1})) < 20:
    print('creating sales invoices')
    for k in range(30):
        days_ago = int(180 * (1 - k / 30)) + random.randint(0, 5)
        posting = max(today - dt.timedelta(days=days_ago), fy_start)
        cust = random.choice(CUSTOMERS)[0]
        inv = insert({'doctype': 'Sales Invoice', 'customer': cust, 'company': COMPANY,
                      'set_posting_time': 1, 'posting_date': str(posting),
                      'due_date': str(posting + dt.timedelta(days=30)),
                      'items': lines(random.randint(1, 4)), 'docstatus': 1})
        # Pay most invoices older than five weeks, and a few recent ones.
        if days_ago > 35 and random.random() < 0.85 or days_ago <= 35 and random.random() < 0.3:
            pe = call('erpnext.accounts.doctype.payment_entry.payment_entry.get_payment_entry',
                      dt='Sales Invoice', dn=inv['name'])
            pay_date = min(posting + dt.timedelta(days=random.randint(5, 28)), today)
            pe.update({'posting_date': str(pay_date), 'reference_no': f'ACH-{random.randint(100000, 999999)}',
                       'reference_date': str(pay_date), 'docstatus': 1})
            insert(pe)

if len(get_list('Purchase Invoice', {'docstatus': 1})) < 5:
    print('creating purchase invoices')
    for k in range(10):
        posting = max(today - dt.timedelta(days=int(170 * (1 - k / 10))), fy_start)
        sup = random.choice(SUPPLIERS[:3])[0]
        items = [{'item_code': c, 'qty': random.choice([5, 10, 20]), 'rate': b}
                 for c, _, _, _, b in random.sample(ITEMS, random.randint(2, 4))]
        insert({'doctype': 'Purchase Invoice', 'supplier': sup, 'company': COMPANY, 'set_posting_date': 1,
                'posting_date': str(posting), 'bill_date': str(posting), 'bill_no': f'INV-{random.randint(10000, 99999)}',
                'due_date': str(posting + dt.timedelta(days=45)), 'items': items, 'docstatus': 1})

if not get_list('Quotation'):
    print('creating quotations and sales orders')
    for cust, _ in CUSTOMERS[:4]:
        insert({'doctype': 'Quotation', 'quotation_to': 'Customer', 'party_name': cust, 'company': COMPANY,
                'transaction_date': str(today - dt.timedelta(days=random.randint(1, 10))),
                'valid_till': str(today + dt.timedelta(days=20)), 'items': lines(random.randint(2, 4)),
                'docstatus': 1})
    for cust, _ in CUSTOMERS[4:8]:
        insert({'doctype': 'Sales Order', 'customer': cust, 'company': COMPANY,
                'transaction_date': str(today - dt.timedelta(days=random.randint(1, 12))),
                'delivery_date': str(today + dt.timedelta(days=random.randint(7, 21))),
                'items': lines(random.randint(1, 3)), 'docstatus': 1})

si = get_list('Sales Invoice', {'docstatus': 1}, ('status',))
print('sales invoices:', len(si), {s: sum(1 for r in si if r['status'] == s) for s in {r['status'] for r in si}})
print('done')
