#!/usr/bin/env python3
"""Seed a Discourse deploy with an invented community for screenshots.

Usage: seed-discourse-demo.py <vars.json> <url>
<vars.json> = `stackblaze variables list --reveal -o json` (needs ADMIN_PASSWORD).
Fictional project "Lumen Home" (open-source home automation hub). All names invented.
"""
import io, json, random, sys, time

import requests
from PIL import Image, ImageDraw

vars_path, url = sys.argv[1], sys.argv[2].rstrip('/')
raw = json.load(open(vars_path))
if isinstance(raw, dict):
    raw = raw.get('vars') or raw.get('variables') or raw
V = {i.get('name') or i.get('key'): i.get('value') for i in raw} if isinstance(raw, list) else raw
admin, pw = V.get('ADMIN_USERNAME') or 'forumadmin', V['ADMIN_PASSWORD']

s = requests.Session()
s.headers.update({'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest'})
s.headers['X-CSRF-Token'] = s.get(f'{url}/session/csrf.json').json()['csrf']
r = s.post(f'{url}/session.json', data={'login': admin, 'password': pw}); r.raise_for_status()
s.headers['X-CSRF-Token'] = s.get(f'{url}/session/csrf.json').json()['csrf']
r = s.post(f'{url}/admin/api/keys.json', json={'key': {'description': 'seed', 'username': None}})
r.raise_for_status()
key = r.json()['key']['key']
key_id = r.json()['key']['id']
api = requests.Session()
api.headers.update({'Api-Key': key, 'Accept': 'application/json'})


def as_user(u):
    api.headers['Api-Username'] = u
    return api


def call(method, path, user='system', **kw):
    for _ in range(6):
        r = as_user(user).request(method, f'{url}{path}', **kw)
        if r.status_code == 429:
            time.sleep(float(r.headers.get('Retry-After', 5)) + 1); continue
        if r.status_code >= 400:
            print('ERR', method, path, r.status_code, r.text[:300])
        return r
    return r


def site_setting(name, value):
    call('PUT', f'/admin/site_settings/{name}', data={name: value})


site_setting('title', 'Lumen Home Community')
site_setting('site_description', 'Help, ideas and show-and-tell for the Lumen Home open-source automation hub')
site_setting('short_site_description', 'Community forum')
site_setting('rate_limit_create_topic', 0)
site_setting('rate_limit_create_post', 0)
site_setting('max_topics_per_day', 1000)
site_setting('max_replies_in_first_day', 1000)
site_setting('newuser_max_replies_per_topic', 100)
site_setting('unique_posts_mins', 0)
site_setting('min_topic_title_length', 5)
site_setting('max_new_accounts_per_registration_ip', 0)

people = [
    ('maren_okafor', 'Maren Okafor'), ('tobiasvell', 'Tobias Vell'), ('priya.lund', 'Priya Lund'),
    ('jonas_reyes', 'Jonas Reyes'), ('ada_kwon', 'Ada Kwon'), ('felixhart', 'Felix Hart'),
    ('noor_selby', 'Noor Selby'), ('dmitri_ash', 'Dmitri Ash'),
]
colors = ['3AB54A', 'F7941D', '0E76BD', 'BF1E2E', '652D90', '25AAE1', '9EB83B', 'ED207B']
for i, (u, n) in enumerate(people):
    r = call('POST', '/users.json', data={'name': n, 'username': u, 'email': f'{u.replace(".", "")}@example.org',
                                         'password': 'Seed-' + ''.join(random.choices('abcdefghjkmnpqrstuvwxyz23456789', k=16)),
                                         'active': 'true', 'approved': 'true'})
    if r.ok and r.json().get('user_id'):
        uid = r.json()['user_id']
        call('PUT', f'/admin/users/{uid}/activate')
        call('PUT', f'/admin/users/{uid}/trust_level', data={'level': 2})

cats = {}
for name, color, desc in [
    ('Announcements', 'BF1E2E', 'Release notes and news from the Lumen Home team.'),
    ('Help', '0E76BD', 'Stuck on setup, a device or an automation? Ask here.'),
    ('Show and Tell', '3AB54A', 'Share your dashboards, automations and builds.'),
    ('Feature Requests', 'F7941D', 'Ideas for the hub, the app and integrations. Vote with likes.'),
    ('Integrations', '652D90', 'Zigbee, Matter, MQTT and every bridge in between.'),
]:
    existing = {c['name']: c['id'] for c in call('GET', '/categories.json').json()['category_list']['categories']}
    if name in existing:
        cats[name] = existing[name]; continue
    r = call('POST', '/categories.json', data={'name': name, 'color': color, 'text_color': 'FFFFFF'})
    if r.ok:
        cid = r.json()['category']['id']; cats[name] = cid
        # category description lives in its "About" topic
        topic_url = r.json()['category'].get('topic_url')
        if topic_url:
            t = call('GET', topic_url + '.json').json()
            pid = t['post_stream']['posts'][0]['id']
            call('PUT', f'/posts/{pid}.json', data={'post[raw]': desc})


def upload_image(user, title, palette):
    img = Image.new('RGB', (1200, 675), palette[0])
    d = ImageDraw.Draw(img)
    for k in range(6):
        x0 = 80 + k * 180
        h = random.randint(140, 420)
        d.rounded_rectangle([x0, 600 - h, x0 + 120, 600], radius=14, fill=palette[1 + k % (len(palette) - 1)])
    d.rounded_rectangle([60, 50, 1140, 130], radius=18, fill=(255, 255, 255))
    d.text((90, 78), title, fill=(40, 40, 40))
    buf = io.BytesIO(); img.save(buf, 'PNG'); buf.seek(0)
    r = call('POST', '/uploads.json', user=user, data={'type': 'composer', 'synchronous': 'true'},
             files={'file': ('dashboard.png', buf, 'image/png')})
    return r.json()['short_url']


topics = [
    ('Announcements', admin, 'Lumen Home 4.2 is out: faster automations and a new energy view',
     "Lumen Home 4.2 is rolling out today. Highlights:\n\n- Automations start about 40% faster on the hub\n- A new **Energy** view with per-room usage\n- Matter 1.3 devices pair from the app\n- Backups can go to any S3-compatible bucket\n\nUpdate from Settings > System > Updates. As always, tell us what breaks in #help.",
     [('maren_okafor', 'The energy view is great. Already found a fridge that never sleeps.'),
      ('tobiasvell', 'Updated two hubs, both came back in under a minute. Nice work.'),
      ('noor_selby', 'Is the S3 backup encrypted before upload?'),
      (admin, '@noor_selby yes, backups are encrypted on the hub with your backup passphrase before they leave it.')]),
    ('Show and Tell', 'priya.lund', 'My kitchen dashboard after six months of tweaking',
     "Finally happy with the wall tablet in the kitchen. Weather, the bin schedule, the dishwasher state and a big 'everyone out' button that turns off the lights and the coffee machine.\n\n{img}\n\nThe bin schedule comes from a calendar feed the council publishes. Happy to share the YAML.",
     [('jonas_reyes', 'The everyone-out button is genius. Please share the YAML!'),
      ('ada_kwon', 'What tablet is that, and how do you keep it from dimming?'),
      ('priya.lund', '@ada_kwon a cheap 10 inch Android tablet in kiosk mode, with the screen kept on by the presence sensor.')]),
    ('Help', 'felixhart', 'Zigbee motion sensor drops off every night around 2am',
     "One of my motion sensors disappears from the network every night at about 2am and comes back after I press the button on it. Hub is on 4.2, coordinator is a USB stick on a short extension cable. Other sensors in the same room are fine. Any ideas?",
     [('dmitri_ash', 'Battery? Some sensors go flaky below 30% long before they report low.'),
      ('maren_okafor', 'Check whether it routes through a smart plug that is on a schedule. If the plug turns off at 2am the sensor loses its parent.'),
      ('felixhart', '@maren_okafor that was it. The heater plug turns off at 2am. Moved the sensor and it has stayed online for three nights.')]),
    ('Feature Requests', 'jonas_reyes', 'Let automations wait for a condition, not just a fixed delay',
     "Right now an automation can only wait a fixed time. I would love a 'wait until' step, for example: wait until the front door is closed, then lock it, with a timeout.",
     [('tobiasvell', 'Yes please. I fake this with three automations today.'),
      ('priya.lund', 'A timeout branch would be important too, so it can notify you if the condition never happens.')]),
    ('Integrations', 'ada_kwon', 'MQTT bridge: publishing sensor history to an external broker',
     "Has anyone set up the MQTT bridge to publish to a broker outside the house? I want the temperature history on a small server at my allotment cabin.",
     [('dmitri_ash', 'Works fine over TLS. Use a dedicated user on the broker and only allow the topics you publish.'),
      ('noor_selby', 'If the link is flaky, turn on the bridge queue so messages are kept while it is down.')]),
    ('Help', 'noor_selby', 'How do I move my hub to a new SD card without re-pairing?',
     "My SD card is getting old. Can I move everything to a new card, including the Zigbee network, without pairing all forty devices again?",
     [('felixhart', 'Take a full backup, flash the new card, restore the backup during setup. The network key is in the backup so devices rejoin by themselves.')]),
    ('Show and Tell', 'tobiasvell', 'Greenhouse automation: vents, misting and a frost alarm',
     "Spring project done. The greenhouse vents open above 26 degrees, misting runs on a humidity threshold, and I get a phone alert if it drops below 3 degrees at night.",
     [('ada_kwon', 'Which actuator do you use for the vents?'),
      ('tobiasvell', '@ada_kwon a 12 V linear actuator with a relay board, controlled over ESPHome.')]),
    ('Feature Requests', 'dmitri_ash', 'Dark theme for the wall dashboard',
     "The dashboard is very bright at night. A dark theme that switches at sunset would be lovely.",
     [('maren_okafor', 'Plus one, ideally per dashboard so the kitchen one can stay light.')]),
]
palette = [(18, 32, 47), (58, 181, 74), (37, 170, 225), (247, 148, 29), (237, 32, 123)]
created = []
latest = call('GET', '/latest.json?per_page=100').json()['topic_list']['topics']
for cat, author, title, body, replies in topics:
    for t in latest:
        if t['title'] == title:
            call('DELETE', f"/t/{t['id']}.json", user=admin)
    if '{img}' in body:
        body = body.replace('{img}', f'![kitchen dashboard|690x388]({upload_image(author, "Kitchen dashboard", palette)})')
    r = call('POST', '/posts.json', user=author, data={'title': title, 'raw': body, 'category': cats.get(cat)})
    if not r.ok:
        continue
    tid = r.json()['topic_id']; created.append(tid)
    for ru, rb in replies:
        rr = call('POST', '/posts.json', user=ru, data={'topic_id': tid, 'raw': rb})
        if rr.ok:
            for liker in random.sample([p[0] for p in people], 3):
                if liker != ru:
                    call('POST', '/post_actions.json', user=liker, data={'id': rr.json()['id'], 'post_action_type_id': 2})
# pin the release announcement
if created:
    call('PUT', f'/t/{created[0]}/status.json', user=admin, data={'status': 'pinned_globally', 'enabled': 'true'})
call('DELETE', f'/admin/api/keys/{key_id}.json', user=admin)
print('seeded topics:', created)
