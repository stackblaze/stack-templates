#!/usr/bin/env python3
"""seed.py <vars.json> <url>: demo flows for screenshots/recording (idempotent by display name).
Only no-auth pieces (forms, schedule, text-helper, store, date-helper, webhook, code), so no step shows a
missing-connection warning. Submits the lead form a few times so Runs has history."""
import json, sys, time, urllib.request, urllib.error
vars_path, url = sys.argv[1], sys.argv[2].rstrip('/')
V = {v['name']: v['value'] for v in json.load(open(vars_path))['vars']}
API = url + '/api/v1'

def rq(m, p, b=None, t=None):
    r = urllib.request.Request(API + p, data=json.dumps(b).encode() if b is not None else None, method=m,
                               headers={'content-type': 'application/json', 'user-agent': 'stackblaze-seed',
                                        **({'authorization': 'Bearer ' + t} if t else {})})
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            body = resp.read()
            return json.loads(body) if body else None
    except urllib.error.HTTPError as e:
        raise SystemExit(f'{m} {p} -> {e.code} {e.read()[:300]}')

a = rq('POST', '/authentication/sign-in', {'email': V['ADMIN_EMAIL'], 'password': V['ADMIN_PASSWORD']})
T, PID = a['token'], a['projectId']
ver = {n: rq('GET', f'/pieces/@activepieces/piece-{n}', t=T)['version']
       for n in ['forms', 'schedule', 'text-helper', 'store', 'date-helper', 'webhook', 'tables']}

def piece(kind, name, display, pc, op, inp, nxt=None):
    s = {'type': kind, 'name': name, 'displayName': display, 'valid': True,
         'settings': {'pieceName': f'@activepieces/piece-{pc}', 'pieceVersion': ver[pc],
                      ('triggerName' if kind == 'PIECE_TRIGGER' else 'actionName'): op,
                      'input': inp, 'propertySettings': {}}}
    if kind != 'PIECE_TRIGGER':
        s['skip'] = False
        s['settings']['errorHandlingOptions'] = {'continueOnFailure': {'value': False}, 'retryOnFailure': {'value': False}}
    if nxt:
        s['nextAction'] = nxt
    return s

def code(name, display, src, inp, nxt=None):
    s = {'type': 'CODE', 'name': name, 'displayName': display, 'valid': True, 'skip': False,
         'settings': {'input': inp, 'sourceCode': {'code': src, 'packageJson': '{}'},
                      'errorHandlingOptions': {'continueOnFailure': {'value': False}, 'retryOnFailure': {'value': False}}}}
    if nxt:
        s['nextAction'] = nxt
    return s

SCORE = '''export const code = async (inputs) => {
  const domain = String(inputs.email || '').split('@')[1] || '';
  const freeMail = ['mail.example', 'inbox.example'].includes(domain);
  const size = Number(inputs.teamSize || 0);
  const score = (freeMail ? 10 : 40) + Math.min(size, 200) / 4;
  return { company: inputs.company, domain, score: Math.round(score), tier: score >= 60 ? 'hot' : score >= 35 ? 'warm' : 'cold' };
};'''
ORDER = '''export const code = async (inputs) => {
  const items = Array.isArray(inputs.items) ? inputs.items : [];
  const total = items.reduce((sum, it) => sum + Number(it.price || 0) * Number(it.qty || 1), 0);
  const units = items.reduce((n, it) => n + Number(it.qty || 1), 0);
  return { orderId: inputs.orderId, customer: inputs.customer, items: units,
           total: Math.round(total * 100) / 100, priority: total >= 500 ? 'express' : 'standard' };
};'''

# An "Orders" table (Activepieces Tables) that the order flow writes to.
ORDER_FLOW = 'New shop order: total and save'
tables = rq('GET', f'/tables?projectId={PID}&limit=100', t=T)['data']
tbl = next((x for x in tables if x['name'] == 'Orders'), None)
if not tbl:
    tbl = rq('POST', '/tables', {'projectId': PID, 'name': 'Orders'}, t=T)
    for i, (fn, ft) in enumerate([('Order', 'TEXT'), ('Customer', 'TEXT'), ('Items', 'NUMBER'), ('Total', 'NUMBER'), ('Shipping', 'TEXT')]):
        rq('POST', '/fields', {'tableId': tbl['id'], 'name': fn, 'type': ft, 'position': i}, t=T)
TABLE_EXT = tbl['externalId']

FLOWS = {
    'Lead intake: score and store': piece('PIECE_TRIGGER', 'trigger', 'Website lead form', 'forms', 'form_submission', {
        'waitForResponse': False,
        'inputs': [{'displayName': 'Name', 'type': 'text', 'description': '', 'required': True},
                   {'displayName': 'Email', 'type': 'text', 'description': '', 'required': True},
                   {'displayName': 'Company', 'type': 'text', 'description': '', 'required': True},
                   {'displayName': 'Seats', 'type': 'text', 'description': '', 'required': False}]},
        code('step_1', 'Score the lead', SCORE, {'email': '{{trigger.email}}', 'company': '{{trigger.company}}',
                                                  'teamSize': '{{trigger.seats}}'},
             piece('PIECE', 'step_2', 'Build the summary', 'text-helper', 'concat', {
                 'texts': ['{{trigger.name}} at {{step_1.company}}', 'score {{step_1.score}} ({{step_1.tier}})'], 'separator': ', '},
                 piece('PIECE', 'step_3', 'Add to the leads list', 'store', 'add_to_list', {
                     'key': 'leads', 'value': ['{{step_2}}'], 'ignore_if_exists': True, 'store_scope': 'COLLECTION'})))),
    'Weekday stand-up reminder': piece('PIECE_TRIGGER', 'trigger', 'Every weekday at 9:00', 'schedule', 'every_day', {
        'hour_of_the_day': 9, 'timezone': 'Europe/Berlin', 'run_on_weekends': False},
        piece('PIECE', 'step_1', 'Today\'s date', 'date-helper', 'get_current_date', {
            'timeFormat': 'YYYY-MM-DD', 'timeZone': 'Europe/Berlin'},
            piece('PIECE', 'step_2', 'Write the reminder', 'text-helper', 'concat', {
                'texts': ['Stand-up for {{step_1}}', 'Bluefin Outfitters team, 9:15 in the Harbor room'], 'separator': ': '},
                piece('PIECE', 'step_3', 'Save the reminder', 'store', 'put', {
                    'key': 'standup', 'value': '{{step_2}}', 'store_scope': 'COLLECTION'})))),
    ORDER_FLOW: piece('PIECE_TRIGGER', 'trigger', 'New order (webhook)', 'webhook', 'catch_webhook', {'authType': 'none'},
        code('step_1', 'Total the order', ORDER, {'orderId': '{{trigger.body.orderId}}', 'customer': '{{trigger.body.customer}}',
                                                  'items': '{{trigger.body.items}}'},
             piece('PIECE', 'step_2', 'Save to Orders', 'tables', 'tables-create-records', {
                 'table_id': TABLE_EXT, 'values': {},
                 'records': [{'Order': '{{step_1.orderId}}', 'Customer': '{{step_1.customer}}', 'Items': '{{step_1.items}}',
                              'Total': '{{step_1.total}}', 'Shipping': '{{step_1.priority}}'}]}))),
}

existing = {f['version']['displayName']: f for f in rq('GET', f'/flows?projectId={PID}&limit=100', t=T)['data']}
ids = {}
for name, trig in FLOWS.items():
    f = existing.get(name) or rq('POST', '/flows', {'displayName': name, 'projectId': PID}, t=T)
    rq('POST', f'/flows/{f["id"]}', {'type': 'IMPORT_FLOW', 'request': {'displayName': name, 'trigger': trig,
                                                                       'schemaVersion': None, 'notes': None}}, t=T)
    rq('POST', f'/flows/{f["id"]}', {'type': 'LOCK_AND_PUBLISH', 'request': {}}, t=T)
    ids[name] = f['id']
    print('flow', name, f['id'])
time.sleep(8)
leads = [('Maya Lindqvist', 'maya@northwind-labs.example', 'Northwind Labs', '120'), ('Jonas Weber', 'jonas.weber@mail.example', 'Weber Design', '3'),
         ('Priya Raman', 'priya@quantaledger.example', 'Quanta Ledger', '45'), ('Tomás Ortega', 'tomas@ortega-freight.example', 'Ortega Freight', '260')]
for n, e, c, s in leads:
    rq('POST', f'/webhooks/{ids["Lead intake: score and store"]}', {'name': n, 'email': e, 'company': c, 'seats': s})
for oid, cust, items in [('A-1042', 'Harbor & Pine Studio', [{'sku': 'desk', 'price': 349, 'qty': 2}, {'sku': 'lamp', 'price': 59, 'qty': 1}]),
                         ('A-1043', 'Maya Lindqvist', [{'sku': 'chair', 'price': 189, 'qty': 1}]),
                         ('A-1044', 'Quanta Ledger', [{'sku': 'shelf', 'price': 129, 'qty': 3}])]:
    rq('POST', f'/webhooks/{ids[ORDER_FLOW]}', {'orderId': oid, 'customer': cust, 'items': items})
    time.sleep(2)
time.sleep(20)
runs = rq('GET', f'/flow-runs?projectId={PID}&limit=50', t=T)['data']
print('runs', len(runs), sorted({r['status'] for r in runs}))
json.dump(ids, open(vars_path + '.seed', 'w'))
