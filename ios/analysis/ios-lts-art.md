# iOS: bringing back the 171 LTS series with Android art (option A)

> Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
> endorsed or supported by Electronic Arts.

Issue #544 (links #400, #438). Research, 2026-11-24, for the iOS coordinator.
Read-only: no tool, lib or box change, no build.

**Status:** two box runs done (Tom, 2026-11-25; section 6).

**Run 1** (`lts_art_a.py`, md5 `c8ebb51b…`): lists only. Its packs folder
`~/server_assets/rr3/live` turned out to hold only 0-byte placeholders.

**Run 2:** `rr3_ios_packs.py build --dry-run` (v1.6 from `main`, md5
`d69295be…`, with sudo) on devel's real packs in `/srv/rr3/assets`,
for all 367 `asset_list_lts_*_assets` lists in `ios-res.zip`.
**Variant (i) works:** 366 of 367 lists complete.

**Correction to part 1:** the 2048x1536 files are not iOS-only. The
Android lists carry them with EA's md5s. The 11-07 build simply had no
real source for those bytes: phone installs keep one GUI size, and its
packs folder was the placeholder one (whether it already was then is not
known).

Marks: **seen** = in a table, log or test result; **inferred** = from code
notes or structure, not tested; **pending** = needs the next box run.

## Short answer

- **Lists:** 146 of the 153 folders have an iOS list
  `asset_list_lts_<folder, lowercased>_assets`; 148 have an Android one.
  Android also keeps some of each folder's files in `asset_list_base_gui`.
  **seen**
- **(i) EA's iOS list as it is: works.**
  - The dry run on devel's real Android packs completed **366 of the 367**
    iOS LTS lists. It found 5,341 of 5,342 entries:
    - 4,064 `android pack` (same bytes);
    - 1,277 `android pack atlas` (Android atlas converted to EA's exact
      bytes). **seen**
  - Every one of the 146 lists of the 171 series is complete.
  - The one gap is `quanticfire_enzo`, not one of the 171: its 480x320
    `sprites.ios.atlas`, a size no iOS device keeps.
  - So **the IPA needs no change for the art**: iPhones already ask for
    these packs under the md5 of EA's lists.
- **(ii) Android's list renamed to iOS** is now needed only for the 2
  rookie series, which have an Android list but no iOS one. It needs the
  new list in the IPA's `res/`.
- **Size:** an iPhone that opens all 148 series with an Android list
  downloads 213.7 MB, about 1.4 MB per series (largest GUI size kept,
  computed on the Android lists). **seen** (box run)
- **Two more things stop a series today, besides the art:**
  - the i09 `lts-filter` patch (188-folder table);
  - the iOS `events.dat`, which closes the 171.

  Both must let a series through, with (i) or (ii). That's patch and data
  work, outside this note.

## 1. Lists per series

Box run 1 (lists on each side that hold paths under
`ltd_timed_series/<folder>/`):

| Folders | iOS list | Android list |
|---|---|---|
| 146 | own (`asset_list_lts_<f>_assets`) | own + `asset_list_base_gui` |
| `rookie_ms_mini_series`, `rookie_rc_mini_series` | none | own + `asset_list_base_gui` |
| `season_2`, `season_3`, `supercheap_ford2017`, `supercheap_holden2017` | none | `asset_list_base_gui` only |
| `limited_time_series` | none | none |

- The two empty `ui_folder` rows (205, 557) were taken as
  `maplethorpe_jimmie_johnson` and `flag_ferrari_488_gte` (matched by
  name). **inferred**
- **The 4 `base_gui`-only folders:** Android ships their art in its base
  GUI list. On iOS no list names it. It is either bundled in the IPA or
  absent. *Pending*: one `unzip -l` (section 6).
- **`limited_time_series`:** no list on either side under that name.
  Its art is under another folder name (it's the 2016 first season), not
  found yet.

**Shape** (typical row, `aston_martin_gt4`):
- iOS: 6 entries, 3 not matched in any Android list. These are the
  `.ios.atlas` files; `formula_e_season_5` has 7.
- Android: 6 entries, of which 3 are `.android.atlas`.
- **No `.atc/.dxt/.etc` lines:** GUI art is `.rgb.pvr.z`, the same on
  every GPU.
- GUI sizes 480x320, 960x640, 2048x1536 on both sides. **seen**

## 2. Coverage

### (i) EA's iOS list as it is

Naive match (same path and md5): 0 of 146 lists complete, since every
list has its `.ios.atlas` lines. **seen**

`build` (v1.6) does more:
- it indexes every Android atlas body also under the md5 of its iOS
  conversion;
- it takes the `.pvr` bodies by md5.

**Dry run (run 2), all 367 iOS LTS lists:**
- packs indexed: 2,215 files, 165,253 entries, 119,191 md5s;
- **366 of 367 lists complete, 947.1 MB of packs**;
- entries found 5,341 / 5,342: `android pack` 4,064, `android pack atlas`
  1,277;
- not found: 1, `asset_list_lts_quanticfire_enzo_assets`,
  `/gui_assets/480x320/ltd_timed_series/quanticfire_enzo/sprites.ios.atlas`
  (md5 `7bf3e371…`). **seen**

`quanticfire_enzo` is not one of the 171. Its gap is at 480x320, which
no device running 14.0.1 keeps (`ios/analysis/ios-binary.md`). So
`--fill gui_assets/480x320 --fill-guard gui_assets/960x640` (v1.4/v1.5)
completes it safely, as long as the file has a 960x640 twin (the guard
checks that).

The 947.1 MB is the full packs of all 367 lists. Many of them are already
hosted, some with zero-filled entries (`ios/analysis/ios-binary.md`,
"Hosted"). Rebuilt from real bytes, they replace those under the same
names. That fills real 960x640 bytes where zeros were. **inferred**: it
also helps LCD iPhones in those lists.

### (ii) Android's list renamed to iOS (fallback)

Rule for each line of `asset_list_lts_<folder>_assets.txt` (Android):

| Line | Do |
|---|---|
| path ends `.android.atlas` | rename the path to `.ios.atlas`; keep md5 and sizes (Android's bytes, as Simon tested) |
| `.atc.dds*`, `.dxt.dds*`, `.etc.dds*` | drop (none in these lists, box run 1) |
| anything else | keep as is |

**Why it's complete by construction:**
- every line keeps Android's md5, so its body is in the Android pack of
  the same list, and `build` finds it by md5;
- the atlas keeps Android's bytes, which list
  `texture_formats=".ptc.pvr .atc.dds .dxt.dds .etc.dds"` (Simon tested
  these on an iPhone).

**What it costs:** the new list must go into the IPA's `res/` (section
3), since its md5 differs from EA's.

**What the iPhone downloads (both variants):** per GUI file, the largest
size not bigger than the screen in both dimensions
(`ios/analysis/ios-binary.md`):
- 2048x1536 on large iPhones;
- 960x640 on the LCD ones (7/8/SE/XR/11).

All three sizes are in both lists.

## 3. What makes the iPhone ask, and where the list must be

- **Which lists are asked for:** in all-lists mode the start-up set is
  every `asset_list_*.txt` in the list folder, plus quest lists, plus LTS
  lists built from career data (Android 0xbe350c). Pre-menu adds active
  LTS lists (0xc41df4). **seen** on Android
  (`analysis/asset-download.md` 14.2-14.3). On 11-09 iPhones asked for
  `asset_list_lts_season_4_assets` and `asset_list_lts_koenigsegg_assets`
  under the md5 of the IPA's own lists. **seen** (box log) So the name
  comes from the series and the md5 from the list file the phone has.
- **What stops the 171 today:** the iOS `events.dat` closes them
  (`rr3_wtt_dates.py close`), and i09's `lts-filter` skips every LTS
  record whose folder isn't in its 188-hash table
  (`ios/tools/rr3_ios_lts_filter.py`). Option A needs both to let each
  rebuilt series through: a new filter table (a new tool version) and
  `events.dat` reopening those series. **seen** (tool)
- **(i) needs no list change:** the pack is named by the md5 of EA's
  list, which the IPA already has. **inferred** from the 11-09 requests.
- **(ii) needs the list in the IPA (`res/`):**
  - Simon ships the new lists in the IPA, and the server hosts packs
    named by the md5 of exactly those files.
  - **They must be the same bytes**: build the packs from the very files
    that go into the IPA.
- **The list through our asset update (10449) instead:** not usable now.
  - iPhones were never seen requesting `asset_list_updates` (#544, box
    2026-11-09).
  - On Android a `.depot` copy wins over `apk/res` for files read through
    the file layer (13), but the list directory scan (0xbe2954) and the
    list loader were not traced for a list in `Library/Caches` on iOS.
  - Would need research first.
- **`asset_list_base.txtCache.txt`:** nothing to add. The game appends
  each file it downloads (14.5). It must **not** name these paths with
  the listed md5s unless the files are on the phone: the game trusts the
  cache, and would skip the download. Simon swapped the cache in his test
  because he copied the files by hand. That isn't needed when the files
  are downloaded. **inferred**
- **Series with no iOS list** (the 2 rookie, 4 `base_gui`-only and
  `limited_time_series`): what the game does with an LTS record whose
  list is missing (skip, or ask for a list it doesn't have) is not traced.
  The rookie ones can get a (ii) list in `res/`. The `base_gui` ones
  depend on the `unzip -l` check.

## 4. Size

From box run 1, on the Android lists (`iphone_bytes`: per GUI file the
largest size; no other-GPU lines exist):
- **all 148 series with an Android list: 213.7 MB**, about 1.4 MB each
  (e.g. `aston_martin_gt4` 0.92 MB);
- (i) should be about the same, since the iOS lists have the same
  entries.

An LCD iPhone downloads less (960x640 instead of 2048x1536; not
computed).

**On the server:**
- **Android packs to fetch** for the build: one per list, about 1.3 MB
  each (the `aston_martin_gt4` pack is 1,303,448 bytes). Under 200 MB
  for the 148 (estimate).
- **The iOS packs:** about the same size.

## 5. Steps (proposed; nothing built)

**Tom, on the box, after his go.** Build with sudo from devel's real
packs; no fetch is needed:

1. **Build (i)** for all 367 LTS lists, `quanticfire_enzo` included via
   the guarded 480x320 fill (section 6). Then hand the output back to
   `user`: `sudo chown -R user: ~/ios-assets/lts-a`.
2. **Optional (ii)** for the 2 rookie series:
   - write their lists (snippet in section 6, with the two folder names);
   - build them with `--ios ~/ios-assets/lts-a/lists`;
   - zip those 2 lists for Simon.

**Simon:**

3. Nothing in the IPA for the art of the 146 lists. Only if (ii) is
   used: the 2 rookie lists go into `Payload/RealRacing3.app/res/`
   (normal and LCD IPA alike).
4. Let these series through: the `lts-filter` table and the iOS
   `events.dat`. This is a separate patch issue, with Tom's go. Without
   it the new packs are simply never asked for.
5. Leave `asset_list_base.txtCache.txt` as it is.

**devel:**

6. Upload `~/ios-assets/lts-a/rr3/live/` to the `rr3-assets` bucket, as
   for the LCD round:
   - from his machine, destination `r2:`, with `--s3-no-check-bucket`;
   - packs already hosted under the same name get replaced by the
     real-bytes version;
   - if the CDN caches packs, the old copies may be served until the
     cache expires or is purged.

**Test (Simon):** after step 4, fresh install, then open one series of
the 171:
- check that its art downloads and shows, on a large iPhone and an LCD
  one;
- check that nothing else re-downloads unexpectedly.

**Not verified:** everything after the dry run. Also open:
- what the game does for a series with no iOS list (the 4 `base_gui`-only
  ones, `limited_time_series`);
- the `unzip -l` bundle check for the 4 `base_gui`-only series.

## 6. Commands for the box

**Find the inputs** (read-only):

```bash
ls -la ~/ios-assets/old/ios-res.zip
ls -d ~/com.ea.games.r3_row_*/files/apk/res ~/com.ea.games.r3_row_*/*/files/apk/res 2>/dev/null
ls /srv/rr3/assets/rr3/live ~/server_assets/rr3/live 2>/dev/null | grep -c asset_list_
```

`ios-res.zip` holds the IPA's lists (used by the earlier builds). Any
Android `apk/res` works: the lists are the same on every GPU (analysis 9.1).

**Run** (read-only; writes only the CSV). Save the script below as
`~/ios-assets/lts_art_a.py`, then:

```bash
cd ~/ios-assets && python3 -I lts_art_a.py old/ios-res.zip "ANDROID_RES" PACKS lts-art-a.csv
```

Paste the printed summary and `lts-art-a.csv` (153 rows).

CSV columns:
- `ios_lists` / `android_lists`: every list holding a path under
  `ltd_timed_series/<folder>/`;
- `ios_not_in_android`: entries of EA's iOS list with no same path and
  md5 in any Android list, and `ios_missing_sizes`: their GUI sizes;
- `a_kept`: lines after dropping `.atc/.dxt/.etc`, and `a_gui_sizes`;
- `a_pack`: the Android pack exists with the size its list gives;
- `iphone_bytes`.

**Run 1 (Tom, 2026-11-25), printed:**

```
iOS lists 1179, Android lists 1236; folders 153
expected iOS list: present 146 (complete from Android 0), absent 7
expected Android list: present 148 (pack ok 0), absent 5; iPhone download if all opened 213.7 MB
iOS missing sizes: [('2048x1536 480x320 960x640', 146), ('-', 7)]
Android GUI sizes: [('2048x1536 480x320 960x640', 148), ('-', 5)]
```

Typical CSV row:
`aston_martin_gt4,asset_list_lts_aston_martin_gt4_assets,6,3,2048x1536 480x320 960x640,asset_list_base_gui asset_list_lts_aston_martin_gt4_assets,6,6,3,2048x1536 480x320 960x640,size 0!=1303448,920357`.

`size 0!=…` on every row: the packs in `~/server_assets` are empty
placeholders.

**Run 2 (Tom, 2026-11-25): dry run (i).** It used `rr3_ios_packs.py`
v1.6 from `main` (md5 `d69295be…`), with sudo, on every
`asset_list_lts_*_assets` in `ios-res.zip` (367 lists). It took 5 min 36 s.

```bash
sudo python3 -I rr3_ios_packs.py build --ios old/ios-res.zip --packs /srv/rr3/assets --out /tmp/lts-dry $L --dry-run --csv lts-not-found.csv
```

`$L` = `--list NAME` for each of the 367 lists. Printed:

```
packs indexed: 2215 files, 165253 entries, 119191 md5s
incomplete asset_list_lts_quanticfire_enzo_assets: 5/6 found, missing /gui_assets/480x320/ltd_timed_series/quanticfire_enzo/sprites.ios.atlas
366 of 367 iOS lists complete (dry run, nothing written), 947.1 MB; entries found 5341/5342 by source {'android pack': 4064, 'android pack atlas': 1277}; not found 1
```

**Build (i)** (step 1, after Tom's go; writes `~/ios-assets/lts-a/`):

```bash
cd ~/ios-assets
L=$(unzip -Z1 old/ios-res.zip | sed -nE 's#(^|.*/)(asset_list_lts_[^/]*_assets)\.txt$#--list \2#p' | sort -u)
sudo python3 -I TOOL build --ios old/ios-res.zip --packs /srv/rr3/assets --out ~/ios-assets/lts-a $L \
  --fill gui_assets/480x320 --fill-guard gui_assets/960x640 --filled-csv lts-a-filled.csv --csv lts-a-missing.csv 2>&1 | tail -6
sudo chown -R user: ~/ios-assets/lts-a lts-a-filled.csv lts-a-missing.csv
```

Expected:
- 367 of 367 written;
- `lts-a-filled.csv` names only the `quanticfire_enzo` 480x320 atlas;
- `lts-a-missing.csv` is empty.

**The 4 `base_gui`-only folders** (read-only): is their art in the IPA
bundle?

```bash
unzip -l /var/www/uploads/files/asset_zips/MZB-RR3-IOS-BUNDLE-FOLDER.zip | grep -iE 'ltd_timed_series/(season_2|season_3|supercheap_ford2017|supercheap_holden2017)/' | head
```

**(ii) lists** (step 4, after Tom's go; writes `~/ios-assets/lts-a/lists/`).
Give the folders after `RES`; with none, every folder with an Android
list is written:

```bash
python3 - "ANDROID_RES" FOLDER... <<'PY'
import csv, os, re, sys
res, want, home = sys.argv[1], set(sys.argv[2:]), os.path.expanduser("~/ios-assets")
out = os.path.join(home, "lts-a", "lists"); os.makedirs(out, exist_ok=True)
for r in csv.DictReader(open(os.path.join(home, "lts-art-a.csv"))):
    if not r["a_entries"] or (want and r["folder"] not in want):
        continue
    n = "asset_list_lts_%s_assets.txt" % r["folder"].lower()
    lines = open(os.path.join(res, n), "rb").read().split(b"\n")
    keep = [l.replace(b".android.atlas\t", b".ios.atlas\t") for l in lines
            if not re.search(rb"\.(atc|dxt|etc)\.dds", l.split(b"\t")[0])]
    open(os.path.join(out, n), "wb").write(b"\n".join(keep))
PY
```

<details><summary><code>lts_art_a.py</code> (read-only report)</summary>

```python
# Read-only: option A (#544). Usage: python3 lts_art_a.py IOS_LISTS(zip|dir) ANDROID_LISTS(dir|zip) ANDROID_PACKS(dir with <list>/<md5>.bin) OUT.csv
import csv, hashlib, os, re, sys, zipfile
FOLDERS = "aston_martin_gt4 audi_r8_gt4 bathurst_ford bathurst_holden bathurst_nissan cabletop_675LT cabletop_caterham_7 cabletop_modena_360 cabletop_porsche_cayman_gt4 camaro_ss_2017 corvette_cr7 daytona_camry_2019 daytona_chevy_2019 daytona_mustang_2019 dempsey_911rsr flag_240z_s30 flag_250gto flag_599gto flag_812_superfast flag_bmw_m5_f90 flag_bugatti_eb110_ss flag_f40_lm flag_ferrari_488_gte flag_ferrari_f50 flag_fxx-k_evo flag_intergra_dc2_typer flag_j50 flag_laferrari flag_lamborghini_countach flag_mclaren_f1 flag_mercedes_evo flag_porsche_962c flag_rx-3 flags_1992_bugatti_eb110_super_sport flags_2015_hennessey_venom_gt flags_2018_lamboorghini_huracan_super_trofeo flags_2019_mclaren_720s_gt3 formula_e_season_4 formula_e_season_5 gameonix_2013_lamborghini_veneno gameonix_2017_bugatti_chiron gameonix_2018_vantage_gte gameonix_2019_porsche-911_gt3_r gameonix_2019_porsche_911_GT2_rs_clubsport gameonix_2020_aston_martin_valkyrie gameonix_2020_ford_shelby_gt500 gameonix_370z_nismo_z34 gameonix_alfa_giulietta gameonix_audi_tt_rs gameonix_bmw_m6_gt3 gameonix_bugatti_veyron_gsv gameonix_ford_gt_2017 gameonix_honda_nsxr gameonix_lotus_type_125 gameonix_porsche_718 gameonix_porsche_911_gt3_rs gameonix_porsche_936 gameonix_porsche_959_s gameonix_spada_codatronca_barchetta imsa_acura_arx_05_dpi imsa_acura_nsx_gt3 imsa_cadillac_dpi imsa_mazda_rt24_p_dpi koenigsegg lancia_lc2 limited_time_series lotus_3eleven maplethorpe_2009_porche_evo_spyder maplethorpe_2014_toyota_ts040 maplethorpe_2016_koeniggsegg_agera_rs maplethorpe_2018_brabham_bt62 maplethorpe_2018_bugatti_chiron_sport maplethorpe_2020_mclaren_senna_gtr maplethorpe_911_carrera_s maplethorpe_amg_c63 maplethorpe_bugatti_chiron maplethorpe_chevrolet_gt4r maplethorpe_civic_typer maplethorpe_f40LM maplethorpe_ferrari_488_gt3 maplethorpe_ford_gt_lm maplethorpe_jaguar_ftype_svr maplethorpe_jimmie_johnson maplethorpe_lambo_aventador maplethorpe_lamborghini_centenario maplethorpe_megane maplethorpe_miura maplethorpe_mp4_4 maplethorpe_rx-7 maplethorpe_svj maplethorpe_veyron mastare_570GT mastare_911_rsr_2018 mastare_F12berlinetta mastare_amg_a45 mastare_bmw_m1 mastare_bmw_m2 mastare_bmw_m8 mastare_cx75 mastare_f12_tdf mastare_hommage_r mastare_huracan_gt3 mastare_huracan_performante mastare_mclaren_p1_gtr mastare_merc_slr mastare_mp4-x mastare_porsche_909 mastare_porsche_935 mastare_project_8 mastare_sesto_elemento mastare_sls_amg mclaren_p13r mercedes_amg_gt4 mpower_m4 nascar_camaro_zl1 nascar_ford_fusion_2018 nascar_toyota_camry_2018 nismo_r35 porsche_919_hybrid_evo pvp_astonmartin_gte quanticfire_300zx_z32 quanticfire_agera_r quanticfire_bugatti quanticfire_f430 quanticfire_gtr33 quanticfire_gtr_lm quanticfire_honda_s2000 quanticfire_nissan_r390 quanticfire_trc500 quanticfire_vantage_59 quanticfire_vantage_amr_pro quanticfire_veneno r3_spec_shelby_gt350r r3spec_240z r3spec_370z r3spec_c-x75 r3spec_gtr_r34 r3spec_gtr_r35 r3spec_huracan r3spec_silvia rookie_ms_mini_series rookie_rc_mini_series samsung_2 season_2 season_3 season_4 season_5 season_6 super_trofeo_2017 supercheap_ford2017 supercheap_holden2017 turboburst_formulae turboburst_huracan_lp610-4".split()
TEX_OTHER = (".atc.dds", ".dxt.dds", ".etc.dds")
LRE = re.compile(r"(^|/)(asset_list_[^/]+)\.txt$")
def lists(src):
    out = {}
    def add(n, d):
        m = LRE.search(n)
        if m and m.group(2) not in out:
            ent = []
            for line in d.split(b"\n"):
                p = line.rstrip(b"\r").decode("latin-1").split("\t")
                if len(p) >= 3 and p[0].startswith("/") and re.fullmatch(r"[0-9a-fA-F]{32}", p[1]):
                    ent.append((p[0], p[1].lower(), int(p[2]) if p[2].isdigit() else 0))
            out[m.group(2)] = (hashlib.md5(d).hexdigest(), ent)
    if os.path.isdir(src):
        for r, _d, fs in os.walk(src):
            for f in fs:
                if LRE.search(f): add(f, open(os.path.join(r, f), "rb").read())
    else:
        z = zipfile.ZipFile(src)
        for n in z.namelist():
            if LRE.search(n): add(n, z.read(n))
    return out
def folder_of(path):
    m = re.search(r"/(?:ltd_timed_series|limited_time_series)/([^/]+)/", path, re.I)
    return m.group(1).lower() if m else None
def gui(path):
    m = re.match(r"/gui_assets/(\d+)x(\d+)(/.*)$", path)
    return (int(m.group(1)), int(m.group(2)), m.group(3)) if m else None
def iphone(ent):
    """bytes an iPhone downloads: drop other GPU formats; per GUI file keep the largest size."""
    keep, best = 0, {}
    for p, _m, dl in ent:
        if any(t in p for t in TEX_OTHER): continue
        g = gui(p)
        if g:
            if g[2] not in best or g[0]*g[1] > best[g[2]][0]: best[g[2]] = (g[0]*g[1], dl)
        else: keep += dl
    return keep + sum(v[1] for v in best.values())
ios, andr, packs, out = lists(sys.argv[1]), lists(sys.argv[2]), sys.argv[3], sys.argv[4]
amd5 = {}
for n, (_h, ent) in andr.items():
    for p, m, dl in ent: amd5.setdefault((p, m), n)
def carriers(L):
    c = {}
    for n, (_h, ent) in L.items():
        for p, _m, _d in ent:
            f = folder_of(p)
            if f: c.setdefault(f, set()).add(n)
    return c
ic, ac = carriers(ios), carriers(andr)
rows, tot = [], dict(ios_ok=0, ios_none=0, a_none=0, a_ok=0, bytes=0, renamed_ok=0)
for f in FOLDERS:
    k = f.lower(); exp = "asset_list_lts_%s_assets" % k
    il, al = sorted(ic.get(k, ())), sorted(ac.get(k, ()))
    r = dict(folder=f, ios_lists=" ".join(il), android_lists=" ".join(al))
    if exp in ios:
        ent = ios[exp][1]
        miss = [e for e in ent if (e[0], e[1]) not in amd5]
        r.update(ios_entries=len(ent), ios_not_in_android=len(miss),
                 ios_missing_sizes=" ".join(sorted({"%dx%d" % gui(e[0])[:2] if gui(e[0]) else "other" for e in miss})))
        tot["ios_ok"] += not miss
    else: tot["ios_none"] += 1
    if exp in andr:
        h, ent = andr[exp]
        pk = os.path.join(packs, exp, h + ".bin")
        want = sum(d + 8 for _p, _m, d in ent)
        have = os.path.getsize(pk) if os.path.isfile(pk) else -1
        kept = [e for e in ent if not any(t in e[0] for t in TEX_OTHER)]
        atl = sum(e[0].endswith(".android.atlas") for e in kept)
        sizes = sorted({"%dx%d" % gui(e[0])[:2] for e in ent if gui(e[0])})
        b = iphone(ent)
        r.update(a_entries=len(ent), a_kept=len(kept), a_atlases=atl, a_gui_sizes=" ".join(sizes),
                 a_pack=("ok" if have == want else "missing" if have < 0 else "size %d!=%d" % (have, want)),
                 iphone_bytes=b)
        tot["a_ok"] += have == want; tot["bytes"] += b
    else: tot["a_none"] += 1
    rows.append(r)
cols = ["folder","ios_lists","ios_entries","ios_not_in_android","ios_missing_sizes","android_lists","a_entries","a_kept","a_atlases","a_gui_sizes","a_pack","iphone_bytes"]
with open(out, "w", newline="") as fh:
    w = csv.DictWriter(fh, cols); w.writeheader(); w.writerows(rows)
print("iOS lists %d, Android lists %d; folders %d" % (len(ios), len(andr), len(FOLDERS)))
print("expected iOS list: present %d (complete from Android %d), absent %d" % (len(FOLDERS)-tot["ios_none"], tot["ios_ok"], tot["ios_none"]))
print("expected Android list: present %d (pack ok %d), absent %d; iPhone download if all opened %.1f MB" % (len(FOLDERS)-tot["a_none"], tot["a_ok"], tot["a_none"], tot["bytes"]/1e6))
from collections import Counter
print("iOS missing sizes:", Counter(r.get("ios_missing_sizes","-") for r in rows).most_common(6))
print("Android GUI sizes:", Counter(r.get("a_gui_sizes","-") for r in rows).most_common(6))
print("folders whose art is in another list or none:")
for r in rows:
    exp = "asset_list_lts_%s_assets" % r["folder"].lower()
    if r["ios_lists"] != exp or r["android_lists"] != exp:
        print("  %s | iOS: %s | Android: %s" % (r["folder"], r["ios_lists"] or "-", r["android_lists"] or "-"))
print("wrote", out)
```

</details>
