"""Normalize an AWS usage-type string into a 'skeleton' for clustering.

The skeleton replaces region/edge tokens with the placeholder `{R}` so that
e.g. `USE1-USW2-AWS-Out-Bytes`, `EUW3-USE1-AWS-Out-Bytes`,
`APS2-USE1-AWS-Out-Bytes` all collapse to `{R}-{R}-AWS-Out-Bytes`.

Rules:
- Split on hyphens (the dominant AWS convention). Other separators like ':',
  '_', and dotted version suffixes are preserved inside a token.
- A token is replaced with `{R}` iff it's in ALL_REGION_TOKENS.
- Region tokens are only matched when they appear before any non-region token
  (i.e. only the leading prefix is region-stripped). This avoids accidentally
  rewriting tokens like `EU` in a service name that happens to match.
- Exception: CloudFront-style usage types may have a single leading
  CloudFront region code (US/EU/AP/...). Same rule applies — only at the front.

The function is intentionally conservative: when in doubt, leave the token.
The Price List lookup is the source of truth; the skeleton is just for
deduplication.
"""

from __future__ import annotations
from .regions import ALL_REGION_TOKENS


def skeleton(usage_type: str) -> str:
    if not usage_type:
        return usage_type
    parts = usage_type.split("-")
    out = []
    leading = True
    for p in parts:
        if leading and p in ALL_REGION_TOKENS:
            out.append("{R}")
        else:
            leading = False
            out.append(p)
    return "-".join(out)


def skeletons(usage_types):
    return [skeleton(u) for u in usage_types]
