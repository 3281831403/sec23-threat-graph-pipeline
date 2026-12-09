"""Inverted index over accepted records.

The index keeps one copy of the record payloads plus one posting list per
token.  A posting list is ordered newest first (``(-ts, id)``), which is the
exact order a condition has to return, so a lookup walks the posting and never
has to look at the whole corpus.  Level floors are answered from the tier kept
on each record.

``serialize`` writes a compact, fully deterministic payload: records as plain
arrays in id order and postings sorted by token.  There is no timestamp of any
kind in the payload, so rebuilding the same batch twice yields byte identical
output and a round trip through :func:`deserialize` answers exactly like the
original index.
"""

from __future__ import annotations

import json
import re

from . import Meter

TIERS = ('weak', 'moderate', 'strong', 'critical')
RANK = {name: position for position, name in enumerate(TIERS)}

_MAGIC = "TGX1"
_WORD = re.compile(r"[a-z0-9]+")


def tier_rank(tier):
    """Numeric rank for a level name; unknown names sort with the lowest one."""
    return RANK.get(tier, 0)


def tokens_of(message):
    """Tokenise a message into lower case ``\\w+`` word tokens."""
    return _WORD.findall(message.lower())


def _order_postings(records, postings):
    for ids in postings.values():
        ids.sort(key=lambda rid: (-records[rid]["ts"], rid))


def _structure(records, postings):
    _order_postings(records, postings)
    return {
        "records": records,
        "postings": postings,
        "vocab": sorted(postings),
    }


def build(records, meter=None):
    """Build the index; one unit is charged per record filed."""
    meter = meter if meter is not None else Meter()
    postings = {}
    for record in records:
        meter.charge(1)
        seen = set()
        for token in tokens_of(record["message"]):
            if token in seen:
                continue
            seen.add(token)
            postings.setdefault(token, []).append(record["id"])
    return _structure(records, postings)


def serialize(index):
    """Write the index out as compact, deterministic bytes."""
    records = [
        [record["ts"], record["tier"], record["node"], record["message"]]
        for record in index["records"]
    ]
    postings = {token: sorted(ids) for token, ids in index["postings"].items()}
    payload = {"magic": _MAGIC, "records": records, "postings": postings}
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def deserialize(data):
    """Rebuild an index from :func:`serialize` output."""
    payload = json.loads(data.decode("utf-8"))
    if payload.get("magic") != _MAGIC:
        raise ValueError("unknown index payload")
    records = [
        {"id": rid, "ts": ts, "tier": tier, "node": node, "message": message}
        for rid, (ts, tier, node, message) in enumerate(payload["records"])
    ]
    postings = {token: list(ids) for token, ids in payload["postings"].items()}
    return _structure(records, postings)
