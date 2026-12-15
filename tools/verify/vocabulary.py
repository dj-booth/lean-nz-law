"""Account for names, ids and links before and after a vocabulary extension."""
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

CITATIONS = {"extref", "intref", "leg-title"}
LINK = "atidlm:link"
PAIR = "atidlm:resourcepair"


def unknown(tag, values, elements, attrs):
    names = {"@" + k for k in values if not k.startswith("xmlns:") and k not in attrs}
    if tag not in elements:
        names.add(tag)
    return names


def compare_output(name, ids, refs, targets, data):
    """Require ordinary references first, then distinct rows for Arbortext targets."""
    got_ids = Counter(r["id"] for group in ("targets", "non_targets") for r in data[group])
    got = Counter((r["kind"], r.get("ref_id"), r["href"]) for r in data["refs"])
    if got_ids != ids or refs - got:
        raise ValueError("Lost or changed ID or reference in " + name)
    extra = Counter()
    for (tag, _, href), count in (got - refs).items():
        extra[tag, href] += count
    if extra != targets:
        raise ValueError("Changed atidlm:link targets or extra references in " + name)


def outputs(directory):
    files = {}
    for path in sorted(directory.rglob("*.json")) if directory else ():
        row = json.loads(path.read_bytes())
        if "source_path" in row:
            name = Path(row["source_path"]).name
            if name in files:
                raise ValueError("Duplicate normalized file " + name)
            files[name] = path
    return files


class Coverage:
    """Attribute names have an @ prefix. Nested repeats count once per site."""
    def __init__(self, baseline, current, normalized=None):
        _, self.refs, self.elements, self.attrs = baseline
        self.new = (current[2] - self.elements) | {"@" + k for k in current[3] - self.attrs}
        self.outputs = outputs(normalized)
        self.counts = defaultdict(Counter)
        self.target_kinds = Counter()
        self.hash = hashlib.sha256()
        self.checked = self.blocked = 0
        self.stack = []

    def begin(self, name):
        self.file = name
        self.names = set()
        self.ids, self.raw, self.targets = Counter(), Counter(), Counter()

    def start(self, tag, values):
        here = unknown(tag, values, self.elements, self.attrs)
        self.names.update(here)
        # Root attributes classify the work. Keep their per-name counts, but
        # exclude the root from the below-root union, like unvetted_ids.
        if self.stack:
            full, below, link = self.stack[-1]
            if here:
                full, below = full | here, below | here
        else:
            full, below, link = here, set(), None
        if tag == LINK:
            link = [values.get("atidlm:xmlId"), 0]
        self.stack.append((full, below, link))
        ident, href = values.get("id"), values.get("href")
        if not (ident or tag in self.refs or tag == PAIR):
            return
        fields = []
        if ident:
            self.ids[ident] += 1
            fields.append("ids")
        if tag in self.refs:
            self.raw[tag, ident, href or ""] += 1
            fields.append(tag)
            if tag in CITATIONS and href:
                fields.append("citation_hrefs")
        if tag == PAIR and link is not None:
            kind, target = values.get("atidlm:markupType"), values.get("atidlm:targetXmlId")
            if not (kind and target):
                raise ValueError("Missing Arbortext target in " + self.file)
            link[1] += 1
            self.targets[kind, target] += 1
            self.target_kinds[kind] += 1
            self.hash.update(json.dumps([self.file, link[0], kind, target]).encode() + b"\n")
            fields.append("arbortext_targets")
        if below:
            self.counts["below_root"].update(fields)
        for name in full:
            self.counts[name].update(fields)

    def end(self, tag):
        _, _, link = self.stack.pop()
        if tag == LINK and not link[1]:
            raise ValueError("No resource pair under Arbortext link in " + self.file)

    def finish(self, refused):
        for name in self.names:
            self.counts[name]["files"] += 1
        if self.names & self.new:
            if refused:
                self.blocked += 1
                return
            if self.file not in self.outputs:
                raise ValueError("Need --normalized output for newly admitted " + self.file)
            compare_output(self.file, self.ids, self.raw, self.targets,
                           json.loads(self.outputs[self.file].read_bytes()))
            self.checked += 1

    def report(self):
        return dict(below_root=self.counts["below_root"],
                    by_name={k: self.counts[k] for k in sorted(self.counts) if k != "below_root"},
                    target_kinds=self.target_kinds, target_sha256=self.hash.hexdigest(),
                    new_names=sorted(self.new), checked_normalized=self.checked,
                    still_refused=self.blocked)
