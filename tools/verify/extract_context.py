"""Optional XML evidence for facts v2 cannot express. No provision text is retained."""
from collections import Counter, defaultdict
import re
from xml.etree import ElementTree as ET

from nzlaw.amend import clean, text
from verify.extract import (BLOCKS, DLM, PROVISIONS, TARGETS, category, is_reference, qname,
                            reference, scope)

GROUPS = {"schedule.amendments.group" + str(i) for i in (1, 2, 3)}
GROUP_EXCLUSIONS = BLOCKS - GROUPS - {"schedule.amendments"}
BOUNDARIES = {"variable-def", "entry", "form", "preamble", "preamble-block", "pursuant", "def-para"}
HEADINGS = {"head" + str(i): i for i in range(1, 7)}


def lead_in(block):
    if clean(block.text):
        return True
    for child in block:
        if child.tag == "label-para":
            break
        if text(child) or clean(child.tail):
            return True
    return False


def cited_title(citation):
    if citation.get("jurisdiction", "nz") != "nz" or len(list(citation.iter("citation"))) != 1:
        return None
    hrefs = {n.get("href") for n in citation.iter("leg-title")}
    return next(iter(hrefs)) if len(hrefs) == 1 else None


def duplicate_kind(members):
    labels = [label for label, *_ in members if label]
    if len(labels) < 2:
        return "unlabelled"
    if any(re.match(r"^(?:[*†‡]|[□•—–-]$)", label) for label in labels):
        return "note-mark"
    runs = {run for _, _, run, _ in members}
    if None not in runs and len(runs) == len(members):
        return "parallel-text"
    if all(alt for _, _, _, alt in members[1:]):
        return "alternatives"
    live = sum(status in {"live", "not-in-force"} for _, status, *_ in members)
    return ("all-repealed", "reused-after-repeal", "live")[min(2, live)]


class Context:
    """Link structural facts to the stream by ordinal, kind and identity in one file."""

    def __init__(self, path, *, match_section_status=False):
        self.match_section_status = match_section_status
        self.targets, self.corrections = {}, {}
        self.groups, self.runs = defaultdict(list), defaultdict(list)
        self.provisions, self.refs = [], []
        root = ET.parse(path).getroot()
        self.series = root.get("series")
        self.title = text(root.find("cover/title"))
        self.visit(root, None, (), True, None, "live", True, None, False, False)
        self.parallel = {ident: i for runs in self.runs.values() if len(runs) > 1
                         for i, ids in enumerate(runs) for ident in ids}
        self.p = self.r = 0

    def visit(self, node, schedule, prefix, eligible, block, status, group_ok, title, linked, alternative):
        tag, ident = node.tag, node.get("id") or None
        eligible, block = scope(node, eligible, block)
        # A schedule.amendments group remains addressable through its own wrappers.
        if not eligible and (tag in GROUP_EXCLUSIONS or node.get("quote", "").strip() not in ("", "0")
                             or node.get("in.amend", "").lower() in {"1", "yes", "true"}):
            group_ok = False
        if status not in ("repealed", "expired"):
            value = node.get("deletion-status", status)
            status = {"revoked": "repealed", "spent": "expired"}.get(value, value)
        if ident and (tag in TARGETS or tag in {"act", "regulation"}):
            reachable = group_ok if tag in GROUPS else eligible
            self.targets[ident] = (status if reachable else "excluded", block if reachable else None)
        if tag == "citation":
            title = cited_title(node)
        if is_reference(node, linked):
            self.refs.append((qname(tag), ident, reference(node) or None, title))
        if tag == "schedule":
            schedule = "".join(text(node.find("label")).split()) or (ident, id(node))
            prefix = ()
        if tag in BOUNDARIES or (schedule and tag in ("part", "subpart")):
            prefix += ((tag, ident or id(node)),)
        if tag in PROVISIONS:
            label = text(node.find("label"))
            if label:
                prefix += (label,)
            if label or tag == "prov":
                self.provisions.append((tag, ident, label, schedule, prefix, id(node), alternative, block))
            if not label:
                prefix += (("anonymous", ident or id(node)),)
        if not len(node):
            return

        # A repeated run within a container, or equal section runs in separate containers.
        children = [c for c in node if c.tag in PROVISIONS and text(c.find("label"))]
        labels = tuple(text(c.find("label")) for c in children)
        half = len(labels) // 2
        if half >= 2 and labels[:half] == labels[half:]:
            for part in (children[:half], children[half:]):
                self.runs["halves", labels[:half]].append(tuple(map(id, part)))
        elif len(labels) >= 2 and all(c.tag == "prov" for c in children):
            # The status belongs to the container, including any inherited deletion.
            key = ("sections", status, labels) if self.match_section_status else ("sections", labels)
            self.runs[key].append(tuple(map(id, children)))

        definition = restart = ()
        seen_list = False
        for i, child in enumerate(node):
            kind = child.tag
            if kind in HEADINGS:
                prefix = tuple(step for step in prefix if not isinstance(step, tuple)
                               or HEADINGS.get(step[0], 0) < HEADINGS[kind])
                prefix += ((kind, child.get("id") or id(child)),)
                definition = restart = ()
                seen_list = False
            key = prefix if kind == "def-para" else prefix + definition
            if kind not in PROVISIONS and kind != "def-para" and child.find("label-para") is not None:
                if seen_list and lead_in(child):
                    restart = (("restart", id(child)),)
                seen_list = True
                key += restart
            alt = (kind in PROVISIONS and i >= 2 and node[i-1].tag in ("para", "text")
                   and node[i-2].tag in PROVISIONS and text(node[i-1]).lower() == "or"
                   and text(child.find("label")) == text(node[i-2].find("label")))
            self.visit(child, schedule, key, eligible, block, status, group_ok, title,
                       linked or tag == DLM + "link", alt)
            if kind == "def-para":
                definition = ((kind, child.get("id") or id(child)),)

    def provision(self, row):
        kind, ident, label, schedule, path, serial, alt, block = self.provisions[self.p]
        self.p += 1
        if (row["kind"], row["id"], row["label"] or "", row["non_operative"]) != (kind, ident, label, bool(block)):
            raise ValueError("Provision/XML mismatch in " + row["file"])
        if row["host"] or row["non_operative"]:
            key = (category(row), schedule, row["lang"], path)
            self.groups[key].append((label, row["status"], self.parallel.get(serial), alt))
        return block

    def reference(self, row):
        kind, ident, href, title = self.refs[self.r]
        self.r += 1
        if (row["kind"], row["ref_id"], row["href"]) != (kind, ident, href):
            raise ValueError("Reference/XML mismatch in " + row["file"])
        return title

    def finish(self, local, counts):
        if self.p != len(self.provisions) or self.r != len(self.refs) or local.keys() != self.targets.keys():
            raise ValueError("XML and extract populations disagree")
        for ident, (status, _) in self.targets.items():
            if local[ident] == "unknown":
                if status != "live":
                    self.corrections[ident] = status
            elif local[ident] != status:
                raise ValueError("Target status mismatch " + ident)
        # Count the highest repeated key only. Descendants repeat as a consequence.
        repeats = {k for k, members in self.groups.items() if len(members) > 1}
        for key in repeats:
            scope_name, schedule, lang, path = key
            if not any((scope_name, schedule, lang, path[:i]) in repeats for i in range(1, len(path))):
                counts[scope_name][duplicate_kind(self.groups[key])] += 1
