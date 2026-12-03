# Server autostart: CC and MP as systemd user units

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

`rr3_cc_server.py` (CC) and `rr3_mp_server.py` (MP) on devel's box run as
**systemd user units of `user`** (`rr3-cc`, `rr3-mp`), not by hand with
`nohup`. They start at boot and come back after a crash. Issue #143 ("No
autostart"), #288 section D. Every step and the reasons:
[details/server-autostart-details.md](details/server-autostart-details.md).
The box itself: server-box.md.

## What it is

- Unit files in `~/.config/systemd/user/` (copies of `tools/systemd/`).
- **Flags** in `~/rr3/cc.args` and `~/rr3/mp.args`, one line each
  (`CC_ARGS=…`, `MP_ARGS=…`). These replace the saved `running-*.txt` lines.
- **Logs** still appended to `~/rr3/cc.log` and `~/rr3/mp.log`.
- **Lingering** (`loginctl enable-linger user`, root, once) keeps `user`'s
  units running without a login and starts them at boot.
- They can't run as root: a user unit runs as its user.

## Daily use (as `user`)

| Task | Command |
|---|---|
| Status | `systemctl --user status rr3-cc rr3-mp` |
| Log | `tail -f ~/rr3/cc.log` (starts, crashes: `journalctl --user -u rr3-cc`) |
| Change a flag | edit `~/rr3/cc.args`, then `systemctl --user restart rr3-cc` |
| New server file | copy it, then `systemctl --user restart rr3-cc` |
| Stop on purpose | `systemctl --user stop rr3-cc` (add `disable` to stay down after a reboot) |
| Start again | `systemctl --user start rr3-cc` |
| After a crash loop | `systemctl --user reset-failed rr3-cc`, fix the cause, `start` |

**Never `kill` or `nohup` a server by hand any more.** `Restart=always`
brings a killed server back after 5 s, and a `nohup` copy would clash on the
port. A server that fails 5 times in 5 minutes stays down until
`reset-failed`.

**"Failed to connect to user scope bus"** (seen by devel from a `su` shell, 2026-11-12): `systemctl --user` needs `user`'s user session. Log in as `user` over SSH, or use `machinectl shell user@.host`; from a `su - user` shell run `export XDG_RUNTIME_DIR=/run/user/$(id -u)` first.

## Rollback to the manual start

```bash
systemctl --user disable --now rr3-mp rr3-cc
```

Then start both with the `nohup` lines in server-box.md,
using the arguments from `~/rr3/cc.args` and `~/rr3/mp.args`.
