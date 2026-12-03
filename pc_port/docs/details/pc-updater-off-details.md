# PC port: self-updater off (details)

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Summary: [../pc-updater-off.md](../pc-updater-off.md). Base: upstream
`port/` at fork commit `2ca4670` (v1.2.0); carried to `294e0ba` (v1.3.0)
on 2026-12-01 ([pc-upstream-merges-details.md](pc-upstream-merges-details.md)).
Every changed spot carries a `// PRR:` comment.

**On v1.3.0:** `config.h` and `updater.cpp` hunks are unchanged
(`kPortVersion` is now `"1.3.0"`). In `configurator.cpp` the hunks moved
(`StartUpdateCheckAsync` @1466, `OpenUpdateDialog` @1487, Updates
section @2247, `ToggleAutoUpdate` @2567 in v1.3.0) and the Updates
section now uses upstream's theme colours:

```diff
             if (!kUpdaterEnabled) {  // PRR: updater off (config.h)
                 ust = L"v" + Utf8ToWide(effective_version) + L" · Updater off in this build";
             }
             Gdiplus::SolidBrush br_ust(ToGdip(latest_release.update_available ? (pal.alt ? kAltCrimson : kColAmber) : pal.card_sub));
-            draw_txt(kContentX + 16, 501, 224, 18, ust.c_str(), f_sub, br_ust);
-
-            draw_txt(kContentX + 248, 470, 88, 62, L"Auto-update", f_sub, pal.alt ? br_card_txt : br_sec, &sf_right);
-            DrawToggleSwitch(g, kContentX + 346, 489, sp_auto_update.val, HitKind::ToggleAutoUpdate);
+            draw_txt(kContentX + 16, 501, kUpdaterEnabled ? 224 : 480, 18, ust.c_str(), f_sub, br_ust);
+
+            if (kUpdaterEnabled) {  // PRR: no update controls when the updater is off
+                draw_txt(kContentX + 248, 470, 88, 62, L"Auto-update", f_sub, pal.alt ? br_card_txt : br_sec, &sf_right);
+                DrawToggleSwitch(g, kContentX + 346, 489, sp_auto_update.val, HitKind::ToggleAutoUpdate);
                 // Check button, as in the v1.2.0 diff below
+            }
```

No new update path in v1.3.0: the callers of the three gated functions
are the same. The full diff below is against v1.2.0.

**v1.3.1** (merged 2026-12-02): upstream changed only code behind the
gates: `ExtractUpdateZipToStaging` also skips `versions/` entries;
`LaunchUpdateApplyHelper`'s batch file uses delayed expansion (`!PID!`),
15 copy retries, `start /D`, and `CREATE_NEW_PROCESS_GROUP` instead of
`DETACHED_PROCESS`. Clean merge; the three gates and their callers are
unchanged. The Updates card keeps our layout at upstream's new positions
([pc-upstream-merges-details.md](pc-upstream-merges-details.md), item 3).

**`4de1e25`** (merged 2026-12-03): upstream reworded `updater.cpp`'s
status lines and the "Update" box title only. Clean merge; the three
gates and their callers are unchanged.

| File | Change |
|---|---|
| `src/config.h` | new `kUpdaterEnabled = false` |
| `src/updater.cpp` | `CheckForUpdates`, `DownloadFileWithProgress`, `LaunchUpdateApplyHelper` return an error first when off. Pure helpers (`CompareSemver`, `ParseLatestReleaseJson`, `IsTrustedGithubUrl`, zip extraction, `CleanupLeftoverUpdateFiles`) unchanged |
| `src/configurator.cpp` | `StartUpdateCheckAsync`, `OpenUpdateDialog` and the Auto-update toggle do nothing when off; the Updates section draws only the status line (wider, 480 px) |

Not changed: `main.cpp` (its `--check-update` gets the error from
`CheckForUpdates`), `rr3_pc.ini`, tests (none call the network
functions).

## Full diff

```diff
diff --git a/pc_port/port/src/config.h b/pc_port/port/src/config.h
index 82d15da..1915f29 100644
--- a/pc_port/port/src/config.h
+++ b/pc_port/port/src/config.h
@@ -5,6 +5,10 @@
 
 inline constexpr const char* kPortVersion = "1.2.0";
 inline constexpr const char* kGithubRepoSlug = "PythonnXD/Real-Racing-3-PC-Port";
+// PRR (Project Resurrection, 2026-11-30): the self-updater installs release zips
+// from GitHub with no hash or signature check, so it is off in PRR builds. When
+// false, the updater never contacts GitHub and the launcher hides its controls.
+inline constexpr bool kUpdaterEnabled = false;
 
 enum class WindowMode {
     Windowed,
diff --git a/pc_port/port/src/configurator.cpp b/pc_port/port/src/configurator.cpp
index 4f72799..e8565b8 100644
--- a/pc_port/port/src/configurator.cpp
+++ b/pc_port/port/src/configurator.cpp
@@ -1240,6 +1240,7 @@ public:
     }
 
     void StartUpdateCheckAsync(bool manual) {
+        if (!kUpdaterEnabled) return;  // PRR: updater off (config.h)
         if (update_checking || !hwnd) return;
         update_checking = true;
         update_status_line = L"v" + Utf8ToWide(effective_version) + L" · Checking...";
@@ -1261,6 +1262,7 @@ public:
     }
 
     void OpenUpdateDialog(bool auto_start) {
+        if (!kUpdaterEnabled) return;  // PRR: updater off (config.h)
         if (!latest_release.update_available) return;
         UpdatePopupResult res = ShowUpdatePopup(hwnd, hinst, dpi, latest_release,
                                                 auto_start, update_popup_screenshot);
@@ -1953,16 +1955,21 @@ public:
             std::wstring ust = update_status_line.empty()
                                    ? (L"v" + Utf8ToWide(effective_version))
                                    : update_status_line;
+            if (!kUpdaterEnabled) {  // PRR: updater off (config.h)
+                ust = L"v" + Utf8ToWide(effective_version) + L" · Updater off in this build";
+            }
             Gdiplus::SolidBrush br_ust(ToGdip(latest_release.update_available ? kColAmber : kColMuted));
-            draw_txt(kContentX + 16, 501, 224, 18, ust.c_str(), f_sub, br_ust);
+            draw_txt(kContentX + 16, 501, kUpdaterEnabled ? 224 : 480, 18, ust.c_str(), f_sub, br_ust);
 
-            draw_txt(kContentX + 248, 470, 88, 62, L"Auto-update", f_sub, br_sec, &sf_right);
-            DrawToggleSwitch(g, kContentX + 346, 489, sp_auto_update.val, HitKind::ToggleAutoUpdate);
+            if (kUpdaterEnabled) {  // PRR: no update controls when the updater is off
+                draw_txt(kContentX + 248, 470, 88, 62, L"Auto-update", f_sub, br_sec, &sf_right);
+                DrawToggleSwitch(g, kContentX + 346, 489, sp_auto_update.val, HitKind::ToggleAutoUpdate);
 
-            const wchar_t* chk_lbl = update_checking ? L"Checking..."
-                                                     : (latest_release.update_available ? L"Update" : L"Check now");
-            DrawButton(g, f_sub_semi, kContentX + 412, 485, 100, 32, chk_lbl,
-                       HitKind::BtnCheckUpdate, 0, false, latest_release.update_available);
+                const wchar_t* chk_lbl = update_checking ? L"Checking..."
+                                                         : (latest_release.update_available ? L"Update" : L"Check now");
+                DrawButton(g, f_sub_semi, kContentX + 412, 485, 100, 32, chk_lbl,
+                           HitKind::BtnCheckUpdate, 0, false, latest_release.update_available);
+            }
         }
 
         BitBlt(hdc, 0, 0, cw, ch, mem_dc, 0, 0, SRCCOPY);
@@ -2205,6 +2212,7 @@ public:
                 break;
             }
             case HitKind::ToggleAutoUpdate:
+                if (!kUpdaterEnabled) break;  // PRR: updater off (config.h)
                 cfg.auto_install_updates = !cfg.auto_install_updates;
                 sp_auto_update.target = cfg.auto_install_updates ? 1.0f : 0.0f;
                 dirty = true;
diff --git a/pc_port/port/src/updater.cpp b/pc_port/port/src/updater.cpp
index ade90e4..8b3d056 100644
--- a/pc_port/port/src/updater.cpp
+++ b/pc_port/port/src/updater.cpp
@@ -399,6 +399,10 @@ ReleaseInfo ParseLatestReleaseJson(const std::string& json_text, const std::stri
 ReleaseInfo CheckForUpdates(const std::string& current_version, const std::string& repo_slug) {
     ReleaseInfo info;
     info.current_version = StripLeadingV(current_version);
+    if (!kUpdaterEnabled) {  // PRR: updater off (config.h)
+        info.error = "Updates are turned off in this build.";
+        return info;
+    }
 
     HINTERNET h_sess = OpenHttpSession("RealRacing3-PC-Port/" + info.current_version);
     if (!h_sess) {
@@ -470,6 +474,10 @@ bool DownloadFileWithProgress(const std::string& url,
                               const std::function<void(uint64_t downloaded, uint64_t total)>& on_progress,
                               std::atomic<bool>* cancel_flag,
                               std::string& out_error) {
+    if (!kUpdaterEnabled) {  // PRR: updater off (config.h)
+        out_error = "Updates are turned off in this build.";
+        return false;
+    }
     if (!IsTrustedGithubUrl(url)) {
         out_error = "Blocked untrusted download URL.";
         return false;
@@ -762,6 +770,10 @@ bool LaunchUpdateApplyHelper(const std::filesystem::path& staging_dir,
                              const std::filesystem::path& zip_path,
                              const std::filesystem::path& install_dir,
                              std::string& out_error) {
+    if (!kUpdaterEnabled) {  // PRR: updater off (config.h)
+        out_error = "Updates are turned off in this build.";
+        return false;
+    }
     const auto script_path = install_dir / "_apply_update.cmd";
     const DWORD pid = GetCurrentProcessId();
 
```
