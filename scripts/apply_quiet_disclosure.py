#!/usr/bin/env python3
"""Idempotent apply step for a verified Watchtower target batch.

Reads data/<batch>.json, appends any target not already in public/data/targets.json,
updates the counts, version, generated time and processing order, prepends a
CHANGELOG entry, then runs scripts/validate_watchtower.py. Exits 0 with no change
when the batch is already applied. Used by the one-shot workflow
.github/workflows/apply-quiet-disclosure-2026-12-23.yml (Buffy agent, 23 Dec 2026).
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "quiet-disclosure-2026-12-23.json"
TARGETS = ROOT / "public" / "data" / "targets.json"
CHANGELOG = ROOT / "CHANGELOG.md"


def main() -> int:
    batch = json.loads(DATA.read_text(encoding="utf-8"))
    feed = json.loads(TARGETS.read_text(encoding="utf-8"))
    release = batch["release"]
    if feed.get("version") == release:
        print(f"Batch {batch['batch']} already applied (version {release}). Nothing to do.")
        return 0
    existing = {t.get("u") for t in feed.get("targets", [])}
    order = feed.setdefault("order", [])
    order_set = set(order)
    added = 0
    for item in batch["targets"]:
        u = item["u"]
        if u in existing:
            continue
        entry = dict(item)
        entry["first_seen"] = batch["generated"]
        entry["found_by"] = batch["found_by"]
        entry.setdefault("wb", None)
        feed["targets"].append(entry)
        if u not in order_set:
            order.append(u)
            order_set.add(u)
        existing.add(u)
        added += 1
    if added == 0:
        print("No new targets. Nothing to apply.")
        return 0
    feed["version"] = release
    feed["generated"] = batch["generated"]
    feed.setdefault("counts", {})["targets"] = len(feed["targets"])
    feed["counts"]["disclosure_logs_added_2026_12_23"] = added
    feed["about"] = (
        str(feed.get("about", "")).rstrip()
        + " Quiet-disclosure batch (23 Dec 2026): verified official disclosure-log and transparency pages of public authorities and record custodians, added so that releases published without announcement are picked up by the weekly archive."
    )
    TARGETS.write_text(json.dumps(feed, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    entry = f"""## [{release}] - 2026-12-23

### Added
- Registered {added} verified official disclosure-log, transparency and official-notice pages of public authorities and record custodians, so that records released without a press announcement are captured by the weekly archive pass and show on the Watchtower timeline:
  - Welsh Government FOI responses disclosure log and open government / transparency page.
  - Vale of Glamorgan Council requests-for-information page (FOI and EIR route).
  - The National Archives FOI request disclosure log.
  - HM Land Registry transparency and freedom of information releases (GOV.UK search).
  - Natural Resources Wales freedom of information requests page.
  - Senedd Commission disclosure log.
  - Audit Wales disclosure log.
  - Cabinet Office freedom of information statistics collection (GOV.UK).
  - The Gazette, the official public record (search and notices).
- Each URL returned HTTP 200 to a direct check on 23 December 2026. Heneb's home page was already a target and was not duplicated.

### Notes
- Verification covers the URL and page identity only. A new target shows no capture until the archive worker returns a timestamp.
- Sites behind bot protection (for example the Information Commissioner's Office, Museum Wales and Cardiff Council's FOI portal) were not added in this batch because a direct check did not return the page.
- No change to the archive worker, its binding names, cursor records or schedule.

"""
    old = CHANGELOG.read_text(encoding="utf-8")
    if f"## [{release}]" not in old:
        CHANGELOG.write_text(entry + old, encoding="utf-8")

    rc = subprocess.call([sys.executable, str(ROOT / "scripts" / "validate_watchtower.py")])
    if rc != 0:
        print("Validation failed after apply.", file=sys.stderr)
        return rc
    print(f"Applied batch {batch['batch']}: added {added} targets; version {release}; total {len(feed['targets'])}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
