// PRR: our own CA for our Cloudcell server (Project Resurrection, issue #1223).
//
// Part of Project Resurrection's work on Real Racing 3. Not affiliated with,
// endorsed or supported by Electronic Arts.
//
// The PC twin of what the APK's network config (rr3_cleartext.py v2,
// res/raw/keep_arcore.xml) and the iOS cc-trust patch do: for kPrrTlsHost,
// only a certificate chain that ends at one of these CAs is accepted. Every
// other host gets normal Windows validation.
//
// Each entry is the SHA-256 of a CA certificate (DER), as
// `tools/rr3_ca.py show` prints it: public data, not a key. CC sends the CA
// with its server certificate (server-chain.pem), so the CA the server sends
// is checked against this list and then used as the chain's only root.
//
// Main CA: "Project Resurrection CA" (Tom), valid 2026-11-27 to 2036-11-24,
// the one in b62's keep_arcore.xml (docs/details/builds-details.md, b62).
// A backup CA, when one exists, is added here as a second entry.
#pragma once

#include <cstdint>

namespace prr_tls {

inline constexpr wchar_t kPrrTlsHost[] = L"servers.example.org";

inline constexpr uint8_t kPrrCaSha256[][32] = {
    // 0000000000000000000000000000000000000000000000000000000000000000
    {0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00,
     0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00, 0x00},
};

} // namespace prr_tls
