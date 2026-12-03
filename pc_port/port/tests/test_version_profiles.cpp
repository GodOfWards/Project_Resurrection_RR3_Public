// PRR: tests for upstream 1.3.1's version folders (versions/<id>), issue #1223: which ids the port
// uses (IsSafeVersionProfileId, config.h) and the VersionRoot marker checks (port_folder_marker.h).
// Part of Project Resurrection's work on Real Racing 3. Not affiliated with, endorsed or
// supported by Electronic Arts.
//
// Plain C++ with no Windows headers, so it also runs on Linux and macOS:
//   clang++ -std=c++20 -Isrc tests/test_version_profiles.cpp -o test_version_profiles
// The Windows-only parts (DeleteVersionProfile, LoadVersionProfileMeta) are in test_clear_data.cpp.

#include "config.h"
#include "port_folder_marker.h"

#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>

#define CHECK(expr)                                                                         \
    do {                                                                                    \
        if (!(expr)) {                                                                      \
            std::fprintf(stderr, "CHECK FAILED at %s:%d: %s\n", __FILE__, __LINE__, #expr); \
            std::exit(1);                                                                   \
        }                                                                                   \
    } while (0)

namespace fs = std::filesystem;

namespace {

void Touch(const fs::path& p) {
    std::error_code ec;
    fs::create_directories(p.parent_path(), ec);
    std::ofstream f(p, std::ios::binary | std::ios::trunc);
    f << "x";
}

}  // namespace

int main() {
    // --- Ids the port makes (SanitizeVersionProfileId's output) ---
    for (const char* ok : {"RR3-v14.0.1", "Project-Resurrection", "RR3-v7.6.0-NA", "RR3-Custom", "a",
                           "RR3_v14.0.1-Mod", "COM10", "CONSOLE", "nul_x"}) {
        CHECK(IsSafeVersionProfileId(ok));
    }
    // --- Ids refused: traversal, separators, drive and stream colons, device names, odd ends ---
    for (const char* bad : {"", ".", "..", ".staging", "-x", "x.", "../x", "a/b", "a\\b", "C:", "x:y",
                            "My Version", "x ", "CON", "con", "Nul", "nul.txt", "AUX.ini", "PRN", "COM1",
                            "lpt9", "com0.x", "tab\tx", "x*", "x?", "x|y", "\"x\"", "<x>"}) {
        CHECK(!IsSafeVersionProfileId(bad));
    }
    CHECK(IsSafeVersionProfileId(std::string(48, 'a')));
    CHECK(!IsSafeVersionProfileId(std::string(49, 'a')));
    CHECK(!IsSafeVersionProfileId(std::string("a\0b", 3)));

    std::error_code ec;
    const fs::path tmp = fs::temp_directory_path() / "prr_test_version_profiles";
    fs::remove_all(tmp, ec);

    // --- A version folder as ExtractApkToVersionProfile makes it ---
    const fs::path v = tmp / "versions" / "RR3-v14.0.1";
    Touch(v / "work_bins" / "lib" / "arm64-v8a" / "libRealRacing3.so");
    fs::create_directories(v / "userdata", ec);
    Touch(v / "profile.ini");
    CHECK(PortFolderHoldsOnlyPortEntries(v, PortFolderKind::VersionRoot));
    MarkPortFolderIfOurs(v, PortFolderKind::VersionRoot);
    CHECK(HasPortFolderMarker(v));
    CHECK(PortFolderHoldsOnlyPortEntries(v, PortFolderKind::VersionRoot));  // marker allowed

    // The work_bins inside is a nested lib\arm64-v8a root, as for Clear data.
    const fs::path wb = v / "work_bins" / "lib" / "arm64-v8a";
    CHECK(PortWorkBinsRoot(wb) == (v / "work_bins").lexically_normal());
    CHECK(PortFolderHoldsOnlyPortEntries(v / "work_bins", PortFolderKind::WorkBins, wb));

    // --- Anything else in the version folder: not the port's ---
    const fs::path w = tmp / "versions" / "Other";
    fs::create_directories(w / "userdata", ec);
    Touch(w / "notes.txt");
    CHECK(!PortFolderHoldsOnlyPortEntries(w, PortFolderKind::VersionRoot));
    MarkPortFolderIfOurs(w, PortFolderKind::VersionRoot);
    CHECK(!HasPortFolderMarker(w));
    fs::remove(w / "notes.txt", ec);
    fs::create_directories(w / "saves", ec);  // an unknown folder
    CHECK(!PortFolderHoldsOnlyPortEntries(w, PortFolderKind::VersionRoot));
    fs::remove_all(w / "saves", ec);
    Touch(w / "userdata.txt");                // a file where a folder is expected
    CHECK(!PortFolderHoldsOnlyPortEntries(w, PortFolderKind::VersionRoot));
    fs::remove(w / "userdata.txt", ec);
    fs::create_directories(w / "profile.ini", ec);  // a folder named like the file
    CHECK(!PortFolderHoldsOnlyPortEntries(w, PortFolderKind::VersionRoot));
    fs::remove_all(w / "profile.ini", ec);
    CHECK(PortFolderHoldsOnlyPortEntries(w, PortFolderKind::VersionRoot));

    // A link in the version folder is never accepted.
    fs::create_directory_symlink(tmp, w / "work_bins", ec);
    if (!ec) {
        CHECK(!PortFolderHoldsOnlyPortEntries(w, PortFolderKind::VersionRoot));
    } else {
        std::fprintf(stdout, "  (symlink check skipped: %s)\n", ec.message().c_str());
    }

    // Not a folder at all.
    CHECK(!PortFolderHoldsOnlyPortEntries(v / "profile.ini", PortFolderKind::VersionRoot));
    CHECK(!PortFolderHoldsOnlyPortEntries(tmp / "absent", PortFolderKind::VersionRoot));

    fs::remove_all(tmp, ec);
    std::fprintf(stdout, "test_version_profiles: all checks passed\n");
    return 0;
}
