"""End to end wiring.

``build`` turns a batch of raw lines into the state every later call works
against; ``search`` answers one condition; ``summarize`` and ``text`` expose the
run summary.

Intake keeps only accepted records, so a rejected line can never reach the
payload or any answer.  The state is a plain, self describing dict, which makes
a rebuilt index, a deserialised index and the original all interchangeable.

Accounting has two independent meters: the optional meter handed to ``build``
counts intake plus index construction (the build budget reading), while every
state owns its own meter that counts query work.  Query counters
(``requests``/``hits``) move only for conditions that pass strict validation;
a malformed condition is refused with ``ok: False`` and leaves summary text,
archive bytes, counters and cache untouched.
"""

from __future__ import annotations

from . import Meter
from . import cache as cache_mod
from . import index as index_mod
from . import ingest as ingest_mod
from . import query as query_mod
from . import report as report_mod

DEFAULT_CAPACITY = 8


def build(lines, capacity=DEFAULT_CAPACITY, meter=None):
    """Build the state for a batch of raw lines."""
    build_meter = meter if meter is not None else Meter()
    records, reasons = ingest_mod.parse_lines(lines, meter=build_meter)
    for position, record in enumerate(records):
        record["id"] = position
    index_obj = index_mod.build(records, meter=build_meter)
    return {
        "capacity": capacity,
        "records": records,
        "index": index_obj,
        "cache": cache_mod.Cache(capacity),
        "meter": Meter(),
        "stats": {
            "accepted": len(records),
            "rejected": sum(reasons.values()),
            "reject_reasons": dict(reasons),
            "requests": 0,
            "hits": 0,
        },
    }


def search(state, spec):
    """Answer one condition; ``{"ok": bool, "hits": [...]}``.

    Malformed conditions are rejected with ``ok`` false and never raise and
    never mutate the state.
    """
    ok, _reason = query_mod.validate(spec)
    if not ok:
        return {"ok": False, "hits": []}
    hits = query_mod.run(state["index"], state["cache"], spec, meter=state["meter"])
    state["stats"]["requests"] += 1
    state["stats"]["hits"] += len(hits)
    return {"ok": True, "hits": hits}


def summarize(state):
    """Return the run summary for a state."""
    return report_mod.build(state)


def text(state):
    """Return the rendered run summary for a state."""
    return report_mod.render(report_mod.build(state))
