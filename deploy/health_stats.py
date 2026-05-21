"""Pretty-print Gold table row counts and alert summary for `make health`."""

from __future__ import annotations

import collections
import json
import sys


def main(path: str) -> int:
    with open(path) as fh:
        d = json.load(fh)
    if not d.get("points"):
        print("  (Gold table is empty — Spark hasn't written rows yet)")
        return 0
    counter = collections.Counter(p["zone_code"] for p in d["points"])
    width = max(len(z) for z in counter)
    for zone, count in sorted(counter.items()):
        latest = d["latest_per_zone"].get(zone, {}).get("avg_price_eur_mwh")
        latest_s = f" latest €{latest:.2f}" if latest is not None else ""
        print(f"  {zone:<{width}}  {count:>4d} rows{latest_s}")
    alerts = d.get("alerts", {})
    print(f"  alerts total: {alerts.get('total', 0)} (by zone: {alerts.get('by_zone', {})})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
