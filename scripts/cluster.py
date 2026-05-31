#!/usr/bin/env python3
"""Cluster a list of usage types by (skeleton, servicecode).

Two modes:
  echo "USE1-USW2-AWS-Out-Bytes" | python3 cluster.py
      → skeleton-only clustering (no service info)
  python3 cluster.py --excel bill.xlsx --usage-col UsageType --service-col Service
      → skeleton + service double-key clustering
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lib.skeleton import skeleton  # noqa: E402


def cluster_pairs(pairs):
    """pairs: iterable of (usage_type, service_or_None) → dict[(skel,svc)] = [usages]."""
    groups = defaultdict(list)
    for ut, svc in pairs:
        groups[(skeleton(ut), svc or "")].append(ut)
    return groups


def write_clusters_csv(groups, out_path):
    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["skeleton", "service", "member_count", "representative", "examples"])
        for (skel, svc), members in sorted(
            groups.items(), key=lambda kv: -len(kv[1])
        ):
            uniq = sorted(set(members))
            w.writerow([skel, svc, len(members), uniq[0], "; ".join(uniq[:5])])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--excel", help="Excel file path (uses pandas)")
    ap.add_argument("--usage-col", default="UsageType")
    ap.add_argument("--service-col", default=None,
                    help="Optional column name for service/productcode")
    ap.add_argument("-o", "--output", default="clusters.csv")
    args = ap.parse_args()

    pairs: list[tuple[str, str | None]] = []
    if args.excel:
        import pandas as pd  # local import to keep stdin mode dep-free
        df = pd.read_excel(args.excel)
        for _, row in df.iterrows():
            ut = str(row.get(args.usage_col, "")).strip()
            if not ut or ut == "nan":
                continue
            svc = (str(row.get(args.service_col, "")).strip()
                   if args.service_col else None)
            pairs.append((ut, svc))
    else:
        for line in sys.stdin:
            ut = line.strip()
            if ut:
                pairs.append((ut, None))

    groups = cluster_pairs(pairs)
    write_clusters_csv(groups, args.output)
    print(f"Input rows: {len(pairs)}")
    print(f"Clusters:   {len(groups)}")
    print(f"Output:     {args.output}")
    print("\nTop 10 clusters by size:")
    for (skel, svc), members in sorted(
        groups.items(), key=lambda kv: -len(kv[1])
    )[:10]:
        print(f"  [{len(members):4d}] {skel}  (service={svc or '-'})")


if __name__ == "__main__":
    main()
