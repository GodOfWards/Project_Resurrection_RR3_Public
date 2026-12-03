#!/usr/bin/env python3
"""Checks the site's WTT pages (issue #362): tools/prr_site/wtt-card.html
(home page card) and the WTT tab of tools/prr_site/index.html, in a real
browser against rr3_cc_server.py's own /prr/api/ answers (v6.15) with
made-up data (no game, no box):
- the card shows the live week's track, cars, "Ends in", drivers, the top
  10 (a held time as its previous best; testers left out), the 8 bands
  and last week's winner; names with a player page are links; "Full
  board" goes to the week's board; it hides itself without a live WTT and
  when the API fails (an older CC: 401);
- the tab (#wtt) shows the live week's top 10 with gaps and dates, More
  adds the next 100 rows, the week list links to past weeks, #wtt/<old
  week> shows its final board, an unknown week says "Not found.", and a
  401 from an older CC doesn't log the visitor out.
- the pages' API calls send the site's cookies: the test server answers
  like the live site's Anubis bot check (an HTML page) to a call without
  its pass cookie, as the card's old credentials "omit" did (2026-11-16).
- the dashboard leaves the site theme's header alone (2026-11-18): served
  with a minima-like header in front, as on /dashboard/, its menu link
  keeps its class and gets no margin, and the body no max-width.
Needs Node with Playwright (the cloud sessions have it: require('playwright')).

Usage: python3 tools/tests/prr_site_wtt_test.py
"""
import http.server
import json
import os
import subprocess
import sys
import tempfile
import threading
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.join(HERE, "..", "prr_site")
sys.path.insert(0, os.path.join(HERE, ".."))
import rr3_cc_server as server  # noqa: E402

DAY = 86400
LIVE, PREV = 83510, 74842
CAR = 194
STATE = {"api": True}


def setup(now):
    d = tempfile.mkdtemp()
    prizes = os.path.join(d, "prize-events.csv")
    with open(prizes, "w") as f:
        f.write("event_id,start,end,start_utc,end_utc,lts_index\n")
        f.write(f"{PREV},{now - 8 * DAY},{now - DAY},,,\n{LIVE},{now - DAY},{now + 6 * DAY - 3600},,,\n")
    server.PRIZES[0] = server.PrizeList(prizes, os.path.join(d, "sent.json"))
    server.WTT_PLAN[0] = server.load_wtt_plan(os.path.join(HERE, "..", "..", "tables", "wtt-plan.csv"))
    keys = [f"a:{i:04x}" for i in range(1, 151)]
    members = {k: 1000 + i for i, k in enumerate(keys, 1)}
    with open(os.path.join(d, "m.json"), "w") as f:
        json.dump({"next": 2000, "members": members}, f)
    with open(os.path.join(d, "u.json"), "w") as f:
        json.dump({k: f"Driver{i}" for i, k in enumerate(keys, 1)}, f)
    times = server.Times(os.path.join(d, "t.json"), None, "PRR", True, server_key=b"k" * 32,
                         members_path=os.path.join(d, "m.json"), usernames_path=os.path.join(d, "u.json"))
    live = {k: {"name": "x", "time_ms": 90000 + i * 250, "car": CAR, "pr": 51.2, "t": now - 3600}
            for i, k in enumerate(keys)}
    live[keys[1]] = {"name": "x", "time_ms": 80000, "car": CAR, "pr": 51.2, "t": now - 60, "held": ["t2"],
                     "prev": {"name": "x", "time_ms": 90100, "car": CAR, "pr": 51.2, "t": now - 7200}}
    times.data = {str(LIVE): live,
                  str(PREV): {keys[5]: {"name": "x", "time_ms": 70000, "car": CAR, "pr": 51.2, "t": now - 5 * DAY}}}
    times.testers = frozenset({members[keys[2]]})
    store = server.OmpStore(None, None, b"k" * 32)
    store.pids[store.pid(members[keys[0]])] = members[keys[0]]
    friends = server.Friends(os.path.join(d, "s.json"), os.path.join(d, "f.json"))
    return times, store, friends, {CAR: "Lamborghini Gallardo LP560 GT3"}


def serve(times, store, friends, car_names):
    card = open(os.path.join(SITE, "wtt-card.html"), encoding="utf-8").read()
    home = ("<!doctype html><html><head><meta charset='utf-8'><title>home</title></head>"
            "<body style='background:#2b2b2b;color:#eee'><p>Welcome</p>" + card
            + "<h1>Home Menu</h1><p><a href='/docs'>Game Documentation</a></p><br><br><hr>"
            "<h2 class='post-list-heading'>Recent News</h2></body></html>").encode()
    dash = open(os.path.join(SITE, "index.html"), "rb").read()
    # like devel's Jekyll page: the theme's header (minima) before the dashboard's content
    dash = dash.replace(b"<body>\n", b"<body>\n<header class='site-header'><nav class='site-nav'>"
                        b"<a class='page-link' href='/about/'>About Us</a></nav></header>\n", 1)

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def do_GET(self):
            u = urllib.parse.urlsplit(self.path)
            if u.path.startswith("/prr/") and "anubis-pass=1" not in (self.headers.get("Cookie") or ""):
                # like the live site's Anubis: no pass cookie -> its challenge page, HTML, 200
                code, extra, out, ctype = 200, {}, b"<!doctype html><title>Making sure you're not a bot!</title>", \
                    "text/html; charset=utf-8"
            elif u.path.startswith("/prr/"):
                if not STATE["api"] and u.path.startswith("/prr/api/wtt"):
                    code, extra, data = 401, {}, {"error": "not logged in"}
                else:
                    code, extra, data, _info = server.web_answer(
                        "GET", u.path, urllib.parse.parse_qs(u.query), self.headers, b"", "9.9.9.9", times,
                        friends, store=store, car_names=car_names)
                out, ctype = json.dumps(data).encode(), "application/json"
            elif u.path == "/":
                code, extra, out, ctype = 200, {"Set-Cookie": "anubis-pass=1; Path=/"}, home, "text/html; charset=utf-8"
            elif u.path == "/dashboard/":
                code, extra, out, ctype = 200, {"Set-Cookie": "anubis-pass=1; Path=/"}, dash, "text/html; charset=utf-8"
            else:
                code, extra, out, ctype = 404, {}, b"", "text/plain"
            self.send_response(code)
            for k, v in extra.items():
                self.send_header(k, v)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

    httpd = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


NODE = r"""
const { chromium } = require('playwright');
const base = process.argv[1], prev = Number(process.argv[2]), live = Number(process.argv[3]);
const ok = (c, m) => { if (!c) { console.error('FAIL: ' + m); process.exit(1); } };
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1200, height: 900 } });
  const errors = [];
  p.on('pageerror', (e) => errors.push(String(e)));
  // --- home card
  await p.goto(base + '/');
  await p.waitForSelector('#prr-wtt:not([hidden])');
  const t = (s) => p.textContent(s);
  ok((await t('#prr-wtt-track')) === 'Catalunya GP', 'track ' + await t('#prr-wtt-track'));
  ok((await t('#prr-wtt-cars')).includes('Lotus Type 125'), 'cars');
  ok(/^Ends in 5d 2[23]h$/.test(await t('#prr-wtt-left')), 'left ' + await t('#prr-wtt-left'));
  ok((await t('#prr-wtt-drivers')) === '149 drivers', 'drivers ' + await t('#prr-wtt-drivers'));
  const rows = await p.$$eval('#prr-wtt-top tr', (rs) => rs.map((r) => [...r.cells].map((c) => c.textContent)));
  ok(rows.length === 5, 'top 5: ' + rows.length);
  ok(rows[0].join('|') === '1|Driver1|1:30.000', 'row 1 ' + rows[0]);
  ok(rows[1][1] === 'Driver2' && rows[1][2] === '1:30.100', 'held shows previous best ' + rows[1]);
  ok(!rows.some((r) => r[1] === 'Driver3'), 'tester left out');
  ok(await p.$eval('#prr-wtt-top tr a', (a) => a.getAttribute('href')).then((h) => h.startsWith('/dashboard/#player/')), 'link');
  ok((await p.$$('#prr-wtt-top tr a')).length === 1, 'one link only');
  ok((await p.$$('#prr-wtt-bands tr')).length === 8, 'bands');
  ok((await t('#prr-wtt-prev')) === 'Last week (Laguna Seca): Driver6, 1:10.000 in the Lamborghini Gallardo LP560 GT3', 'prev ' + await t('#prr-wtt-prev'));
  ok((await p.getAttribute('#prr-wtt-full', 'href')) === '/dashboard/#wtt/' + live, 'full link');
  const box = await p.$eval('#prr-wtt', (e) => getComputedStyle(e).float);
  ok(box === 'right', 'floats right on a wide screen');
  await p.screenshot({ path: process.argv[4] + '/card.png' });
  await p.setViewportSize({ width: 390, height: 800 });
  ok((await p.$eval('#prr-wtt', (e) => getComputedStyle(e).float)) === 'none', 'full width on a phone');
  await p.waitForFunction(() => document.getElementById('prr-wtt').getBoundingClientRect().top
    > document.querySelector('h1').getBoundingClientRect().top, null, { timeout: 3000 }).catch(() => {});
  const order = await p.evaluate(() => {
    const y = (e) => e.getBoundingClientRect().top;
    return [y(document.querySelector('h1')), y(document.getElementById('prr-wtt')), y(document.querySelector('hr'))];
  });
  ok(order[0] < order[1] && order[1] < order[2], 'phone: Home Menu, then the card, then Recent News ' + order);
  await p.screenshot({ path: process.argv[4] + '/card-phone.png', fullPage: true });
  await p.setViewportSize({ width: 1200, height: 900 });
  await p.waitForFunction(() => document.getElementById('prr-wtt').getBoundingClientRect().top
    < document.querySelector('h1').getBoundingClientRect().bottom, null, { timeout: 3000 }).catch(() => {});
  const wide = await p.evaluate(() => document.getElementById('prr-wtt').getBoundingClientRect().top
    < document.querySelector('h1').getBoundingClientRect().bottom);
  ok(wide, 'wide again: the card is back beside Home Menu');
  // a phone that opens the page at its own width (no resize)
  const ph = await b.newPage({ viewport: { width: 390, height: 800 } });
  await ph.goto(base + '/');
  await ph.waitForSelector('#prr-wtt:not([hidden])');
  const o2 = await ph.evaluate(() => {
    const y = (e) => e.getBoundingClientRect().top;
    return [y(document.querySelector('h1')), y(document.getElementById('prr-wtt')), y(document.querySelector('hr'))];
  });
  ok(o2[0] < o2[1] && o2[1] < o2[2], 'phone load: Home Menu, then the card, then Recent News ' + o2);
  await ph.close();
  // --- dashboard tab
  await p.goto(base + '/dashboard/#wtt');
  await p.waitForFunction(() => document.querySelectorAll('#wtt-rows tr').length > 1);
  ok((await t('#wtt-head')) === 'Weekly Time Trial: Catalunya GP', 'head ' + await t('#wtt-head'));
  ok((await t('#wtt-tag')).includes('149 drivers · live now'), 'tag ' + await t('#wtt-tag'));
  let n = (await p.$$('#wtt-rows tr')).length;
  ok(n === 10, 'first page: top 10 ' + n);
  const r2 = await p.$$eval('#wtt-rows tr:nth-child(2) td', (c) => c.map((x) => x.textContent));
  ok(r2[4] === '+0:00.100' && /^\d{4}-\d\d-\d\d$/.test(r2[5]), 'gap and date ' + r2);
  ok(!(await p.isHidden('#wtt-more')), 'More shown');
  await p.click('#wtt-more');
  await p.waitForFunction(() => document.querySelectorAll('#wtt-rows tr').length === 110);
  const r11 = await p.$$eval('#wtt-rows tr:nth-child(11) td', (c) => c.map((x) => x.textContent));
  ok(r11[0] === '11', 'More continues at rank 11 ' + r11);
  await p.click('#wtt-more');
  await p.waitForFunction(() => document.querySelectorAll('#wtt-rows tr').length === 149);
  ok(await p.isHidden('#wtt-more'), 'More hidden at the end');
  const weeks = await p.$$eval('#wtt-weeks tr', (rs) => rs.map((r) => r.textContent));
  ok(weeks.length === 2 && weeks[0].includes('live now') && weeks[1].includes('Laguna Seca'), 'weeks ' + weeks);
  ok((await p.getAttribute('#prr nav a.on', 'data-tab')) === 'wtt', 'nav');
  const head = await p.$eval('.site-nav a', (a) => [a.className, getComputedStyle(a).marginRight,
    getComputedStyle(document.body).maxWidth]);
  ok(head[0] === 'page-link' && head[1] === '0px' && head[2] === 'none', 'theme header untouched ' + head);
  await p.screenshot({ path: process.argv[4] + '/tab.png' });
  await p.click('#wtt-weeks tr:nth-child(2) a');
  await p.waitForFunction(() => document.getElementById('wtt-head').textContent.includes('Laguna'));
  ok((await t('#wtt-tag')).includes('final board'), 'old week');
  ok((await p.$$('#wtt-rows tr')).length === 1, 'old week rows');
  await p.goto(base + '/dashboard/#wtt/99999');
  await p.waitForFunction(() => document.getElementById('msg').textContent !== '');
  ok((await t('#msg')) === 'Not found.', 'unknown week ' + await t('#msg'));
  ok(errors.length === 0, 'page errors ' + errors);
  console.log('ok');
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""

NODE_OFF = r"""
const { chromium } = require('playwright');
const base = process.argv[1];
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage();
  await p.goto(base + '/');
  await p.waitForTimeout(800);
  if (!(await p.isHidden('#prr-wtt'))) { console.error('FAIL: card shown without the API'); process.exit(1); }
  await p.goto(base + '/dashboard/#wtt');
  await p.waitForFunction(() => document.getElementById('msg').textContent !== '');
  const msg = await p.textContent('#msg');
  if (msg !== 'The WTT board is not on the server yet.') { console.error('FAIL: msg ' + msg); process.exit(1); }
  console.log('ok');
  await b.close();
})().catch((e) => { console.error(e); process.exit(1); });
"""


def node(script, *args):
    r = subprocess.run(["node", "-e", script, *map(str, args)], capture_output=True, text=True, timeout=120)
    if r.returncode != 0 or r.stdout.strip() != "ok":
        sys.exit(f"node: {r.stdout}{r.stderr}")


def main():
    import time
    now = int(time.time())
    times, store, friends, cars = setup(now)
    httpd = serve(times, store, friends, cars)
    base = f"http://127.0.0.1:{httpd.server_address[1]}"
    shots = os.environ.get("PRR_SHOTS") or tempfile.mkdtemp()
    node(NODE, base, PREV, LIVE, shots)
    STATE["api"] = False
    node(NODE_OFF, base)
    httpd.shutdown()
    print(f"prr_site_wtt_test: ok (screenshots in {shots})")


if __name__ == "__main__":
    main()
