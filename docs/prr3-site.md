# The public site `site.example.org` and the PRR dashboard (summary)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

`site.example.org` is the project's public site: a Jekyll site with the
default `minima` theme, served through Cloudflare. Its source is **not in
this repo**. It runs on devel's box as `jekyll serve` (root,
127.0.0.1:4000) behind Caddy's `http://:8444` block
(server-box.md), and devel maintains it.

**Status (2026-11-06):** the results and friends page (#360) is a page of
that site, **`https://site.example.org/dashboard/`** (devel, in the site's
layout and menu). Its login and API stay under `/prr/` (#359 R10, live
since 2026-11-06). The old page address `/prr/` redirects to the dashboard
(Caddy block below, live since 2026-11-06 ~01:45; `/var/www/prr` removed).

## How the pieces fit

| Address | Served by | What |
|---|---|---|
| `/dashboard/` | Jekyll (devel's page) | the page: Results, Players, My races, Friends |
| `/prr/api/*`, `/prr/login` | `rr3_cc_server.py` (CC), through Caddy | the API and the in-game login |
| `/prr/api/replays`, `/prr/api/replay/<id>` | CC v5.99 (#691), public | OMP race replays from MP's files ([multiplayer.md](multiplayer.md) "Race replays") |
| `/prr/api/trackline/<track_id>` | CC v7.24 (#1565), public | a track's node line and road edges from `tables/track-lines.csv` ([track-lines.md](track-lines.md)) |
| `/replay/` (proposed) | Jekyll (devel's page, from `tools/prr_site/replay.html`) | the replay list and player (#691 step 3); the dashboard's race detail links to it |
| `/prr/api/stats`, `/prr/api/admin/stats` | CC v6.05 (#739); public, admin | metrics history: online over time, days, busiest-times heatmap ([metrics.md](metrics.md)) |
| `/stats/` (proposed) | Jekyll (devel's page, from `tools/prr_site/stats.html`) | the Stats page (#739): online now and today, players online over time, busiest times, races and players per day; admins also see refusals and builds |
| `/prr/api/wtt`, `/prr/api/wtt/weeks`, `/prr/api/wtt/<event>` | CC v6.15 (#362), public | the WTT board: the live week (track, cars, end, bands, top 10), last week's winner, every past week ([community-leaderboard-server.md](community-leaderboard-server.md) "WTT board on the site"); read by the home card and the dashboard's WTT tab (below) |
| `/prr`, `/prr/`, `/prr/index.html` | Caddy | redirect to `/dashboard/` (`?login=failed` kept) |
| `https://rr3-upload.example.org/prr/…` | Caddy | redirect to the same path on prr3 (the game's login URL) |

- **The login cookie** (`prr_session`) has `Path=/prr/`, so browsers send
  it only to `/prr/…`. The page therefore calls the API at the absolute
  path `/prr/api/…` from `/dashboard/`. The same site means no CORS. An
  API under `/dashboard/api/` would never get the cookie.
- **The in-game login** opens `https://rr3-upload.example.org/prr/login?…`
  (built into the lib). Caddy redirects it to prr3, CC sets the cookie and
  sends the browser to `/prr/` (or `/prr/?login=failed`), and Caddy sends
  that on to `/dashboard/`. Confirmed in game on 2026-11-06: the login
  lands on `/dashboard/`, logged in (#259).
- **No framing:** CC's `/prr/` answers (v5.44) and the dashboard (Caddy
  `header` lines below) say `Content-Security-Policy: frame-ancestors
  'none'` and `X-Frame-Options: DENY`. The in-game browser opens the page
  as a page of its own, so it is not affected.

## Updating the page

The page's source is `tools/prr_site/index.html` in this repo (it also
works on its own, opened at any address on prr3). Devel's Jekyll page holds
a copy of its **body**: everything from `<h1>Project Resurrection</h1>`
to the end of the `<script>`, with his own `<style>` changes. After a
change to the repo file, devel pastes the new body into the Jekyll page
(keep the `fetch("/prr/api/" + path, …)` line as it is). Checked
2026-11-06: devel's copy matches the repo's body line for line apart from
that `fetch` line, which the repo now has too, and his CSS. Checked again
2026-11-09: the body matched the repo's (before the Live box) apart from
one comment line (`// --- OMP invites (#427) ---…`, devel's kept).

**What to paste (since 2026-11-18):** the page's content is wrapped in
`<div id="prr">…</div>` and every rule in its `<style>` is scoped to
`#prr` (`#prr h1`, `#prr nav a`, …); the script only touches `#prr nav a`
and `#prr section`. Before this, the bare rules (`body { max-width: 48em;
font-family: sans-serif … }`, `nav a`, `footer`) and the script's
`nav a` loop (which cleared the class of every `<nav>` link, so the
theme's `page-link` class too) also hit the theme's header and footer:
on `/dashboard/` the menu was narrower, yellow, in another font and
spaced wider, and wrapped under the logo. The Jekyll page is now:
front matter and devel's comment, then the repo file's `<style>` block
(replacing the old one), then everything from `<div id="prr">` to the end
of the `<script>` (the `</head>` and `<body>` lines between them are not
pasted). Old CSS kept on the live page must be scoped to `#prr` too.

**Match tags at the start of a line.** The repo file's own comment
(top of the file) mentions `<style>` and `<div id="prr">`, so a script
that cuts at their first occurrence starts inside the comment and puts
its text on the page (happened 2026-11-18, fixed the same day; see
server-box.md). Cut at `\n<style>` and
`\n<div id="prr">`, and check that the result holds one
`<div id="prr">` and no comment text.

**Where it lives:** `/var/www/website/dashboard/index.html` (root, Jekyll
front matter `layout: page`, `title: PRR Results and Friends`, then devel's
comment and `<style>`, then the body). `jekyll serve` rebuilds
`/var/www/website/_site/dashboard/index.html` from it within seconds.
Backups of the page: `/srv/website-backups/`.

**`/docs`: club rounds' starting grid, 2026-12-13 03:06 UTC (Tom; PR #1685, #1269 decision 20):** from `main` at `020e7be`, in the server bundle `v748.tgz` (`ae3b29a9e713f758782bc6fbd9a80c1c`, `site/`). `/var/www/website/docs/index.markdown` ← `docs/website/docs.markdown` (`5fb37ebd…`), `sudo cmp` OK, 200. Backup `/srv/website-backups/site-20261213-0306/`.

**Club starting grid on the dashboard, 2026-12-13 00:19 UTC (Tom; PR #1681, #1269 decision 20):** from `main` at `910ab8b`, in the server bundle `v747.tgz` (`f2d88b00c88b677aad4fa6c1f14f99ad`, `site/`), unpacked in `~/deploys/v747/site` (`md5sum -c` OK). `/var/www/website/dashboard/index.html` built with `build-dashboard.py` (live header of 21 lines and 1 trailing line kept; `dashboard-part.html` `9f51ed63…` from `tools/prr_site/index.html`), 2927 lines, `sudo cmp` OK, 200. Backup `/srv/website-backups/site-20261213-0019/`.

**`/replay/` with the track's own line, and `/server`, 2026-12-09 14:27 UTC (Tom; PRs #1574, #1576, #1577, #1565):** from `main` at `c2fd4ef`, in the server bundle `v725.tgz` (`f671642b…`, `site/`). `/var/www/website/replay/index.html` rebuilt with `build-replay.py` (front matter `layout: page`, `title: PRR Race Replays` kept, then `replay.html` `949d518c…` style lines 51–81 and body 84–601): 553 lines; the page asks `/prr/api/trackline/<track>` (CC v7.24+) and draws the road (edges, centre line, lap line), falling back to the race outline; list text "kept 14 days, club rounds 90 days". `/var/www/website/server/index.markdown` ← `docs/website/server.markdown` (`2405b429…`: replay retention and cap). Both `sudo cmp` OK, 644, 200. Backup `~/website-backups/site-20261209-1427/{replay,server}/`. Undo: copy them back.

**`/replay/` zoom, pan and follow, clean page, 2026-12-09 12:53 UTC (Tom; PR #1566, #1565 part 1):** from `main` at `e006360`, sent as `site-replay.tgz` (`b13e1049727ef800fe88fc573913d13e`; `replay.html` `08825e3c…`, deploy helper `build-replay.py` `6daba029…`), unpacked in `~/deploys/site-replay` (`md5sum -c` OK). The live page was garbled from an earlier paste (part of the header comment missing, two `<style>` blocks, a stray `</head><body>`), so it was rebuilt clean: only its Jekyll front matter kept (`layout: page`, `title: PRR Race Replays`), then `replay.html`'s `<style>` block (lines 48–78) and body (`<h1>` to the last `</script>`, lines 81–552): 507 lines, `sudo cmp` OK, 644, `/replay/` 200. New on the page: wheel/pinch zoom, drag to pan, Fit, follow a car (tap it on the map or its row), keys `+` `-` `F` `Esc`. With CC v7.22 (#1564) the Sebring replay `20261209-120142-731` has its track outline. Backup `~/website-backups/site-20261209-1253/replay/index.html` (the garbled page). Undo: copy it back.

**Command boxes readable on the dark theme, 2026-12-04 ~12:20 UTC (Tom; devel's theme file, devel to be told):** fenced code blocks (`/server`, `/termux`, `/adb`, `/manual-install`, `/migrate`, `/getting_started`, …) showed black lines inside a light grey box: devel's `_sass/minima/_base.scss` (lines ~151–170) makes `pre` and `code` `#000000`, but minima's `syntax-highlighting` (from the gem, imported last) gives `.highlighter-rouge .highlight` `#eef` and token colours made for a light page. Fix: 8 lines appended to the end of `/var/www/website/_sass/minima.scss`, after its `@import`s (so they win over the syntax colours), marked `// PRR (2026-12-04): dark command boxes`: `.highlighter-rouge .highlight, .highlight` black with `#f0f0f0` text, `pre > code` transparent, comments `#9a9a9a`, strings `#ffb3a7`, keywords and operators `#f0f0f0`, names and variables `#8cc8ff`, numbers `#7fd6c2`. Sent as one base64 line, md5 `1d444c916455477a4b557315fe10133c` checked before writing; Jekyll rebuilt `/assets/main.css` within 30 s (`8cc8ff` found). Backup `~/website-backups/minima.scss.before-code-*`. Undo: copy it back with sudo (Jekyll rebuilds by itself).

**Home Menu, /server, /migrate and guide fixes, 2026-12-04 11:54 UTC (Tom; PRs #1442, #1444 and the public-repo and devel-build doc changes):** from `main` at `20f4a85`, sent as `site1204.tgz` (`984d62dc780b2ad2bb55442ebcc5a3a4`), unpacked in `~/deploys/site1204` (`md5sum -c` OK). `/var/www/website/index.html` ← `docs/website/index.html` (`10178f95…`: Home Menu titles 20px, "Host your own server" item, "Source code" item removed; 10 lines changed against the live page, so no live-only edits were lost); `/var/www/website/<page>/index.markdown` for `faq` (`da0b6904…`: open source answer with the public repo link), `getting_started` (`1bbd611a…`), `adb` (`d742da62…`) and `manual-install` (`b5d70ef1…`: devel builds install over develified.apk with Update); **new** `migrate/index.markdown` (`49e439dd…`, "Move from EA's game", `/migrate/`) and `server/index.markdown` (`edd2adc3…`, "Host your own server", `/server/`; held on 12-03 until the public repository existed, now linked from the Home Menu), both `show_in_topbar: false`, folders 755, files 644. All seven `sudo cmp` OK, all 200 locally after a minute; the home page shows the server item. Not changed (already current): `/docs`, `/troubleshoot`, `/staff-troubleshoot`, `/termux`, `/known-issues`. `docs/website/documentation.md` is not a site page and was not copied. Backup: `~/website-backups/site-20261204-1154/` (`index.html` and the four replaced pages). Undo: copy them back and `sudo rm -r /var/www/website/migrate /var/www/website/server`.

**Clubs v1.1, Race Team walls, stats reasons and guide pages, 2026-12-03 17:35 UTC (Tom; PRs #1324, #1325, #1330, #1335, #1344, #1350, #1356, #1361):** from `main` at `ba2d4585`, in the server bundle `v704.tgz` (`6e4c5b45ba74e604f216b752a93aaf03`, `site/`), unpacked in `~/deploys/v704/site` (`md5sum -c` OK). `/var/www/website/dashboard/index.html` built with `build-dashboard.py` (live header of 21 lines and 1 trailing line kept, then `dashboard-part.html` `d969117e…`: clubs track and car group search, greyed waiting groups, Admin tab Race Team walls, proof column only when requests carry one), 2620 lines. `/var/www/website/stats/index.html` built with a deploy helper `build-stats.py` (live front matter of 6 lines kept, then `tools/prr_site/stats.html` `b6fc8622…` from its line-start `<style>` to `</style>` and from `<h1>` to the last `</script>`: admin refusal columns from CC's `refused_reasons`), 351 lines. `/var/www/website/<page>/index.markdown` ← `docs/website/<page>.markdown`: `docs` (`a941c7ef…`: clubs and championships; first shared-races week "coming soon"), `faq` (`c780a39a…`), `getting_started` (`e949c536…`: in-joke console script removed, #1344), `troubleshoot` (`677da1c4…`), `staff-troubleshoot` (`485f01f0…`: clubs and car groups). All seven `sudo cmp` OK, mode 644, all 200 locally after a minute. CC v7.04 (clubs v1.2, walls API) was already running. **Not deployed:** `/server` (new self-host page, #1379/#1382): it tells readers to run `rr3_repoint.py` and other tools that are not public yet; held until they are (Tom to decide). Backup: `~/website-backups/site-20261203-1735/<page>/` (`index.html` for dashboard and stats, `index.markdown` for the rest). Undo: copy each back to `/var/www/website/<page>/`.

**Rooms tab and Clubs tab, 2026-12-01 18:39 UTC (Tom; #1280 Rooms card in its own tab, #1308 clubs v1 site):** from `main` at `38f6d7e3`, sent as `prr-site-2026-12-01.tgz` (`368653b6db90889a885c703438bcaeb7`), unpacked in `~/deploys/prr-site-2026-12-01` (`md5sum -c` OK). `/var/www/website/dashboard/index.html` built with `tools/prr_site/build-dashboard.py` (live header of 21 lines and 1 trailing line kept, then `dashboard-part.html` `3e231402…`: the Rooms tab, the Clubs tab with club, championship and round pages, the club admin dashboard and the Admin tab club tools), 2457 lines (was 1760). `sudo cmp` OK, `/dashboard/` 200. CC v6.90 (clubs API) was already running. `/docs` not updated: its latest change (#1288) describes the #1212 shared C+B week, which isn't running yet. Backup: `~/website-backups/site-20261201-1839/dashboard/index.html`. Undo: copy it back.

**Rooms: player docs and Create a room, 2026-11-29 ~22:12 UTC (Tom; PRs #1234, #1235, player rooms #1228):** from `main` at `36d9ca6`, sent as `prr-site-2026-11-29.tgz` (`e051d32d39f22a74f868214947d9e175`), unpacked in `~/deploys/prr-site-2026-11-29` (`md5sum -c` OK). `/var/www/website/docs/index.markdown` ← `docs/website/docs.markdown` (`7872b05d…`: 3.10 Rooms, ROOMS tab, the league step, team rooms, how to make your own room). `/var/www/website/dashboard/index.html` built with `tools/prr_site/build-dashboard.py` (live header of 21 lines and 1 trailing line kept, then `dashboard-part.html` `5afde0cf…` from `tools/prr_site/index.html`: Create a room, Close room, private rooms, admin Delete, the league hint), 1751 lines. Both `sudo cmp` OK, `/dashboard/` and `/docs/` 200, `/docs/` contains "Make your own room". Gotcha: the builder's first check refused the build because devel's header comment (lines 7–21) is a copy of the repo file's comment; the check now looks at the new part only. Backups: `~/website-backups/site-20261129-2211/{docs/index.markdown,dashboard/index.html}`. Undo: copy them back.

**Game Documentation for b62, FAQ and b62 sweep, 2026-11-28 (Tom; PR #1203):** from `main` at `0b6ca14`, sent as `prr-site-2026-11-28.tgz` (`327c933b8594822f583e5f56b329f0b3`), unpacked in `~/deploys/prr-site-2026-11-28` (all 9 files `md5sum -c` OK). Replaced `/var/www/website/<page>/index.markdown` for `docs` (`2b685d6d…`: every b62 feature, (untested) marks, sections 1.6–1.7, 2.3, 3.8–3.15, 4.10–4.14, part 5), `faq` (`712d3ad9…`), `troubleshoot` (`b4ab0f2a…`), `known-issues` (`e7cca832…`), `staff-troubleshoot` (`ca45279e…`), `adb` (`8e0860ef…`: b62 download and md5), `termux` (`d13a3a1f…`), `manual-install` (`4d13edcd…`); new `/var/www/website/assets/gearbox-zones.png` (`00103d87…`, the tap-zone picture in `/docs` 5.2). All eight pages 200 locally and the same as the pack (`sudo cmp`); `/troubleshoot/` serves `b62-stable`; the picture 200 once copied (Jekyll copies `assets/` into `_site/assets/`). Gotcha: long multi-line pastes got garbled in the terminal (one loop ran without `manual-install`, the picture line didn't run), so `troubleshoot` and the picture were copied again by single lines; check every file with `sudo cmp` after a deploy, since `cmp -s` reports an unreadable file as different. The re-copied `troubleshoot/index.markdown` came out `-rw-r-----` (root only) and was set back to 644. Backups: `~/website-backups/site-20261128-0247/<page>/index.markdown` (the old `/docs` is also still in `/var/www/website/docs/index.markdown.bak`). Undo: copy each back to `/var/www/website/<page>/index.markdown` and `sudo rm /var/www/website/assets/gearbox-zones.png`.

**Home menu and top bar (darkblox), 2026-11-27 (Tom; PR #1183):** from `main` at `fb4f732`, sent as `prr-site-2026-11-27.tgz` (`8243134d3b98158dd9e94b4dfc175901`): `/var/www/website/index.html` (`c1d23f4b…`: Home Menu Getting started, Online dashboard, FAQ, Something not working?, Game Documentation; bold on hover), `getting_started/index.markdown` (`bd9ab93b…`: section 1.3 Installing on iPhone, `show_in_topbar: false`), `faq/index.markdown` (`ed3efca4…`: `show_in_topbar: false`). Dashboard front matter (devel's, not in the repo) changed on the box: `title: PRR Results and Friends` → `title: Online dashboard` plus `show_in_topbar: true`; the deploy coordinator's dashboard pastes keep the front matter (everything above the first line-start `<style>`), so this survives them. Top bar checked from outside: **About Us · Online dashboard · Documentation · Troubleshooting**; all four pages 200. Backups: `~/website-backups/site-20261127-<time>/` (index, getting_started, faq, dashboard).

**Dashboard restyle, 2026-11-26 (Tom; PR #1166):** devel's front matter and comment kept (everything above the live file's first `<style>` line), then the restyled style block and page body (`dashboard-part.html` `c4b4aa2c…` from commit `1ea3c5f`). Checked live from outside on 2026-11-27 (new tiles and colours); the deploy coordinator has since pasted `main`'s body at `fb4f732` (`c9d2019c…`, CC v6.70 night). Backup: `~/website-backups/dashboard-20261126-<time>/index.html`.

**FAQ and guide fixes, 2026-11-26 (Tom; PRs #1159, #1161):** from `main` at `9934a73`, sent as `prr-site-2026-11-26b.tgz` (`2cfc98e5617c4f80ad682322512faaee`). New `/var/www/website/faq/index.markdown` (`b81e3b84…`, `show_in_topbar: true`: the top bar now reads About Us, Getting Started, FAQ, Documentation, Troubleshooting); `/var/www/website/index.html` (`61acb68b…`, the Home Menu's "How do I…?" → `/faq/` link on); `troubleshoot` (`44ea87f5…`), `staff-troubleshoot` (`22ca45ea…`), `known-issues` (`6b80cbf4…`), `manual-install` (`9854d3d8…`): age check, zip wording, Android 16 splash. All six 200 locally; checked from outside: FAQ in the top bar and the home menu, `/faq/` content, `/troubleshoot/` Race Teams text. Backups of the five replaced files: `~/website-backups/site-20261126-<time>/`. Undo: copy them back and `sudo rm -r /var/www/website/faq`.

**Home Menu and log size limit, 2026-11-26 (Tom; PRs #1142, #1151):** from `main` at `f7968d7`, sent as `prr-site-2026-11-26.tgz` (`ceff525d6d7f11d398dc8c5d7787b403`). `/var/www/website/index.html` ← `docs/website/index.html` (`7e5e90dc1f04f41e663c8e83d8553f5d`: the new Home Menu, five links with one line each; WTT card unchanged), and `/var/www/website/<page>/index.markdown` for `termux` (`cdc41b37…`), `adb` (`8bf959f2…`), `troubleshoot` (`cbd978f0…`), `staff-troubleshoot` (`a6d6f4bd…`), `known-issues` (`8c87552c…`): the log recording with a size limit. All six 200 locally; checked from outside: the home page shows the new menu, `/termux/` has `-r 4096 -n 1`, `/known-issues/` the `rr3-live.txt` row. Backups of all six: `~/website-backups/site-20261126-<time>/`. Undo: copy them back.

**Player troubleshooting page and `/staff-troubleshoot`, 2026-11-17 (Tom, PR #908):** from `main` at `1c1daae`, sent as `prr-site-troubleshoot.tgz` (`b7c5aab384842c1d87efa9838db04e17`). `/var/www/website/troubleshoot/index.markdown` replaced by the players' page (`080ea5f8f9b257a2e83ff8e26d5f6450`, `show_in_topbar: true`: "Troubleshooting" is now in the top menu); new `/var/www/website/staff-troubleshoot/index.markdown` with the helpers' page (`4cde42d97df7e56cde368c94cface160`, unlisted). Both 200 locally and on `https://site.example.org/` (titles "Troubleshooting" and "Troubleshooting guide (helpers)", checked from outside). Backup of the old helpers' page: `~/website-backups/troubleshoot-20261117-<time>/troubleshoot.markdown`. Undo: copy it back and `sudo rm -r /var/www/website/staff-troubleshoot`. Helpers to be told their link is now `/staff-troubleshoot`.

**Player guide pages, 2026-11-17 (Tom; PRs #894, #896, #897, #898, #900, #901):** the six `docs/website/*.markdown` from `main` at `40bea86` (after #901), sent as `prr-site-pages.tgz` (`f641146d1823941c54a2aef9dbbfe415`) and saved as `/var/www/website/<page>/index.markdown` with sudo: `troubleshoot` (`9db86985…`, updated), `getting_started` (`5886e7db…`, updated; its source is now in the repo), and new `termux` (`65a89e36…`), `known-issues` (`58182b0a…`), `adb` (`bb4f9c39…`), `manual-install` (`2851e8f7…`). New pages gave 404 until Jekyll's rebuild (about a minute), then 200; all six answer 200 locally and on `https://site.example.org/<page>/` (checked from outside). Backups of the two pages replaced: `~/website-backups/site-pages-20261117-<time>/` (`troubleshoot.markdown`, `getting_started.markdown`). Undo: copy those back; `sudo rm -r /var/www/website/<page>` for the new ones. Not in the top menu (`show_in_topbar: false`), except Getting Started. devel's site: devel to be told.

**Home welcome text, menu name and spacing, 2026-11-17 ~21:00 UTC (Tom):** (1) `/var/www/website/index.html` → `752195d6999c2c7b5b13dccd7742bada`: the welcome sentence is now "Welcome to the official website for one of the leading Real Racing 3 revival projects, Project Resurrection. You can see the announcements, look through the guides, take a quick look at what's happening online, get our latest updates and more here!" (backup `~/website-backups/home-index.html.20261117-*`). (2) `docs/index.markdown` line 3 `title: Game Documentation` → `title: Documentation` (the menu takes page titles; no `header_pages` in `_config.yml`; backup `~/website-backups/docs-index.markdown.*`). (3) `_sass/minima/_layout.scss` line 45: desktop gap between menu links `margin-right: 20px` → `12px`, then (2026-11-18) → `8px`, plus `font-size: 0.9em;` in the same `.site-nav .page-link` rule (also applies inside the phone menu), so the menu fits next to the logo at medium window widths (it wrapped at ~790 px); backups `~/website-backups/minima-layout.scss.*`. devel's site: devel to be told. Also seen: `troubleshoot/index.markdown` is root-only readable (`sudo chmod 644` if needed). 

**Troubleshooting page, 2026-11-16 ~13:13 UTC (Tom, #850):** `docs/website/troubleshoot.markdown` from `main` (`7f7f5dbf8e691911969e7b40493f56e1`) saved as `/var/www/website/troubleshoot/index.markdown` (new folder, root-owned, sudo); permalink `/troubleshoot/`, `show_in_topbar: false` (not in the top menu). Jekyll rebuilt within ~1 min (a check right after the copy still gave 404); `_site/troubleshoot/index.html` built 13:13, local `/troubleshoot/` 200; Tom checked it on his phone (~13:20 UTC): the table-of-contents links work. devel's site: devel to be told. Undo: `sudo rm -r /var/www/website/troubleshoot`.

**WTT pages updated to #834, 2026-11-16 ~04:15 UTC (Tom):** `/var/www/website/index.html` → `055fca1c46cf4b6c8b29df8bc2aecb10` (WTT card with the Anubis cookie fix, no frame); `/var/www/website/dashboard/index.html` → `a08a786f91ca742b305e646cabd0244f` (WTT tab shows the top 10 first, no frames on cards). These replace the 03:46 md5s below; backups of the originals stay `/srv/website-backups/{home,dashboard}-index.html.20261116-0345`. CC v6.17 (with v6.15's WTT API) is live, and Tom saw the home card. `main` matches the live pages once #834 is merged.

**WTT site pages installed, 2026-11-16 ~03:46 UTC (Tom, #362):** `/var/www/website/index.html` → `a3e5d97f6242bd535f60ccfadfc1ca96` (devel's home + `tools/prr_site/wtt-card.html` from `main` after #826; the jsonplaceholder test script removed); `/var/www/website/dashboard/index.html` → `4d8ea511cd5b55fe8bae3e29124cbecc` (devel's front matter and comment + `main`'s `index.html` CSS and body after #828, with the WTT tab #816). Backups `/srv/website-backups/{home,dashboard}-index.html.20261116-0345`; Jekyll rebuilt (live 03:46:10). Until CC v6.15+ is live, `/prr/api/wtt` answers 401: the home card stays hidden and the tab says "not on the server yet".

**Getting Started download link, 2026-11-16 ~03:07–03:20 UTC (Tom):** `/var/www/website/getting_started/index.markdown` line 110: the whole phrase "download our custom APK from here" is now the link (was only "here"; still `https://rr3-apk.example.org/rr3-b57.apk`), and a stray `))` became `)`. Backups `~/website-backups/getting_started-link.bak` and `…20261116-0307-link`; checked live with curl. This is the page `/update` redirects to (#783, server-box.md), so **when b58 ships, this APK address must change too**. devel's page: devel to be told.

**Getting Started page, 2026-11-10 (Tom):** `/var/www/website/getting_started/index.markdown` (root-owned, edited with sudo). Removed "2.1) Prompt for additional xMB % asset download" (a MEGA link to `asset_list_base.txtCache.txt` with "replace in .depot"): its front-matter `21-name`/`21-handle`, the TOC row and the h3+div block. Visible labels renumbered 2.2–2.6 → 2.1–2.5 (2.5.1/2.5.2 → 2.4.1/2.4.2); front-matter keys and handles unchanged, so the anchors (`#22-…`, `#23-…`) and links still work. Backup `/srv/website-backups/getting_started-index.markdown.<date-time>`, edit script `/srv/website-backups/remove-21.py`. Nothing hosted on the box was removed (the file was on MEGA). Checked live: `curl https://site.example.org/getting_started/ | grep -ci asset_list_base` → 0; sections 2.1–2.5 render; menu (About Us / Getting Started / Game Documentation) intact.

**Installed 2026-11-10 ~16:05 UTC (Tom):** the page was still the v5.72 install `ab3dca19…` (the release-night build `82d236db…` was never installed), now `c3d12397…`: `main`'s `tools/prr_site/index.html` body (`f5984252…`) with devel's front matter, `<style>` and his `// --- OMP invites (#427) ---` comment line kept. New on the live page: "· K members" (CC v5.77), the Rating tab and race-detail rating column (#263; hidden while ratings are off), the `rr3://` link for the game's browser (#492), "–" for players who didn't finish (#618). Backup `/srv/website-backups/dashboard-index.before-v582.html`. The home-page counter is still not installed (Tom, 2026-11-10: dashboard first).

**Installed 2026-11-10 ~22:16 UTC (Tom, CC v5.84):** `c3d12397…` → `b7c52be9…`: `main`'s `index.html` (`6be95f88…`) body with devel's comment line; adds the **Admin tab** (held results, #606) for members in `data/lb-admins.txt` (1000). Backup `/srv/website-backups/dashboard-index.before-v584.html`.

**Stray `[` file removed, 2026-11-10 ~13:40 UTC (Tom, #617; broken since ~11:43 UTC, the second link downloaded a file; verified fixed):** `/var/www/website/[` was a duplicate of `getting_started/index.markdown` and added a broken second "Getting Started" menu link. Moved aside with `sudo mv '/var/www/website/[' /var/www/website-stray-bracket.bak` (can be deleted later); `jekyll serve` rebuilt by itself; no Caddy change. For devel (optional): the site runs as `jekyll serve` on :4000 without `JEKYLL_ENV=production`, so its canonical, og and feed URLs say `http://localhost:4000`. Anubis 1.24.0 now sits in front of the site; its effect on the in-game browser (the login and `/dashboard/`) is not checked yet.

### Live box (issue #522, needs CC v5.68; replaced by the online dashboard below, #542)

On the Results page, above the race list, a **Live** box shows
"N online · M racing" and one line per room racing now
("Bathurst, 3 laps · B League · 3 players · 2 min", or
"Private room · 2 players · 1 min"), from the public `/prr/api/live`
(no login). Refreshed every 30 s while the page is visible; hidden quietly
when the call fails (a CC before v5.68 answers 401 or 404). Online = players whose
game talked to CC in the last 5 minutes (v5.69: any request that names the
player, not only syncs).

- **For devel's copy:** paste the new body as usual, and add the three
  `#live` lines from the repo page's `<style>` to your CSS (the box border
  and list spacing), before his `footer {…}` rule, after the invite box
  lines. Without them the box still works, plain. The new script
  calls `fetch("/prr/api/live", …)` directly: keep that path absolute too.
- **Live on devel's page since 2026-11-09 ~15:50 box time** (Tom, with
  `sudo`; CC v5.68 since ~15:46): the page was copied off the box
  (md5 `a141c416…`) and patched outside it, so the only change is the 3 CSS
  lines, the Live box, the `loadLive` code and `loadLive()` in the Results
  route (32 lines added, 1 changed); devel's front matter, comment and the
  rest kept. New md5 `62db38e833e11611fb1a8b16462003e5`; `_site` rebuilt
  (`id="live"` found). Backup:
  `/srv/website-backups/dashboard-2026-11-09-live/index.html`. Undo:
  `sudo cp` the backup back.
- **Updated 2026-11-09 ~18:27 box time with the #542 dashboard and the #530
  Cloud save tab** (Tom, with `sudo`; CC v5.72 since ~18:26): built off the
  box from the page as left above (`62db38e8…`, checked on the box first):
  the body from `<h1>` to the end of the `<script>` replaced with
  `tools/prr_site/index.html`'s (main `b8deed3`, `bf166b38…`; devel's
  `// --- OMP invites (#427) ---` comment line kept), and the 3 `#live`
  CSS lines replaced with the repo page's 14 (`#live, #top` … `.note`),
  before his `footer {…}` rule; front matter, comment and the rest of his
  CSS kept. New md5 `ab3dca19e3d76a44881097145e94dafd`; `_site` rebuilt
  (`id="top"` found). Backup:
  `/srv/website-backups/dashboard-2026-11-09-v572/index.html`.
  **The Cloud save tab is open to every logged-in player** from then on.
  The home page counter (`tools/prr_site/home-widget.html`) is not on the
  home page yet: devel's OK and the home page's file are still open.

### Online dashboard (issue #542, needs CC v5.71 and MP v0.28)

The Live box grows into the full online view on the Results page, above
the race list. **Untested.**

- **Status line:** a green dot and "Online" (red and "Offline" when
  `/prr/api/live` fails), then "N online · M racing · R rooms" (rooms =
  waiting in the lobby + racing, `rooms_open`).
- **One card per room**, in the lobby or racing: "In lobby" or "Racing",
  league, players / max, minutes waiting or running, the players' names;
  track and laps once racing (MP doesn't know a public room's track
  before the race). Invite and Race Selector rooms: "Private room",
  players / max and minutes only, **never names**. Players who asked to
  be hidden show as "Player N". Names are written with `textContent` only.
- **Racing cards hold only the players still racing (CC v7.40, #1672).**
  A player leaves a racing card once their phone sent its FinishedMatch
  for that race (finished, left or dnf), and a player on two cards (they
  quit a race and started another before the first was settled) shows
  only on the newer one. A card with nobody left disappears, and
  "M racing" counts each player once. Before v7.40 a card kept its whole
  starting grid until CC settled the race (every starter reported, 5 min
  after the first finish, or laps x 5 min), so players showed in two
  rooms at once and were counted twice. Settling, results and ratings are
  unchanged. **Untested.**
- **Top 10** box: tabs Wins / Podiums / Races finished, from the public
  `/prr/api/top`; all-time, public races (CC v5.82: Races finished counts
  solo finishes too, Wins / Podiums need 2+ finishers). Hidden when
  the call fails (a CC before v5.71). **Rating tab (CC v5.79, #263):**
  shown only when `/prr/api/ratings` says `"ranked": true`; until then
  the box says "Ratings start soon.". Ranked races add a Rating column in
  race detail and "Rating ±N" on player pages. **Untested.**
- **Registered members (CC v5.77):** the status line ends with "· K
  members", the `registered` count from the public `/prr/api/status`
  (member ids CC has given out: every player that ever synced, hidden
  players included; a number only), read at most once a minute. Left out
  when the call fails or CC is older than v5.77. **Untested.** For devel's
  copy: paste the new body as usual; no CSS change.
- **Refresh:** the status and cards every 15 s, the Top 10 when the page
  opens and every 5 min; both only while the Results page is shown and
  the tab is visible.
- With CC v5.68-v5.70 (no `lobby`, no `names`) the cards still work:
  racing rooms only, without names. With no MP file (MP before v0.28, or
  stale), lobby rooms are missing and racing rooms still show.
- **For devel's copy:** paste the new body as usual (it replaces the Live
  box HTML and the `loadLive` code), and **replace the three `#live`
  lines** in his CSS with the repo page's eleven lines from `#live, #top`
  to `#top ol` (before his `footer {…}` rule). Without them the boxes
  still work, plain (no coloured dot). The script calls `/prr/api/live`
  and `/prr/api/top` with absolute paths: keep them.

### Recent races (issue #754, CC v5.47+)

Under the Live and Top 10 boxes, the Results page's race list is headed
**Recent races** (was "Online races"). It shows the latest **10** races
(`/prr/api/matches?limit=10`); **More** loads the next 10
(`?limit=10&before=<next>`) and hides when there are no older races. No CC
change: CC already takes `limit` (1-50, default 20). The player page and
My races still load 20 at a time. Checked in Chromium against a mock API
(10, then 20, then the rest). **Untested on the live page.** For devel's
copy: paste the new body as usual; no CSS change.

### Home page counter (issue #542, needs CC v5.68+)

The home page `https://site.example.org/` gets one line, "N online · M
racing", linking to the dashboard's Results page. Nothing else changes on
devel's page. **Untested.**

- **The snippet:** [`tools/prr_site/home-widget.html`](../tools/prr_site/home-widget.html),
  one `<p>` and one small `<script>` (no CSS: it takes the theme's link
  style). It reads the public `/prr/api/live` every 60 s while the tab is
  visible and hides itself when the server doesn't answer. With CC v5.77+
  it also reads `/prr/api/status` and adds "· K members" (registered
  members, a number only): "N online · M racing · K members". On an older
  CC that part is left out.
- **Where:** paste the whole file into the home page, right under the
  "Online Dashboard" link in the "Home Menu" list (above the line and
  "Recent News"). Jekyll passes raw HTML and `<script>` through in both an
  `.md` and an `.html` page.
- **The home page's file on the box is not known yet** (devel's Jekyll
  site, `/var/www/website/`: likely `index.md`, `index.html` or
  `index.markdown` there). Note the path here once found. Back it up to
  `/srv/website-backups/` first, as with the dashboard.

### Dashboard in the site's look (2026-11-16, Tom: "match our current styles")

The dashboard's own CSS (`tools/prr_site/index.html`) now fits devel's
dark theme (`assets/main.css`) instead of fighting it: notes (`.tag`) and
the footer at 75 % opacity instead of dark grey `#666` / `#555` (they were
hard to read on `#2c2d2d`); errors (`#msg`) in a light red `#ff6b6b`; no
frames around the Live and Top 10 boxes, and the live room cards on a
faint grey background instead of a border (Tom, 2026-11-16: "I don't like
all these blue lines around the boxes"; they were blue `#0067fe` for a few
hours); the race invite boxes and the Stats page's tiles lose their
frames the same way (Tom: no frames on any card; the theme's blue header
lines stay); buttons
outlined in the text colour, the chosen Top 10 tab and hover in the
site's yellow `#ffcc00`; table cells `6px 10px` (the theme's `10px 15px`
made long lists tall and wrapped the dates) and the first column (dates)
never wrapped. Colours are chosen to work on a plain white page too.
Checked in Chromium inside a copy of the live dashboard with the live
`main.css` (Results, WTT, Players, Friends). **For devel's copy:** replace
the `<style>` lines that changed (button, `th, td`, `.tag`, `#msg`,
`#live, #top`, `#live-cards .card`, `#top-tabs button.on`, `footer`) and
add the new ones (`button:hover`, `table th, table td`,
`td.date, .wide td:first-child`), keeping his own lines.

### WTT card on the home page (issue #362, needs CC v6.15)

A Weekly Time Trial card fills the empty space to the right of the "Home
Menu" links (full width above them on a phone). **Untested on the live
site** (checked in Chromium against CC's own answers:
`tools/tests/prr_site_wtt_test.py`).

- **The snippet:** [`tools/prr_site/wtt-card.html`](../tools/prr_site/wtt-card.html),
  one `<div>` with its own small `<style>` (scoped to `#prr-wtt`) and one
  `<script>`. It reads the public `/prr/api/wtt` every 60 s while the tab
  is visible and shows the live week's track, cars, "Ends in", number of
  drivers, the top 5 (rank, name, time), the reward bands (time
  needed, folded) and last week's winner, with "Full board" and "Past
  weeks" links to the dashboard's WTT tab. Names with a player page link
  to it. It hides itself when CC doesn't answer or has no live WTT.
- **Style (2026-11-16, Tom: "match our current styles"):** matched to
  devel's `assets/main.css`: no frame, a faint grey background like the
  dashboard's cards (Tom: "remove the frame on the card too, and frames in
  all cards"; it had a blue `#0067fe` frame for a few hours), the track in the theme's `#ffcc00` heading yellow, the
  theme's own tables (white lines, `#3b3c3c` zebra rows) with tighter
  padding. The Recent News line (`<hr>`) and heading start below the card
  (`clear: both`, from the card's own CSS), so a long card never runs into
  the Recent News box. Checked in Chromium inside a copy of the live home
  page with the live `main.css`, desktop and phone width.
- **Anubis (2026-11-16, seen live):** the site's Anubis bot check also
  covers `/prr/api/`. A browser's call without Anubis's pass cookie gets
  its challenge page (HTML, status 200) instead of JSON. The card first
  fetched with `credentials: "omit"`, so on the live site it stayed hidden
  while the dashboard (cookies sent) worked. It now sends the site's
  cookies (`same-origin`), as does `home-widget.html`; the test server in
  `tools/tests/prr_site_wtt_test.py` answers like Anubis to a call without
  the cookie.
- **Phone order (2026-11-16, Tom):** on a screen 700 px or narrower the
  card's script moves it below the Home Menu links, just above the Recent
  News line (the first `<hr>` after the paste spot), so the page reads
  Home Menu, then the WTT card, then Recent News. Wider again, it goes back
  beside Home Menu. Without an `<hr>` after it, it stays where it was
  pasted.
- **Where (Tom pastes it, with `sudo`):** in the home page's file, right
  after the "Welcome to Project Resurrection's official website…" line
  and before the `<h1> … Home Menu …</h1>` line. Back up the file to
  `/srv/website-backups/` first; `jekyll serve` rebuilds by itself.
- **Seen on the live home page (2026-11-16):** a leftover test script at
  the top of the page fetches `https://jsonplaceholder.typicode.com/users`
  and logs it to the console. It does nothing for the site, but every
  visitor's browser contacts that outside host. Worth removing in the same
  edit (devel's page: ask or tell him).

### WTT tab on the dashboard (issue #362, needs CC v6.15)

A **WTT** tab (`#wtt`) between Results and Players, public, no login:
the live week's board (or any week's, `#wtt/<event>`): the top 10 first,
then More adds 100 rows at a time (Tom, 2026-11-16): rank, driver, car, time, gap to first, UTC date of the time.
Below it every week so far, newest first (`#wtt/weeks` jumps there). Held
times show as the driver's previous best; testers, banned and shadowed
players are not listed (as in game). On a CC older than v6.15 the tab
says "The WTT board is not on the server yet." and the visitor stays
logged in. **For devel's copy:** paste the new body as usual; one CSS line
is new (`tr.live td { font-weight: bold; }`, before his `footer {…}`
rule). Untested on the live site.

### Race invites box (issue #427 phase 3, needs CC v5.56)

While logged in, a green **Race invites** box under the tabs (on every tab)
lists the OMP invites waiting for the player, from `/prr/api/me/invites`,
polled every 15 s while the page is visible:
"**GodOfWards** invited you to race · expires in 14 min **Join**".

- **Join** on Android is the `intent://MultiplayerInvite#Intent;scheme=rr3;
  package=com.ea.games.r3_row;S.deepLinkUrl=…;S.alert=…;end` link: Chrome
  opens Real Racing 3 with the invite, the game shows its own "… invited you"
  popup, **Confirm** joins the host's private room (MP v0.24). An "other
  link" (the plain `rr3://` link) is the fallback. On a PC, Join is the
  `rr3://` link and the note says to open the page on the phone.
- **In the game's own browser** each invite has one link, **Join via
  Chrome** (since 2026-11-25, #492). Until then there was also **Join (in
  game)**, the plain `rr3://MultiplayerInvite/…` link for builds with
  `browser-rr3@v1`; it crashed the game on b57-stable (2026-11-21) and comes
  back only with `browser-rr3@v2`.
  - **Join via Chrome** is
    `externalbrowser://<this page>#join=<rr3 link>&from=<name>`, which works on
    every build. The game's browser hands `externalbrowser://X` to the
    phone's browser as `http://X` (Caddy redirects to https, the `#…` part
    stays).
  Opened at `#join=…`, the page shows one **Race invite** box whose
  Join is the `intent://` link, without login (Chrome has no PRR cookie);
  only `rr3://MultiplayerInvite/<IP>:<5 numbers>` links are accepted. The
  game's browser is told apart by `; wv)` in its user agent (Android
  WebView). Analysis: `analysis/online-multiplayer.md` "The game's browser
  and links".
- **iPhones in the game's browser** (2026-11-26, untested on an iPhone):
  - The page treats them as Android. The game's browser there is a web
    view inside the app: an iPhone user agent with `AppleWebKit` and no
    `Safari/` token. Safari, Chrome, Firefox and Edge on iOS all send that
    token. Facebook, Instagram, Google and LINE in-app browsers are left out.
  - Invites and rooms get one link, **Join via Safari**: the same
    `externalbrowser://…#join=` link. iOS's `LoadShouldStartCallback`
    handles `externalbrowser://` as Android does
    (`ios/docs/details/ios-patch-details.md` section 35), so Safari opens the
    page. There, Join is the plain `rr3://` link, which opens the game
    (section 59.1).
  - Why: iOS's `browser-rr3@v1` is the same as Android's, so its `rr3://`
    link in the game's browser is assumed to crash the same way (#492).
  - Before this, an iPhone in the game's browser got the plain `rr3://`
    Join.
  - Not covered: if the iOS game sets its own user agent with `Safari/` in
    it, the page can't tell it apart, and the iPhone gets the plain Join as
    before.
  - With CC v6.65's `game_build_ios` > 0, iPhones on an older build also
    see "Update to build iNN or later to join in game", and an iPhone on
    that build gets the in-game Join (`"join": "game"`), like b62.
- **In game on b62 and later** (CC v6.64, #1109): the site reads
  `/prr/api/me/rooms` and, when the logged-in player's latest build has
  `rrtv-link@v2` (`"join": "game"`), shows no Chrome link at all: an invite
  says "Open or restart RR3 to join" (its popup carries the link and VIEW
  CONTENT opens the game's invite popup), and a room's **Join** button
  queues the room's popup (`POST /prr/api/me/rooms/join`). Older builds
  keep Join via Chrome; iPhones the plain `rr3://` link. Details:
  [details/custom-rooms-details.md](details/custom-rooms-details.md) §4–5.
- **No restart** (CC v6.67, #1109): when the player's build has
  `news-poll@v1` (`"close": true`), a Join in the game's browser closes
  the browser (`close://`) and the room pops up at once; queued rooms and
  invites there say "Close this page" with a Close link.
- Tested in game (#427, 2026-11-09): game's browser → Chrome → game popup
  passed. **Join (in game)** on b57-stable (2026-11-21): the game crashed
  (#492); removed from the site.
- **For devel's copy:** paste the new body as usual, and add the three
  `#invites, #join-one` lines from the repo page's `<style>` to your CSS
  (the box border and the bold Join link); without them the boxes still
  work, plain. On devel's live file the CSS goes **before** his
  `footer {…}` rule. (Earlier notes said a `footer {…}*/` line with a stray
  `*/`; the live file of 2026-11-09 has no such line: the commented-out
  rule is `/*body {…}*/`, closed on its own line.)
  (2026-11-08: the live file was updated this way from the box copy, with
  a backup in `/srv/website-backups/website-2026-11-08`.)
- The page also explains a login refused because the phone's secret
  changed (`?login=failed&reason=secret-changed`, CC v5.54, #423). Caddy's
  `@prrfailed` redirect drops `reason`; to pass it on, add before it
  (proposal, not tried on the box):

      @prrsecret {
              path /prr/ /prr/index.html
              query login=failed reason=secret-changed
      }
      redir @prrsecret /dashboard/?login=failed&reason=secret-changed 302

## Caddy: old `/prr/` page to the dashboard

The whole file: details/Caddyfile.prr3-dashboard
(the live R10 file with only the `:8444` block changed). In `:8444` the
`/prr/` file block is replaced by:

    redir /prr /dashboard/ 308
    @prrfailed {
            path /prr/ /prr/index.html
            query login=failed
    }
    redir @prrfailed /dashboard/?login=failed 302
    @prrpage path /prr/ /prr/index.html
    redir @prrpage /dashboard/ 302
    header /dashboard/* Content-Security-Policy "frame-ancestors 'none'"
    header /dashboard/* X-Frame-Options DENY

The `@website` block (API and login to CC) stays above it, unchanged.
Checked with Caddy v2.8.4 outside the box (2026-11-06): `caddy validate`
passes, and with a local CC and a stand-in for Jekyll, `/prr`, `/prr/`,
`/prr/index.html` → `/dashboard/`, `/prr/?login=failed` →
`/dashboard/?login=failed`, `/prr/api/matches` 200, `/prr/api/me` 401,
`/prr/login?…` → CC's own 302, `/dashboard/` 200 with both frame headers,
`/` 200. (`{?query}` was tried first and dropped the query on that
version, hence the two matchers.)

Applied on the box 2026-11-06 ~01:45 (Tom); steps, checks and rollback:
server-box.md "Dashboard redirect". `/var/www/prr` was
removed after the in-game login was checked.

## Fix the site's address in `_config.yml`

Seen 2026-11-05 and still so on 2026-11-06: the site's links, canonical
URLs and feed point at `http://localhost:4000/`, and `/dashboard` (no
slash) redirects to `http://…`: the site runs as `jekyll serve` in
development mode, which puts its own address in the links whatever
`_config.yml` says. In `_config.yml`:

```yaml
url: "https://site.example.org"
baseurl: ""
```

Then run it in production mode. Either restart the server from the site
folder with `JEKYLL_ENV=production jekyll serve --host 127.0.0.1 --port 4000`,
or (better: no development server on the internet) build once with
`JEKYLL_ENV=production jekyll build` and let Caddy serve the output: in
the `http://:8444` block, `root * <site folder>/_site` and `file_server`
instead of `reverse_proxy localhost:4000`.

## Cleanup (seen 2026-11-05)

- The only post was Jekyll's sample **"Welcome to Jekyll!"**: delete it
  from `_posts/` (or replace it with a real first post).
- The **GitHub** link goes to `https://github.com/project`, which looks
  like a placeholder (`github_username:` in `_config.yml`). Point it at
  the right account or remove the line. The project's own repo is
  private, so don't link it.
- In the dashboard's copy (2026-11-06): its `<style>` ends with a stray
  `*/`, a stray `<body>` tag sits inside the post, and its HTML comment
  still describes the old `/var/www/prr` page. All harmless; tidy at the
  next paste.
