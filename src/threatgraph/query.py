"""Condition validation and hit assembly.

A condition carries a term, a level floor and a positive limit.  Validation is
strict on purpose: anything that is not a plain ``dict`` with exactly the three
documented keys is refused before any work is done, a term has to be a
canonical lower case word token, the floor has to be one of the four level
names and the limit an integer in ``1..LIMIT_MAX`` (booleans are not integers
here and ``0`` / over-large limits are malformed).

Assembly walks the term's posting list, which is already ordered newest first,
keeps records at or above the floor and stops as soon as the limit is reached.
A condition therefore never scans the corpus, and its answers never depend on
visit order, on the cache capacity or on what a caller does with a previous
result list: every call returns fresh lists of fresh dicts.
"""

from __future__ import annotations

import re

from . import Meter
from .index import RANK

TIERS = ('weak', 'moderate', 'strong', 'critical')
LIMIT_MAX = 50

_TERM = re.compile(r"[a-z0-9]+\Z")

_SPEC_KEYS = frozenset(("term", "min_weight", "limit"))


def validate(spec):
    """Return ``(ok, reason)`` for a condition."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if set(spec) != _SPEC_KEYS:
        return False, "bad_spec"
    term = spec.get("term")
    if not isinstance(term, str) or not _TERM.match(term):
        return False, "bad_term"
    level = spec.get("min_weight")
    if not isinstance(level, str) or level not in RANK:
        return False, "bad_level"
    limit = spec.get("limit")
    if isinstance(limit, bool) or not isinstance(limit, int):
        return False, "bad_limit"
    if not 1 <= limit <= LIMIT_MAX:
        return False, "bad_limit"
    return True, ""


def _hit(record):
    return {
        "id": record["id"],
        "ts": record["ts"],
        "tier": record["tier"],
        "node": record["node"],
    }


def _copy_hits(hits):
    return [dict(hit) for hit in hits]


def assemble(index, term, floor, limit):
    """Return the hits for a canonical term, floor name and limit.

    The posting list is in ``(-ts, id)`` order already; filtering by floor
    preserves that order and stopping at ``limit`` yields exactly the same
    prefix the reference reader produces after sorting and trimming.
    """
    records = index["records"]
    postings = index["postings"].get(term, ())
    floor_rank = RANK[floor]
    hits = []
    for rid in postings:
        if len(hits) >= limit:
            break
        record = records[rid]
        if RANK[record["tier"]] >= floor_rank:
            hits.append(_hit(record))
    return hits


def run(index, cache, spec, meter=None):
    """Assemble the hits for an already validated condition."""
    meter = meter if meter is not None else Meter()
    term = spec["term"]
    limit = spec["limit"]
    floor = spec["min_weight"]
    key = "%s|%s|%d" % (term, floor, limit)
    hits = cache.get(key)
    if hits is None:
        hits = assemble(index, term, floor, limit)
        meter.charge(len(hits))
        cache.put(key, hits)
    return _copy_hits(hits)
