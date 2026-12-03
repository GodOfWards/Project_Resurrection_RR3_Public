# Fewer, bigger asset packs? (research, 2026-11-28)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Devel's question (he hosts the CDN): could we serve fewer, bigger packs
(10 MB or more each) instead of one `.bin` per asset list
(`rr3/live/<list>/<md5 of list .txt>.bin`), many under 1 MB?

Static reading of the develified Android lib (md5 `0e8cc145…`), on top of
[asset-download.md](asset-download.md) (pack format §4.1, ranges §9.3,
start-up set §14). iOS from the existing notes only
([ios/analysis/ios-binary.md](../ios/analysis/ios-binary.md)); the iOS
binary was not disassembled for this. **Nothing here is tested in game.**
**seen** = instructions read; **inferred** = from structure, not traced to
the end.

## Answer

**Merging the lists themselves: no, not without game data and lib
changes.** The game builds every list name from a car, track, quest or LTS
id and asks for that name's pack, with byte offsets that only hold inside
that list's own pack. A merged list under a new name is never asked for.

**Bigger objects on the CDN: yes, with no game change, on the server
side only.** The game asks only for `<list>/<md5>.bin` with a `Range`.
Devel can store many packs in one big object and have the edge (a
Cloudflare Worker, or Caddy/`serve_assets.py`) map
`<list>/<md5>.bin` + `Range: a-b` to `bundle` + `Range: (start+a)-(start+b)`
from an index `(list, md5) → (bundle, start, length)`. The phone sees the
same URLs and bytes as today. Neither approach cuts the number of
requests, because the game never asks for more than 512 KB at a time
(§9.3).

**Update (§5, 2026-11-29):** R2 bills every read, so neither option
lowers devel's bill. What does: caching on the custom domain (§5).

## 1. Which lists exist

No index or master list. Names come from three places (**seen**):

| Source | Name built | Where (Android) |
|---|---|---|
| Car id (car data, car `+0x670`) | `asset_list_vehicle_` + id + `.txt` | race loading 0xb08548, car code 0xc55ae8, debug "own all cars" 0xe3b83c |
| Track id | `asset_list_track_` + id + `.txt` | 0xbe3b70 (GOT 0x1f6fd30, suffix 0x3af360) |
| LTS / quest id (career data) | `asset_list_lts_` / `asset_list_quest_` + id + `_assets.txt` | 0xbe350c, 0xbe2df8 |
| A string vector in a series group or supergroup (game data, object `+0x38`) | `asset_list_` + each string + `.txt` | 0xbe4444, called from `RequiredLists` 0xbe8c88 (`STREAM_GROUP_FORMULA_1`) and `CarPurchaseScreen` 0x14c8bd8 (`EnterSuperGroup`) |
| Hard-coded | about 40 names (`asset_list_base.txt`, `gui_assets_core`, `menu`, `Tutorial`, …) | `RequiredLists` 0xbe86a4, level loading 0xb06e74 |
| Directory scan | every `asset_list_*.txt` in the list folder | "all lists" 0xbe2fa8 (0xbe2954), used only by Download All (0x1517cdc, 0xda07f8) and by the start-up check when `asset_packs.cfg` is not `T` (§14.2) |

**Where a list file is read from** (AM vtable `+0x138`, 0x1cd1c0c,
**seen**): the lib tries each folder in the vector at AM `+0x120`, in
order, as `folder + "/" + name`, and takes the first that exists. At init
(0xcd2e7c) `+0x48` adds the download folder (0x12a59a4, `files/.depot/`,
**inferred** from the iOS twin) and `+0x50` (0x1cd022c) then appends
`…/apk/res` if it is not there. So **a `.depot/` copy of a list wins over
`files/apk/res/`** (**inferred**; it fits §13, where `.depot/` copies of
startup files win). So our 10449 asset update could likely replace a list
`.txt` without a new data zip. Not tested.

**iOS:** the same AssetManager code (§ "Asset update" in ios-binary.md).
Lists ship in `RealRacing3.app/res/`; downloads go to `Library/Caches/`
(set with the same `+0x48`). The order is likely the same (Caches first);
not traced on iOS. Before `asset-path` (i15) the update list was written
without the `/`, so nothing reached Caches through 10449 anyway.

## 2. When each list is downloaded

- **At start-up** (after the 10449 answer, §14.2): in packs mode
  (`asset_packs.cfg` = `T`) the required set (`RequiredLists` 0xbe86a4:
  base, common, audio, GUI, menu, core quest/LTS lists, Laguna Seca, Brands
  Hatch, two cars, F1 group, tutorial quest). Otherwise **every list on
  disk** plus quest and LTS lists from career data. Which mode our phones
  run is not known (§14 open question).
- **Before the menu** (splash step 12, once a cloud save was loaded): the
  required set + F1 Academy series + **active LTS lists** (0xc41df4 →
  0xbe350c).
- **On demand:** race loading (`download_track`, `download_cars`,
  `download_menu`, `download_tutorial`), the car purchase screen (car and
  its supergroup lists), the LTS page's "Download LTS assets" popup
  (0xa5fd3c), championship logic (0x9ac874), Settings → Download All.

Each run drops lists the cache already holds (`IsListComplete`, by path
and md5), and asks only for missing entries of the phone's GPU (§9).

## 3. Merging lists

What a merged layout would need, by option:

| Option | Works? | What changes |
|---|---|---|
| **A. Server-side bundles** (game unchanged) | yes | CDN only: big objects + an index; the edge rewrites the path and shifts the `Range`. Answers must stay `206` with the exact bytes (§9.3). |
| **B. One list grows into a superset** (A's list also holds B's lines; B's list stays) | yes, but nothing gained | List txts (asset update or data zip) + new packs for the new md5s. Downloading A also fetches B's files; B's own request then finds them in the cache. Still one pack per list name the game asks for, and A's download gets bigger. |
| **C. Lists replaced by a merged list under a new name** | **no** | The game builds car, track, LTS and quest names from ids and never asks for the new one. Removing B's list gives `Asset List not found` when B is needed. Only the series/supergroup name vector (§1) is data-driven. |
| **D. Game asks for a merged pack** | only with lib changes | A table `list → (pack name, base offset)` and a change in the URL builder (0x1cd7884..0x1cd79fc) and in the offsets `LoadAssetList` gives each entry (0x1cd3fcc), so a list's ranges point inside the bigger pack. Same effect as A, but on every phone, and iOS too. Not worth it while A is possible. |

## 4. Costs

- **Requests:** the same with any layout: at most 512 KB and 500 entries
  per request, and a new request at every gap (other GPUs' textures,
  files already present) (§9.3). Bigger packs don't mean fewer requests.
- **Start-up size and the 100 MB prompt:** both count the **missing bytes
  of the lists in the set**, not pack sizes. Merging on-demand content
  (cars, tracks, LTS) into a required list (option B on `asset_list_base`)
  would add it to every first start and push it over 100 MB: the consent
  popup every start until done (consent is not saved, §14.2). Merges must
  stay inside lists that are downloaded at the same moment.
- **md5 changes:** a phone never downloads a file again because its list
  changed. The cache is per path and md5, and only missing entries are
  asked. But a changed list needs a new pack under its new md5. A merged
  pack (B) or a bundle (A) holding it must be rebuilt or added to, so keep
  often-changed lists (`asset_list_updates`, LTS) out of big bundles.
- **iOS:** separate lists and md5s from Android (ios-binary.md), so
  separate bundles. The 0xDEADBEEF hash field in devel's Android packs
  (ios-binary.md, 2026-11-07) is a pack-content question, unchanged by
  bundling.

## Open

- Which mode our phones run (`asset_packs.cfg`), and so how big a fresh
  phone's start-up set is.
- Whether a list `.txt` served through 10449 really takes over from
  `files/apk/res/` (Android) and the app bundle (iOS). One test would
  settle it: serve a changed small list and check the pack URL the phone
  asks for.
- Where the series/supergroup list vector is read from in game data (the
  object at `+0x38` isn't traced back to its file).

## 5. What R2 bills, and how to cut it (research, 2026-11-29, #1222)

Devel's bill (screenshot, 2026-11-29): **R2 Class B operations 27.78M, 10M
free, 17.78M billed, $6.48** ($0.36 per million). Class B is reads
(`GetObject`, `HeadObject`); **every GET is one, Range included, whatever
the object's size**. So bigger packs don't lower the bill (§4: a phone
asks at most 512 KB per request, so requests ≈ bytes downloaded / 512 KB).
Reordering list lines doesn't help either: lists already keep each GPU
format together (Audi TT: 13 shared files, then 18 `.atc`, 18 `.dxt`,
18 `.etc`, 18 `.ptc`, [asset-download.md](asset-download.md) §9.1), so a
phone's ranges are capped by the 512 KB limit, not by gaps.
**List merging is dropped.**

### What is live (checked 2026-11-29)

- `curl -r 0-1023` on
  `https://cdn-assets-01.example.org:443//rr3/live/asset_list_vehicle_2012_audi_tt/94760a94….bin`
  (no User-Agent, a b62 one, an i15 one): `302`, `content-length: 0`
  (the hanging 302 of 2026-11-09 is gone), `cf-cache-status: BYPASS`,
  `location: https://rr3-assets.example.org/rr3/live/…` (the custom
  domain, **no presigned link**). Following it: `206`, 1,024 bytes.
- `rr3-assets.example.org`, the same range twice: `206`,
  **`cf-cache-status: HIT`**, `age: 1410`, `cache-control: max-age=14400`.
- Caddyfile on the box (read as `user`): `@rr3assets` (`/rr3/live/*`,
  `//rr3/live/*`, `/assetman/*`, `//assetman/*`) collapses the slashes and
  does `redir https://rr3-assets.example.org{uri}`;
  `reverse_proxy 127.0.0.1:9081` is commented out and **there is no
  `forward_auth`** (the asset gate, CC `/prr-gate/asset`, is off). So:
  - devel's presigned setup (9081) is not used by this route;
  - `/assetman/*` (the Cloudcell fallback, a POST, §10) is redirected to
    static storage, which can't answer it: the fallback is off in practice;
  - asset downloads are ungated.
- No Caddy access log (`/var/log/caddy/` empty; the journal needs `adm`),
  so the box can't count requests per IP or path.
- iOS packs on the box: 6.3 GB, none over 500 MB. Android's
  (`/srv/rr3/assets`) not checked.
- Every build, Android and iOS (`rr3_ios_cc_local.py --cdn-host`), uses
  `cdn-assets-01.example.org`, so every download passes devel's Caddy first.

So today the R2 reads are **cache misses on `rr3-assets`**: with a 4 h
lifetime (likely Cloudflare's default) every data centre asks R2 again for
each pack every 4 h. The bill period may also include 2026-11-09 onward,
when the presigned links were live: those go to
`<account>.r2.cloudflarestorage.com`, which no cache sees, so every range
was a billed read.

### Cloudflare facts used (docs, 2026-11-29)

- Presigned URLs work only on the S3 API host, never on a custom domain;
  caching needs a custom domain (`r2.dev` has none).
- A cold cache miss for a Range request fetches the whole file (no Range
  to the origin): one R2 read per file per miss, not per range. Free plan
  cache limit: 512 MB per file.
- Cache Rules on every plan: "eligible for cache", edge TTL, and cache key
  "ignore query string" (Free: yes; choosing single parameters is
  Enterprise only).
- WAF custom rules run before the cache. `http.request.uri.query` can be
  matched on Free; `is_timed_hmac_valid_v0` (timed HMAC tokens) needs Pro
  or above.
- A Worker in front bills per request (about $0.30 per million past the
  plan), about the same as the R2 reads it would save.

### Gate and cost in one change (proposed, not done)

The gate signs the redirect; the cached host checks it.

| # | Who | Change | Effect |
|---|---|---|---|
| 1 | devel, Cloudflare | Cache Rule on `rr3-assets.example.org/rr3/live/*`: eligible, **ignore query string**, edge TTL 1 year (the md5 in the URL never changes); Smart Tiered Cache on | most R2 reads gone |
| 2 | Caddyfile (devel, or Tom with devel told) | `forward_auth 127.0.0.1:62002 { uri /prr-gate/asset }` before the redirect; `redir https://rr3-assets.example.org{uri}?k=<secret>`; `/assetman/*` back to 9081 behind the gate | gate logs again; fallback works again |
| 3 | anyone | `curl -L -r 0-1023` through `cdn-assets-01` gives `206` | nothing broken |
| 4 | devel, Cloudflare | WAF custom rule: `/rr3/live/*` on `rr3-assets` without `k=<secret>` in the query → Block | direct access to the bucket's host closed |
| 5 | Tom, later | measure the share of downloads without `X-PRR-Att` in `cc.log`, decide the iOS route, then `--asset-gate-enforce` | a real gate |

- **The cache key must ignore the query string**; otherwise each `k`
  value (or token) is its own entry and every request misses.
- **Fixed secret, not HMAC:** free, and no CC change (Caddy writes it).
  Changing it = the Caddyfile and the WAF rule together; the cache is not
  affected. It protects only once the gate enforces: in log-only mode
  anyone can ask `cdn-assets-01` and read `k` in the redirect. A
  per-request HMAC needs Pro (more a month than this bill) and a way to
  put CC's answer into Caddy's `redir` (not confirmed for Caddy 2.6.2;
  `copy_headers` also has an advisory, CVE-2026-30851, about client
  headers passing through).
- **The gate in CC is unchanged** (v6.77): token check, 60 s verdict cache
  per token and IP, its own `--local-connections` slots since v5.81.
  Every 512 KB range is one gate call and one `cc.log` line.
- **iPhones send no token** and their download User-Agent has no PRR tag
  (`CFNetwork…`); enforcing today refuses every iPhone (#248 question 3).
  Android b62 carries `attest-dex@v5`; the tokenless share since b54/b55
  (about 25%, asset-gate-tokenless.md) is not
  measured.

### Open (devel's dashboard)

- R2 reads per day: did they drop when the redirect went back to
  `rr3-assets`? Which period does the bill cover?
- Cache hit ratio on `rr3-assets`; is Tiered Cache on?
- Top paths and IPs, and egress / requests (to rule out scrapers or loops).
- What the presigned setup is for now, and the Cloudflare plan.
