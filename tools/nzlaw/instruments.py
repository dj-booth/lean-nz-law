"""The normalized instruments as the defect report reads them.

``tools/report.py`` used to hold every normalized instrument in memory at
once: a peak of 6.55 GiB at 8,890 files on macOS, and 6.94 GiB on the
audit's Linux box (queue 09 item 4, queue 10 item 3). Two things bring it
down without changing a byte of the report:

* ``for_report`` drops the fields no report check reads, and keeps one
  copy of each short value that recurs. The dropped fields are the
  extract's document positions and reference sites, the parser's link and
  reference ids, Māori spans and tags, headings, the API record, the
  definitions list, and the contents of each history note. Of the notes
  the report reads only how many there are (``notes_count``).
* ``InstrumentStore`` keeps each instrument compressed (``marshal``, then
  ``zlib``) and hands them back one at a time, in id order, on every
  pass. A check that loops over the instruments then holds one of them at
  a time. Only what it keeps across instruments stays in memory: the id
  index, its counters and its rows.

The checks call ``in_id_order`` where they used to sort. A store is kept
in id order, and sorting it would load every instrument at once.
"""

from __future__ import annotations

import json
import marshal
import sys
import zlib
from pathlib import Path
from typing import Iterable, Iterator

# Top-level fields no report check reads.
UNREAD_TOP = ("api", "defs", "lang_attr", "maori_tags", "number", "stage", "terminated", "year")
# Fields of provisions, targets, non-targets, references and tree nodes that
# no report check reads.
UNREAD_FIELDS = frozenset({"heading", "link_id", "link_kind", "link_source", "maori_spans", "order", "ref_id",
                           "ref_kind", "site_id", "site_target"})
# The record lists ``for_report`` slims.
RECORD_LISTS = ("provisions", "non_host_provisions", "targets", "non_targets", "refs", "tree")
# Short values that recur in nearly every record, and the label lists of
# provisions: each distinct value is kept once (``sys.intern``).
SHARED_VALUES = frozenset({"block", "body_deletion_status", "ctx", "deletion_status", "kind", "lang",
                           "site_status", "status"})
SHARED_LISTS = frozenset({"path", "scope"})


def _slim(rows: list) -> list:
    out = []
    for row in rows:
        if not isinstance(row, dict):
            out.append(row)
            continue
        record = {}
        for key, value in row.items():
            if key in UNREAD_FIELDS:
                continue
            if key == "children" and isinstance(value, list):
                value = _slim(value)
            elif key in SHARED_VALUES and isinstance(value, str):
                value = sys.intern(value)
            elif key in SHARED_LISTS and isinstance(value, list):
                value = [sys.intern(item) if isinstance(item, str) else item for item in value]
            record[key] = value
        out.append(record)
    return out


def for_report(document: dict) -> dict:
    """``document``, a normalized instrument, without the fields no report
    check reads (``UNREAD_TOP``, ``UNREAD_FIELDS``) and with its history
    notes replaced by their number (``notes_count``). Changed in place and
    returned."""

    for key in UNREAD_TOP:
        document.pop(key, None)
    if "notes" in document:
        document["notes_count"] = len(document.pop("notes"))
    for key in RECORD_LISTS:
        if isinstance(document.get(key), list):
            document[key] = _slim(document[key])
    return document


def notes_count(instrument: dict) -> int | None:
    """How many history notes the instrument holds: its ``notes`` list, or
    the number ``for_report`` keeps in its place. ``None`` for normalized
    JSON written before the list existed."""

    if "notes_count" in instrument:
        return instrument["notes_count"]
    if "notes" in instrument:
        return len(instrument["notes"])
    return None


class InstrumentStore:
    """Instruments held compressed and read back one at a time.

    Iterating gives every instrument in id order, the order
    ``nzlaw.generate.load_instruments`` gives (path order, then a stable
    sort by id), as new dicts on each pass. ``len`` is the number of
    instruments. Nothing a check does to one pass's dicts is seen by the
    next pass.
    """

    sorted_by_id = True

    def __init__(self, documents: Iterable[dict]):
        entries = [(document["id"], zlib.compress(marshal.dumps(document), 1)) for document in documents]
        entries.sort(key=lambda entry: entry[0])
        self._ids = [ident for ident, _ in entries]
        self._blobs = [blob for _, blob in entries]

    @classmethod
    def load(cls, directory: Path) -> "InstrumentStore":
        """The instrument JSON in ``directory``, each slimmed by ``for_report``."""

        return cls(for_report(json.loads(path.read_text(encoding="utf-8")))
                   for path in sorted(Path(directory).glob("*.json")))

    def __len__(self) -> int:
        return len(self._blobs)

    def __iter__(self) -> Iterator[dict]:
        for blob in self._blobs:
            yield marshal.loads(zlib.decompress(blob))

    def select(self, ids: set[str]) -> Iterator[dict]:
        """The instruments whose id is in ``ids``, in id order; the others
        stay compressed."""

        for ident, blob in zip(self._ids, self._blobs):
            if ident in ids:
                yield marshal.loads(zlib.decompress(blob))


def in_id_order(instruments: Iterable[dict]) -> Iterable[dict]:
    """The instruments in id order: a store as it is, anything else sorted
    by id (stable, so equal ids keep their order)."""

    if getattr(instruments, "sorted_by_id", False):
        return instruments
    return sorted(instruments, key=lambda item: item["id"])


def instruments_with(instruments: Iterable[dict], ids: set[str]) -> Iterable[dict]:
    """The instruments whose id is in ``ids``, in id order (``select`` on a store)."""

    select = getattr(instruments, "select", None)
    if select is not None:
        return select(ids)
    return [item for item in in_id_order(instruments) if item["id"] in ids]
