# "Someone beat your time" mail for every event: details

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../friends-mail.md](../friends-mail.md). Issue #163. Research:
[`analysis/friends.md`](../../analysis/friends.md),
[`analysis/leaderboard-ghosts.md`](../../analysis/leaderboard-ghosts.md) §7.1.
Develified lib: develified, md5 `0e8cc145c5a8b5d9e8ee9a4cb9483793`.
Static analysis with `llvm-objdump`. **Confirmed in game 2026-10-26** (b37,
two phones, `rr3_cc_server.py` v5.8): the mail shows.

## 1. Why mail was dropped

The mail reply (subsync 10459/1603, callback 0x1357200) reads N mails. For
each one it needs the event's entry in `RacerManager`'s friends map
(`RM+0xf8`):

| Address | Develified code | What it does |
|---|---|---|
| 0x135734c..0x1357380 | `ldr x9, [x26]` ... `b.le 0x1357434` | looks the event (w28) up in the map; found → 0x1357434 (sort 0x134c308, then the row) |
| 0x1357384..0x135738c | `mov x0, x19; mov w1, w28; bl 0x1356c68` | not found: load `res_<event>.pld` |
| 0x1357394 | `cbz x0, 0x13575e0` | no file: **skip the mail** |

Map entries are created only by 0x1351d90 with create = 1, called only by
the 10419 reply reader (0x1353200). The phone sends 10419 only for a few
events without social friends (`analysis/friends.md` §2.1). Log of
2026-10-24 (`rr3_cc_server.py` v5.7): mail for event 3702 sent at
`[0119]` and `[0161]` ("sent 1"), 10419 only for 65353 and 18130, no mail
shown.

## 2. The patch

0x1351d90(`RacerManager`, event, create) does the same steps as the reader:
map lookup (0x1351dc4..0x1351dfc; found → sort 0x134c308 and return
entry + 0x28), else 0x1356c68 (file), else with create bit 0 set a new
entry (0x1351e84 ..., returns entry + 0x28 like the found path). So the
reader's own lookup is skipped and the file call becomes this call:

| Address | Develified | Patched |
|---|---|---|
| 0x135734c | `f9400349` ldr x9, [x26] | `52800022` mov w2, #1 |
| 0x1357350 | `b40001a9` cbz x9, 0x1357384 | `1400000d` b 0x1357384 |
| 0x135738c | `97fffe37` bl 0x1356c68 | `97ffea81` bl 0x1351d90 |

Checks:

- w2 is not written between 0x135734c and the call (0x1357384 and
  0x1357388 set only x0 and w1).
- No branch from outside lands in 0x1357354..0x1357380 (the only one into
  that range is the loop's own `cbnz` at 0x135736c); 0x1357434 is reached
  only from 0x1357380, now dead.
- After the call the develified code runs as before: x24 = entry,
  0x134c274(entry, member id) finds the sender's row or the reader adds
  one (0x1357450), then the mail is built, de-duplicated and shown
  (`leaderboard-ghosts.md` §7.1). The `cbz` at 0x1357394 stays, now
  never taken.
- x26 is overwritten later in the same loop by the develified code
  (0x13573a8), so skipping its read changes nothing else.

## 3. Side effects

- An event mailed for gets a friends-map entry with only the sender's row.
  It is not written to `res_<event>.pld` (only the 10419 reader calls
  0x135410c). Its `+0x8` (probably the refresh time) is the empty entry's
  default; a later 10419 answer for the event replaces the rows (our server
  answers with none, which removes the sender's row).
- The friends' results screens may now show the sender on that event (not
  checked).
- Mails the phone already dropped are not sent again: the phone sets
  `[Character+0x1270] = time()` after every mail reply, and the server
  sends only newer mail.

## 3a. Server: friends only (CC v6.0, issue #703)

The lib patch above only decides whether the phone keeps a mail. Which
mails exist is the server's choice (`tools/rr3_cc_server.py`):

| Step | Before v6.0 | v6.0 |
|---|---|---|
| New best stored (`Times.add_history`, 10451 mode 13: TT, WTT, TTC) | `mail_passed` mails every member whose best it passes, the 20 fastest | the same, but only members for which `Times.mail_friend(sender, member)` is true |
| Mail sent (`mail_reply`, 10459) | every stored mail from a visible sender | also drops a mail whose sender is not (or no longer) a friend; admins (`--lb-admins`) still get all |
| `mail_friend(a, b)` | - | `--mail-all`, or no `Friends` object (CC without `--answer`), or `Friends.are_friends(a, b)` (a mutual pair in `--friends`) |

Unchanged: held times (#606, rules t1-t7) mail nobody; shadowed, banned
and tester senders mail nobody; the mail box (20 per player, 30 days, one
per event). The start line says `beaten mail: friends only` or
`everyone`. Test: `python3 tools/tests/rr3_cc_mail_test.py` (v6.0 part).

## 4. Reproduce

```sh
python3 tools/rr3_friends_mail.py patch develified-libRealRacing3.so out.so
llvm-objdump -d --start-address=0x1357348 --stop-address=0x1357398 out.so
python3 tools/tests/rr3_friends_mail_test.py
```

## 5. Not checked

- That mail then shows in game (toaster `ToasterPopupMail.xml`, mailbox).
- Whether 0xe0152c lets Time Trial and Ghost Challenge events like 3702
  through (series kinds 4, 6 and 9 are dropped).
- What the friends screens do with the made entry.
