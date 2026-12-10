"""Intake for raw collector output.

The collector hands over one text line per event, four pipe separated segments:
timestamp, level, node and message.  A segment is only kept when every field
passes the same reading the independent reference parser uses:

* exactly four ``|`` separated segments,
* a ten digit timestamp inside the accepted window ``[1600000000, 1900000000]``,
* a known level (case folded to lower case),
* a node of the documented lower-case shape ``[a-z][a-z0-9_-]{1,15}``,
* a message that is non empty and at most 120 characters once whitespace is
  collapsed.

Every dropped line is filed under exactly one reason code, so the reason tally
always sums to the reject count and a rejected segment can never reach the
index or any answer.

Each raw line costs one abstract unit at intake; the index charges separately
for each accepted record it files.
"""

from __future__ import annotations

import re

from . import Meter

TIERS = ('weak', 'moderate', 'strong', 'critical')

_TS = re.compile(r"[0-9]{10}\Z")
_ENTITY = re.compile(r"[a-z][a-z0-9_-]{1,15}\Z")
_WORD = re.compile(r"[a-z0-9]+")

_TS_MIN = 1600000000
_TS_MAX = 1900000000
MESSAGE_MAX = 120


def clean_message(message):
    """Collapse runs of whitespace inside a message."""
    return " ".join(message.split())


def tokens_of(message):
    """Tokenise a message the same way the reference reader does."""
    return _WORD.findall(message.lower())


def parse_lines(lines, meter=None):
    """Split raw lines into records.

    Returns ``(records, reasons)``.  ``reasons`` maps a short code to the number
    of lines dropped for it; ids are assigned in acceptance order starting at 0.
    """
    meter = meter if meter is not None else Meter()
    records = []
    reasons = {}

    def drop(code):
        reasons[code] = reasons.get(code, 0) + 1

    for line in lines:
        meter.charge(1)
        text = line.strip()
        parts = text.split("|")
        if len(parts) != 4:
            drop("bad_fields")
            continue
        ts_text, tier, entity, message = parts
        if not _TS.match(ts_text):
            drop("bad_ts")
            continue
        ts = int(ts_text)
        if not _TS_MIN <= ts <= _TS_MAX:
            drop("bad_ts")
            continue
        tier = tier.lower()
        if tier not in TIERS:
            drop("bad_tier")
            continue
        if not _ENTITY.match(entity):
            drop("bad_node")
            continue
        message = clean_message(message)
        if not message:
            drop("empty_text")
            continue
        if len(message) > MESSAGE_MAX:
            drop("long_text")
            continue
        records.append(
            {
                "id": len(records),
                "ts": ts,
                "tier": tier,
                "node": entity,
                "message": message,
            }
        )
    return records, reasons
