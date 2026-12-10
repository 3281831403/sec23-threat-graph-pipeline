"""Run summary.

The summary is the only thing most operators look at, so it stays small and
flat: exactly the eleven documented fields and nothing else.  It is rendered as
deterministic JSON (sorted keys, stable nested ordering) because it is pasted
into incident tickets and compared byte for byte across two builds of the same
batch.

Nothing time dependent is kept, so the same batch always renders to exactly the
same text.  ``top_nodes`` lists at most the three busiest nodes, ties broken by
node name so the ordering is reproducible.
"""

from __future__ import annotations

import json

FIELDS = (
    "accepted",
    "rejected",
    "reject_reasons",
    "records",
    "terms",
    "requests",
    "hits",
    "cache_hits",
    "cache_misses",
    "top_nodes",
    "version",
)


def _top_nodes(records, limit=3):
    counts = {}
    for record in records:
        node = record["node"]
        counts[node] = counts.get(node, 0) + 1
    ranked = sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    return [{"node": node, "records": count} for node, count in ranked[:limit]]


def build(state):
    """Collect the counters for a run."""
    stats = state["stats"]
    cache_stats = state["cache"].stats()
    index_obj = state["index"]
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": dict(stats.get("reject_reasons", {})),
        "records": len(index_obj["records"]),
        "terms": len(index_obj["vocab"]),
        "requests": int(stats.get("requests", 0)),
        "hits": int(stats.get("hits", 0)),
        "cache_hits": int(cache_stats["hits"]),
        "cache_misses": int(cache_stats["misses"]),
        "top_nodes": _top_nodes(index_obj["records"]),
        "version": "1",
    }


def render(report):
    """Render a summary as deterministic JSON text."""
    return json.dumps(report, indent=1, sort_keys=True)
