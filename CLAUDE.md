# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

A Claude Code skill that maps AWS billing Excel `UsageType` codes to official descriptions from the AWS Price List Bulk API. It also doubles as a standalone CLI tool.

## Commands

```bash
# Install deps
pip install -r requirements.txt

# Build the local Price List index (first run: 1-3 hours, resumable)
python3 scripts/build_index.py
python3 scripts/build_index.py --services S3 EC2 CloudFront   # subset for testing
python3 scripts/build_index.py --rebuild                       # drop + rebuild

# Check index freshness (prints: ok / missing / stale)
python3 scripts/annotate.py --check-index

# Annotate a billing Excel → bill.annotated.xlsx
python3 scripts/annotate.py path/to/bill.xlsx

# Cluster usage types from stdin (no index needed)
echo "USE1-USW2-AWS-Out-Bytes" | python3 scripts/cluster.py
python3 scripts/cluster.py --excel bill.xlsx --usage-col UsageType --service-col Service
```

No test suite yet. Smoke-test clustering with: `echo "USE1-USW2-AWS-Out-Bytes\nEUW3-APN1-AWS-Out-Bytes" | python3 scripts/cluster.py`

## Architecture

**Data flow**: AWS Price List Bulk JSON → SQLite index → lookup per usage type → annotated Excel

- `scripts/lib/skeleton.py` — normalizes usage types by replacing leading region tokens with `{R}` (e.g. `EUW3-USE1-AWS-Out-Bytes` → `{R}-{R}-AWS-Out-Bytes`). Only replaces *leading* tokens to avoid false matches.
- `scripts/lib/regions.py` — static dictionaries of AWS region codes (`USE1`, `EUC1`, …), CloudFront edge codes (`US`, `EU`, `AP`, …), and a `servicecode → docs URL` map. When AWS adds regions, update the sets here.
- `scripts/build_index.py` — downloads `https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/index.json`, iterates all service offers, extracts `(usagetype, servicecode, description)` into SQLite at `~/.cache/awsbill-skill/pricelist.sqlite`. Tracks progress per `(servicecode, region)` for resume-after-interrupt. No AWS credentials needed (public API).
- `scripts/cluster.py` — groups usage types by `(skeleton, servicecode)`. Two input modes: stdin (one per line) or `--excel`.
- `scripts/annotate.py` — main entry point. Auto-detects UsageType/Service columns from several naming conventions (EN/CN/CUR-style). Clusters, looks up each cluster representative in SQLite, back-fills the group, writes `.annotated.xlsx` with Confidence column (`high` / `medium` / `low`).

**SQLite schema**: `pricelist(usagetype, servicecode, description, product_family, location, operation, attributes_json, sample_sku)` with PK `(usagetype, servicecode)`. `progress` table tracks indexing resume state. `meta` table stores `built_at` timestamp (30-day TTL).

## Key design decisions

- Skeleton replaces region tokens only in the *leading prefix* — stops at the first non-region token. This prevents false matches (e.g. `EU` appearing mid-string in a service name).
- `INSERT OR IGNORE` during indexing keeps the first description seen per `(usagetype, servicecode)`. Different SKUs with the same usagetype differ by pricing tier, not meaning.
- Column detection tries multiple naming conventions: `UsageType`, `lineItem/UsageType`, `用量类型`, etc. Same for service column.
