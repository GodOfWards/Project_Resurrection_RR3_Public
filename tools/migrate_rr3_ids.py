import json
import os
import shutil
import tempfile

import rr3_cc_server as server

base = os.path.dirname(os.path.abspath(__file__))
key_path = os.path.join(base, "server.key")
names_path = os.path.join(base, "names.json")
times_path = os.path.expanduser("~/rr3-leaderboard.json")

for path in (key_path, names_path, times_path):
    if not os.path.isfile(path):
        raise SystemExit(f"Required file missing: {path}")

key = server.load_server_key(key_path)

with open(times_path, encoding="utf-8") as f:
    times = json.load(f)
with open(names_path, encoding="utf-8") as f:
    names = json.load(f)

if not isinstance(times, dict) or not isinstance(names, dict):
    raise SystemExit("Unexpected JSON structure; no files changed.")

new_times = {}
record_count = 0

for event, entries in times.items():
    if not isinstance(entries, dict):
        raise SystemExit(f"Unexpected structure in event {event}; no files changed.")

    converted = {}
    for old_key, record in entries.items():
        if not old_key.startswith("a:"):
            raise SystemExit(f"Unexpected leaderboard key format; no files changed.")

        new_key = server.private_player_key(key, "a", old_key[2:])
        if new_key in converted:
            raise SystemExit("Leaderboard key collision; no files changed.")

        converted[new_key] = record
        record_count += 1

    new_times[event] = converted

new_names = {}
for old_id, username in names.items():
    if ":" in old_id:
        raise SystemExit("Unexpected name mapping key format; no files changed.")

    new_key = server.private_player_key(key, "a", old_id)
    if new_key in new_names:
        raise SystemExit("Name mapping key collision; no files changed.")

    new_names[new_key] = username

paths = (times_path, names_path)
for path in paths:
    backup = path + ".pre-hmac.bak"
    if os.path.exists(backup):
        raise SystemExit(f"Backup already exists: {backup}; no files changed.")

temps = []
try:
    for path, data in ((times_path, new_times), (names_path, new_names)):
        fd, temp_path = tempfile.mkstemp(dir=os.path.dirname(path), prefix=".rr3-migrate-")
        temps.append(temp_path)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.write("\n")

    for path in paths:
        shutil.copy2(path, path + ".pre-hmac.bak")

    os.replace(temps[0], times_path)
    os.replace(temps[1], names_path)
    temps.clear()
except Exception:
    raise
finally:
    for temp_path in temps:
        if os.path.exists(temp_path):
            os.remove(temp_path)

print("Migration complete.")
print(f"Leaderboard events: {len(new_times)}")
print(f"Leaderboard records converted: {record_count}")
print(f"Name mappings converted: {len(new_names)}")
print("Backups created alongside both JSON files.")
