#!/usr/bin/env python3
"""Build a local SQLite index of the AWS Price List Bulk API.

Index path: ~/.cache/awsbill-skill/pricelist.sqlite

The index keys on (usagetype, servicecode) so the annotator can look up the
official description for any line-item usage type. Re-runnable: progress is
tracked per (servicecode, region), so a Ctrl-C is safe.

Usage:
    python3 build_index.py                    # full build / resume
    python3 build_index.py --services S3 EC2  # subset by partial servicecode match
    python3 build_index.py --rebuild          # drop existing index first
"""
from __future__ import annotations

import argparse
import json
import os
import sqlite3
import sys
import time
from pathlib import Path
from typing import Iterable

import requests
from tqdm import tqdm

CACHE_DIR = Path(os.path.expanduser("~/.cache/awsbill-skill"))
DB_PATH = CACHE_DIR / "pricelist.sqlite"
BASE = "https://pricing.us-east-1.amazonaws.com"
INDEX_URL = f"{BASE}/offers/v1.0/aws/index.json"

SCHEMA = """
CREATE TABLE IF NOT EXISTS pricelist (
    usagetype       TEXT NOT NULL,
    servicecode     TEXT NOT NULL,
    description     TEXT,
    product_family  TEXT,
    location        TEXT,
    operation       TEXT,
    attributes_json TEXT,
    sample_sku      TEXT,
    PRIMARY KEY (usagetype, servicecode)
);
CREATE INDEX IF NOT EXISTS idx_pricelist_usagetype ON pricelist(usagetype);

CREATE TABLE IF NOT EXISTS progress (
    servicecode TEXT NOT NULL,
    region      TEXT NOT NULL,
    done_at     INTEGER NOT NULL,
    PRIMARY KEY (servicecode, region)
);

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,
    value TEXT
);
"""


def open_db() -> sqlite3.Connection:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    return conn


def fetch_json(url: str, retries: int = 4) -> dict:
    """GET JSON with simple exponential backoff."""
    for attempt in range(retries):
        try:
            r = requests.get(url, timeout=120)
            r.raise_for_status()
            return r.json()
        except (requests.RequestException, ValueError) as e:
            if attempt == retries - 1:
                raise
            wait = 2 ** attempt
            print(f"  retry {attempt+1}/{retries} after {wait}s ({e})", file=sys.stderr)
            time.sleep(wait)
    raise RuntimeError("unreachable")


def synthesize_description(product: dict) -> str:
    """Build a one-line human description from a product entry."""
    attrs = product.get("attributes", {}) or {}
    pf = product.get("productFamily") or attrs.get("productFamily") or ""
    bits = []
    # Common informative fields across services
    for k in ("groupDescription", "operation", "usagetype"):
        v = attrs.get(k)
        if v and v not in bits:
            bits.append(str(v))
    # Location info
    loc = attrs.get("location")
    from_loc = attrs.get("fromLocation")
    to_loc = attrs.get("toLocation")
    if from_loc and to_loc:
        bits.append(f"{from_loc} → {to_loc}")
    elif loc:
        bits.append(loc)
    transfer = attrs.get("transferType")
    if transfer:
        bits.append(transfer)
    desc = pf
    if bits:
        desc = f"{pf}: " + " | ".join(bits) if pf else " | ".join(bits)
    return desc[:500]


def upsert_products(conn: sqlite3.Connection, products: dict, servicecode: str) -> int:
    rows = []
    for sku, product in products.items():
        attrs = (product or {}).get("attributes", {}) or {}
        ut = attrs.get("usagetype")
        if not ut:
            continue
        sc = attrs.get("servicecode") or servicecode
        rows.append((
            ut,
            sc,
            synthesize_description(product),
            product.get("productFamily"),
            attrs.get("location"),
            attrs.get("operation"),
            json.dumps(attrs, ensure_ascii=False),
            sku,
        ))
    if not rows:
        return 0
    # INSERT OR IGNORE keeps the first description we saw for a given
    # (usagetype, servicecode). Different SKUs sharing a usagetype usually
    # differ only by pricing tier, not by meaning.
    conn.executemany(
        """INSERT OR IGNORE INTO pricelist
           (usagetype, servicecode, description, product_family, location,
            operation, attributes_json, sample_sku)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
        rows,
    )
    return len(rows)


def services_to_process(top_index: dict, filters: list[str] | None) -> list[tuple[str, str]]:
    """Return list of (offerCode, currentRegionIndexUrl or currentVersionUrl)."""
    out = []
    for offer_code, info in top_index.get("offers", {}).items():
        if filters and not any(f.lower() in offer_code.lower() for f in filters):
            continue
        region_index = info.get("currentRegionIndexUrl")
        version = info.get("currentVersionUrl")
        out.append((offer_code, region_index, version))
    return out


def process_service(conn, offer_code: str, region_index_url: str | None,
                    version_url: str | None) -> tuple[int, int]:
    """Returns (regions_processed, rows_inserted)."""
    rows_inserted = 0
    regions_done = 0

    done = {
        r for (r,) in conn.execute(
            "SELECT region FROM progress WHERE servicecode = ?", (offer_code,)
        )
    }

    if region_index_url:
        ridx = fetch_json(BASE + region_index_url)
        regions = ridx.get("regions", {})
        for region_code, entry in regions.items():
            if region_code in done:
                continue
            url = entry.get("currentVersionUrl")
            if not url:
                continue
            data = fetch_json(BASE + url)
            n = upsert_products(conn, data.get("products", {}), offer_code)
            rows_inserted += n
            conn.execute(
                "INSERT OR REPLACE INTO progress (servicecode, region, done_at) VALUES (?,?,?)",
                (offer_code, region_code, int(time.time())),
            )
            conn.commit()
            regions_done += 1
    elif version_url:
        # Service has no regional split (global offer file).
        if "__global__" in done:
            return 0, 0
        data = fetch_json(BASE + version_url)
        rows_inserted = upsert_products(conn, data.get("products", {}), offer_code)
        conn.execute(
            "INSERT OR REPLACE INTO progress (servicecode, region, done_at) VALUES (?,?,?)",
            (offer_code, "__global__", int(time.time())),
        )
        conn.commit()
        regions_done = 1

    return regions_done, rows_inserted


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--services", nargs="*", help="Filter offer codes by substring match")
    ap.add_argument("--rebuild", action="store_true", help="Drop existing DB first")
    args = ap.parse_args()

    if args.rebuild and DB_PATH.exists():
        DB_PATH.unlink()
        print(f"Removed {DB_PATH}")

    conn = open_db()

    print(f"Fetching top index: {INDEX_URL}")
    top = fetch_json(INDEX_URL)
    svc_list = services_to_process(top, args.services)
    print(f"Found {len(svc_list)} services to process")

    total_rows = 0
    for offer_code, region_url, version_url in tqdm(svc_list, desc="services"):
        try:
            r, n = process_service(conn, offer_code, region_url, version_url)
            total_rows += n
            tqdm.write(f"  {offer_code}: {r} regions, {n} rows")
        except Exception as e:
            tqdm.write(f"  ! {offer_code} failed: {e}")
            continue

    conn.execute(
        "INSERT OR REPLACE INTO meta (key, value) VALUES (?, ?)",
        ("built_at", str(int(time.time()))),
    )
    conn.commit()

    count = conn.execute("SELECT COUNT(*) FROM pricelist").fetchone()[0]
    print(f"\nDone. Total unique (usagetype, servicecode) rows: {count}")
    print(f"Index file: {DB_PATH}")


if __name__ == "__main__":
    main()
