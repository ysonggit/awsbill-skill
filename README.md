# awsbill-skill

Map AWS billing Excel `UsageType` codes to official descriptions from the AWS
Price List Bulk API.

## Why

AWS billing exports contain hundreds of opaque codes like
`USE1-USW2-AWS-Out-Bytes`, `Fargate-vCPU-Hours:perCPU`, `EUC1-Requests-Tier1`.
There is no public master list. This tool:

1. Downloads the AWS Price List Bulk JSON (authoritative, every SKU carries its
   own `usagetype` + description) into a local SQLite index.
2. Clusters similar usage types in your bill (all cross-region data-transfer
   entries collapse into one cluster, etc.) so review is tractable.
3. Annotates your Excel with the official description, service, and doc link.

## One-time setup

```bash
pip install -r requirements.txt
python3 scripts/build_index.py        # 1–3 hours, ~10 GB temp download
```

Index goes to `~/.cache/awsbill-skill/pricelist.sqlite` (multi-project shared,
30-day TTL).

## Annotate a bill

```bash
python3 scripts/annotate.py path/to/bill.xlsx
# → path/to/bill.annotated.xlsx
```

## Ad-hoc cluster a usage-type list

```bash
python3 scripts/cluster.py < usage_types.txt
```
