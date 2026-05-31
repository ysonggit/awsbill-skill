---
name: awsbill-usage-type-explainer
description: Map AWS billing Excel/CSV usage types (e.g. USE1-USW2-AWS-Out-Bytes, EUC1-Requests-Tier1, Fargate-vCPU-Hours:perCPU) to official descriptions from the AWS Price List API. Use when the user asks to explain, decode, annotate, or look up AWS usage types from a billing export, Cost Explorer CSV, or AWS bill spreadsheet. Triggers include "AWS 账单", "Usage Type 解释", "billing excel", "CUR usage type", "解读 AWS 账单", "cost explorer 导出 解释".
---

# AWS Bill Usage Type Explainer

This skill annotates AWS billing exports by mapping each `UsageType` string to its
official description from the AWS Price List Bulk API. It clusters similar usage
types (e.g. all cross-region `*-AWS-Out-Bytes`) so the user doesn't see hundreds of
duplicates.

## When to use

Trigger when the user:
- Provides an AWS billing Excel/CSV (Console export, Cost Explorer export) and asks
  what the usage types mean.
- Mentions specific opaque codes like `USE1-USW2-AWS-Out-Bytes`,
  `EUC1-Requests-Tier1`, `Fargate-vCPU-Hours:perCPU`.
- Asks to "decode", "explain", "annotate", or "build a dictionary for" AWS usage
  types.

Do NOT use this skill for:
- Cost anomaly detection or billing analysis (only does usage-type → description).
- CUR parquet files (Excel/CSV only for now).

## Workflow

1. **Ask the user for the billing file path** if not provided.

2. **Check the local Price List index** at `~/.cache/awsbill-skill/pricelist.sqlite`:
   ```bash
   python3 /Users/yang/awsbill-skill/scripts/annotate.py --check-index
   ```
   This prints `ok`, `missing`, or `stale` (>30 days old).

3. **If missing or stale**, warn the user:
   > "Building the local AWS Price List index downloads ~10–20 GB of JSON and takes
   > 1–3 hours. Proceed? [y/N]"
   Then run:
   ```bash
   python3 /Users/yang/awsbill-skill/scripts/build_index.py
   ```
   This is resumable — re-running picks up where it left off.

4. **Run annotation**:
   ```bash
   python3 /Users/yang/awsbill-skill/scripts/annotate.py <input.xlsx>
   ```
   Output: `<input>.annotated.xlsx` with new columns
   `Cluster`, `Official Description`, `Service (PriceList)`, `Confidence`,
   `Pricing Doc URL`.

5. **Report to the user**:
   - Total rows, unique usage types, cluster count
   - Hit rate (% rows with high-confidence description)
   - First 10 unmapped clusters for manual review

## Files

- `scripts/build_index.py` — downloads bulk JSON, builds SQLite
- `scripts/annotate.py` — main entry; clusters + looks up + writes annotated Excel
- `scripts/cluster.py` — standalone clustering CLI (for ad-hoc lists)
- `scripts/lib/skeleton.py` — usage-type normalization (region tokens → `{R}`)
- `scripts/lib/regions.py` — AWS region + CloudFront edge code dictionaries

## Dependencies

```bash
pip install -r /Users/yang/awsbill-skill/requirements.txt
```
(`requests`, `pandas`, `openpyxl`, `tqdm`)
