# APK signature label (details)

Summary: [../apk-signature-label.md](../apk-signature-label.md). Research:
[`analysis/apk-identification.md`](../../analysis/apk-identification.md).
Spec: issue #143, "Spec: APK signature label". Server: `tools/rr3_cc_server.py`
v5.11 and `tools/rr3_cc_blob.py` (`header()["sig"]`), test
`tools/tests/rr3_cc_sig_test.py`. Key attestation (real proof, later):
issue #204.

> **One APK for every GPU.** Based on the latest `develified.apk` from the
> [Project Resurrection Discord](https://discord.com/invite/project-resurrection-official-server-1482888689854971997)
> (its lib is already modified by the community; it is not EA's vanilla
> 14.0.1).

> **Project Resurrection.** Part of Project Resurrection's work on
> Real Racing 3. Not affiliated with, endorsed or supported by Electronic
> Arts.

**Status (2026-10-27; update 2026-11-04):** works in game: b50's own-key APK
logs `apk other (sig db89e3ca…)` on CC v5.29 (`tables/builds.csv` b50). The new method below was
written from the dex listing (androguard 4.1.4), then **assembled** with
smali 2.5.2 in Termux (section 3) and checked: the patched `classes2.dex`
(md5 `f272adabe4b46debf12ce9e4e8d93765`, 8503420 bytes, dex 035) has the
same 9505 classes and 53186 methods as b42's (`6ede7f6afc5d315466441351585372bd`,
the same in Tom's and devel's b42), and only `GetDeviceMacAddress`
differs. Its instructions match section 2, the try block covers
everything up to the last `return`, and the catch-all goes to `sig:none`.
The dex was sent to devel (on devel's box, `~/apk-sig/classes2-sig.dex`)
for a signed test build. Upload checked by Tom on 2026-10-27: on the box
the file is 8503420 bytes with md5 `f272adabe4b46debf12ce9e4e8d93765`, the
same as the one he sent:

    cd ~/storage/downloads
    ssh user@server 'mkdir -p ~/apk-sig'
    scp classes2-sig.dex user@server:~/apk-sig/
    ssh user@server 'ls -la ~/apk-sig && md5sum ~/apk-sig/classes2-sig.dex'

## 1. The method today

`com.firemonkeys.cloudcellapi.util.GetInfo.GetDeviceMacAddress()`, in
`classes2.dex` (`public static`, returns `String`; 3 registers, one try
block over the first 0x28 bytes). No Java code calls it; the lib calls it
by name over JNI (`cc::DeviceInfo` vtable slot 0x30, function 0x1cbfed0,
which caches the result for the whole run).

    invoke-static {}, Lcom/firemonkeys/cloudcellapi/CC_Component;->GetActivity()Landroid/app/Activity;
    move-result-object v0
    const-string v1, "wifi"
    invoke-virtual {v0, v1}, Landroid/app/Activity;->getSystemService(Ljava/lang/String;)Ljava/lang/Object;
    move-result-object v0
    check-cast v0, Landroid/net/wifi/WifiManager;
    invoke-virtual {v0}, Landroid/net/wifi/WifiManager;->getConnectionInfo()Landroid/net/wifi/WifiInfo;
    move-result-object v0
    invoke-virtual {v0}, Landroid/net/wifi/WifiInfo;->getMacAddress()Ljava/lang/String;
    move-result-object v0
    return-object v0
    # on an exception: logs "GetDeviceMacAddress() error: ..." with
    # Logging.CC_ERROR("GetInfo", ...) and returns ""

On every phone since Android 6 it returns `02:00:00:00:00:00`.

## 2. The new method

Replace the whole method, from `.method public static
GetDeviceMacAddress()Ljava/lang/String;` to its `.end method`, in
`smali_classes2/com/firemonkeys/cloudcellapi/util/GetInfo.smali` (the path
`apktool d` gives; another tool may put `classes2.dex` elsewhere):

```smali
.method public static GetDeviceMacAddress()Ljava/lang/String;
    .locals 6

    # Project Resurrection (issue #143): "sig:" + SHA-256 of the
    # signing certificate, in place of the Wi-Fi MAC; "sig:none" on error.
    :try_start_0
    invoke-static {}, Lcom/firemonkeys/cloudcellapi/CC_Component;->GetActivity()Landroid/app/Activity;
    move-result-object v0

    invoke-virtual {v0}, Landroid/app/Activity;->getPackageManager()Landroid/content/pm/PackageManager;
    move-result-object v1

    invoke-virtual {v0}, Landroid/app/Activity;->getPackageName()Ljava/lang/String;
    move-result-object v0

    const/16 v2, 0x40    # PackageManager.GET_SIGNATURES

    invoke-virtual {v1, v0, v2}, Landroid/content/pm/PackageManager;->getPackageInfo(Ljava/lang/String;I)Landroid/content/pm/PackageInfo;
    move-result-object v0

    iget-object v0, v0, Landroid/content/pm/PackageInfo;->signatures:[Landroid/content/pm/Signature;

    const/4 v1, 0x0
    aget-object v0, v0, v1

    invoke-virtual {v0}, Landroid/content/pm/Signature;->toByteArray()[B
    move-result-object v0

    const-string v1, "SHA-256"
    invoke-static {v1}, Ljava/security/MessageDigest;->getInstance(Ljava/lang/String;)Ljava/security/MessageDigest;
    move-result-object v1

    invoke-virtual {v1, v0}, Ljava/security/MessageDigest;->digest([B)[B
    move-result-object v0

    new-instance v1, Ljava/lang/StringBuilder;
    const-string v2, "sig:"
    invoke-direct {v1, v2}, Ljava/lang/StringBuilder;-><init>(Ljava/lang/String;)V

    array-length v2, v0
    const/4 v3, 0x0

    :loop_0
    if-ge v3, v2, :done_0

    aget-byte v4, v0, v3
    and-int/lit16 v4, v4, 0xff
    or-int/lit16 v4, v4, 0x100    # always 3 hex digits; the first is dropped
    invoke-static {v4}, Ljava/lang/Integer;->toHexString(I)Ljava/lang/String;
    move-result-object v4

    const/4 v5, 0x1
    invoke-virtual {v4, v5}, Ljava/lang/String;->substring(I)Ljava/lang/String;
    move-result-object v4

    invoke-virtual {v1, v4}, Ljava/lang/StringBuilder;->append(Ljava/lang/String;)Ljava/lang/StringBuilder;

    add-int/lit8 v3, v3, 0x1
    goto :loop_0

    :done_0
    invoke-virtual {v1}, Ljava/lang/StringBuilder;->toString()Ljava/lang/String;
    move-result-object v0
    :try_end_0
    .catchall {:try_start_0 .. :try_end_0} :catch_0

    return-object v0

    :catch_0
    const-string v0, "sig:none"
    return-object v0
.end method
```

What it does, step by step:

1. Gets the activity the old code used (`CC_Component.GetActivity()`).
2. Reads this APK's own package info with `GET_SIGNATURES` (0x40) and
   takes the first certificate (`Signature.toByteArray()` = the DER
   certificate).
3. SHA-256 of it. This is the "certificate SHA-256 digest" that
   `apksigner verify --print-certs` and `keytool -printcert` print.
4. Writes `sig:` + 64 lowercase hex digits.
5. Anything thrown (no activity, no signatures, ...) returns `sig:none`;
   the old method returned `""` and logged an error.

Choices:
- `GET_SIGNATURES` on every Android version, not `GET_SIGNING_CERTIFICATES`
  on API 28+: one code path, and the same certificate unless the signing
  key is rotated (APK signature scheme v3), which devel doesn't do. With a
  rotated key it would give the original certificate.
- `sig:` + 64 hex is never 16 hex digits or 8–20 digits, which the server
  would take for the Android id or Synergy id (`rr3_cc_blob.header()`).
- The value is 68 characters; the lib copies it as a `std::string`, no
  fixed size.

## 3. Applying it

### 3.1 Make the patched `classes2.dex` (Termux, as done 2026-10-27)

Only `classes2.dex` changes, so only it is disassembled and assembled
again (smali 2.5.2; the dex is version 035, smali's default). Needs Java
(`pkg search openjdk`; openjdk-21 works), `python` and `wget`.

    mkdir -p ~/smali && cd ~/smali
    wget https://bitbucket.org/JesusFreke/smali/downloads/baksmali-2.5.2.jar
    wget https://bitbucket.org/JesusFreke/smali/downloads/smali-2.5.2.jar
    unzip -p ~/storage/downloads/rr3-b42-devel.apk classes2.dex > orig.dex
    md5sum orig.dex                 # 6ede7f6afc5d315466441351585372bd for b42
    java -jar baksmali-2.5.2.jar d -o out orig.dex

Save the method of section 2 (from `.method` to `.end method`) as
`new_method.smali`, then swap it in and assemble:

    python -c "import re;p='out/com/firemonkeys/cloudcellapi/util/GetInfo.smali';s=open(p).read();n=open('new_method.smali').read().rstrip()+'\n';r=re.compile(r'^\.method public static GetDeviceMacAddress\(\)Ljava/lang/String;\n.*?^\.end method\n',re.M|re.S);assert len(r.findall(s))==1;open(p,'w').write(r.sub(lambda m:n,s));print('replaced')"
    java -jar smali-2.5.2.jar a out -o classes2.dex
    md5sum classes2.dex             # f272adabe4b46debf12ce9e4e8d93765 from b42's dex

A different md5 doesn't have to mean a bad dex (another smali version
may lay it out differently); then compare it with the original method by
method, as in the status above (androguard).

### 3.2 Put it in the APK and sign (Tom builds, devel signs)

Since 2026-11-03 Tom builds every APK with this dex, his own-key builds
included (his digest is trusted on the server too); devel only signs the
APKs Tom makes. The dex holds no key, so one patched dex serves every
build and every key.

1. If the APK's `classes2.dex` is b42's (md5 above), replace it with the
   patched one. Otherwise (devel changed their own dex), apply section 2
   to that dex with 3.1 instead of swapping the file, so their other
   changes are kept.
2. Keep the original compression: `unzip -v devel.apk classes2.dex` shows
   `Stored` (use `zip -0`) or `Defl` (plain `zip`).
3. Align and sign as for every build ([installing.md](../installing.md)).
   Players already on devel's builds install it as a normal **Update**
   (same key, same Android id, same player).
4. Check: `unzip -p <new>.apk classes2.dex | md5sum`.
5. Print the digest to give the server:
   `apksigner verify --print-certs rr3-signed.apk` ("Signer #1 certificate
   SHA-256 digest") or `keytool -printcert -jarfile rr3-signed.apk`
   ("SHA256:", with colons). `--trusted-sig` takes either form. Without
   the SDK, in Termux: `unzip -p rr3-signed.apk 'META-INF/*.RSA' | openssl
   pkcs7 -inform DER -print_certs | openssl x509 -noout -subject
   -fingerprint -sha256` (needs a v1 signature, `META-INF/*.RSA`; the
   devel builds have one).

   Devel's digest (alias `ALIAS_NA`, subject `C=us, ST=east coast usa,
   L=east murica, O=PRR3, OU=Networking, CN=devel`; read from
   `rr3-b42-devel.apk`, 2026-10-27):

       0000000000000000000000000000000000000000000000000000000000000000

The patched lib (`lib/arm64-v8a/libRealRacing3.so`) is untouched by this
change; put it in as usual. With apktool instead (`apktool d`, replace the
method in `smali_classes2/.../GetInfo.smali`, `apktool b`) the result is
the same method; the swap above avoids rebuilding the resources.

## 4. Server (`rr3_cc_server.py` v5.11, `--shadow-other` v5.13)

- `rr3_cc_blob.header()` returns `sig`:
  - `""` with no `sig:` string;
  - the digest for `sig:` + 64 lowercase hex;
  - `"none"` for `sig:` with anything else (`sig:none`, upper case, too
    short).
- `--trusted-sig SHA256` (repeatable, needs `--answer`): the trusted
  digests. Colons, spaces and upper case are accepted; anything that
  isn't 64 hex digits stops the server at start-up. The start-up line
  says how many are trusted. Its keys log `apk trusted` (v5.29; `apk
  devel` before).
- `--trusted-sigs FILE` (v5.29, needs `--answer`): one `name digest` per
  line, `#` comments, blank lines ignored. Names: `A-Z a-z 0-9 _ . -`, at
  most 32, not `unknown` and not starting with `other` (they would read as
  the untrusted labels). A bad line, a bad digest or a digest listed twice
  stops the server at start-up. The file is re-read when its mtime changes
  (checked at most once a second, on a request); if the new file doesn't
  parse, the old list stays and the log says so. For a digest in both the
  file and `--trusted-sig`, the file's name is used. The start-up line
  lists the names (`2 trusted APK signature(s): devel, tom`). Example:
  `tools/rr3-trusted-sigs.example.txt`.
- With `--answer`, each request's log line gets a label before
  `subsyncs`:

  | Header | Log |
  |---|---|
  | `sig:` + a trusted digest | `apk <name>` from `--trusted-sigs` (`apk devel`, `apk tom`); `apk trusted` for a `--trusted-sig` key (v5.29; before: `apk devel` for every trusted key) |
  | `sig:` + another digest | `apk other (sig 1a2b3c4d..)` (first 8 digits) |
  | `sig:none`, or `sig:` + something else | `apk other (sig:none)` |
  | no `sig:` string (every APK without this change) | `apk unknown` |

- **Log only without `--shadow-other`.** Answers, player keys,
  leaderboards and mail are the same for all labels. `unknown` is never
  counted as `other`.
- **`--shadow-other` (v5.13, needs `--trusted-sig`).** Each request sets
  its player's state from its label: `other` shadows the player,
  `devel` or `unknown` makes them visible. The shadowed player keys are
  kept in `--shadowed` (default `data/rr3-shadowed.json`, a JSON list),
  so it survives restarts. For a shadowed player:

  | What | The player themselves | Everyone else |
  |---|---|---|
  | results (10451), ghost uploads | stored as before | |
  | leaderboard (10477), Ghost Challenge rows (10516) | sees their own row | row left out, not counted in the player total |
  | ghost download (10476) | gets their own ghost | "none" |
  | mail (10459) | gets mail from others | no mail from them (none is made; old ones are not sent) |

  The log line reads `apk other (sig 1a2b3c4d..) (shadowed)`. Without
  the option nothing is hidden, even with players in the file. A
  re-signed APK on the same phone gets a different Android id (Android
  8+), so in practice it is a separate player anyway. OMP is not
  affected (the OMP server can't see the label).
- The digest is public, so the label is safe to log and to put in the
  start command.

Check: `python3 tools/tests/rr3_cc_sig_test.py`.

## 5. In-game check (not done)

1. Install the APK with the change and start the game with the server
   running with `--answer --trusted-sig <devel's digest>`.
2. The request log lines read `apk devel` (`apk other` with any other
   signing key).
3. With `--save`, the request's `.bin` shows `sig:` + the digest where
   `02:00:00:00:00:00` was (`rr3_cc_blob.py plain` and a hex view; the
   header is private, don't share it).
4. The game starts, syncs, races and shows leaderboards as before.

## 6. Limits

- The phone computes the value, so it can be faked: a modder copies
  devel's digest into their own smali. The label stops casual re-signed
  copies and tells honest builds apart; it is not security.
- Real proof that devel's key signed the installed APK needs Android key
  attestation (issue #204).
- The lib's other readers of the MAC (an info panel, a hash in
  `DeviceInfo` slot 0x38 whose callers are not all traced, a fallback id
  when the Android id is empty) see the new value too; see
  `analysis/apk-identification.md` §2.
