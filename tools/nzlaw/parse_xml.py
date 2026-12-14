"""Parse one PCO LENZ legislation document into normalized JSON.

The walk follows the element names in the PCO guide (LENZ 16, September
2015). It does not validate against the DTD. Fixtures in this repository
are synthetic documents that use those element names; they are not PCO
output.

Host operative provisions are ``prov``, ``subprov``, and ``label-para``
nodes that are not inside amending text, quotations, amendment schedules,
history or editorial notes, examples, or footnotes. References inside
those blocks are kept on the document with ``host: false`` so they are
not charged to the host instrument. That split is the Canadian project's
main false-positive lesson (reprinted and quoted text).

A provision's identity is ``(ctx, label path, PCO id)``. ``ctx`` is
``body`` or ``sch`` plus the schedule label. The path is the chain of
labels (``5A``, then ``1``, then ``a``, then ``ii``). An empty label
does not add a path step: this parser does not invent the implicit
subsection ``(1)`` the DTD guide mentions for single-subprovision sections.

Each record also carries a numbering ``scope``: the label path plus one
``def:<id>`` step per enclosing ``def-para``. Paragraph labels restart in
every definition, so the duplicate-label check compares scopes, not paths.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from xml.etree import ElementTree as ET

from nzlaw import SCHEMA_VERSION

XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

# Presence of deletion-status means the structure was deleted (DTD 8.7.1),
# except the value not-in-force, which the Act/Reg value table lists
# separately and which is not a repeal.
REPEALED_DELETION = {"repealed", "revoked", "expired", "spent"}

NON_HOST_TAGS = {
    "amend": "amend",
    "amend.in": "amend",
    "quote": "quote",
    "quote.in": "quote",
    "schedule.amendments": "schedule-amendments",
    "schedule.amendments.group1": "schedule-amendments",
    "schedule.amendments.group2": "schedule-amendments",
    "schedule.amendments.group3": "schedule-amendments",
    "history": "history",
    "history-note": "history",
    "editorial-note": "history",
    "amends-note": "history",
    "notes": "history",
    "example": "example",
    "footnote": "footnote",
}

LABELLED = {"prov", "subprov", "label-para"}

TREE_TAGS = LABELLED | {
    "part",
    "subpart",
    "crosshead",
    "para",
    "def-para",
    "schedule",
    "schedule.provisions",
    "schedule.misc",
    "schedule.forms",
    "schedule.amendments",
    "schedule.amendments.group1",
    "schedule.amendments.group2",
    "schedule.amendments.group3",
    "amend",
    "quote",
    "example",
}

SKIP_WALK = {"cover"}
YEAR_NUMBER = re.compile(r"\((\d{4})\s+No\.?\s+(\d+[A-Za-z]*)\)")


def local(tag: str) -> str:
    if tag.startswith("{"):
        return tag.split("}", 1)[1]
    return tag


def xml_lang(el: ET.Element) -> str | None:
    return el.get(XML_LANG) or el.get("xml:lang")


def collapse(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def direct_text(el: ET.Element, tag: str) -> str:
    for child in list(el):
        if local(child.tag) == tag:
            return collapse("".join(child.itertext()))
    return ""


SYNTHETIC_MARKER = re.compile(r"<!--\s*SYNTHETIC\b", re.IGNORECASE)


def classify_source(raw: str, override: str | None) -> str:
    """``synthetic`` only for files that open with a ``<!-- SYNTHETIC`` comment.

    The marker has to be an XML comment. A word in the text (an Act titled
    "Synthetic ...") must not turn real legislation into a fixture.
    """

    if override:
        return override
    if SYNTHETIC_MARKER.search(raw[:2000]):
        return "synthetic"
    return "pco"


@dataclass(frozen=True)
class State:
    ctx: str = "body"
    path: tuple[str, ...] = ()
    # The numbering scope: the label path plus one step per enclosing
    # def-para. Paragraph labels restart inside every definition, so
    # paragraph (a) of two definitions in one section shares a path but
    # not a scope. Only the duplicate-label check uses it.
    scope: tuple[str, ...] = ()
    host: bool = True
    block: str = "operative"
    status: str = "live"
    lang: str = "en-NZ"


def apply_block(el: ET.Element, state: State) -> State:
    tag = local(el.tag)
    host = state.host
    block = state.block
    if tag in NON_HOST_TAGS:
        host = False
        block = NON_HOST_TAGS[tag]
    elif host and (el.get("quote") or "").strip():
        host = False
        block = "quote"
    elif host and (el.get("in.amend") or "").strip().lower() in {"1", "true", "yes"}:
        host = False
        block = "amend"
    if host == state.host and block == state.block:
        return state
    return replace(state, host=host, block=block)


def combine_status(inherited: str, raw: str | None) -> tuple[str, str | None]:
    """Return ``(status, raw deletion-status)``.

    A repealed ancestor stays repealed. ``not-in-force`` is its own status.
    Any other present value is treated as deleted, because the DTD says the
    attribute's presence means the structure was deleted.
    """

    if inherited == "repealed":
        return "repealed", raw
    if raw is None:
        return inherited, None
    if raw == "not-in-force":
        return "not-in-force", raw
    return "repealed", raw


def instrument_status(root: ET.Element) -> tuple[str, str | None, str | None]:
    terminated = root.get("terminated")
    stage = root.get("stage")
    if terminated:
        return "repealed", stage, terminated
    if stage in {"not-in-force", "prospective-consolidation"}:
        return "not-in-force", stage, None
    return "in-force", stage, None


def maori_spans(el: ET.Element, inherited: str) -> list[str]:
    spans: list[str] = []

    def rec(node: ET.Element, lang: str, is_root: bool) -> None:
        lang = xml_lang(node) or lang
        tag = local(node.tag)
        if not is_root and tag in LABELLED:
            return
        if tag != "label" and node.text and lang == "mi-NZ":
            text = node.text.strip()
            if text:
                spans.append(collapse(text))
        for child in list(node):
            rec(child, lang, False)
            if tag != "label" and child.tail and lang == "mi-NZ":
                tail = child.tail.strip()
                if tail:
                    spans.append(collapse(tail))

    rec(el, inherited, True)
    return spans


def defined_terms(el: ET.Element) -> list[str]:
    terms: list[str] = []

    def rec(node: ET.Element, is_root: bool) -> None:
        if not is_root and local(node.tag) == "def-para":
            return
        if local(node.tag) == "def-term":
            text = collapse("".join(node.itertext()))
            if text:
                terms.append(text)
            return
        for child in list(node):
            rec(child, False)

    rec(el, True)
    return terms


def parse_history_note(el: ET.Element) -> dict:
    raw = collapse("".join(el.itertext()))

    def first(tag: str) -> ET.Element | None:
        for node in el.iter():
            if local(node.tag) == tag:
                return node
        return None

    def text_of(tag: str) -> str | None:
        node = first(tag)
        if node is None:
            return None
        value = collapse("".join(node.itertext()))
        return value or None

    provision = first("amending-provision")
    match = YEAR_NUMBER.search(raw)
    return {
        "id": el.get("id"),
        "raw": raw,
        "amended_provision": text_of("amended-provision"),
        "amendment_date": text_of("amendment-date"),
        "amending_operation": text_of("amending-operation"),
        "amending_provision": text_of("amending-provision"),
        "amending_provision_href": None if provision is None else provision.get("href"),
        "amending_leg": text_of("amending-leg"),
        "amending_instruction": text_of("amending-instruction"),
        "year": None if match is None else match.group(1),
        "number": None if match is None else match.group(2),
    }


def site_of(state: State) -> str:
    if not state.path:
        return state.ctx
    return state.ctx + ":" + "/".join(state.path)


def parse_instrument(
    raw: str | bytes,
    source_path: str,
    classification: str | None = None,
    api: dict | None = None,
) -> dict:
    if isinstance(raw, bytes):
        text = raw.decode("utf-8")
    else:
        text = raw
    kind = classify_source(text, classification)
    root = ET.fromstring(text)
    status, stage, terminated = instrument_status(root)
    title = ""
    for el in root.iter():
        if local(el.tag) == "cover":
            title = direct_text(el, "title")
            break
    if not title:
        title = direct_text(root, "title")

    number = root.get("act.no") or root.get("sr.no") or root.get("bill.no")
    state = State(lang=xml_lang(root) or "en-NZ")
    provisions: list[dict] = []
    non_host_provisions: list[dict] = []
    refs: list[dict] = []
    defs: list[str] = []
    tree: list[dict] = []
    def_para_seq = [0]

    def nearest_host(stack: list[dict]) -> dict | None:
        for entry in reversed(stack):
            if entry["host"] and entry["record"] is not None:
                return entry["record"]
        return None

    def add_ref(el: ET.Element, state: State, stack: list[dict]) -> None:
        node = stack[-1] if stack else None
        host = state.host and (node["host"] if node else False)
        refs.append(
            {
                "kind": local(el.tag),
                "href": el.get("href") or "",
                "document": el.get("document"),
                "text": collapse("".join(el.itertext())),
                "site": node["site"] if node else "frontmatter",
                "site_id": node["record"]["id"] if node and node["record"] else None,
                "host": host,
                "block": state.block,
            }
        )

    def walk(el: ET.Element, state: State, tree_parent: list[dict], stack: list[dict]) -> None:
        tag = local(el.tag)
        if tag in SKIP_WALK:
            return
        if tag in {"intref", "extref"}:
            add_ref(el, state, stack)
            return
        state = apply_block(el, state)
        if tag == "history-note":
            note = parse_history_note(el)
            host_rec = nearest_host(stack)
            if host_rec is not None:
                host_rec["history"].append(note)
            for child in list(el):
                walk(child, state, tree_parent, stack)
            return
        if tag == "schedule":
            label = direct_text(el, "label")
            ctx = "sch" + re.sub(r"\s+", "", label) if label else "sch"
            node = {
                "kind": "schedule",
                "id": el.get("id"),
                "label": label or None,
                "heading": direct_text(el, "heading") or None,
                "host": state.host,
                "children": [],
            }
            tree_parent.append(node)
            child_state = replace(state, ctx=ctx, path=(), scope=())
            for child in list(el):
                walk(child, child_state, node["children"], stack)
            return
        if tag == "def-para":
            if state.host and state.block == "operative":
                for term in defined_terms(el):
                    if term not in defs:
                        defs.append(term)
            def_para_seq[0] += 1
            marker = "def:" + (el.get("id") or f"#{def_para_seq[0]}")
            state = replace(state, scope=state.scope + (marker,))
        if tag in TREE_TAGS:
            label = direct_text(el, "label") if tag in LABELLED or tag in {"part", "subpart", "schedule"} else ""
            node = {
                "kind": tag,
                "id": el.get("id"),
                "label": label or None,
                "heading": direct_text(el, "heading") or None,
                "host": state.host and state.block == "operative",
                "children": [],
            }
            tree_parent.append(node)
            children_target = node["children"]
        else:
            children_target = tree_parent
        stack2 = stack
        child_state = state
        if tag in LABELLED:
            label = direct_text(el, "label")
            path = state.path + (label,) if label else state.path
            scope = state.scope + (label,) if label else state.scope
            status, deletion = combine_status(state.status, el.get("deletion-status"))
            lang = xml_lang(el) or state.lang
            child_state = replace(state, path=path, scope=scope, status=status, lang=lang)
            if label:
                record = {
                    "id": el.get("id") or "",
                    "ctx": child_state.ctx,
                    "path": list(path),
                    "scope": list(scope),
                    "label": label,
                    "heading": direct_text(el, "heading") or None,
                    "status": status,
                    "deletion_status": deletion,
                    "lang": lang,
                    "host": child_state.host and child_state.block == "operative",
                    "block": child_state.block,
                    "maori_spans": maori_spans(el, lang),
                    "history": [],
                }
                if record["host"]:
                    provisions.append(record)
                else:
                    non_host_provisions.append(record)
                stack2 = stack + [
                    {
                        "host": record["host"],
                        "site": site_of(child_state),
                        "record": record,
                    }
                ]
        for child in list(el):
            walk(child, child_state, children_target, stack2)

    for child in list(root):
        walk(child, state, tree, [])

    api_block = {
        "work_id": None,
        "version_id": None,
        "legislation_status": None,
        "xml_url": None,
    }
    if api:
        api_block.update(api)

    return {
        "schema_version": SCHEMA_VERSION,
        "classification": kind,
        "source_path": source_path,
        "id": root.get("id") or "",
        "title": title,
        "kind": local(root.tag),
        "year": root.get("year"),
        "number": number,
        "stage": stage,
        "terminated": terminated,
        "status": status,
        "lang": xml_lang(root) or "en-NZ",
        "date_as_at": root.get("date.as.at"),
        "api": api_block,
        "defs": defs,
        "provisions": provisions,
        "non_host_provisions": non_host_provisions,
        "refs": refs,
        "tree": tree,
    }
