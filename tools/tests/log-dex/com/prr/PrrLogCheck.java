// Project Resurrection (issue #904): checks PrrLog's masking and line folding
// on the JVM. Run by tools/tests/rr3_log_dex_test.py when javac is present.
// Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
// endorsed or supported by Electronic Arts.
package com.prr;

public final class PrrLogCheck {
    static int failed;

    static void eq(String got, String want) {
        if (!got.equals(want)) {
            failed++;
            System.out.println("FAIL\n  got:  " + got + "\n  want: " + want);
        }
    }

    static final String P = "11-18 11:22:29.765  1234  5678 I RR3: ";

    public static void main(String[] args) {
        PrrLog.setSecrets(new String[] {"0123456789abcdef", "v1.eyJleHAiOjF9.abcdefgh"});
        // the lib's own format strings (analysis/game-log-file.md section 1)
        eq(PrrLog.mask(P + "CC: AUTH INFO [MemberId: 123456], [Token: abcDEF123] [NewAuthTokenTimeout: 3600] [CurrentAuthTokenTimeout: 0]"),
           P + "CC: AUTH INFO [MemberId: 123456], [Token: ***] [NewAuthTokenTimeout: 3600] [CurrentAuthTokenTimeout: 0]");
        eq(PrrLog.mask(P + "CC Changing Authenticator (Google) - ID: 99 Name: Bob Token: xyz.123-abc"),
           P + "CC Changing Authenticator (Google) - ID: 99 Name: Bob Token: ***");
        eq(PrrLog.mask(P + "Firebase auth token : eyJhbGciOi.payload.sig"),
           P + "Firebase auth token : ***");
        eq(PrrLog.mask(P + "device UID: 7f3a9c0b-1111"), P + "device UID: ***");
        eq(PrrLog.mask(P + "Authorization: AWS4-HMAC-SHA256 Credential=AKIA/2026, SignedHeaders=host, Signature=abc"),
           P + "Authorization: ***");
        eq(PrrLog.mask(P + "Proxy-Authorization: Basic dXNlcjpwYXNz"), P + "Proxy-Authorization: ***");
        eq(PrrLog.mask(P + "Expected IP address = 192.168.1.50 port 62002"),
           P + "Expected IP address = x.x.x.x port 62002");
        // IPv6 (and MAC addresses, which look the same)
        eq(PrrLog.mask(P + "connect [2001:db8::1]:443 and fe80::a00:27ff:fe4e:66a1"),
           P + "connect [x:x:x:x]:443 and x:x:x:x");
        eq(PrrLog.mask(P + "wifi 3c:22:fb:01:02:03 up"), P + "wifi x:x:x:x up");
        // literal secrets (Android id, attest token)
        eq(PrrLog.mask(P + "aid 0123456789abcdef att v1.eyJleHAiOjF9.abcdefgh"), P + "aid *** att ***");
        // URL parameters and JSON
        eq(PrrLog.mask(P + "url http://x/?token=abc&b=1 json {\"secret\":\"s3cr3t\",\"n\":1} X-PRR-Att: v1.x.y"),
           P + "url http://x/?token=***&b=1 json {\"secret\":\"***\",\"n\":1} X-PRR-Att: ***");
        // kept: the member id, times, versions with three parts, words that only contain "token"
        String keep = P + "CC: Member changed [MemberId: 123456] at 22:43:30 ver 14.0.1 race 12:30";
        eq(PrrLog.mask(keep), keep);
        keep = P + "Sponsor Collection: Event Id count does not equal number of tokens (3=4)";
        eq(PrrLog.mask(keep), keep);
        keep = "11-18 11:22:29.765  1234  5678 I RR3: nothing to see here";
        eq(PrrLog.mask(keep), keep);
        // v2: only the message is checked; a clean line comes back as the same object
        String padded = "11-18 11:22:29.765  1234  5678 I RR3     : nothing to see here";
        eq(String.valueOf(PrrLog.messageStart(padded)), String.valueOf(padded.indexOf("nothing")));
        eq(String.valueOf(PrrLog.messageStart(P + "x")), String.valueOf(P.length()));
        eq(String.valueOf(PrrLog.mask(padded) == padded), "true");
        eq(String.valueOf(PrrLog.mask(keep) == keep), "true");
        eq(PrrLog.mask("11-18 11:22:29.765  1234  5678 W Net     : peer 10.0.0.2 Token: q"),
           "11-18 11:22:29.765  1234  5678 W Net     : peer x.x.x.x Token: ***");
        // not threadtime: the whole line is checked
        for (String s : new String[] {"--------- beginning of main", "token: abc", "11-18 bad Token: abc",
                                      "11-18 11:22:29.765  x  5678 I RR3: Token: abc",
                                      "11-18 11:22:29.765  1234  5678 Q RR3: Token: abc",
                                      "11-18 11:22:29.765  1234  5678 I no colon here"}) {
            eq(String.valueOf(PrrLog.messageStart(s)), "0");
        }
        eq(PrrLog.mask("token: abc"), "token: ***");
        eq(PrrLog.mask("11-18 11:22:29.765  x  5678 I RR3: Token: abc"), "11-18 11:22:29.765  x  5678 I RR3: Token: ***");
        // v2: the debug menu's PRR > Log (debug_menu_settings.dat, flags +0x14 bit 2 = OFF)
        byte[] f = new byte[28];
        f[0] = 'R'; f[1] = 'R'; f[2] = 'D'; f[3] = 'M'; f[4] = 4;
        eq(String.valueOf(PrrLog.logOffFlag(f)), "false");              // flags 0: ON
        f[0x14] = 3;
        eq(String.valueOf(PrrLog.logOffFlag(f)), "false");              // Offline + Pin date only: ON
        f[0x14] = 4;
        eq(String.valueOf(PrrLog.logOffFlag(f)), "true");               // bit 2: OFF
        f[0x14] = 7;
        eq(String.valueOf(PrrLog.logOffFlag(f)), "true");
        eq(String.valueOf(PrrLog.logOffFlag(java.util.Arrays.copyOf(f, 24))), "true");   // 24 bytes hold the flags
        eq(String.valueOf(PrrLog.logOffFlag(java.util.Arrays.copyOf(f, 20))), "false");  // older file: ON
        eq(String.valueOf(PrrLog.logOffFlag(null)), "false");           // no file: ON
        f[0] = 'X';
        eq(String.valueOf(PrrLog.logOffFlag(f)), "false");              // wrong magic: ON
        // folding key: the line without its timestamp
        eq(PrrLog.key(P + "x"), "  1234  5678 I RR3: x");
        eq(PrrLog.key("11-18 11:22:30.001  1234  5678 I RR3: x"), PrrLog.key(P + "x"));
        // names and the reported reasons
        eq(PrrLog.reasonName(5), "CRASH_NATIVE (5)");
        eq(PrrLog.reasonName(99), "REASON_99 (99)");
        eq(String.valueOf(PrrLog.reported(3) && PrrLog.reported(5) && !PrrLog.reported(10) && !PrrLog.reported(1)),
           "true");
        eq(PrrLog.hex(new byte[] {0, 15, (byte) 0xab}), "000fab");
        // the tombstone's log_buffers (field 18) taken out, the rest byte for byte
        byte[] pb = {0x08, 0x01, (byte) 0x92, 0x01, 0x02, 'a', 'b', 0x12, 0x01, 'x', 0x21, 1, 2, 3, 4, 5, 6, 7, 8,
                     (byte) 0x92, 0x01, 0x00, 0x2d, 9, 9, 9, 9};
        eq(PrrLog.hex(PrrLog.dropField(pb, 18)), "080112017821010203040506070" + "82d09090909");
        eq(String.valueOf(PrrLog.dropField(new byte[] {0x12, 0x05, 'a'}, 18)), "null");      // too short
        eq(String.valueOf(PrrLog.dropField(new byte[] {0x0b, 0x01}, 18)), "null");           // a group
        eq(PrrLog.hex(PrrLog.dropField(new byte[0], 18)), "");
        System.out.println(failed == 0 ? "PrrLogCheck: ok" : "PrrLogCheck: " + failed + " failed");
        System.exit(failed == 0 ? 0 : 1);
    }
}
