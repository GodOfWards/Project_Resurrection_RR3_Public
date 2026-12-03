# "Someone beat your time" mail for every event

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #163. Tool: `tools/rr3_friends_mail.py`. Details:
[details/friends-mail-details.md](details/friends-mail-details.md).

**Status:** written 2026-10-24. **Confirmed in game 2026-10-26** with b37
(two phones, `rr3_cc_server.py` v5.8): the mail shows.

## What it does

When another player beats your time, our server (`rr3_cc_server.py`, mail
since v5.6) sends a "someone beat your time" mail. Unpatched RR3 throws the mail
away unless the phone already has friends' results for that event. Without
Facebook friends the phone almost never asks for those results, so every
mail was dropped (test 2026-10-24: the server sent two mails for Dubai Oval,
neither phone showed one).

This patch makes the phone keep the mail for any event: when the event has
no friends' results yet, an empty entry is made for it, the same way the
game does when friends' results arrive.

The game's own filter for which mails can be shown or opened (event type,
event unlocked) is unchanged.

## Use

```sh
python3 tools/rr3_friends_mail.py check LIB
python3 tools/rr3_friends_mail.py patch IN OUT          # --restore puts develified back
```

Works on its own or with every other patch tool (no shared addresses,
`tables/lib-patch-sites.csv`). Needs a server that sends mail
(`rr3_cc_server.py` v5.6 or later). Mail the phone already received and
dropped is not sent again: beat a time again after installing.

## Who gets the mail (server, CC v6.0)

Since `rr3_cc_server.py` v6.0 (issue #703, 2026-11-12) the mail goes
**only between PRR friends**: when you set a new best on a Time Trial,
World Time Trial or Time Trial Championship event, the server mails the
friends whose time you passed (at most 20, the fastest). Friends are the
ones made on the PRR friends site: both players must have accepted, a
pending request does not count. A player with no friends gets no "beaten
your time" mail. Removing a friend also stops the mail they already had
waiting. Admins still get every mail. OMP lap times send no mail.

The server owner can turn the rule off with `--mail-all` (everyone
passed is mailed, as before v6.0). Not tested in game.
