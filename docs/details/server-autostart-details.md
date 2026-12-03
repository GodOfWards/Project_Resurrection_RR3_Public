# Server autostart: details

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../server-autostart.md](../server-autostart.md). Unit files:
`tools/systemd/`. Issue #143, #288 section D.

## Why user units

Before, CC and MP were started by hand as `user` with `nohup … &` from saved
lines. Nothing restarted them after a crash or a reboot, and retyped lines
went wrong (2026-11-08: one start ran as root, another lost
`--attest-enforce`).

Survey of the box (2026-11-09): systemd 259; devel's own services are system
units (`caddy`, `rr3-assets`, `rr3-server`, `website`); `user` had no crontab
and `Linger=no`.

| | System units | **User units + linger (chosen)** | `@reboot` cron + watchdog |
|---|---|---|---|
| Root | install and every deploy (sudo) | once (`enable-linger`) | never |
| Can run as root by mistake | if `User=` is wrong | no | no |
| Crash restart | yes | yes | up to 1 min, own script |
| devel's `/etc` touched | yes | no | no |

Tom chose user units (2026-11-09). Devel's services are not changed.

## Unit settings

| Setting | Why |
|---|---|
| `WorkingDirectory=/srv/rr3` | the servers use relative paths (`data/…`, `assets`) |
| `EnvironmentFile=…/cc.args`, `ExecStart=… $CC_ARGS` | flags in one file: change = edit + `restart`, no `daemon-reload`. `$VAR` unquoted is split on spaces, so no argument may contain a space or quotes |
| CC: `venv/bin/python3` | the venv carries the attestation packages (`venv/bin/python3` is a symlink to the system Python; the venv is what matters) |
| MP: `/usr/bin/python3` | as before |
| `StandardOutput=append:…/cc.log`, `StandardError=inherit` | same as `>> cc.log 2>&1`; existing tools and greps keep working. The log files must exist and belong to `user` |
| `PYTHONUNBUFFERED=1` | lines reach the log at once, not in blocks |
| `Restart=always`, `RestartSec=5` | a crash or a stray `kill` brings the server back; only `systemctl stop` keeps it down |
| `StartLimitIntervalSec=300`, `StartLimitBurst=5` | crash-loop guard (e.g. a bad allowlist line that stops CC from starting) |
| MP: `After=` + `Wants=rr3-cc.service` | MP reads `data/rr3-admit.json`, which CC writes; a missing file admits nobody. Not `Requires=`: stopping CC doesn't stop MP |
| `UMask=0027` | new files (in `data/`, which holds secrets) are not readable by other users |
| `NoNewPrivileges=yes` | no setuid escalation from the servers |
| `WantedBy=default.target` | starts with `user`'s user manager, at boot with lingering |

Nothing secret is in the unit or args files: keys and player data stay in
`data/`. Args files: `chmod 640`.

## Install (once; Tom runs every command)

1. **As root, once** (tell devel first):
   `sudo loginctl enable-linger user && loginctl show-user user -p Linger`
   → `Linger=yes`. Check `echo "$XDG_RUNTIME_DIR"; systemctl --user is-system-running`.
2. **Save the rollback line, write the args files** from the line to run
   (`tools/systemd/*.args.example` shows the format):
   `pgrep -fa "rr3_(cc|mp)_server.py" > ~/running-before-units.txt`, then
   `printf 'CC_ARGS=%s\n' '<args>' > ~/rr3/cc.args`. An unchanged server's
   args can be copied from its process:
   `tr '\0' ' ' </proc/<pid>/cmdline | cut -d' ' -f3-`. `chmod 640` both.
3. **Units:** copy `tools/systemd/rr3-cc.service` and `rr3-mp.service` to
   `~/.config/systemd/user/`, then
   `systemctl --user daemon-reload && systemd-analyze --user verify rr3-cc.service rr3-mp.service`.
4. **Switch over** (a few seconds down): `kill` the `nohup` processes, wait
   until `pgrep` finds none, then `systemctl --user enable --now rr3-cc rr3-mp`.
5. **Check:** `ps -o user,pid,cmd` shows `user`; fresh start lines in both
   logs; `ss -lntup` shows 62000–62002.
6. **Crash test:** `kill -9 $(systemctl --user show -p MainPID --value rr3-cc)`,
   wait 8 s: a new MainPID, `is-active` says `active`.

## Status

**Live since 2026-11-10 16:05:55 UTC** (Tom, in the CC v5.82 deploy window):
`Linger=yes` (checked again by Tom: units start at boot without a login); `systemd-analyze --user verify` OK; both units `active
(running)` as `user`; CC v5.82 and MP v0.29 start lines in their logs; ports
62000/62001 (UDP) and 62002 (TCP) listening. **Crash test passed:** `kill -9`
of CC's MainPID → a new MainPID within 8 s, both `active`. Reboot not tested.
