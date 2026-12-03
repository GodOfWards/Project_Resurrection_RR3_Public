# Game log, phone side: sources

> **Project Resurrection.** Part of Project Resurrection's work on Real
> Racing 3. Not affiliated with, endorsed or supported by Electronic Arts.

Issue #904. Guide: [docs/game-log.md](../../docs/game-log.md). Put into
`classes2.dex` with [`rr3_log_dex.py`](../rr3_log_dex.py).

| File | What |
|---|---|
| `src/com/prr/PrrLog.java` | the code, version 2. A background thread: the session log (`logcat --pid`, masked, 2 MB) in `Android/media/…/prr-log/`, crash zips from Android's exit reasons, copies to `Download/RR3/`; the live log is skipped when the debug menu's PRR › Log is OFF (settings v7). One class (no inner classes) |
| `PrrLog.smali` | the same class compiled (below); this is what goes into the dex (md5 `469f218848ac7d5c0140e29360d1912b`, = `CLASS_MD5` in `rr3_log_dex.py`) |
| `PrrLog-v1.smali` | version 1's class (md5 `1e9e5dcd962c04bf88a6a1b7253e70e7`; masking ran on the whole line), written by `rr3_log_dex.py apply --version 1` |
| `stubs/` | compile-only stand-ins for the Android classes and `CC_Component` the code calls (signatures only; never packed). `Build.VERSION.SDK_INT` is deliberately not a constant, so the checks stay run-time reads |

The masking check, `../tests/log-dex/com/prr/PrrLogCheck.java`, is run by
`../tests/rr3_log_dex_test.py` when `javac` is installed.

## Making `PrrLog.smali` from the Java (after a change)

Same tools as attest-dex and updater-dex: OpenJDK 21, D8 from
`com.android.tools:r8:8.7.18`, baksmali 3.0.9 and its jars (all on
Google's Maven; `mvn dependency:get -Dartifact=com.android.tools:r8:8.7.18`
and `com.android.tools.smali:smali-baksmali:3.0.9` fetch them). Done
2026-11-18 (v1) and 2026-11-19 (v2). The same steps rebuilt updater-dex's `PrrUpdate.smali`
byte for byte that day.

```bash
mkdir -p build/dex
javac --release 8 -d build/stubs $(find stubs -name "*.java")
javac --release 8 -cp build/stubs -d build/classes src/com/prr/PrrLog.java
java -cp r8-8.7.18.jar com.android.tools.r8.D8 --release --min-api 21 --classpath build/stubs --output build/dex build/classes/com/prr/*.class
java -cp <baksmali 3.0.9 and its jars> com.android.tools.smali.baksmali.Main d -o build/smali build/dex/classes.dex
cp build/smali/com/prr/PrrLog.smali .
```

Use `--min-api 21`: a higher one lets D8 drop the `SDK_INT` checks. After a
change:
- keep the old `PrrLog.smali` as `PrrLog-vN.smali`;
- raise `VERSION` in the Java;
- raise `VERSION`, `CLASS_MD5` and `CLASSES` in `rr3_log_dex.py`;
- update `tools/tests/rr3_log_dex_test.py`.
