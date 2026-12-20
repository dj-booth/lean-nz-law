"""Independent document and title lookup over unmodified XML."""
import re
from collections import defaultdict
from typing import NamedTuple
from xml.etree import ElementTree as ET

from nzlaw.amend import folded, text
from verify.census import KINDS
from verify.corpus import inputs, records
from verify.recount import BLOCKS, LANG

END_MATTER = {"end", "promulgation", "issue-authority", "conv.end", "signature-block"}
EXCLUDE = BLOCKS | {"explnote", "skeleton.reg", "leg-history", "reprint.index", "readers-notes"}
# Consolidated insertwords inherit context, including any enclosing amendment.
EMBED = {"quote", "quote.in", "amend", "amend.in", "schedule.amendments", "skeletons",
         "skeleton.act", "skeleton.reg", "struckoutwords"}
DELETED = {"repealed", "revoked", "expired", "spent"}


class Target(NamedTuple):
    work: str
    tag: str
    deleted: str
    embedded: bool

    def outcome(self):
        if self.embedded:
            return "quoted_or_amending"
        if self.deleted in DELETED:
            return self.deleted
        if self.deleted:
            return "undetermined_status"
        return "structural" if self.tag in KINDS else "non_target_id"


def walk(root, wanted=(), ids=False):
    """Yield selected nodes and a borrowed ancestor stack. Consume before advancing."""
    stack = []

    def visit(node, lang, embedded, deleted, block, end):
        tag = node.tag
        lang = node.get(LANG, lang)
        if deleted not in DELETED:
            deleted = node.get("deletion-status", deleted)
        embedded = (embedded or tag in EMBED or node.get("quote", "").strip() not in ("", "0")
                    or node.get("in.amend", "").lower() in ("1", "true", "yes")
                    or node.get("skeleton") == "yes")
        # Preserve earlier exclusions within end matter to measure the scope delta.
        if not end and tag in END_MATTER:
            end = tag
        if not block:
            block = tag if tag in EXCLUDE else "embedded" if embedded else ""
        if tag in wanted or (ids and node.get("id")):
            yield node, stack, lang, embedded, deleted, block or end
        if len(node):
            stack.append(node)
            for child in node:
                yield from visit(child, lang, embedded, deleted, block, end)
            stack.pop()

    return visit(root, "en-NZ", False, "", "", "")


def source_scope(block, deleted):
    return "nonhost" if block else "deleted_site" if deleted else "host"


def enclosing(stack, tag):
    return next((n for n in reversed(stack) if n.tag == tag), None)


class Index:
    def __init__(self, corpus):
        self.metadata = {}
        self.titles = defaultdict(set)
        versions = {}
        for r in records(corpus):
            work = r["work_id"]
            self.metadata[work] = (r["status"], r["group"], r["fetch_state"])
            self.titles[folded(r["title"])].add(work)
            if r["xml_path"]:
                versions[r["version_id"]] = work
        self.files = {versions.pop(p.stem): p for p in inputs(corpus)}
        if versions:
            raise ValueError("missing downloaded XML " + repr(versions))
        self.ids = defaultdict(list)
        self.roots = defaultdict(set)
        for work, path in self.files.items():
            root = ET.parse(path).getroot()
            if root.get("id"):
                self.roots[root.get("id")].add(work)
            for node, _, _, embedded, deleted, _ in walk(root, ids=True):
                self.ids[node.get("id")].append(Target(work, node.tag, deleted, embedded))

    def by_title(self, title, root_id=""):
        works = self.titles.get(folded(title), set()) if title else set()
        roots = self.roots.get(root_id, set())
        if roots:
            if len(roots) != 1 or (works and not roots.intersection(works)):
                return None, "conflict"
            return next(iter(roots)), "root"
        if len(works) > 1:
            return None, "ambiguous"
        if works:
            work = next(iter(works))
            if root_id and (work in self.files or root_id in self.ids):
                return None, "conflict"
            return work, "title"
        return None, "absent" if title else "undetermined"

    def cited(self, stack):
        citation = enclosing(stack, "citation")
        if citation is None or citation.get("jurisdiction", "nz") != "nz":
            return None, "undetermined"
        if citation.find(".//citation") is not None:
            return None, "ambiguous"
        labels = {(text(n), n.get("href", "")) for n in citation.iter("leg-title")}
        if len(labels) == 1:
            return self.by_title(*next(iter(labels)))
        if labels:
            return None, "ambiguous"
        # A full title after 'of [the]' must match the manifest exactly.
        matches = set()
        phrase = folded(text(citation))
        for m in re.finditer(r"\bof (?:the )?", phrase):
            matches.update(self.titles.get(phrase[m.end():].rstrip(".,;:"), ()))
        if len(matches) == 1:
            return next(iter(matches)), "suffix"
        return None, "ambiguous" if matches else "undetermined"

    def outside(self, work):
        status, group, fetch = self.metadata[work]
        if fetch == "http_404":
            return "xml_unavailable"
        if group == "secondary-legislation-agency-drafted":
            return "agency_drafted"
        return status or "undetermined"

    def resolve(self, source, node, stack):
        href = node.get("href")
        if not href:
            return "undetermined", None, "missing_href"
        matches = self.ids.get(href, ())
        if node.tag == "intref":
            local = [t for t in matches if t.work == source]
            if not local and matches:
                return "absent_locally_found_elsewhere", None, "other_work"
            if not local:
                return "truly_absent", source, "local"
            matches = local
        if len(matches) > 1:
            primary = [t for t in matches if not t.embedded]
            if len(primary) == 1:
                target = primary[0]
                return target.outcome(), target.work, "unique_nonembedded"
        if len(matches) == 1:
            target = matches[0]
            return target.outcome(), target.work, "id"
        if matches:
            return "undetermined", None, "multiple_targets"
        if re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", href):
            return "undetermined", None, "url"
        owner, evidence = self.cited(stack)
        if not owner:
            if evidence == "absent":
                return "outside.absent", None, "no_manifest_title"
            return "undetermined", None, evidence
        if owner not in self.files:
            return "outside." + self.outside(owner), owner, evidence
        if evidence == "root":
            return "truly_absent", owner, "cited_root"
        return "truly_absent.loaded_owner", owner, "loaded_title_only"
