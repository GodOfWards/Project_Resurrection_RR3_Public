# Player secret for the website login (summary)

The phone makes a random secret of its own and sends it with every
Cloudcell request, so our server can tell later that a website login
really comes from that phone. The secret is 32 random bytes, made the
first time the game talks to the server. It is kept in a new file of
ours, `files/doc/prr_secret.dat` (never in the save), and sent as
`rrsecret:<64 hex>` in the request header. The server
(`tools/rr3_cc_server.py` v5.16) keeps the first secret each player
sends. The website login entry (`rr3_prr_login.py`, issue #220 part 2)
uses the same file to make its login code. Detailed version:
[details/prr-secret-details.md](details/prr-secret-details.md).

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1). The tool checks the bytes it changes and refuses a
> library where they don't match (it doesn't check the md5).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status:** version 1 written 2026-10-28 (issue #220 part 1, plan #163).
Emulator check (`tools/tests/rr3_prr_secret_test.py`). **Works in game**
(b48, 2026-11-03, #163): a deleted file is made again at the next start,
and the admin secret reset (below) was tested on Tom's A32.

## Using it

Nothing to do in game. The secret is made at the first game start with
the patch and sent from then on. It is never shown: the player only ever
sees the short login codes made from it.

- **Don't share or copy `prr_secret.dat`.** Anyone with the file can log
  in on the website as you.
- **Deleting the file, or reinstalling the game, makes a new secret.** The
  server keeps the first one it got. If the Android id stays the same, the
  new secret is refused and the website login fails until an admin resets
  it: since `rr3_cc_server.py` v5.25 (#163) the admin adds your member id
  to `data/rr3-secret-resets.txt` (one per line,
  `echo 1000 >> data/rr3-secret-resets.txt`, no server restart). The next
  request to the server drops your old secret, ends your website sessions
  and empties the file; your phone's next request sends the new secret,
  and that one is kept. Then log in again from the game.
- **Since `rr3_cc_server.py` v5.54 (#423)** the server notices it: the log
  says `secret differs from the kept one` (once per server run), and a
  login from the game with the new secret logs `wrong code (phone's secret
  changed …; reset requested)` and files a reset request in
  `data/rr3-secret-reset-requests.json` (private). The admin checks with
  you (Discord) and adds your member id to `data/rr3-secret-resets.txt` as
  above; with a request open, **the secret from your request is kept at
  once** (log: `(requested secret kept)`), so you can log in straight away
  and no other phone can get its secret in first. Approve only a player
  who asked you: anyone who knows a player's Android id could file a
  request with their own secret.
- **Since `rr3_cc_server.py` v5.92 (#423)** this also works while CC
  enforces key attestation, where a reinstalled phone's syncs are refused:
  the refused sync notes the new secret and applies an admin reset. With
  `attest-dex@v4` (not in a build yet) no admin is needed: the phone's
  attestation proves the new secret and its own Android id, and CC keeps
  the new secret (log: `secret replaced by attestation (member N)`), at
  most once per 30 minutes (once a day before CC v6.63, #1132), only on a
  phone with a locked bootloader (key-attestation.md).
- **Since `rr3_cc_server.py` v6.63 (#1132)** a player with no secret on
  the server (a new player, or a reset with no open request) gets it kept
  as soon as their phone's proof of it passes, not one sync later. A
  website login before that redirects with `reason=no-secret`, and the
  page says the key isn't on the server yet (open the game, wait on the
  main menu, try again).
- **Since `rr3_cc_server.py` v6.01 (#710)** admins (`--lb-admins`) approve
  or reject the open requests on the site's **Admin tab** ("Login key
  resets"), with no `echo` on the box. Approve does exactly what the
  `data/rr3-secret-resets.txt` line does with a request open: the
  requested secret is kept at once. Reject drops the request. Each row
  shows what to check before approving, never the IP or a secret:
  - the username;
  - when the new secret was first seen and when the player asked;
  - whether the phone still sends it;
  - the latest proof of the new secret (passed, or why not);
  - when the old (kept) secret last came in.

  A warning appears when the old phone still syncs after the new secret
  appeared (two devices, or someone else's phone) and when no proof of the
  new secret passed. Since CC v6.63 (#1132) one also appears when the
  proof passed except that the bootloader is unlocked: the APK and the
  hardware are genuine, but the Android id can't be trusted, so check the
  rest before approving. Proofs and syncs are remembered only since CC's
  last start. API: `GET /prr/api/admin/resets`, `POST /prr/api/admin/resets`
  `{"action": "approve" | "reject", "member": N}` (header `X-PRR: 1`).
- **Since `rr3_cc_server.py` v6.74 (#1210)** the Admin tab has an
  **Approve all without warnings (N)** button above the table. It approves,
  in one go, every listed request that has no warning (a passed proof of
  the new secret, and the old phone silent since the new secret appeared);
  each approval is the same as the row's own Approve. Requests with a
  warning stay in the table to be judged one by one, and there is no
  "reject all". The site sends the member ids it listed, and the server
  checks the warnings again, so a request filed or changed since the page
  loaded is skipped. Proofs are remembered only since CC's last start:
  right after a restart every request carries "no proof", and the button
  appears again once the phones have sent a new proof. API: `POST
  /prr/api/admin/resets` `{"action": "approve", "members": [N, …]}`
  answers `{"ok": true, "approved": [N, …], "skipped": {"N": "why"}}`.
  Untested on the live site.
- **Since `rr3_cc_server.py` v7.02 (#1385)** the server checks the secret
  on every sync, not only on a website login (`--secret-check`). A sync
  whose secret differs from the kept one, or that sends none while one
  is kept:
  - `log` (the default): it is answered as before, and the log line says
    `(secret check: would refuse, secret differs)` or `(… no secret)`.
    This shows how many syncs enforcing would refuse before anyone is
    refused.
  - `enforce`: it is refused (403, or only the news popup with
    `--news-refused`; log `secret refused (secret differs)`). The refused
    sync still notes the new secret and applies an admin reset, so a
    reinstalled phone gets back in as above: a reset request approved on
    the Admin tab, or `data/rr3-secret-resets.txt`. Until then the game
    can't sync (no leaderboards, cloud save, OMP schedule).
  - `off`: no check.

  A player with no secret on the server keeps the first one sent, as
  before. A build without the secret patch (before b44, and b49) sends
  none: it is answered while no secret is kept for that player.
  Untested on the live server.
- To see the secret the server gets (for a test):
  `python3 tools/rr3_prr_secret.py show prr_secret.dat`.

## Patching

```
python3 tools/rr3_prr_secret.py check  libRealRacing3.so
python3 tools/rr3_prr_secret.py patch  libRealRacing3.so out.so
python3 tools/rr3_prr_secret.py patch  out.so back.so --restore
```

Works on the develified lib alone; needs no other patch. It writes in the
first 512 bytes of the code cave at 0x1583704 (`tables/lib-code-caves.csv`)
and in one instruction of the request header writer, which no other tool
uses (`tools/rr3_patch_sites.py check`). The secret only reaches a server
that knows `rrsecret:` (v5.16 or later); an older server ignores it.
