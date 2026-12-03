# Cloud save (research, 2026-11-09, issue #501)

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

How the game backs up and restores its save through Cloudcell, what devel's
old server does with it, and what our CC server (`rr3_cc_server.py`) would
need to answer. Static research only, on the develified lib (md5
`0e8cc145…`), plus a read of devel's old server code on the box (described
here, not copied: it is devel's code). Nothing here is tested on a phone.

## 1. Summary

- Cloud save is a set of **Cloudcell subsyncs inside `CC_Sync.php`**, sent by
  `cc::GameSaveManager`. The phone sends them to our CC (`:62002`), straight,
  not through Caddy.
- The upload works like ghost uploads: ask for a slot (**10660**), the reply
  gives a key and a URL, the phone **PUTs** the save there, then reports it
  done (**10661**).
- Restore: list the saves (**47**), then download (**48**, or an HTTP GET).
  The game shows **one** cloud save row only (the first entry of the first
  save), with its upload time and optional progress; decoded in §2.3.
- **Validate (10555) can wipe progress.** A reply of 0 tells the game the save
  was "copied to too many devices", and the game then deletes the player's
  progress. A missing or empty answer counts as valid.
- Our CC answers none of these today (unknown subsyncs get an empty answer,
  which the readers treat as a failure or, for 10555, as valid).
- devel's old server does not implement cloud save (§4), so a redirect to it
  would not work.

## 2. The requests (develified lib)

`cc::GameSaveManager` (`CloudcellApi/GameSaveManager.cpp`, typeinfo name
0x602c1e, vtable 0x1f65378). Requests are queued like every subsync:
`cloudcell->vfunc 0x18()` returns the sync manager, whose `vfunc 0x10(blob,
type, type2, callback)` queues the request. The reply readers below are the
bound callbacks (GOT 0x1f7e2d0..0x1f7e330).

| Request | Type / type2 | Writer | Reply reader | Notes |
|---|---|---|---|---|
| Upload slot | **10660 / 5638** | 0x1ce887c | 0x1ce8d88 | normal upload |
| Upload done | **10661 / 5639** | 0x1ceacd4 (the PUT's done callback, GOT 0x1f7e2e8) | 0x1ceae84 | carries the key from the slot reply |
| Corrupt-save report | **22 / 2816** | 0x1ce8a28 | 0x1ce8c54 | the save goes inline |
| List saves | **47 / 7277** | 0x1ce9da0 (`QueueDownloadList`) | 0x1ce9fb8 | layout §2.3; screen: `CloudSaveList::CloudcellCallback` 0xccc2cc, `FillProfileItem` 0xccc780 |
| Download | **48 / 809** | 0x1ce9654 (`QueueDownloadSync`) | 0x1ce994c | |
| Direct download | HTTP | 0x1ce92b8 (`QueueDirectDownload`) | | uses the asset downloader (`AssetManager` bind) |
| Validate | **10555 / 5757** | 0x1cea864 (`QueueValidate`) | 0x1ceab68 | payload: a 32-character hex string (seen once in an old capture, `docs/details/cloudcell-sync-format.md`) |

Not placed yet, but next to this code: 10547/4663 (0x1ce7480, among the
`AndroidAccountManager` JNI code), 10631/5245 (0x1cee760), 10662/5645
(0x1cf37bc), 10663/5646 (0x1cf41f8).

### 2.1 Upload (vtable +0x38, 0x1ce842c)

Arguments: w1 force, w2, w3 corrupt, w4, x5.

1. If the manager is ready (`vfunc 0x48`) and either **12 hours** have passed
   since the last upload (`[this+0x180]` + 43,200 s, against the clock from
   `cloudcell vfunc 0x168`), or `force`, or `corrupt` is set, it continues.
   Otherwise it returns false.
2. It needs three callbacks (`[this+0x60]`, `[this+0x90]`, `[this+0xc0]`).
   If one is missing it logs `CC: Missing callbacks when trying to upload
   save game` and stops.
3. It gets the save data from the `[this+0x60]` callback and wraps it with
   BinaryBlob mode 1 (zlib, 0x1cbd3d0), like ghosts.
4. With `corrupt` the description is `"CORRUPT"` and the save goes **inline**
   in **22/2816** (0x1ce8a28): u32 bool, u32 bool, u32 size + data, str, str,
   u32 0, empty string.
5. Otherwise it sends **10660/5638** (0x1ce887c): u32 flag, str, str (no data).

### 2.2 Slot reply and PUT (0x1ce8d88)

`u32 status`: **0 = success** (`cbz` at 0x1ce8de4), the opposite of the
ghost slot 10695, where 1 is success. Any other value, or an empty reply,
calls the failure callbacks (`[manager+0x150]`, `[entry+0x80]`) with false
and drops the upload; nothing is sent. (Corrected 2026-11-09: CC v5.63
answered 1, and the A32 test got the slot but never PUT.) On 0: `str` (kept
at `[entry+0x98]`, the key), then `str` URL. It then builds the method string `"PUT"`, takes the wrapped save
(`[entry+0x10]`, length `[entry+0x18]`) as the body and calls the HTTP request
builder 0x1c761a0, the one ghost uploads use (0x1c7592c parses the URL:
`http://` port 80, `https://` port 443; `analysis/leaderboard-ghosts.md`
§3.2). So the URL can point at CC, as `--ghost-url` does for ghosts. On
success the done callback sends **10661/5639** with the key. Its reply
(0x1ceae84) is one u32: **1 = success** (`cmp w8, #1`), unlike the slot.

To see it in logcat: every Cloudcell HTTP request logs `CC: [<n>] <METHOD>
request [<url>]` (post function 0x1ce1c00), so a working upload shows a
`PUT request [<ghost-url>/save/<key>]` line after the sync.

### 2.3 List and download (decoded 2026-11-09)

Decoded twice the same day, independently (PR #515 for #501, and PR #517
for #514); the two readings agree on the layout. Static reading of the
develified lib.

**47/7277 request:** `u32 1`.

**47 reply** (0x1ce9fb8), all little endian, `str` = u32 length + bytes. The
reader first checks that the sync succeeded (vtable +0x48) and that the
reply isn't empty; either failure reports `ok = false` (that's what an
unanswered 47 does, §7).

| # | Field | Notes |
|---|---|---|
| 1 | u32 A (0/1) | a value ≥ 2 trips an assert (0x9f42ec); passed to the callback as a second flag (`CloudSaveList` +0x31); meaning not traced, send 0 |
| 2 | u32 B (0/1) | same assert; 1 = a list follows; 0 = ok, no saves (0x1cea6a4) |
| 3 | u32 N | number of saves; send **1** (below) |
| per save | `str` | name (`cc::GameSave_Struct`, 0x30 bytes) |
| | u32 M | number of entries |
| per entry | u32 flag (0/1), **u32 id**, u32 **time**, `str` **meta**, `str`, u32, u32, u32 | `cc::GameSaveMember_Struct` (0x68 bytes): +0x0 flag, **+0x4 id** (48's request, `m_LastPromptedSaveId`), **+0x8 upload time, Unix seconds**, **+0x10 meta**, +0x28 str, +0x40, +0x44, +0x48 (the last four not used by the list screen) |
| tail (optional) | `str` per entry, every save in order | no count or flag: read only while bytes remain (0x1cea6c8), and then **one string for every entry of every save**; entry +0x50, the **download URL** (an empty string is allowed) |

An empty reply ends with ok = false; B = 0 or N < 1 with ok = true and no
saves. The callback (vtable +0x30 of the request's handler) gets `(ok, A ==
1, saves)`.

**What the Cloud Save screen uses: one row only.**
`CloudSaveList::CloudcellCallback` (0xccc2cc) takes the **first save that
has at least one entry**. If a second save has entries too, it only logs
`"Found more than one save in CloudSaveList::CloudcellCallback. Expecting
only one."` (0x42ffce) and keeps the first. From that save it uses **only
the first entry** (0xccc3a8); later entries are read but never shown. So
the game shows **one** cloud save, never a list of versions.

That entry fills one `ProfileItem` (`FillProfileItem`, 0xccc780): every
entry field is copied, then `meta` is split on `,`, each part trimmed
(space, tab, CR, LF) and split on `=` into a key/value map
(0xccc4c4–0xccc5ec). Known keys (globals 0x1f70670 … 0x1f706a8):

| Key | Stored | Read as |
|---|---|---|
| `G` | — | **empty value** (`G=`) selects the keys `Ver`, `Prog`, `EventComp`, `RegComp`; otherwise `G`, `M`, `R`, `F` |
| `Ver` | +0x70 string | game version; when set, the progress shown is `Prog` |
| `Prog` | +0xb0 `atoi` | progress in hundredths of a percent (5000 = 50 %), clamped 0–100 % |
| `EventComp` | +0xa8 `atoi` | events completed (also used by the "better save" check, below) |
| `RegComp` | +0xb4 `atoi` | default −1; < 0 hides the progress line; without `Ver` the % is `RegComp × 100 / total` |
| `G`, `M`, `R`, `F` (other format) | +0x88, +0x90, +0x98, +0xa0 `strtoll` | 64-bit numbers (gold, money, R$, fame?); not shown by the row text |

The row text (0xccbfac, header from 0xccbf58; English from `text_en`):

- `Prog` or `EventComp` ≠ 0: **"Best Save Uploaded"**, `[nProgress]%
  progress` (when `RegComp` ≥ 0), then the upload time.
- both 0 (no meta): **"Last Uploaded"** and the upload time only.
- The upload time is `now − time` as elapsed text (0xd38610), so `time`
  must be the real upload time in Unix seconds.
- No usable row: **"No Games have been saved"**
  (`GAMETEXT_THERE_ARE_NO_SAVED_GAMES`).
- The buttons: "Backup To Cloud" and **"Restore To Device"**
  (`GAMETEXT_CLOUD_SAVE_BUTTON_LOAD_FROM_CLOUD`); then "Downloading your
  save", "Download success" or "Download failed", and the "Profile Restore"
  screen.

**Download (vtable +0x40, 0x1ce926c)** looks at the entry chosen:

- entry +0x50 (URL) **not empty** → `QueueDirectDownload` (0x1ce92b8):
  an HTTP **GET** of that URL (method `"GET"`, request builder 0x1c761a0,
  as for ghosts);
- empty → `QueueDownloadSync`: **48/809** with `u32 id` (entry +0x4),
  `u32 0`.

**48 reply** (0x1ce994c): u32 flag (0/1), `str`, then for flag 0: u32 size
+ that many bytes. Flag 1 ends the download with no data (callback with
both flags true; meaning not traced). An empty reply is a failure.

Both paths hand the bytes to 0x1ceafe0, which unwraps them as a
BinaryBlob (0x1cbd8f0) and passes them to the game's save loader. So a
download is **the same wrapped bytes the phone PUT on upload**: CC can serve
a stored version back unchanged. The GET path keeps the save (about 573 KB,
§7) out of the sync reply. After loading, `OnDownloadedSave` shows success
or failure, and `RunPostCloudRestoreChecksAndReload` checks the restored
save before reloading, for example with the TTC "missing progress" message
(`GAMETEXT_TTC_MISSING_PROGRESS_*`). The game asks first: "Are you sure you
want to load the saved game? Current unsaved progress will be lost."

**The game's own prompt.** `CloudSaveListAsynchronous` (0xccd360…) can ask
the player by itself: "A Cloud Save with more progress has been detected.
Do you want to download it?" (`GAMETEXT_PROMPT_DOWNLOAD_CLOUD_SAVE`, on the
rookie `profile_restore_screen.xml`, 0x1382584), or the `_NO_PROGRESS`
variant with `[current_progress]%` and `[time_ago]`. From the code (not
traced to the end):

- It compares the cloud row's `EventComp` (list +0xf8 = item +0xa8) with a
  local count (0x9bdb38, 0xccd4e0).
- It asks only once per save id: the item's id (list +0x5c) is compared
  with `m_LastPromptedSaveId` (0xccd70c), kept with
  `m_bPromptToDownloadCloudSave` (0xccef08).

So a row with **no meta** (`EventComp` 0) should never look "better" than a
local save. A row with a high `EventComp` could make the game offer a
download to a player who didn't ask for it.

**Smallest valid list for phase (b)** (one row, "Last Uploaded", no
progress, no auto prompt expected):

```
u32 0, u32 1, u32 1,                 A, B = list, N = 1
  str "save", u32 1,                 name, M = 1
    u32 0, u32 <id>, u32 <unix time>, str "", str "", u32 0, u32 0, u32 0
  str "<ghost-url>/save/<key>"       tail: the GET URL
```


### 2.4 Validate (0x1ceab68): the dangerous one

1. Manager not ready, or an **empty reply** → callback with **true** (valid).
2. Otherwise `u32 v` (asserts if v ≥ 2). `v == 1` → valid, `v == 0` →
   invalid. The result is cached per save id in a map at `[this+0x168]`
   (count at `[this+0x178]`).

The game text tied to an invalid save: "The save file you are using has been
copied to too many devices - your progress will now be deleted." and
"Download Failed. You have reached the maximum number of devices you can load
this save game on." **A server must never answer 10555 with 0.** Leaving it
unanswered is safe (step 1).

### 2.5 The Settings button

The Cloud Save button (0x1516050) opens `ProfileLoadSaveScreen` when feature
bit 32 is set (`analysis/settings-buttons.md`). The game-mode feature bits
are all on in normal play (`analysis/tutorial.md`), so the screen opens. Its
buttons: `GAMETEXT_CLOUD_SAVE_BUTTON_UPLOAD_TO_CLOUD`, `…_LOAD_FROM_CLOUD`,
`…_CLEAR_LOCAL_SAVE`. Connection errors log `(ProfileLoadSaveScreen)` and
`(OnDownloadSaveFileCallback)`.

### 2.6 What an upload contains (traced 2026-11-09)

The body the phone PUTs is a BinaryBlob mode 1 (u32 checksum, u32 1, u32
unpacked size, zlib). Unpacked, it's a small container of the game's three
save files, read from Tom's uploads (§8):

```
u32 2                     container version
u32 3                     number of files
3 × { str name, u32 size, size bytes }
    "character.2.dat"       ~745 KB  the career save (XOR-encrypted, magic 0xabcffcba, version 5; tools/rr3_dat.py)
    "player_profile.2.dat"  1,186 bytes
    "nrc.bin.2.dat"         436 bytes
```

The container ends right after the third file. So CC could check a
stored version deeply before serving it: the container parses, the three
names are there, and `character.2.dat` has the magic, version 5 and its
own size field (header +0x8) equal to its length.

## 3. Our CC today

`rr3_cc_server.py` v5.62 doesn't answer 10660, 10661, 22, 47, 48 or 10555.
A request's unknown subsyncs get an empty answer, so:

- uploads and lists fail (the game shows its own error or "Cloud save backup
  failed");
- validation passes (empty = valid), so nothing is deleted.

Each sync log line lists its subsync types, so this shows whether phones
already ask (run on the box, in the CC folder):

```bash
grep -E -w '10660|10661|10555' cc.log | tail -5
```

(47 and 48 are too short to grep for reliably; a phone that opens the
Cloud Save screen should also send one of the three above.)

## 4. devel's old CC server (`/srv/rr3/app/server.py`, :9080)

Read on 2026-11-09 (excerpt redacted by Tom). Described, not copied:

- `POST /CC_Sync.php` decodes the blob and keys players by **GAID, then
  Android id**. It answers from a scripted per-session sequence: config,
  asset manifest, message, leaderboard, videos. Its `"cloud_save"` reply
  type is only a **log label chosen by reply size** (500–2000 bytes). There
  is no cloud-save handler and no upload URL.
- It stores every raw sync payload (identity included) in its database.
- `PUT /cloud-save/{player_id}/{filename}` writes the body to
  `cloud_saves/<player_id>/<file>` and to the database. `GET` on the same
  path returns it. There is **no check of any kind** (anyone can read or
  replace any player's save by id), each upload **overwrites** the last, and
  there is no size cap.
- The running copy is `/srv/rr3/private_server/server.py` (same md5 as
  `app/server.py`, run as root). Its `cloud_saves/` folder (made 2026-03-01)
  is **empty**, so no upload has reached it, at least not to disk.
- Next to it, `cloud_save_response.bin` (1,494 bytes) is a canned sync
  reply. It starts with the reply header (`u32 1` status, `u32 15710`,
  `u32 1`, `u32 0`, …; `docs/details/cloudcell-sync-format.md` §3), so it may
  be a captured EA reply. Not decoded yet; it could show the `meta` EA
  sent in 47 (§2.3).
- Caddy's bare `handle { reverse_proxy localhost:9080 }` on `:60205` sends
  every unmatched request there, without `forward_auth`.

So redirecting cloud save to the old server would not work: the phone's
sync goes to our CC, and nothing in the old server hands out an upload URL.

## 5. What CC would need (proposal)

1. **10660:** answer status **0** (success), a one-use key and a PUT URL on CC
   (`<ghost-url>/save/<key>`), only for an admitted player (allowlist,
   attestation, blocklist). Cap open keys per member.
2. **PUT `/save/<key>`:** size cap, store under the **member id** as a new
   version (`data/saves/<member>/<time>-<md5>.bin`). Never overwrite and
   never delete on upload. Keep the **3 newest versions** per member
   (Tom, 2026-11-09, #501; first noted here as 10), at most 9 MB each. Back up
   `data/saves/` with the rest of `data/` (there is no daily backup on the
   box yet, #143).
3. **10661:** link the upload (bool 1). **22:** keep the inline save as a
   version marked "corrupt" and answer.
4. **47 / 48 (phase b, #514):** the game shows **one** row (§2.3), so CC
   offers one of the asking member's own versions (Tom, 2026-11-09:
   always the newest; a pin only keeps a version from being rotated out):
   one save, one entry, the upload time in
   `time`, **empty meta** (row "Last Uploaded", no auto prompt), and a
   one-use GET URL on CC in the tail, so the phone downloads with GET and
   no 48 is sent. Still unknown: A, the entry flag, the second string and
   the three u32 (not used by the list screen; send 0 / empty).
5. **10555:** leave unanswered, or always answer 1. **Never 0.**
6. **Phases:** (a) uploads only (backup), restore by hand on request;
   (b) list and download after a test on one phone with a backed-up save.
   **Tom, 2026-11-09: phase (a) first.** In phase (a) CC leaves 47 and 48
   unanswered, so the game's list and download fail as they do today.

Risks:

- A wrong 10555 answer deletes progress (step 5).
- A restore replaces local progress. The game asks first (§2.3), but a
  wrong save served to the wrong member would be a loss: key by member id
  only.
- Members keyed by Android id change with the signing key (devel signs every
  APK), so a re-signed phone is a new member and won't see its old saves
  until the members are linked (`rr3_member_move.py`).
- Unknown fields in 47 (§2.3): A, the entry flag, the second string and
  the three u32 aren't used by the list screen; the download only needs
  the URL. A `meta` with a high `EventComp` could trigger the game's own
  download prompt (§2.3), so CC sends none.
- Disk: measured in the first test (§7): about 573 KB per upload, so
  3 versions ≈ 1.7 MB per member.
- Three versions with an upload at most every 12 h is about 1.5 days of
  history, and the Settings button uploads at once. Two uploads minutes
  apart had different md5s (§7), so the same-as-newest rule doesn't stop
  them: three taps push every older version out, and so would a broken
  save uploaded three times.

## 6. Open questions

- ~~Tom: phase (a) only at first, or downloads too?~~ Phase (a) first
  (Tom, 2026-11-09).
- ~~Tom: how many versions per member?~~ 3, at most 9 MB each (Tom,
  2026-11-09, #501).
- ~~What the upload is (assumed `character.2.dat`, about 4.3 MB)?~~ Not
  the 4.3 MB file: about 573 KB wrapped, 746,924 bytes unpacked (§7).
  Which data it holds is not traced.
- How a restore by hand works (who asks, how the save gets onto the phone).
- devel: cloud-save subsyncs in the EA captures (10660/10661/47/48/10555)?
- devel: keep or purge the raw sync payloads (with GAIDs) in the old
  server's database?
- ~~Does any phone send these today?~~ Yes (Tom's `cc.log` check,
  2026-11-09): b52 phones send 10555 (with 10688 and 10735); an iPhone
  without a PRR tag sent 10660 and was refused.

## 7. First in-game test (CC v5.64, 2026-11-09)

Tom, Samsung A32, member 1001, `PRR b53-alpha`, attestation `tom (tee,
locked)`, CC v5.64 `--cloud-save` (md5 `81e4dc14…`, checked on the box).
Settings › Cloud Save › upload, three times (box 04:06:05, 04:06:18,
04:11:19). v5.63 (status 1) had failed with "Cloud save failed" and no PUT.

Phone logcat, third upload (phone clock):

```
01:11:18.403 CC: SubSync Received: 10660
01:11:18.407 CC: [52] PUT request [http://servers.example.org:62002/save/<key>]
01:11:20.043 CC: [52] PUT complete [Succeeded=True]
01:11:20.046 CC: Sub Sync Queued: 10661
01:11:20.646 CC: SubSync Received: 10661
01:11:20.646 CC: Sub Sync Queued: 47
01:11:21.200 CC: SubSync Received: 47
```

Box `cc.log`, each upload: the slot answered, `PUT save … stored, N
version(s) -> 200`, 10661 `key … uploaded; 4 more bytes`, then 47 `(save
list: empty)` in a sync with 68. A 47 is also sent before the upload.

| Upload | Bytes (wrapped) | Unpacked | md5 (start) |
|---|---|---|---|
| 1 | 572,982 | 746,924 | `3138bdb8…` |
| 2 | 572,980 | 746,924 | `8417fa98…` |
| 3 | 572,981 | 746,924 | `d07ac38c…` |

Findings:

- §2.2 is right: status 0 makes the reader PUT straight away (4 ms after
  the reply), and 10661 follows the PUT's 200.
- The upload is BinaryBlob mode 1, about 573 KB, unpacking to a fixed
  746,924 bytes. It is not the 4.3 MB `character.2.dat` this note assumed.
- Each upload differs (md5), even minutes apart with no play between.
- 10661 carries 4 bytes after the key (not decoded).
- The game shows "Cloud save in progress" for a second or two, then the
  message goes away with no error (v5.63: "Cloud save failed"). The Cloud
  Save screen then says **"No games have been saved"**: that's the empty
  47 list (A 0, B 0, N 0), as intended in phase (a). Players will read it
  as "nothing was saved"; phase (b) (a real list) is what changes it.
- Not checked: the fourth upload that drops the oldest version (#259).

## 8. Restore test in game (CC v5.65, 2026-11-09)

Tom, Samsung A32, member 1001, `PRR b53-alpha`, attestation `tom (tee,
locked)`, CC v5.65 `--cloud-save --cloud-save-restore` with only 1001 in the
file (md5 `b9db7305…`, checked on the box). Phone save backed up first
(`character.2.dat`, 745,228 bytes). Tom: "Everything works perfectly both
ways": the restore and the uploads after it. The phone logcat was not
captured (the `-s` tag filter matched nothing); the box log below.

Box `cc.log` (box clock):

```
04:54:21 request 47 (save list: 20261109T041416262405Z md5 834823a9, restore key 635fa839) -> ANSWERED
05:00:33 GET save: member 1001: 20261109T041416262405Z-834823a9….bin, 572981 bytes md5 834823a9…;
         pinned 20261109T041416262405Z, 2 rolling -> 200
05:00:33 request 10555                          (unanswered)
05:00:42 request 10555, 10766, 10448            (unanswered)
05:00:47 request 10547, 10459, 10480 … then the full start-up syncs (OMP schedule, 10477, …)
05:01:09 request 47 (save list: …041416… md5 834823a9, …) -> ANSWERED
05:01:11 10660 slot → 05:01:12 PUT save 573183 bytes … stored → 05:01:13 10661 uploaded; 47 → newest (664abf09)
05:01:18 10660 slot → 05:01:20 PUT save 573183 bytes … stored → 05:01:21 10661 uploaded; 47 → newest (207fe4d6)
```

After the test, `data/saves/1001/`: the pinned `…041416…-834823a9` plus 3
rolling (`…041311…-5bdd1131`, `…050112…-664abf09`, `…050120…-207fe4d6`);
the oldest (`…041119…-d07ac38c`) went at the second upload. `pins.json`:
`{"1001": "20261109T041416262405Z-834823a9….bin"}`.

Findings:

- §2.3 holds in game: the one-row reply with empty meta and the URL in the
  tail shows the row, and "Restore To Device" downloads by **GET** (no 48
  was sent). The game asks before replacing the local save.
- The bytes served unchanged (as PUT) load: the game reloads with the
  restored career.
- Right after the download the game sends **10555** (twice, the second
  with 10766 and 10448), then a full start-up sync, which looks like the
  reload. Unanswered 10555 = "valid": nothing was deleted.
- No auto prompt was reported with empty meta.
- Saves made after the restore are 573,183 bytes (746,929 unpacked), five
  bytes more than before it unpacked (746,924): the game records the
  restored save's id in the save (§8.1).
- The pin works as designed: two uploads after the restore were stored,
  the pinned version stayed out of the rotation, and the 47 offered the
  newest each time.
- Not tested: a restore onto a second phone (same member).

### 8.1 What the restore changes in the save (traced 2026-11-09)

Tom's question: what are the 5 extra bytes after a restore? Three files,
compared with `tools/rr3_dat.py` (decrypt) and an aligned byte diff. The
files are kept outside the repo.

- **served**: the version CC sent (`…041416…-834823a9`), uploaded at 04:14
  before the restore;
- **after**: the first upload after the restore (`…050112…-664abf09`), no
  play in between;
- **local**: the phone's `character.2.dat` just before the restore (05:00).

In the container (§2.6), `player_profile.2.dat` and `nrc.bin.2.dat` are
**byte-identical** before and after. Only `character.2.dat` changed:
745,222 → 745,227 bytes.

**The 5 bytes are one field:** at 0x0638e4 the entry `ca 50 00 01` goes from
`09` (empty) to `81` + varint **2202543017 = 0x834823A9**. That's exactly
the `id` CC sent in the 47 row: the first 8 hex digits of the served
version's md5 (`834823a9…`). So after a restore the game **records the id
of the cloud save it restored**, most likely `m_LastPromptedSaveId` (the
lib writes it next to `m_bPromptToDownloadCloudSave`, §2.3, 0xccef08), so
it never offers that same save again. The field is empty in both the
served and the local save.

**Everything else in served → after:**

- **Timestamps and a counter:** three "last time" fields 04:11:30 →
  05:01:03 (Unix seconds as varints), 04:14:13 → 05:01:10, and a small
  counter. A normal 46 minutes (served → local, no restore) changes the
  same fields.
- **The same entries in another order:**
  - four `YYYY_ROUND_*` names;
  - a block of id lists at 0x0b4574–0x0b5933, including the on/off flags
    `ce33…ce48`, `9adc…9b11` and per-car flags in the Season sections.

  The bytes are the same multiset, the round names the same set, and the
  "on" flags the same count (5 before, 5 after) at new positions. That
  looks like hash-map order after the reload rebuilt those tables, not new
  values. The served → local control has none of these reorderings.
- **Currencies identical** in all three (`rr3_wallet.py show`: gold 3,
  R$ 27,520, M$ 500,000), and the table counts match (`rr3_dat.py
  tables`).

**For CC:**

- The 47 `id` ends up in the player's save. It must be **stable per
  version** (md5-based: yes). A different id per answer would make the
  game see a "new" cloud save every time.
- Nothing in the restore path changes progress. The game loads the served
  bytes and writes back the same career plus the restored id.
- Not traced: the exact meaning of the reordered blocks (which features
  the flag lists belong to). They hold the same content.

## 9. What a save carries about its owner (research for presets, 2026-11-09)

Question (Tom): could the site set a player's cloud save to one of our
preset `character.2.dat` files (money, all cars), so players never touch
Android folders? Before one file goes to many players, this research
checks what it carries about whoever made it. Tom's own save from the v5.65
test was read with `tools/rr3_dat.py` and the object-tree parser in
`tools/rr3_events.py`; the file is kept outside the repo, and ids are not
written here.

**The other two files of an upload (§2.6) carry no identity:**

- `player_profile.2.dat` holds settings only: controls, camera, assists,
  volume, language, minimap, `numberOfRacesSinceGameInstalled`.
- `nrc.bin.2.dat` holds the news room's seen items
  (`m_seenNewsItemIds`, `m_seenPopupIds`, `m_categorySeenTimes`).

**`character.2.dat` does carry identity fields:**

| Field | In Tom's save | Notes |
|---|---|---|
| `m_sUUID` | 32 hex characters | a per-player or per-install id; candidate for the 10555 payload (a 32-hex id, §2.4) |
| `m_sSaveGameUID` | 32 hex characters | a per-save id; the other candidate for 10555 |
| `m_vDeviceIdList` | 1 entry: `nTimestamp`, `nDeviceId` 1, **`nCCMemberId` 1001**, `nRTMemberId` 0 | 1001 is **our** CC member id (CC sends it in every reply) |
| `m_garage.m_cars.*.m_customisation.Ver6.m_nCCMemberId` | **1001** on every customised car | with `m_sCCMemberName` (empty) and `m_sCCSyncServer` = our sync host |
| `m_garage.m_sLastCustomisationSyncServer` | our sync host | not personal, but tied to our servers |
| `m_MetaData.m_nRTMemberId` | 0 | |
| `m_nBlockedUsers`, `m_nReportedCCMemberIds`, `m_RegisteredCompetitionCCMemberIds` | empty lists in Tom's save | could hold other members' ids in someone else's save |
| `m_LastPromptedSaveId` | empty before a restore; the restored save's 47 id after one (§8.1) | |
| `m_bPlayerLoggedIntoSocialNetwork`, `m_bHasReceivedFacebookLoginGold` | false | |

No GAID, Android id, Synergy id, e-mail or username was found as text in
any of the three files.

**What it means for presets:** a preset made from someone's save would hand
every player that person's `m_sUUID`, `m_sSaveGameUID`, member id 1001 in
the device list and on every livery, and any blocked or reported members.
What the game does with these when the ids don't match the player isn't
traced. Possible effects:

- several players sharing one `m_sUUID` / `m_sSaveGameUID`: an EA-style
  server would answer 10555 with "copied to too many devices" (ours never
  answers 10555);
- the device list or livery owner pointing at the wrong member.

**Tom, 2026-11-09: presets are given as-is, with no rewriting** (#530).
The two "no progress" presets are clean templates: livery member id 2, no
device entries. The full "everything" preset carries an EA-era player's
member and device ids and is tested on one phone first. The recipe below
was the proposal before that decision, kept for reference.

**A rewriting recipe (not used):** build each player's preset on the server
from the preset plus the player's own last upload:

- `character.2.dat` from the preset, with these fields copied from the
  player's own `character.2.dat`: `m_sUUID`, `m_sSaveGameUID`,
  `m_vDeviceIdList`;
- every `m_customisation.Ver6.m_nCCMemberId` set to the player's member id;
- `m_nBlockedUsers`, `m_nReportedCCMemberIds` and
  `m_RegisteredCompetitionCCMemberIds` emptied;
- `m_LastPromptedSaveId` reset;
- size and checksum fixed;
- `player_profile.2.dat` and `nrc.bin.2.dat` from the player's own upload.

To settle before coding: what the lib does with `m_sUUID`,
`m_sSaveGameUID` and `m_vDeviceIdList` on load (static reading), and which
of the two ids 10555 sends.

