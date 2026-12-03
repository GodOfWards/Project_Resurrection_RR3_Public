// Project Resurrection's game log (issue #904). Part of Project
// Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
// supported by Electronic Arts.
package com.prr;

/*
 * Started by GetInfo.GetDeviceMacAddress() (rr3_log_dex.py adds the call),
 * once per game start, in a background thread. Every error ends the thread
 * quietly; the game never waits for it. Files, in
 * Android/media/com.ea.games.r3_row/prr-log/ (Context.getExternalMediaDirs(),
 * no permission, reachable with a file manager on Android 11+):
 *
 * 1. rr3-log.txt: this session's log. `logcat -v threadtime --pid=<own pid>`
 *    (Java and native lines), masked line by line (mask()), repeated lines
 *    folded, cut off at CUT_OFF characters. At start the older sessions move
 *    to rr3-log.1.txt and rr3-log.2.txt (SESSIONS kept). The header names
 *    the pid, the start time, Android, the phone model and the APK; a
 *    "# member id N" line follows once the game logs it.
 * 2. rr3-crash-<yyyyMMdd-HHmmss>.zip, at the next start, one per abnormal
 *    exit of the game's process not reported yet (Android 11+,
 *    ActivityManager.getHistoricalProcessExitReasons): report.txt (reason,
 *    description, the dead process's last logcat lines), session-log.txt
 *    (the end of that session's rr3-log file), and tombstone.pb (native
 *    crash, Android 12+: Android's tombstone protobuf as it comes, minus its
 *    own unmasked logcat lines, field 18; tools/rr3_tombstone.py reads it)
 *    or anr-trace.txt (ANR). Android 8-10: one zip when
 *    `logcat -b crash` holds lines not reported yet. CRASH_KEEP kept.
 *    The time of the newest exit seen is kept in files/doc/prr_log.dat.
 * 3. Android 10+: each new crash zip is copied to Download/RR3/ through
 *    MediaStore (no permission); DOWNLOAD_KEEP of our own copies kept.
 *
 * v2: masking checks only the message (after the threadtime prefix and
 * tag), so lines with nothing to mask skip the patterns. And the debug
 * menu's PRR > Log (rr3_debug_menu.py settings v7: files/doc/
 * debug_menu_settings.dat, flags bit 2) turns the live log off from the
 * next start: no rr3-log.txt and no rotation (the last logs stay); crash
 * reports are written as before. No file, or an older one, means ON.
 *
 * Masked before anything is written: the values of prr_secret.dat (hex,
 * base64) and prr_att.dat and the Android id, as literal strings; the text
 * after token / secret / password / Authorization / device UID / X-PRR-*;
 * IPv4 and IPv6 addresses (and MAC addresses, which look the same). The
 * member id is kept: helpers match it with CC's log.
 *
 * One class, no inner classes (rr3_log_dex.py copies one smali file).
 */

import android.app.Activity;
import android.app.ActivityManager;
import android.app.ApplicationExitInfo;
import android.content.ContentResolver;
import android.content.ContentUris;
import android.content.ContentValues;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.provider.MediaStore;
import android.provider.Settings;
import android.util.Base64;
import android.util.Log;

import com.firemonkeys.cloudcellapi.CC_Component;

import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.io.OutputStreamWriter;
import java.io.RandomAccessFile;
import java.text.SimpleDateFormat;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Date;
import java.util.List;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import java.util.zip.ZipEntry;
import java.util.zip.ZipOutputStream;

public final class PrrLog implements Runnable {
    public static final int VERSION = 2;
    static final String TAG = "PRR";
    static final String DIR = "prr-log";
    static final String LOG = "rr3-log";            // rr3-log.txt, rr3-log.1.txt, rr3-log.2.txt
    static final int SESSIONS = 3;
    static final long CUT_OFF = 2L * 1024 * 1024;   // characters per session
    static final String CRASH = "rr3-crash-";
    static final int CRASH_KEEP = 5;
    static final int DOWNLOAD_KEEP = 3;
    static final String DOWNLOAD_PATH = "Download/RR3/";
    static final String STATE_FILE = "prr_log.dat";
    static final String MENU_FILE = "debug_menu_settings.dat";  // v2: the debug menu's PRR > Log
    static final int LOG_OFF_BIT = 4;               // flags (+0x14) bit 2
    static final int TAIL_LINES = 5000;             // logcat lines of the dead process in report.txt
    static final long TAIL_BYTES = 512 * 1024;      // end of its rr3-log file in session-log.txt
    static final long TRACE_MAX = 8L * 1024 * 1024; // tombstone / ANR trace
    static final int EXITS_MAX = 16;
    static final int WAIT_ACTIVITY_S = 120;
    static final String MASK = "***";

    // ApplicationExitInfo.REASON_*: names by number, and the ones that get a report
    static final String[] REASONS = {"UNKNOWN", "EXIT_SELF", "SIGNALED", "LOW_MEMORY", "CRASH", "CRASH_NATIVE",
        "ANR", "INITIALIZATION_FAILURE", "PERMISSION_CHANGE", "EXCESSIVE_RESOURCE_USAGE", "USER_REQUESTED",
        "USER_STOPPED", "DEPENDENCY_DIED", "OTHER", "FREEZER", "PACKAGE_STATE_CHANGE", "PACKAGE_UPDATED"};
    static final int[] REPORTED = {2, 3, 4, 5, 6, 7, 9, 12};
    static final int CRASH_NATIVE = 5;
    static final int ANR = 6;
    static final int TOMBSTONE_LOGS = 18;           // Tombstone.log_buffers (AOSP tombstone.proto)

    static final Pattern KEYED = Pattern.compile(
        "(?i)((?:token|secret|password|passwd|x-prr-att|x-prr-sig)\"?\\s*[:=]\\s*\"?)[^\\s\\],;\"')}&]+");
    static final Pattern AUTH = Pattern.compile("(?i)((?:proxy-)?authorization\"?\\s*[:=]\\s*).+");
    static final Pattern UID = Pattern.compile("(?i)(device\\s*uid\\s*[:=]\\s*)\\S+");
    static final Pattern IPV4 = Pattern.compile("(?<![\\d.])(?:\\d{1,3}\\.){3}\\d{1,3}(?![\\d.])");
    static final Pattern IPV6 = Pattern.compile(
        "(?<![0-9A-Za-z:])[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?![0-9A-Za-z:])");
    static final Pattern MEMBER = Pattern.compile("(?i)memberid\\s*[:=]\\s*(\\d{3,})");

    private static boolean started;
    private static volatile String[] secrets = new String[0];

    /** Called by GetInfo.GetDeviceMacAddress(); never throws, never blocks. */
    public static synchronized void start() {
        try {
            if (started) {
                return;
            }
            started = true;
            Thread t = new Thread(new PrrLog(), "prr-log");
            t.setDaemon(true);
            t.setPriority(Thread.MIN_PRIORITY);
            t.start();
        } catch (Throwable e) {
            // nothing: the game goes on as before
        }
    }

    @Override
    public void run() {
        try {
            work();
        } catch (Throwable e) {
            log("log stopped: " + e);
        }
    }

    private static void work() throws Exception {
        Activity a = null;
        for (int i = 0; a == null; i++) {
            a = CC_Component.GetActivity();
            if (a == null) {
                if (i >= WAIT_ACTIVITY_S) {
                    return;
                }
                Thread.sleep(1000);
            }
        }
        File dir = logDir(a);
        if (dir == null) {
            return;
        }
        loadSecrets(a);
        boolean off = logOff(a);
        if (!off) {
            rotate(dir);                            // off: the last logs stay as they are
        }
        String exits;
        try {
            exits = reportExits(a, dir);
        } catch (Throwable e) {
            exits = "# exits: not read (" + e + ")\n";
        }
        if (off) {
            log("log: off (debug menu PRR > Log); crash reports only");
            return;
        }
        live(a, dir, exits);
    }

    /** v2: true when the debug menu's PRR > Log is OFF (debug_menu_settings.dat, flags bit 2). */
    static boolean logOff(Activity a) {
        return logOffFlag(read(docFile(a, MENU_FILE), 4096));
    }

    /**
     * The settings file rr3_debug_menu.py (settings v7+) writes: "RRDM",
     * version, ..., flags at +0x14 (int32, little-endian), bit 2 = log OFF.
     * No file, a short one (versions before flags) or a wrong magic: ON.
     */
    static boolean logOffFlag(byte[] b) {
        if (b == null || b.length < 0x18 || b[0] != 'R' || b[1] != 'R' || b[2] != 'D' || b[3] != 'M') {
            return false;
        }
        return (b[0x14] & LOG_OFF_BIT) != 0;
    }

    // ---------- files ----------

    static File logDir(Activity a) {
        File base = null;
        try {
            File[] m = a.getExternalMediaDirs();
            for (int i = 0; m != null && i < m.length && base == null; i++) {
                base = m[i];
            }
        } catch (Throwable e) {
            // older or odd phones: the app's own folder below
        }
        if (base == null) {
            base = a.getExternalFilesDir(null);
        }
        if (base == null) {
            return null;
        }
        File d = new File(base, DIR);
        d.mkdirs();
        return d.isDirectory() ? d : null;
    }

    static void rotate(File dir) {
        new File(dir, LOG + "." + (SESSIONS - 1) + ".txt").delete();
        for (int k = SESSIONS - 2; k >= 0; k--) {
            File f = new File(dir, k == 0 ? LOG + ".txt" : LOG + "." + k + ".txt");
            if (f.isFile()) {
                f.renameTo(new File(dir, LOG + "." + (k + 1) + ".txt"));
            }
        }
    }

    private static File docFile(Activity a, String name) {
        for (File d : new File[] {a.getExternalFilesDir(null), a.getFilesDir()}) {
            if (d != null && new File(d, "doc").isDirectory()) {
                return new File(new File(d, "doc"), name);
            }
        }
        return null;
    }

    private static byte[] read(File f, int max) {
        if (f == null || f.length() <= 0 || f.length() > max) {
            return null;
        }
        try (InputStream in = new FileInputStream(f)) {
            byte[] b = new byte[(int) f.length()];
            int n = 0;
            while (n < b.length) {
                int r = in.read(b, n, b.length - n);
                if (r < 0) {
                    break;
                }
                n += r;
            }
            return n == b.length ? b : Arrays.copyOf(b, n);
        } catch (IOException e) {
            return null;
        }
    }

    // ---------- masking ----------

    static void loadSecrets(Activity a) {
        List<String> s = new ArrayList<String>();
        try {
            addSecret(s, Settings.Secure.getString(a.getContentResolver(), "android_id"));
        } catch (Throwable e) {
            // nothing
        }
        byte[] secret = read(docFile(a, "prr_secret.dat"), 4096);
        if (secret != null) {
            String hex = hex(secret);
            addSecret(s, hex);
            addSecret(s, hex.toUpperCase(Locale.US));
            try {
                addSecret(s, Base64.encodeToString(secret, Base64.NO_WRAP));
            } catch (Throwable e) {
                // nothing
            }
        }
        byte[] att = read(docFile(a, "prr_att.dat"), 4096);
        if (att != null) {
            try {
                addSecret(s, new String(att, "UTF-8").trim());
            } catch (IOException e) {
                // nothing
            }
        }
        setSecrets(s.toArray(new String[0]));
    }

    static void setSecrets(String[] s) {
        secrets = s;
    }

    private static void addSecret(List<String> s, String v) {
        if (v != null && v.length() >= 8 && !s.contains(v)) {
            s.add(v);
        }
    }

    /**
     * The line with private values replaced (see the class comment). v2: in a
     * threadtime line only the message (after "TAG: ") is checked, so the
     * quick "nothing to mask" test isn't defeated by the prefix's time and
     * the tag's colon. Other lines are checked whole.
     */
    public static String mask(String s) {
        int p = messageStart(s);
        if (p == 0) {
            return maskText(s);
        }
        String body = s.substring(p);
        String m = maskText(body);
        return m == body ? s : s.substring(0, p) + m;
    }

    /**
     * Where the message starts in a `logcat -v threadtime` line,
     * "MM-DD HH:MM:SS.mmm  PID  TID L TAG     : message", or 0 if s isn't one.
     */
    static int messageStart(String s) {
        int n = s.length();
        if (n < 25 || s.charAt(2) != '-' || s.charAt(5) != ' ' || s.charAt(8) != ':' || s.charAt(11) != ':'
                || s.charAt(14) != '.') {
            return 0;
        }
        int[] digits = {0, 1, 3, 4, 6, 7, 9, 10, 12, 13, 15, 16, 17};
        for (int i : digits) {
            char c = s.charAt(i);
            if (c < '0' || c > '9') {
                return 0;
            }
        }
        int i = 18;
        for (int field = 0; field < 2; field++) {   // pid, tid: spaces then digits
            int start = i;
            while (i < n && s.charAt(i) == ' ') {
                i++;
            }
            if (i == start) {
                return 0;
            }
            start = i;
            while (i < n && s.charAt(i) >= '0' && s.charAt(i) <= '9') {
                i++;
            }
            if (i == start) {
                return 0;
            }
        }
        if (i + 3 > n || s.charAt(i) != ' ' || "VDIWEFA".indexOf(s.charAt(i + 1)) < 0 || s.charAt(i + 2) != ' ') {
            return 0;
        }
        int colon = s.indexOf(": ", i + 3);         // the tag ends at the first ": "
        return colon < 0 ? 0 : colon + 2;
    }

    /** mask() on text without a prefix; returns s itself when nothing changed. */
    static String maskText(String s) {
        String in = s;
        for (String v : secrets) {
            if (s.indexOf(v) >= 0) {
                s = s.replace(v, MASK);
            }
        }
        if (s.indexOf(':') < 0 && s.indexOf('=') < 0 && s.indexOf('.') < 0) {
            return s;
        }
        s = AUTH.matcher(s).replaceAll("$1" + MASK);
        s = KEYED.matcher(s).replaceAll("$1" + MASK);
        s = UID.matcher(s).replaceAll("$1" + MASK);
        s = IPV4.matcher(s).replaceAll("x.x.x.x");
        if (s.indexOf(':') >= 0) {
            Matcher m = IPV6.matcher(s);
            StringBuffer b = null;
            while (m.find()) {
                String g = m.group();
                if (g.indexOf("::") >= 0 || hasHexLetter(g)) {
                    if (b == null) {
                        b = new StringBuffer();
                    }
                    m.appendReplacement(b, "x:x:x:x");
                }
            }
            if (b != null) {
                m.appendTail(b);
                s = b.toString();
            }
        }
        return s.equals(in) ? in : s;
    }

    private static boolean hasHexLetter(String g) {
        for (int i = 0; i < g.length(); i++) {
            char c = (char) (g.charAt(i) | 0x20);
            if (c >= 'a' && c <= 'f') {
                return true;
            }
        }
        return false;
    }

    // ---------- the live log ----------

    /** The part of a threadtime line after its timestamp: equal keys are folded. */
    static String key(String line) {
        return line.length() > 18 ? line.substring(18) : line;
    }

    private static void live(Activity a, File dir, String exits) throws Exception {
        int pid = android.os.Process.myPid();
        Process p = Runtime.getRuntime().exec(new String[] {"logcat", "-v", "threadtime", "--pid=" + pid});
        try (BufferedWriter w = new BufferedWriter(new OutputStreamWriter(
                 new FileOutputStream(new File(dir, LOG + ".txt")), "UTF-8"), 16384);
             BufferedReader in = new BufferedReader(new InputStreamReader(p.getInputStream(), "UTF-8"), 16384)) {
            String head = header(a, pid) + exits;
            w.write(head);
            w.flush();
            log("log: " + new File(dir, LOG + ".txt"));
            long size = head.length();
            String prev = null;
            int repeats = 0;
            boolean member = false;
            String line;
            while ((line = in.readLine()) != null) {
                String k = key(line);
                if (k.equals(prev)) {
                    repeats++;
                } else {
                    StringBuilder out = new StringBuilder();
                    if (repeats > 0) {
                        out.append("    (previous line repeated ").append(repeats).append(" times)\n");
                        repeats = 0;
                    }
                    prev = k;
                    if (!member) {
                        Matcher m = MEMBER.matcher(line);
                        if (m.find()) {
                            out.append("# member id ").append(m.group(1)).append('\n');
                            member = true;
                        }
                    }
                    out.append(mask(line)).append('\n');
                    w.write(out.toString());
                    size += out.length();
                    if (size >= CUT_OFF) {
                        w.write("# cut off at 2 MB (log-dex v" + VERSION + "): the rest of this session is not kept\n");
                        break;
                    }
                }
                if (!in.ready()) {
                    w.flush();                      // nothing more waiting: write what we have
                }
            }
        } finally {
            p.destroy();
        }
    }

    private static String header(Activity a, int pid) {
        StringBuilder h = new StringBuilder();
        h.append("# Project Resurrection game log (log-dex v").append(VERSION).append(")\n");
        h.append("# pid ").append(pid).append(", started ").append(when(System.currentTimeMillis())).append('\n');
        h.append("# Android ").append(Build.VERSION.RELEASE).append(" (SDK ").append(Build.VERSION.SDK_INT)
            .append("), ").append(Build.MANUFACTURER).append(' ').append(Build.MODEL).append('\n');
        try {
            File apk = new File(a.getApplicationInfo().sourceDir);
            h.append("# APK ").append(apk.length()).append(" bytes, installed ").append(when(apk.lastModified()))
                .append('\n');
        } catch (Throwable e) {
            // nothing
        }
        h.append("# masked: tokens, secrets, device UID, IP addresses; the member id is kept\n");
        return h.toString();
    }

    static String when(long ms) {
        return new SimpleDateFormat("yyyy-MM-dd HH:mm:ss Z", Locale.US).format(new Date(ms));
    }

    // ---------- crash reports ----------

    static String reasonName(int r) {
        return (r >= 0 && r < REASONS.length ? REASONS[r] : "REASON_" + r) + " (" + r + ")";
    }

    static boolean reported(int r) {
        for (int x : REPORTED) {
            if (x == r) {
                return true;
            }
        }
        return false;
    }

    /** Writes the crash zips not written yet; returns the header lines naming the earlier exits. */
    private static String reportExits(Activity a, File dir) throws Exception {
        File state = docFile(a, STATE_FILE);
        if (state == null) {
            state = new File(dir, "." + STATE_FILE);
        }
        String st = "";
        byte[] sb = read(state, 4096);
        if (sb != null) {
            st = new String(sb, "UTF-8");
        }
        if (Build.VERSION.SDK_INT < 30) {
            return reportOld(a, dir, state, st);
        }
        long last = 0;
        Matcher lm = Pattern.compile("(?m)^t=(\\d+)$").matcher(st);
        if (lm.find()) {
            last = Long.parseLong(lm.group(1));
        }
        ActivityManager am = (ActivityManager) a.getSystemService("activity");
        List<ApplicationExitInfo> exits = am.getHistoricalProcessExitReasons(a.getPackageName(), 0, EXITS_MAX);
        StringBuilder sum = new StringBuilder();
        long newest = last;
        int written = 0;
        for (ApplicationExitInfo e : exits) {       // newest first
            if (e.getTimestamp() <= last) {
                continue;
            }
            newest = Math.max(newest, e.getTimestamp());
            String proc = e.getProcessName();
            sum.append("# earlier exit: ").append(when(e.getTimestamp())).append(", ")
                .append(reasonName(e.getReason())).append(", pid ").append(e.getPid());
            if (proc != null && !proc.equals(a.getPackageName())) {
                sum.append(", process ").append(proc);
            }
            if (e.getDescription() != null) {
                sum.append(", ").append(mask(e.getDescription()));
            }
            sum.append('\n');
            if (reported(e.getReason()) && (proc == null || proc.equals(a.getPackageName()))
                    && written < CRASH_KEEP) {
                File z = crashZip(a, dir, e, null);
                if (z != null) {
                    written++;
                    sum.append("# crash report: ").append(z.getName()).append('\n');
                }
            }
        }
        writeState(state, "t=" + newest + "\n");
        prune(dir);
        return sum.toString();
    }

    /** Android 8-10: no exit reasons; a report when `logcat -b crash` has lines not reported yet. */
    private static String reportOld(Activity a, File dir, File state, String st) throws Exception {
        List<String> lines = logcat(new String[] {"logcat", "-d", "-v", "threadtime", "-b", "crash"});
        if (lines.isEmpty()) {
            return "# exits: Android 11+ only; no crash lines in the log buffer\n";
        }
        String mark = "c=" + Integer.toHexString(lines.get(lines.size() - 1).hashCode());
        if (st.indexOf(mark) >= 0) {
            return "# exits: Android 11+ only; crash lines already reported\n";
        }
        File z = crashZip(a, dir, null, lines);
        writeState(state, mark + "\n");
        prune(dir);
        return z == null ? "" : "# crash report: " + z.getName() + " (from the crash log buffer)\n";
    }

    private static void writeState(File state, String text) {
        File tmp = new File(state.getPath() + ".tmp");
        try (OutputStream os = new FileOutputStream(tmp)) {
            os.write(text.getBytes("UTF-8"));
        } catch (IOException e) {
            return;
        }
        if (!tmp.renameTo(state)) {
            tmp.delete();
        }
    }

    private static List<String> logcat(String[] cmd) {
        ArrayDeque<String> ring = new ArrayDeque<String>();
        Process p = null;
        try {
            p = Runtime.getRuntime().exec(cmd);
            BufferedReader in = new BufferedReader(new InputStreamReader(p.getInputStream(), "UTF-8"), 16384);
            String line;
            while ((line = in.readLine()) != null) {
                if (ring.size() == TAIL_LINES) {
                    ring.removeFirst();
                }
                ring.addLast(mask(line));
            }
            in.close();
        } catch (Throwable e) {
            ring.addLast("# logcat failed: " + e);
        } finally {
            if (p != null) {
                p.destroy();
            }
        }
        return new ArrayList<String>(ring);
    }

    /** One crash zip: e (Android 11+) or the crash buffer lines (Android 8-10). */
    private static File crashZip(Activity a, File dir, ApplicationExitInfo e, List<String> crashLines) {
        long t = e != null ? e.getTimestamp() : System.currentTimeMillis();
        String name = CRASH + new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(new Date(t)) + ".zip";
        File z = new File(dir, name);
        if (z.exists()) {
            return null;
        }
        File tmp = new File(dir, name + ".tmp");
        try (ZipOutputStream zip = new ZipOutputStream(new FileOutputStream(tmp))) {
            StringBuilder r = new StringBuilder();
            r.append("Project Resurrection crash report (log-dex v").append(VERSION).append(")\n");
            r.append("written ").append(when(System.currentTimeMillis())).append('\n');
            r.append("Android ").append(Build.VERSION.RELEASE).append(" (SDK ").append(Build.VERSION.SDK_INT)
                .append("), ").append(Build.MANUFACTURER).append(' ').append(Build.MODEL).append('\n');
            List<String> lines = crashLines;
            int pid = 0;
            if (e != null) {
                pid = e.getPid();
                r.append("exit ").append(when(t)).append('\n');
                r.append("reason ").append(reasonName(e.getReason())).append('\n');
                r.append("status ").append(e.getStatus())
                    .append(e.getReason() == CRASH_NATIVE || e.getReason() == 2 ? " (signal)" : "").append('\n');
                r.append("process ").append(e.getProcessName()).append(", pid ").append(pid).append('\n');
                r.append("importance ").append(e.getImportance()).append('\n');
                r.append("pss ").append(e.getPss()).append(" KB, rss ").append(e.getRss()).append(" KB\n");
                r.append("description ").append(e.getDescription() == null ? "-" : mask(e.getDescription()))
                    .append('\n');
                lines = logcat(new String[] {"logcat", "-d", "-v", "threadtime", "-b", "main,system,crash",
                    "--pid=" + pid});
                r.append("\n--- logcat of pid ").append(pid).append(" (main, system, crash; last ")
                    .append(TAIL_LINES).append(" lines) ---\n");
            } else {
                r.append("\n--- logcat crash buffer ---\n");
            }
            for (String l : lines) {
                r.append(l).append('\n');
            }
            zip.putNextEntry(new ZipEntry("report.txt"));
            zip.write(r.toString().getBytes("UTF-8"));
            zip.closeEntry();
            File session = sessionLog(dir, pid);
            if (session != null) {
                zip.putNextEntry(new ZipEntry("session-log.txt"));
                tail(session, zip);
                zip.closeEntry();
            }
            if (e != null && (e.getReason() == CRASH_NATIVE || e.getReason() == ANR)) {
                InputStream trace = null;
                try {
                    trace = e.getTraceInputStream();
                } catch (Throwable x) {
                    // none
                }
                if (trace != null) {
                    java.io.ByteArrayOutputStream raw = new java.io.ByteArrayOutputStream();
                    copy(trace, raw, TRACE_MAX);
                    trace.close();
                    byte[] b = raw.toByteArray();
                    if (e.getReason() == CRASH_NATIVE) {
                        byte[] noLogs = dropField(b, TOMBSTONE_LOGS);
                        if (noLogs != null) {
                            b = noLogs;             // the logcat lines are in report.txt, masked
                        }
                    }
                    zip.putNextEntry(new ZipEntry(e.getReason() == CRASH_NATIVE ? "tombstone.pb" : "anr-trace.txt"));
                    zip.write(b);
                    zip.closeEntry();
                }
            }
        } catch (Throwable x) {
            tmp.delete();
            log("crash report failed: " + x);
            return null;
        }
        if (!tmp.renameTo(z)) {
            tmp.delete();
            return null;
        }
        try {
            toDownloads(a, z);
        } catch (Throwable x) {
            log("copy to Download failed: " + x);
        }
        return z;
    }

    /**
     * The rr3-log file whose header names pid; pid 0: the newest one. v2 also
     * looks at rr3-log.txt: with the log OFF nothing was rotated at this start.
     */
    private static File sessionLog(File dir, int pid) {
        File newest = null;
        for (int k = 0; k < SESSIONS; k++) {
            File f = new File(dir, k == 0 ? LOG + ".txt" : LOG + "." + k + ".txt");
            if (!f.isFile()) {
                continue;
            }
            if (pid == 0) {
                if (newest == null || f.lastModified() > newest.lastModified()) {
                    newest = f;
                }
                continue;
            }
            byte[] head = new byte[256];
            int n = 0;
            try (InputStream in = new FileInputStream(f)) {
                n = Math.max(0, in.read(head));
            } catch (IOException e) {
                continue;
            }
            try {
                if (new String(head, 0, n, "UTF-8").indexOf("\n# pid " + pid + ",") >= 0) {
                    return f;
                }
            } catch (IOException e) {
                // next
            }
        }
        return newest;
    }

    private static void tail(File f, OutputStream out) throws IOException {
        try (RandomAccessFile r = new RandomAccessFile(f, "r")) {
            long len = r.length();
            if (len > TAIL_BYTES) {
                out.write(("# (the first " + (len - TAIL_BYTES) + " bytes are left out)\n").getBytes("UTF-8"));
                r.seek(len - TAIL_BYTES);
            }
            byte[] b = new byte[16384];
            int n;
            while ((n = r.read(b)) > 0) {
                out.write(b, 0, n);
            }
        }
    }

    private static void copy(InputStream in, OutputStream out, long max) throws IOException {
        byte[] b = new byte[16384];
        long total = 0;
        int n;
        while (total < max && (n = in.read(b, 0, (int) Math.min(b.length, max - total))) > 0) {
            out.write(b, 0, n);
            total += n;
        }
    }

    /** Keeps the newest CRASH_KEEP crash zips (names sort by time). */
    static void prune(File dir) {
        String[] names = dir.list();
        if (names == null) {
            return;
        }
        List<String> z = new ArrayList<String>();
        for (String n : names) {
            if (n.startsWith(CRASH) && n.endsWith(".zip")) {
                z.add(n);
            } else if (n.startsWith(CRASH) && n.endsWith(".tmp")) {
                new File(dir, n).delete();
            }
        }
        String[] s = z.toArray(new String[0]);
        Arrays.sort(s);
        for (int i = 0; i < s.length - CRASH_KEEP; i++) {
            new File(dir, s[i]).delete();
        }
    }

    // ---------- Download/RR3 (Android 10+) ----------

    private static void toDownloads(Activity a, File z) throws Exception {
        if (Build.VERSION.SDK_INT < 29) {
            return;
        }
        ContentResolver cr = a.getContentResolver();
        Uri base = MediaStore.Downloads.EXTERNAL_CONTENT_URI;
        ContentValues v = new ContentValues();
        v.put("_display_name", z.getName());        // MediaColumns.DISPLAY_NAME
        v.put("mime_type", "application/zip");      // MediaColumns.MIME_TYPE
        v.put("relative_path", DOWNLOAD_PATH);       // MediaColumns.RELATIVE_PATH
        v.put("is_pending", Integer.valueOf(1));     // MediaColumns.IS_PENDING
        Uri u = cr.insert(base, v);
        if (u == null) {
            return;
        }
        try (InputStream in = new FileInputStream(z); OutputStream out = cr.openOutputStream(u)) {
            copy(in, out, Long.MAX_VALUE);
        } catch (Exception e) {
            cr.delete(u, null, null);
            throw e;
        }
        ContentValues done = new ContentValues();
        done.put("is_pending", Integer.valueOf(0));
        cr.update(u, done, null, null);
        // keep our newest DOWNLOAD_KEEP copies (Android lists only the files the game owns)
        Cursor c = cr.query(base, new String[] {"_id", "_display_name"},
            "relative_path=? AND _display_name LIKE ?", new String[] {DOWNLOAD_PATH, CRASH + "%"},
            "_display_name DESC");
        if (c == null) {
            return;
        }
        try {
            int i = 0;
            while (c.moveToNext()) {
                if (++i > DOWNLOAD_KEEP) {
                    cr.delete(ContentUris.withAppendedId(base, c.getLong(0)), null, null);
                }
            }
        } finally {
            c.close();
        }
    }

    // ---------- tombstone ----------

    /**
     * The protobuf message pb without its top-level field `field` (all
     * occurrences), or null if pb isn't a well-formed message. Used to take
     * the tombstone's own unmasked logcat lines out (Tombstone.log_buffers).
     */
    static byte[] dropField(byte[] pb, int field) {
        java.io.ByteArrayOutputStream out = new java.io.ByteArrayOutputStream(pb.length);
        int i = 0;
        while (i < pb.length) {
            int start = i;
            long tag = 0;
            int shift = 0;
            while (true) {                          // the key varint
                if (i >= pb.length || shift > 63) {
                    return null;
                }
                int c = pb[i++] & 0xff;
                tag |= (long) (c & 0x7f) << shift;
                shift += 7;
                if (c < 0x80) {
                    break;
                }
            }
            int type = (int) (tag & 7);
            long len;
            if (type == 0) {                        // varint
                while (true) {
                    if (i >= pb.length) {
                        return null;
                    }
                    if ((pb[i++] & 0x80) == 0) {
                        break;
                    }
                }
                len = 0;
            } else if (type == 1) {
                len = 8;
            } else if (type == 5) {
                len = 4;
            } else if (type == 2) {
                len = 0;
                shift = 0;
                while (true) {
                    if (i >= pb.length || shift > 63) {
                        return null;
                    }
                    int c = pb[i++] & 0xff;
                    len |= (long) (c & 0x7f) << shift;
                    shift += 7;
                    if (c < 0x80) {
                        break;
                    }
                }
            } else {
                return null;                        // groups (3, 4) aren't used by tombstones
            }
            if (len < 0 || len > pb.length - i) {
                return null;
            }
            i += (int) len;
            if ((tag >>> 3) != field) {
                out.write(pb, start, i - start);
            }
        }
        return out.toByteArray();
    }

    // ---------- small helpers ----------

    static String hex(byte[] b) {
        StringBuilder s = new StringBuilder();
        for (byte x : b) {
            s.append(Character.forDigit((x >> 4) & 15, 16)).append(Character.forDigit(x & 15, 16));
        }
        return s.toString();
    }

    private static void log(String msg) {
        try {
            Log.i(TAG, msg);
        } catch (Throwable e) {
            // nothing
        }
    }
}
