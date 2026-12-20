"""Offline vocabulary and refusal audit. Structural checks only, not legal advice."""
import argparse
import hashlib
import json
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path
from xml.parsers import expat

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from verify.archives import PINS, extract, revision
from verify.vocabulary import Coverage
from verify.corpus import NOTICE, dump, inputs

RESULTS = ROOT / "results/astra"
# A closed inventory, independent of the corpus being tested. The pre-gate parser
# walks all children and registers IDs even on non-targets. Enumerate those
# wrappers explicitly so the generic walk cannot authorize a new element.
ID_OR_LABEL = set("""
act amend.in amending-leg amending-provision body citation conv conv.body cover crosshead
def-para def-term emphasis end end.reprint-note eqn explnote explnote.part extref figure
footnote form front graphic graphic.inline head1 head2 head3 head4 head5 head6 history-note
intref ird-crosshead ird.aids item label-para label-para.crosshead leg-history leg-title
long-title pageref para part preamble preamble-block prov quote.in regulation reprint.note
schedule schedule.amendments.group1 schedule.amendments.group2 schedule.amendments.group3
schedule.misc skeleton.act skeleton.reg skeletons subpart subprov subprov.crosshead table term text
""".split())
OTHER_READ = set("amended-provision amending-operation amendment-date heading label title variable-def".split())
IGNORED = set("""
admin-office amending-instruction amends-affect amends-effective amends-text assent atict:info
atict:user atidlm:delete atidlm:link atidlm:linkcontent atidlm:metadata atidlm:resourcepair
authorisation authority brk changeable colspec commencement contents contents-note conv.end
conv.front date date.text delete denominator description enactment eqn-line event
explnote.crosshead explnote.group explnote.ris explnote.subhead1 explnote.subhead2
external-document field follow-text form.body fraction gazette-date gg graphic-text history-item
info issue-authority leader legtable list made made.at made.present metadata ministry numerator
pcnote preamble.headlev2 preamble.headlev3 proclamation promulgation prov.body proviso pursuant
quoted-heading readers-notes reprint-date reprint.amend reprint.index resourcepair row
schedule.group sig.officer sig.para sig.separator signature-block skeleton.act.body
skeleton.act.cover skeleton.act.front skeleton.reg.body skeleton.reg.cover skeleton.reg.end
skeleton.reg.front struckoutwords subheading subscript summary superscript tbody term.list
tgroup thead title.alt title.former toc user variable
""".split())
READ_ATTR = set("""act.no bill.no sr.no date.as.at date.terminated deletion-status document href id
in.amend quote stage terminated xml:lang year""".split())
SKIP_ATTR = set("""
act.type align alt-text amend.level1 atidlm:branchLabel atidlm:isIncludeOrRef atidlm:key
atidlm:locale atidlm:markupType atidlm:name atidlm:parentFolderId atidlm:seqNum
atidlm:sourceLocator atidlm:sourceName atidlm:sourceXmlId atidlm:state atidlm:targetKey
atidlm:targetLocator atidlm:targetName atidlm:targetXmlId atidlm:value atidlm:xmlId
auto.number border char charoff colname colnum color cols colsep colwidth date.assent
date.first.valid date.gazetted date.instructed date.signed denominator description display
fileref fill fill-length fontsize footer frame fullname gazette-only hard.copy.reprint imperial
increment indented instructing.office irdnumbering jurisdiction leading morerows nameend namest
orientation pgwide prospective.consolidation prospective.consolidation.base.version
prospective.consolidation.based.on prov-type ref restart.at rowsep rule-after rule-before
scaletofit schedule.heading.continue series skeleton sonz space-before sr.type style toc
tracking type user valign xmlns:atict xmlns:atidlm xmlns:dctm year.imprint
""".split())
LEGACY = ("secondary-legislation_pco-drafted_2016_225_en_2026-09-04.xml", "DLM6955623",
          "unread-href", ("quote.in",), ("href",))
PROBE = b'<act id="test"><unknown-astra href="missing"/></act>'


def tables(tree):
    # Import constants only in a separate interpreter. Never invoke ingest,
    # parse_instrument, check_vocabulary or the corpus run.
    code = """
import json,sys
sys.path.insert(0,sys.argv[1])
from nzlaw import parse_xml as p
def names(k):
    return sorted(p.readable_name(x) for x in getattr(p,k,()))
tags=set()
for key in 'NON_HOST_TAGS REFERENCE_KINDS STRUCTURAL_TARGETS SITE_CONTAINERS OUTER_PARTS HEAD_LEVELS INLINE_TAGS TREE_TAGS'.split():
    tags.update(getattr(p,key,()))
print(json.dumps([sorted(tags), sorted(p.REFERENCE_KINDS), names('KNOWN_ELEMENTS'), names('KNOWN_ATTRIBUTES')]))
"""
    return tuple(map(set, json.loads(subprocess.check_output(
        [sys.executable, "-IB", "-c", code, str(tree / "tools")], cwd=tree))))


class Audit:
    def __init__(self, policy):
        tags, self.refs, self.allowed, self.attributes = policy
        self.read = tags | ID_OR_LABEL | OTHER_READ
        self.ignore = IGNORED - self.read
        self.elements, self.attrs, self.pairs = set(), set(), set()
        self.links = Counter()

    def scan(self, raw, name, coverage=None):
        if coverage:
            coverage.begin(name)
        stack, unknown, attrs, leaks = [], set(), set(), []
        last = first = None

        def start(tag, values):
            nonlocal last, first
            last = values.get("id") or last
            self.elements.add(tag)
            self.attrs.update(values)
            self.pairs.update((tag, k) for k in values)
            if tag not in self.read and tag not in self.ignore:
                leaks.append((tag, "unknown element", last))
            if tag == "label" and stack and stack[-1] in self.ignore:
                leaks.append((stack[-1], "label", last))
            bad = bool(self.allowed and tag not in self.allowed)
            if bad:
                unknown.add(tag)
            for key in values:
                local = key.split(":")[-1].lower()
                if self.allowed and not key.startswith("xmlns:") and key not in self.attributes:
                    attrs.add(key)
                    bad = True
                if key not in READ_ATTR and key not in SKIP_ATTR:
                    leaks.append((tag, key, last))
                if tag in self.ignore and local in {"id", "label", "href"}:
                    leaks.append((tag, key, last))
                if "href" in local:
                    self.links[tag] += 1
                    if tag not in self.refs or key != "href":
                        leaks.append((tag, key, values.get("id")))
            if bad and first is None:
                first = last
            stack.append(tag)
            if coverage:
                coverage.start(tag, values)

        def end(tag):
            stack.pop()
            if coverage:
                coverage.end(tag)

        parser = expat.ParserCreate()
        parser.StartElementHandler = start
        parser.EndElementHandler = end
        parser.Parse(raw, True)
        self.legacy = None
        if leaks:
            tag, key, ident = leaks[0]
            self.legacy = name, ident, "unread-href" if key == "href" else "uncovered", (tag,), (key,)
        if coverage:
            coverage.finish(bool(unknown or attrs or leaks))
        if unknown or attrs:
            return name, first, "unseen-markup", tuple(sorted(unknown)), tuple(sorted(attrs))
        return self.legacy


def expected(tree):
    path = tree / "results/corpus/refusals.json"
    if not path.exists():
        return [LEGACY]
    data = json.loads(path.read_bytes())
    rows = []
    for group in data["signatures"]:
        for entry in group["file_and_nearest_id"]:
            name, ident = entry.split()
            rows.append((name, ident, group["reason"], tuple(group["elements"]), tuple(group["attributes"])))
    if len(rows) != data["summary"]["refused"] or len({r[0] for r in rows}) != len(rows):
        raise ValueError("Inconsistent archived refusal list")
    return sorted(rows)


def compare(actual, wanted):
    if sorted(actual) != wanted:
        delta = sorted(set(actual) ^ set(wanted), key=str)
        raise ValueError(f"Refusal list changed ({len(actual)} versus {len(wanted)}), first differences {delta[:3]}")


def dual(tree, strict, legacy, count, coverage):
    compare(legacy, [LEGACY])
    masked = {r[0] for r in strict if r[2] == "unseen-markup"}
    archived = json.loads((tree / "results/corpus/refusals.json").read_bytes())
    totals = dict(files_read=count, normalized=count-len(strict), refused=len(strict),
                  refused_by_reason=Counter(r[2] for r in strict))
    signatures = len({r[2:] for r in strict})
    elements = Counter(k for r in strict for k in r[3])
    attributes = Counter(k for r in strict for k in r[4])
    if (totals != archived["summary"] or signatures != len(archived["signatures"]) or
            elements != archived["refused_files_by_element"] or
            attributes != archived["refused_files_by_attribute"]):
        raise ValueError("Archive totals or vocabulary changed")
    return dict(strict=dict(**totals, elements=len(elements), attributes=len(attributes),
                            signatures=signatures),
                legacy=dict(accepted=count-len(legacy), refused=len(legacy), refusals=legacy,
                            masked=[r for r in legacy if r[0] in masked]),
                coverage=coverage.report())


def verify(tree, corpus, pilot, rev, sha, baseline=None, normalized=None):
    policy = tables(tree)
    audit, base = Audit(policy), Audit(policy)
    for path in sorted(pilot.glob("*.xml")):
        if base.scan(path.read_bytes(), path.name):
            raise ValueError("Unexpected pilot refusal " + path.name)
    probe = Audit(policy).scan(PROBE, "mutation")
    if not probe:
        raise ValueError("Unknown href mutation accepted")
    files, refusals, legacy = inputs(corpus), [], []
    coverage = Coverage(tables(baseline), policy, normalized) if baseline else None
    for path in files:
        row = audit.scan(path.read_bytes(), path.name, coverage)
        if audit.legacy:
            legacy.append(audit.legacy)
        if row:
            refusals.append(row)
    compare(refusals, expected(tree))
    delta = dict(new_elements=sorted(audit.elements - base.elements),
                 new_attributes=sorted(audit.attrs - base.attrs),
                 new_element_attributes=sorted(audit.pairs - base.pairs))
    markup = json.loads((RESULTS / "markup.json").read_bytes())
    sizes = list(map(len, delta.values()))
    if len(files) != 8890 or sizes != [54, 51, 280] or any(
            json.loads(json.dumps(v)) != markup[k] for k, v in delta.items()):
        raise ValueError("Corpus or pilot vocabulary changed")
    uncovered = (audit.elements - audit.read - audit.ignore) | (audit.attrs - READ_ATTR - SKIP_ATTR)
    if uncovered:
        raise ValueError(f"Names outside the audit inventory {sorted(uncovered)}")
    details = dual(tree, refusals, legacy, len(files), coverage) if coverage else {}
    return dict(revision=rev, tree=sha, **details, gate=bool(audit.allowed), files=len(files),
                accepted=len(files)-len(refusals), refused=len(refusals),
                refusal_sha256=hashlib.sha256(json.dumps(sorted(refusals)).encode()).hexdigest(),
                refusals=sorted(refusals) if len(refusals) < 10 else "See pinned results/corpus/refusals.json",
                compared_fields=["file", "id", "reason", "elements", "attributes"],
                mutation=probe, markup=dict(zip(delta, sizes)), href_occurrences=audit.links,
                read_elements=sorted(audit.read & audit.elements), ignored_elements=sorted(audit.ignore & audit.elements),
                read_attributes=sorted(READ_ATTR & audit.attrs), ignored_attributes=sorted(SKIP_ATTR & audit.attrs))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("revision", type=revision)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("--pilot-xml", type=Path)
    parser.add_argument("--archives", type=Path)
    parser.add_argument("--normalized", type=Path, help="existing Claude output for newly admitted files")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rev = args.revision
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        base = revision("1edf99b")
        both = list(PINS).index(rev) >= list(PINS).index(base)
        revisions = [rev, base] if both and rev != base else [rev]
        sha = extract(ROOT, folder, revisions, args.archives)[rev]
        data = verify(folder / rev[:7], args.corpus, args.pilot_xml or args.corpus.parent / "pilot/xml",
                      rev, sha, folder / base[:7] if both else None, args.normalized)
        target = RESULTS / f"failclosed-{rev[:7]}.json"
        dump(folder / target.name, data)
        raw = (folder / target.name).read_bytes()
        if args.check:
            if raw != target.read_bytes():
                raise SystemExit("Changed " + target.name)
        else:
            target.write_bytes(raw)
        print(NOTICE, target.name, data["accepted"], "accepted,", data["refused"], "refused")


if __name__ == "__main__":
    main()
