"""Independent XML recount for the 25-Act pilot. Structural checks only, never legal advice."""
import hashlib
import json
import re
from collections import Counter, defaultdict
from xml.etree import ElementTree as ET
from xml.parsers import expat

from verify.census import KINDS
from verify.corpus import inputs, records
from verify.duplicates import inspect
from verify.links import walk
from verify.recount import BLOCKS, REFS

AMEND_GROUPS = {f"schedule.amendments.group{i}" for i in range(1, 4)}
EXCLUDED = (BLOCKS - {"front"}) | AMEND_GROUPS
KINDS_CHECKED = ("intref", "extref", "leg-title", "pageref")
FINDINGS = {"dangling": "dangling_refs", "repealed": "repealed_provision_refs",
            "expired": "expired_provision_refs", "mismatch": "type_mismatch_refs",
            "unverified": "external_unverified_refs"}
SUBTYPES = {"corpus": "unloaded", "none": "nowhere", "web-address": "web", "clash": "clash"}
METRICS = (*KINDS_CHECKED, *FINDINGS, *SUBTYPES.values(), "named", "unresolved",
           "unloaded_repealed", "unloaded_expired", "duplicate_labels", "duplicate_ids")
SITE_METRICS = METRICS[:-2]
SITE_FIELDS = ("live", "front", "front_live", "astra_all")
IDENTIFIER = re.compile(r"\((?:(SR|LI|SL)\s+([0-9]{4})/|([0-9]{4})\s+No\.?\s+)([0-9]+[a-zA-Z]*)\)")
LEGACY_IDENTIFIER = re.compile(IDENTIFIER.pattern.replace("|SL", ""))
HAND_IDS = {"DLM328327", "DLM2998633", "DLM367228", "LMS245981"}


def host(nodes, group=False):
    """Pilot convention includes front matter, inserted words and deleted sites."""
    for node in nodes:
        if node.tag in EXCLUDED and not (group and node.tag.startswith("schedule.amendments")):
            return False
        if node.get("quote", "").strip() not in ("", "0") or node.get("in.amend", "").lower() in ("1", "true", "yes"):
            return False
    return True


def status(value):
    return {"revoked": "repealed", "spent": "expired", "": "live"}.get(value, value)


def work(path):
    return path.stem.split("_en_")[0]


def history_vote(note, pattern=IDENTIFIER):
    words = " ".join("".join(note.itertext()).split())
    names = set()
    for series, year, act, number in pattern.findall(words):
        number = number.lstrip("0") or "0"
        names.add(f"Act {act} No {number}" if act else f"{series} {year}/{number}")
    return next(iter(names)) if len(names) == 1 else None


def scan(corpus, pilot, history_map, numbering=False):
    """Count all ids. Retain typed copies for pilot targets and all ids on pilot files."""
    desired = set()
    for path in pilot:
        for n in ET.parse(path).iter():
            desired.update((n.get("id"), n.get("href")))
    counts, copies, votes = Counter(), defaultdict(list), defaultdict(set)
    examples, hits, refused, roots = {}, Counter(), [], {}
    files = inputs(corpus)
    for path in files:
        root = ET.parse(path).getroot()
        key = work(path)
        roots[key] = root.get("id")
        for n, stack, _, _, deleted, _ in walk(root, {"history-note", "quote.in"}, ids=True):
            if n.tag == "quote.in" and "href" in n.attrib:
                refused.append([key, n.get("id")])
            if n.tag == "history-note":
                vote = history_vote(n, LEGACY_IDENTIFIER)  # pre-35e8ac5 archive replays
                for ref in n.iter("amending-provision"):
                    href = ref.get("href")
                    if href:
                        votes[href].add(vote)
                        hits[href] += 1
                        if href in HAND_IDS:
                            examples.setdefault(href, dict(file=path.relative_to(corpus).as_posix(),
                                note_id=n.get("id"), words=" ".join("".join(n.itertext()).split())[-240:]))
            ident = n.get("id")
            if not ident:
                continue
            counts[ident] += 1
            if ident in desired:
                cls = "non-target"
                if not stack or n.tag in KINDS or (numbering and n.tag == "head6"):
                    cls = "host" if host(stack + [n], n.tag in AMEND_GROUPS) else "non-host"
                copies[ident].append((key, n.tag, cls, status(deleted)))
    links = {k: next(iter(v)) for k, v in votes.items() if len(v) == 1 and None not in v}
    if history_map is not None:
        assert links == history_map
    for href, example in examples.items():
        example.update(count=hits[href], identifier=links.get(href))
    summary = dict(files=len(files), ids=len(counts), occurrences=sum(counts.values()),
                   shared_ids=sum(v > 1 for v in counts.values()), max_copies=max(counts.values()),
                   history_links=len(links), quote_in_href=refused, history_checks=examples)
    return copies, roots, links, hits, summary


def duplicate_groups(root, numbering=False):
    """Derive scopes from source order and parent type, before reading any normalized rows."""
    groups = defaultdict(list)
    counters = Counter()
    containers = {"entry", "form", "variable-def"}
    if numbering:
        containers.update({"preamble", "preamble-block"})
    levels = "head[1-6]" if numbering else "head[1-5]"

    def visit(node, context, scope):
        tag = node.tag
        ident = node.get("id")
        label = node.find("label")
        number = "" if label is None else " ".join("".join(label.itertext()).replace("\ufeff", "").split())
        if tag == "schedule":
            context = "sch" + ("".join(number.split()) or "#" + str(ident))
            scope = ()
        elif tag in ("part", "subpart") and context != "body":
            scope += ("part:" + (ident or tag),)
        elif tag == "def-para":
            counters["definitions"] += 1
            scope += ("def:" + (ident or "#" + str(counters["definitions"])),)
        elif tag in containers:
            counters["containers"] += 1
            scope += (tag + ":" + (ident or str(counters["containers"])),)
        elif tag in ("prov", "subprov", "label-para") and (number or (tag == "prov" and ident)):
            if number:
                scope += (number,)
            groups[context, scope].append(node)
        definition = run = ()
        seen_list = False
        for child in node:
            if re.fullmatch(levels, child.tag):
                scope = tuple(k for k in scope if not (re.match(levels + ":", k) and k[4] >= child.tag[4]))
                name = child.get("id")
                if numbering and not name:
                    counters["containers"] += 1
                    name = "#" + str(counters["containers"])
                scope += (child.tag + ":" + (name or str(counters["containers"])),)
                definition = run = ()
                seen_list = False
            extra = () if child.tag == "def-para" else definition
            if (numbering and child.tag not in {"prov", "subprov", "label-para", "def-para"}
                    and child.find("label-para") is not None):
                before = list(child)[:list(child).index(child.find("label-para"))]
                prefix = (child.text or "") + "".join("".join(c.itertext()) + (c.tail or "") for c in before)
                if seen_list and prefix.replace("\ufeff", "").strip():
                    counters["containers"] += 1
                    run = ("list:" + str(counters["containers"]),)
                extra += run
                seen_list = True
            visit(child, context, scope + extra)
            if numbering and child.tag == "def-para":
                definition = ("def:" + (child.get("id") or "#" + str(counters["definitions"])),)

    visit(root, "body", ())
    return groups


def root_groups(root, labels, numbering):
    grouped = defaultdict(list)
    for (ctx, scope), nodes in duplicate_groups(root, numbering).items():
        for node in nodes:
            included, lang, _ = labels[node]
            if included:
                grouped[ctx, lang if numbering else "", scope].append(node)
    for (ctx, lang, scope), nodes in grouped.items():
        if len(nodes) < 2:
            continue
        if numbering and any(len(grouped.get((ctx, lang, scope[:i]), ())) > 1
                             for i in range(1, len(scope))):
            continue
        yield ctx, scope, nodes


def raw_windows(path, positions):
    """Expat and ElementTree use the same preorder. Keep original start tags, including id-less links."""
    raw = path.read_bytes()
    parser = expat.ParserCreate()
    found = {}
    serial = 0

    def start(tag, attrs):
        nonlocal serial
        serial += 1
        if serial not in positions:
            return
        i = parser.CurrentByteIndex
        j = raw.index(b">", i) + 1
        found[serial] = [b.decode("utf-8", "ignore").replace("\r", " ").replace("\n", " ")
                         for b in (raw[max(i-76, 0):i], raw[i:j], raw[j:j+86])]
    parser.StartElementHandler = start
    parser.Parse(raw, True)
    assert set(found) == positions
    return found


def resolve(source, n, copies, loaded, links):
    href = n.get("href", "")
    if n.tag == "intref":
        targets = [c for c in copies.get(href, ()) if c[0] == source and c[2] == "host"]
        if not targets:
            return ["dangling"]
    else:
        if href.lower().startswith(("http://", "https://")):
            return ["unverified", "web"]
        available = copies.get(href, ())
        targets = [c for c in available if c[2] == "host"]
        if len(targets) > 1:
            return ["unverified", "clash"]
        if not available:
            if not re.fullmatch("(DLM|LMS)[1-9][0-9]*", href):
                return ["dangling"]
            return ["unverified", "nowhere", "named" if href in links else "unresolved"]
        if not targets:
            if any(c[0] in loaded for c in available):
                return ["dangling"]
            targets = available
        if targets[0][0] not in loaded:
            deletion = targets[0][3]
            return ["unverified", "unloaded"] + (["unloaded_" + deletion] if deletion in ("repealed", "expired") else [])
    owner, _, _, deletion = targets[0]
    result = ["mismatch"] if n.tag == "extref" and owner == source else []
    if deletion in ("repealed", "expired"):
        result.append(deletion)
    return result


def measured(report):
    """Claude's published lists, grouped by instrument and original reference index."""
    events = defaultdict(lambda: defaultdict(set))
    for metric, key in FINDINGS.items():
        for row in report[key]:
            group = events[row["instrument_id"]]
            i = row["ref_index"]
            group[metric].add(i)
            if metric == "unverified":
                subtype = SUBTYPES[row["basis"]]
                group[subtype].add(i)
                if subtype == "nowhere":
                    group["named" if row.get("named_instrument") else "unresolved"].add(i)
                elif subtype == "unloaded" and row["holder_element"]["status"] in ("repealed", "expired"):
                    group["unloaded_" + row["holder_element"]["status"]].add(i)
    return events


def cause(stack, block, deleted):
    if block == "embedded":
        return next((n.tag for n in stack if n.tag == "struckoutwords"), block)
    return block or deleted


def count_act(path, loaded, copies, links, report, norm, observed, checks, numbering=False):
    root = ET.parse(path).getroot()
    ident = root.get("id")
    source = work(path)
    serial = {n: i for i, n in enumerate(root.iter(), 1)}
    parents = {n: p for p in root.iter() for n in p}
    raw, tight, reasons = defaultdict(set), defaultdict(set), {}
    refs, labels, seen_ids = [], {}, Counter()
    citation_status = Counter()
    inactive, front, blocked = set(), set(), set()
    by_index = {row["ref_index"]: row for key in FINDINGS.values()
                for row in report[key] if row["instrument_id"] == ident}
    for n, stack, lang, _, deleted, block in walk(root, set(REFS) | {"prov", "subprov", "label-para"}, ids=True):
        if n.get("id"):
            seen_ids[n.get("id")] += 1
        if n.tag in ("prov", "subprov", "label-para"):
            labels[n] = (host(stack + [n]), lang, block or deleted)
        if n.tag not in REFS:
            continue
        i = len(refs)
        refs.append(n)
        if not host(stack + [n]) or n.tag not in KINDS_CHECKED:
            continue
        raw[n.tag].add(i)
        if status(deleted) in ("repealed", "expired"):
            inactive.add(i)
        if any(a.tag == "front" for a in stack):
            front.add(i)
        if block:
            blocked.add(i)
        why = cause(stack, block, deleted if i in inactive else "")
        if why:
            reasons[i] = why
        else:
            tight[n.tag].add(i)
        href = n.get("href")
        if n.tag == "pageref":
            assert not len(n) and not n.text and copies[href] == [(source, "head4", "host", "live")]
            assert any(e.tag == "schedule" and e.findtext("label") == "4" for e in stack)
            assert any(e.tag == "contents" for e in stack)
            cell = parents[n]
            assert cell.tag == "entry" and list(parents[cell]).index(cell) == 2
        if n.tag not in ("intref", "extref"):
            continue
        outcomes = resolve(source, n, copies, loaded, links)
        for metric in outcomes:
            raw[metric].add(i)
            if not why:
                tight[metric].add(i)
        if outcomes:
            row = by_index[i]
            assert (row["target_id"], row["site_status"]) == (href, status(deleted))
            if "unloaded" in outcomes:
                info = row["holder_element"]
                assert (row["holder_work_id"], info["kind"], info["class"], info["status"]) in copies[href]
            if "nowhere" in outcomes:
                checks["nowhere"].add(href)
                if parents[n].find("leg-title") is not None:
                    checks["title_sibling"] += 1
                if "named" in outcomes:
                    assert links[href] == row["named_instrument"]["identifier"]
                    checks["named"][href] = dict(source=source, index=i, name=row["named_instrument"],
                                                 citation=" ".join("".join(parents[n].itertext()).split())[:400])
            if "dangling" in outcomes:
                checks["direction"][href] = list(copies.get(href, []))
            for m in set(outcomes).intersection(FINDINGS):
                citation_status[m + "." + status(deleted)] += 1

    # Check the normalized stream, including index alignment and all source statuses.
    assert len(refs) == len(norm["refs"])
    for i, (n, other) in enumerate(zip(refs, norm["refs"])):
        assert (n.tag, n.get("href", "")) == (other["kind"], other["href"])
        if other["host"] and n.tag in KINDS_CHECKED:
            observed[n.tag].add(i)
            assert (other["site_status"] in ("repealed", "expired")) == (i in inactive)
    for key in (*KINDS_CHECKED, *FINDINGS, *SUBTYPES.values(), "named", "unresolved",
                "unloaded_repealed", "unloaded_expired"):
        if raw[key] != observed[key]:
            raise ValueError((source, key, sorted(raw[key] ^ observed[key])[:10]))

    expected_groups, live_groups = [], []
    excluded = []
    lang_totals = Counter()
    for ctx, scope, nodes in root_groups(root, labels, numbering):
        expected_groups.append((ctx, "/".join(scope), tuple(n.get("id", "") for n in nodes)))
        live = defaultdict(list)
        all_lang = Counter()
        for n in nodes:
            _, lang, skip = labels[n]
            code = "en" if lang in ("en", "en-NZ") else lang
            all_lang[code] += 1
            if not skip:
                live[code].append(n)
        lang_totals.update({"incl_deleted." + k: 1 for k, count in all_lang.items() if count > 1})
        lang_totals.update({"live." + k: 1 for k, part in live.items() if len(part) > 1})
        for language, members in live.items():
            if len(members) > 1:
                live_groups.append(dict(language=language, ctx=ctx, scope=list(scope),
                                        positions=[serial[n] for n in members],
                                        elements=[n.tag for n in members]))
        if max(map(len, live.values()), default=0) < 2:
            why = "parallel languages" if len(all_lang) > 1 else " + ".join(sorted({labels[n][2] for n in nodes if labels[n][2]}))
            excluded.append((nodes, why))
    actual_groups = [(r["ctx"], r["scope"], tuple(r["ids"])) for r in report["duplicate_labels"]
                     if r["instrument_id"] == ident]
    assert Counter(actual_groups) == Counter(expected_groups), source
    metrics = {k: len(raw[k]) for k in METRICS}
    metrics["duplicate_ids"] = sum(count > 1 for count in seen_ids.values())
    assert metrics["duplicate_ids"] == sum(r["instrument_id"] == ident for r in report["duplicate_ids"])
    metrics["duplicate_labels"] = len(expected_groups)
    astra = {k: len(tight[k]) for k in METRICS}
    astra["duplicate_ids"] = metrics["duplicate_ids"]
    astra["duplicate_labels"] = sum(v for k, v in lang_totals.items() if k.startswith("live."))
    diffs, examples = [], {}

    def sample(nodes):
        picked, fallback, seen = [], [], set()
        for n in nodes:
            pos = serial[n]
            ancestor = n
            while not ancestor.get("id") and ancestor in parents:
                ancestor = parents[ancestor]
            entry = dict(element=n.tag, id=n.get("id"), href=n.get("href"), anchor=ancestor.get("id"))
            if n in labels:
                _, language, exclusion = labels[n]
                entry.update(label=n.findtext("label"), language=language, exclusion=exclusion)
            key = n.get("id") or n.get("href") or ancestor.get("id")
            (fallback if key in seen else picked).append((pos, entry))
            seen.add(key)
            if len(picked) == 3:
                break
        selected = (picked + fallback)[:3]
        examples.update(selected)
        return [pos for pos, _ in selected]

    for metric in METRICS:
        if metrics[metric] == astra[metric]:
            continue
        if metric == "duplicate_labels":
            why = Counter(reason for _, reason in excluded)
            positions = sample(n for nodes, _ in excluded for n in nodes)
        else:
            delta = sorted(raw[metric] - tight[metric])
            why = Counter(reasons[i] for i in delta)
            positions = sample(refs[i] for i in delta)
        assert sum(why.values()) == metrics[metric] - astra[metric]
        diffs.append(dict(metric=metric, claude=metrics[metric], astra=astra[metric],
                          diagnosis="definitional difference", reasons=why, examples=positions))
    for pos, lines in raw_windows(path, set(examples)).items():
        examples[pos]["excerpt"] = lines
    claude = {k: len(observed[k]) for k in METRICS}
    claude["duplicate_labels"] = len(actual_groups)
    claude["duplicate_ids"] = sum(r["instrument_id"] == ident for r in report["duplicate_ids"])
    sites = {k: {} for k in SITE_FIELDS}
    for k in SITE_METRICS:
        sites["live"][k] = len(raw[k] - inactive)
        sites["front"][k] = len(raw[k] & front)
        sites["front_live"][k] = len((raw[k] & front) - inactive)
        sites["astra_all"][k] = len(raw[k] - blocked)
        assert tight[k] == raw[k] - blocked - inactive
    return dict(claude=claude, **sites, title=" ".join("".join(root.find("cover/title").itertext()).split()), file=path.name,
                sha256=hashlib.sha256(path.read_bytes()).hexdigest(), root_id=ident,
                reproduced=metrics, astra=astra, site_status=citation_status,
                duplicates_by_language=lang_totals, live_groups=live_groups,
                c4_prov_groups=inspect(root)[0]["prov.within_language"],
                differences=diffs, examples=examples)


def review(corpus, pilot_dir, norm_dir, report, history_map=None, numbering=False):
    pilot = sorted(pilot_dir.glob("*.xml"))
    loaded = {work(path) for path in pilot}
    assert len(loaded) == len(pilot) == 25
    for p in pilot:
        assert (corpus / "xml/act-public" / p.name).read_bytes() == p.read_bytes()
    copies, roots, links, hits, summary = scan(corpus, pilot, history_map, numbering)
    observed = measured(report)
    checks = dict(nowhere=set(), named={}, direction={}, title_sibling=0)
    acts = {}
    for path in pilot:
        ident = roots[work(path)]
        norm = json.loads((norm_dir / (ident + ".json")).read_bytes())
        acts[work(path)] = count_act(path, loaded, copies, links, report, norm, observed[ident], checks, numbering)
    named = {v["name"]["work_id"]: v["name"] for v in checks["named"].values()}
    for row in records(corpus):
        if row["work_id"] in named:
            expected = named.pop(row["work_id"])
            assert (row["title"], row["status"]) == (expected["title"], expected["status"])
    assert not named
    nowhere = checks.pop("nowhere")
    checks.update(nowhere_ids=len(nowhere), history_links_to_nowhere=sum(hits[k] for k in nowhere))
    shared = {k: v for k, v in copies.items() if len(v) > 1 and any(c[0] in loaded for c in v)}
    assert set(shared) == {r["id"] for r in report["shared_ids"]}
    for row in report["shared_ids"]:
        assert sorted((roots[w], tag, cls, status_) for w, tag, cls, status_ in shared[row["id"]]) == sorted(
            (c["instrument"], c["kind"], c["class"], c["status"]) for c in row["copies"])
    checks["shared_pairs"] = Counter(" + ".join(sorted(c[0] for c in v)) for v in shared.values())
    checks["shared_host_counts"] = Counter(str(sum(c[2] == "host" for c in v)) for v in shared.values())
    checks["site_status"] = sum((r["site_status"] for r in acts.values()), Counter())
    totals = {field: {k: sum(r[field][k] for r in acts.values()) for k in METRICS}
              for field in ("claude", "reproduced", "astra")}
    for field in SITE_FIELDS:
        totals[field] = {k: sum(r[field][k] for r in acts.values()) for k in SITE_METRICS}
    for key in KINDS_CHECKED:
        assert totals["reproduced"][key] == report["reference_counts"]["by_kind"][key]["host"]
    for key, field in FINDINGS.items():
        assert totals["reproduced"][key] == report["summary"][field]
    return dict(index=summary, checks=checks, totals=totals, acts=acts)
