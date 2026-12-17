#!/usr/bin/env python3
"""Say when the prices were last checked, and when a price was last seen to change. Python 3 only.

    python3 refresh_status.py --previous old.csv --current data/azure_gpu_vm_prices.csv --status data/refresh_status.json

A weekly check that finds the same prices is a successful check, not a price change. The two dates are kept apart so
that neither can stand in for the other. last_price_change is the day this dataset first saw the change; Microsoft may
have made it earlier. The date is carried forward from the status file when no price differs.
"""
import argparse, csv, json, pathlib

PRICES = ["linux_per_hour", "linux_spot_per_hour", "linux_savings_1y_per_hour", "linux_savings_3y_per_hour",
          "windows_per_hour", "windows_spot_per_hour"]


def load(path):
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    times = {r["fetched_at"] for r in rows}
    if len(times) != 1:
        raise SystemExit(f"{path}: expected one fetch time, found {len(times)}")
    return {(r["sku"], r["region"]): r for r in rows}, times.pop()


def status(previous, current, earlier):
    old, old_at = load(previous)
    new, new_at = load(current)
    if new_at < old_at:
        raise SystemExit(f"the new file was fetched {new_at}, before the previous one ({old_at})")
    both = old.keys() & new.keys()
    changed = {p: sum(old[k][p] != new[k][p] for k in both) for p in PRICES}
    out = {"last_checked": new_at, "compared_with": old_at, "rows": len(new), "rows_added": len(new.keys() - old.keys()),
           "rows_removed": len(old.keys() - new.keys()), "changed": changed}
    paygo = changed["linux_per_hour"] or changed["windows_per_hour"]
    moved = any(changed.values()) or out["rows_added"] or out["rows_removed"]
    out["last_price_change"] = new_at if moved else earlier.get("last_price_change")
    out["last_pay_as_you_go_change"] = new_at if paygo else earlier.get("last_pay_as_you_go_change")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--previous", required=True)
    ap.add_argument("--current", required=True)
    ap.add_argument("--status", required=True, help="read if it exists, then written")
    a = ap.parse_args()
    path = pathlib.Path(a.status)
    earlier = json.loads(path.read_text()) if path.exists() else {}
    out = status(a.previous, a.current, earlier)
    path.write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out))


if __name__ == "__main__":
    main()
