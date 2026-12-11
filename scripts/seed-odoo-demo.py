#!/usr/bin/env python3
"""Seed an Odoo (services/odoo) deploy with invented demo data for screenshots.

usage: ODOO_ADMIN_PASSWORD=... python3 seed-odoo-demo.py <app url>

Installs CRM, Sales and Invoicing, renames the company, and creates customers,
products, a CRM pipeline, quotations / confirmed orders and posted invoices.
Every name is invented. Safe to re-run: it skips when the seed marker exists.
"""
import json, os, random, sys, time, urllib.request, http.cookiejar

URL = sys.argv[1].rstrip('/')
PASSWORD = os.environ['ODOO_ADMIN_PASSWORD']
DB = os.environ.get('ODOO_DB', 'odoo')
jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
random.seed(7)


def rpc(path, params, timeout=900):
    body = json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params, 'id': 1}).encode()
    req = urllib.request.Request(URL + path, data=body, headers={'Content-Type': 'application/json'})
    with opener.open(req, timeout=timeout) as r:
        d = json.loads(r.read())
    if 'error' in d:
        raise RuntimeError(d['error'].get('data', {}).get('message') or d['error'])
    return d['result']


def login():
    jar.clear()
    return rpc('/web/session/authenticate', {'db': DB, 'login': 'admin', 'password': PASSWORD})['uid']


def call(model, method, *args, **kwargs):
    return rpc('/web/dataset/call_kw', {'model': model, 'method': method, 'args': list(args), 'kwargs': kwargs})


def install(names):
    mods = call('ir.module.module', 'search_read', [['name', 'in', names]], fields=['state'])
    todo = [m['id'] for m in mods if m['state'] != 'installed']
    if not todo:
        return
    try:
        call('ir.module.module', 'button_immediate_install', todo)
    except Exception as e:  # the edge can time out while the install goes on
        print('install call:', str(e)[:100])
    for _ in range(120):
        time.sleep(10)
        try:
            login()
            mods = call('ir.module.module', 'search_read', [['name', 'in', names]], fields=['state'])
            if all(m['state'] == 'installed' for m in mods):
                return
        except Exception:
            pass
    raise SystemExit('module install did not finish')


uid = login()
if call('ir.config_parameter', 'get_str', 'stackblaze.demo_seeded'):
    print('already seeded')
    sys.exit(0)

print('installing CRM, Sales, Invoicing')
install(['crm', 'sale_management', 'account'])
uid = login()

company = call('res.users', 'read', [uid], ['company_id'])[0]['company_id'][0]
call('res.company', 'write', [company], {'name': 'Larkspur Design Co.', 'email': 'hello@larkspur.example',
                                         'street': '18 Harbor Lane', 'city': 'Portland', 'zip': '97209'})
# tour_enabled off: no onboarding tour pointers in the screenshots.
call('res.users', 'write', [uid], {'name': 'Jordan Vale', 'email': 'jordan@larkspur.example', 'tour_enabled': False})

customers = ['Brightwater Hotels', 'Cedar & Pine Cafe', 'Kestrel Analytics', 'Maplestone Dental', 'Orchard Lane Bakery',
             'Pioneer Coworking', 'Quayside Architects', 'Riverbend Clinic', 'Silverleaf Books', 'Tidewater Yoga Studio',
             'Willow Creek Library', 'Harborview Realty']


def get_or_create(model, name, vals):
    # Re-runs after a partial seed reuse what is already there.
    found = call(model, 'search', [['name', '=', name]], limit=1)
    return found[0] if found else call(model, 'create', dict(vals, name=name))


partners = {n: get_or_create('res.partner', n, {'is_company': True,
                                               'email': 'office@' + n.lower().replace(' & ', '-').replace(' ', '') + '.example',
                                               'city': random.choice(['Portland', 'Seattle', 'Boise', 'Eugene', 'Tacoma'])})
            for n in customers}

products = [('Oak Meeting Table', 1850), ('Ergonomic Task Chair', 420), ('Acoustic Wall Panel', 135),
            ('Pendant Lamp, Brass', 240), ('Standing Desk', 780), ('Lounge Sofa, 3 Seat', 2350),
            ('Interior Design Consultation (hour)', 95), ('Installation Service (day)', 640)]
prod = {n: get_or_create('product.product', n, {'list_price': p, 'sale_ok': True,
                                               'type': 'service' if '(' in n else 'consu'})
        for n, p in products}

stages = call('crm.stage', 'search_read', [], fields=['name', 'is_won'], order='sequence')
opps = [('Lobby refresh', 'Brightwater Hotels', 18500), ('Cafe seating, 40 seats', 'Cedar & Pine Cafe', 9600),
        ('Analyst floor, 24 desks', 'Kestrel Analytics', 26400), ('Waiting room redesign', 'Maplestone Dental', 7200),
        ('Bakery counter and lighting', 'Orchard Lane Bakery', 5400), ('Phone booths and panels', 'Pioneer Coworking', 12800),
        ('Studio meeting rooms', 'Quayside Architects', 15200), ('Patient lounge', 'Riverbend Clinic', 8900),
        ('Reading nook', 'Silverleaf Books', 3600), ('Studio acoustics', 'Tidewater Yoga Studio', 4300),
        ('Children\'s corner', 'Willow Creek Library', 6100), ('Show office', 'Harborview Realty', 11700),
        ('Second floor fit-out', 'Kestrel Analytics', 31000), ('Terrace furniture', 'Brightwater Hotels', 14200)]
for i, (name, cust, rev) in enumerate(opps):
    stage = stages[i % len(stages)]
    if call('crm.lead', 'search', [['name', '=', name], ['partner_id', '=', partners[cust]]], limit=1):
        continue
    # A lead in a Won stage keeps probability 100 (Odoo 20 refuses otherwise).
    call('crm.lead', 'create', {'name': name, 'type': 'opportunity', 'partner_id': partners[cust],
                                'expected_revenue': rev,
                                'probability': 100 if stage['is_won'] else random.choice([20, 40, 60, 80]),
                                'priority': random.choice(['0', '1', '2', '3']),
                                'stage_id': stage['id']})

orders = []
for cust in customers[:10]:
    lines = [[0, 0, {'product_id': prod[p], 'product_uom_qty': q}]
             for p, q in random.sample([(n, random.randint(1, 8)) for n, _ in products], 3)]
    orders.append(call('sale.order', 'create', {'partner_id': partners[cust], 'order_line': lines}))
for so in orders[:7]:
    call('sale.order', 'action_confirm', [so])

# Invoice four confirmed orders and post the invoices.
for so in orders[:4]:
    moves = call('sale.advance.payment.inv', 'create', {'advance_payment_method': 'delivered'},
                 context={'active_model': 'sale.order', 'active_ids': [so], 'active_id': so})
    call('sale.advance.payment.inv', 'create_invoices', [moves],
         context={'active_model': 'sale.order', 'active_ids': [so], 'active_id': so})
draft = call('account.move', 'search', [['move_type', '=', 'out_invoice'], ['state', '=', 'draft']])
if draft:
    call('account.move', 'action_post', draft)

call('ir.config_parameter', 'set_str', 'stackblaze.demo_seeded', '1')
print(f'seeded: {len(partners)} customers, {len(prod)} products, {len(opps)} opportunities, '
      f'{len(orders)} orders, {len(draft)} invoices')
