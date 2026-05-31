#!/usr/bin/env python3
"""Annotate an AWS billing Excel with official Price List descriptions.

Usage:
    python3 annotate.py bill.xlsx                  # writes bill.annotated.xlsx
    python3 annotate.py --check-index              # prints ok / missing / stale
"""
from __future__ import annotations

import argparse
import os
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from lib.skeleton import skeleton  # noqa: E402
from lib.regions import doc_url_for  # noqa: E402

CACHE_DIR = Path(os.path.expanduser("~/.cache/awsbill-skill"))
DB_PATH = CACHE_DIR / "pricelist.sqlite"
STALE_DAYS = 30

# Column name candidates to auto-detect in AWS Console exports.
USAGE_COL_CANDIDATES = [
    "UsageType", "lineItem/UsageType", "usage_type", "Usage Type", "用量类型",
]
SERVICE_COL_CANDIDATES = [
    "ProductCode", "product/servicecode", "Service", "服务", "Service Code",
    "lineItem/ProductCode",
]


def index_status() -> str:
    if not DB_PATH.exists():
        return "missing"
    try:
        conn = sqlite3.connect(DB_PATH)
        row = conn.execute(
            "SELECT value FROM meta WHERE key='built_at'"
        ).fetchone()
        conn.close()
    except sqlite3.DatabaseError:
        return "missing"
    if not row:
        return "stale"
    age_days = (time.time() - int(row[0])) / 86400
    return "stale" if age_days > STALE_DAYS else "ok"


def detect_column(df, candidates):
    cols_lower = {c.lower(): c for c in df.columns}
    for cand in candidates:
        if cand in df.columns:
            return cand
        if cand.lower() in cols_lower:
            return cols_lower[cand.lower()]
    return None


def lookup_one(conn, usagetype: str, service: str | None):
    """Return (description, servicecode_resolved, confidence) or None."""
    if service:
        row = conn.execute(
            """SELECT description, servicecode FROM pricelist
               WHERE usagetype=? AND servicecode=? LIMIT 1""",
            (usagetype, service),
        ).fetchone()
        if row:
            return row[0], row[1], "high"
    # Fall back to any service match
    row = conn.execute(
        "SELECT description, servicecode FROM pricelist WHERE usagetype=? LIMIT 1",
        (usagetype,),
    ).fetchone()
    if row:
        return row[0], row[1], "medium" if service else "high"
    return None


def annotate(input_path: Path) -> Path:
    import pandas as pd

    df = pd.read_excel(input_path)
    usage_col = detect_column(df, USAGE_COL_CANDIDATES)
    service_col = detect_column(df, SERVICE_COL_CANDIDATES)
    if not usage_col:
        raise SystemExit(
            f"Could not find a usage-type column. Tried: {USAGE_COL_CANDIDATES}\n"
            f"Columns present: {list(df.columns)}"
        )
    print(f"Usage column:   {usage_col}")
    print(f"Service column: {service_col or '(none — confidence will be lower)'}")

    conn = sqlite3.connect(DB_PATH)

    # Build (skeleton, service) → representative for clustering.
    skeletons_col = df[usage_col].astype(str).map(skeleton)
    df["Cluster"] = skeletons_col

    # Cache lookups by (usagetype, service) — many duplicate rows in a bill.
    cache: dict[tuple[str, str], tuple[str, str, str] | None] = {}

    def resolve(ut, svc):
        key = (ut, svc or "")
        if key in cache:
            return cache[key]
        result = lookup_one(conn, ut, svc) if ut and ut != "nan" else None
        cache[key] = result
        return result

    descs, svcs, confs, docs = [], [], [], []
    for _, row in df.iterrows():
        ut = str(row[usage_col]).strip()
        svc = str(row[service_col]).strip() if service_col else None
        res = resolve(ut, svc)
        if res:
            descs.append(res[0])
            svcs.append(res[1])
            confs.append(res[2])
            docs.append(doc_url_for(res[1]))
        else:
            descs.append("")
            svcs.append("")
            confs.append("low")
            docs.append("")

    df["Official Description"] = descs
    df["Service (PriceList)"] = svcs
    df["Confidence"] = confs
    df["Pricing Doc URL"] = docs

    out = input_path.with_suffix(".annotated.xlsx")
    df.to_excel(out, index=False)
    conn.close()

    total = len(df)
    high = sum(1 for c in confs if c == "high")
    med = sum(1 for c in confs if c == "medium")
    low = sum(1 for c in confs if c == "low")
    print(f"\nRows:        {total}")
    print(f"Hits high:   {high}  ({100*high/total:.1f}%)")
    print(f"Hits medium: {med}   ({100*med/total:.1f}%)")
    print(f"Missed:      {low}   ({100*low/total:.1f}%)")
    print(f"Output:      {out}")

    if low:
        # Show first 10 unique unmapped usage types
        missed = sorted({
            df.iloc[i][usage_col] for i, c in enumerate(confs) if c == "low"
        })[:10]
        print("\nFirst unmapped usage types:")
        for m in missed:
            print(f"  - {m}")

    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input", nargs="?", help="Path to billing Excel file")
    ap.add_argument("--check-index", action="store_true")
    args = ap.parse_args()

    if args.check_index:
        print(index_status())
        return

    if not args.input:
        ap.error("input file required (or pass --check-index)")

    status = index_status()
    if status != "ok":
        raise SystemExit(
            f"Index is {status}. Run: python3 {Path(__file__).parent}/build_index.py"
        )

    annotate(Path(args.input))


if __name__ == "__main__":
    main()
