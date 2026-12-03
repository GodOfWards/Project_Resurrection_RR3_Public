# PC port: self-updater off

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

**What:** PRR builds of the PC port never check for or install updates.
The upstream port asks GitHub for the author's latest release at every
launch and can download and install its zip **without any hash or
signature check** (review §3, `../analysis/pc-community-port.md`). We
can't control what that release contains, so PRR builds turn it off.

**How:** one build-time switch, `kUpdaterEnabled` in `port/src/config.h`,
set to `false`. With it off:
- the launcher never contacts `api.github.com` and hides the
  Auto-update toggle and the Check button; the Updates line reads
  "vX · Updater off in this build";
- the update functions (`CheckForUpdates`, `DownloadFileWithProgress`,
  `LaunchUpdateApplyHelper`) refuse and return "Updates are turned off
  in this build", so no other caller can reach GitHub either;
  `rr3_pc.exe --check-update` prints that and exits 1;
- the `[updates]` keys in `rr3_pc.ini` are still read and written, but
  do nothing.

Setting it back to `true` restores upstream behaviour exactly. A PRR
updater that checks our own hashes is possible later; not planned.

**Status:** not built or tested (Windows/MSVC only). Issue #1223.

Every changed line: [details/pc-updater-off-details.md](details/pc-updater-off-details.md).
