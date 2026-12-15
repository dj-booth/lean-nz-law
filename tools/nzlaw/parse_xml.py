"""Parse one PCO LENZ legislation document into normalized JSON.

The walk follows the element names in the PCO guide (LENZ 16, September
2015) and the markup measured on 25 real PCO Acts (docs/PILOT-claude.md).
It does not validate against the DTD.

Host operative provisions are ``prov``, ``subprov``, and ``label-para``
nodes that are not inside amending text, quotations, amendment schedules,
history, compare or reprint notes, editorial notes, examples, footnotes,
old-Act and old-regulation skeletons, a regulation's explanatory note or
promulgation statement, a PCO note, or non-operative matter (a
convention's end matter, a signature block, a provision marked
``skeleton="yes"``, struck-out words; ``NON_OPERATIVE_BLOCKS``). References
inside those blocks are kept on the document with ``host: false`` so they
are not charged to the host instrument. That split is the Canadian
project's main false-positive lesson (reprinted and quoted text).

Reference targets (``targets``) are the structural elements that carry
an ``id``: provisions, subprovisions and paragraphs, Parts, subparts,
schedules, headings ``head1``-``head6``, crossheads, forms, the preamble,
amendment-schedule groups, definitions (``def-para``) and the root. Real
``intref`` elements point at Parts, subparts, schedules, headings, forms
and preambles as well as sections, so a target index of labelled
provisions only reports all of those as dangling (review finding N09).
Every other id-bearing element (a reference, a history note, a defined
term, a table) goes to ``non_targets``: a link to one of those ids is a
finding, not a live reference (AUDIT-2 item 1). A target keeps a ``host``
flag: a provision inside quoted or amending text is a target of nothing
in the host instrument.

A provision's identity is ``(ctx, label path, PCO id)``. ``ctx`` is
``body`` or ``sch`` plus the schedule label. The path is the chain of
labels (``5A``, then ``1``, then ``a``, then ``ii``). An empty label
does not add a path step: this parser does not invent the implicit
subsection ``(1)`` the DTD guide mentions for single-subprovision sections
(PCO marks that case with ``<label denominator="no"/>``).

Each record also carries a numbering ``scope``: the label path plus one
step per enclosing element that restarts numbering (a definition, a
schedule Part, a schedule heading group, a form, a table cell, a formula
variable, a preamble and each of its blocks, a block that opens a new list
with its own lead-in text). The
label-paras that follow a definition as its siblings take its step. The
duplicate-label check compares scopes and language, not paths.

Unknown values of ``deletion-status``, ``quote`` and ``in.amend``, and an
``href`` on an element this parser does not know, raise ``UnknownMarkup``
instead of being guessed (review findings N01, N16, N24).

The parser is fail-closed on vocabulary (AUDIT-3 item 7). A document that
uses an element or attribute name outside ``KNOWN_ELEMENTS`` and
``KNOWN_ATTRIBUTES`` is refused before it is read. Those sets hold every
name in the 25 pilot Acts and the synthetic fixtures, the names the
parser's own tables handle, and the names decided one by one over the whole
corpus (``DECIDED_ELEMENTS``, ``DECIDED_ATTRIBUTES``; AUDIT-5 item 2).
Unseen markup can carry links the parser would drop or text that is not the
host's, so the file is refused rather than guessed at. A refusal lists
every reason the file has, not only the first (``UnknownMarkup.reasons``).

Arbortext link metadata (``atidlm:link``) is a link with no ``href``: the
element stands where an ``intref``, ``extref``, ``leg-title`` or
``amending-provision`` would, and its kind and target are only in its
resource pair (``atidlm:markupType``, ``atidlm:targetXmlId``). Each is read
as a reference of its own kind, ``ref_kind`` ``link-metadata-only``, with
``link_kind`` and ``href`` taken from the pair. A link that does not have
exactly one pair of a known kind with a target refuses the file
(``unclassified-link``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from xml.etree import ElementTree as ET

from nzlaw import SCHEMA_VERSION
from nzlaw.cite import first_act_phrase

XML_LANG = "{http://www.w3.org/XML/1998/namespace}lang"

# Inline elements a citation's sentence runs on through. Text after a
# reference is read up to the end of the first enclosing element that is
# not one of these (a text block, a table cell, a heading).
INLINE_TAGS = {
    "citation", "emphasis", "insertwords", "deletewords",
    "intref", "extref", "leg-title", "term", "def-term",
    # Wraps a citation in an empowering provision's text (21 corpus files).
    "changeable",
}
FOLLOW_LIMIT = 240


class UnknownMarkup(ValueError):
    """The document uses an attribute value or element this parser has not seen.

    ``reason`` is ``unseen-value``, ``unread-href``, ``unseen-markup`` or
    ``unclassified-link``. ``elements`` and ``attributes`` list the unknown
    names (for ``unseen-markup``, every one in the file) and ``ident`` the id
    of the first offending element or, failing that, the nearest id before
    it. ``reasons`` holds every reason the file has, this one first
    (``markup_problems``); the fields above describe the first.
    """

    def __init__(self, message: str, *, reason: str = "unseen-value", elements=(), attributes=(),
                 ident: str | None = None):
        super().__init__(message)
        self.reason = reason
        self.elements = list(elements)
        self.attributes = list(attributes)
        self.ident = ident
        self.reasons: list[UnknownMarkup] = [self]

    def own_record(self) -> dict:
        return {"reason": self.reason, "elements": self.elements, "attributes": self.attributes,
                "id": self.ident, "message": str(self)}

    def record(self) -> dict:
        return {**self.own_record(), "reasons": [problem.own_record() for problem in self.reasons]}


# deletion-status values. repealed, expired and not-in-force occur in the 25
# pilot Acts; revoked and spent are documented for secondary legislation.
DELETION_STATUS = {
    "repealed": "repealed",
    "revoked": "repealed",
    "expired": "expired",
    "spent": "expired",
    "not-in-force": "not-in-force",
}

# quote="1" and quote="2" occur (8,237 and 20 times). Any value except "0"
# marks quoted text. Other values are refused until someone has looked.
QUOTE_VALUES = {"0": False, "1": True, "2": True}
IN_AMEND_VALUES = {"0": False, "no": False, "false": False, "1": True, "yes": True, "true": True}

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
    # Real PCO markup (pilot): compare notes to earlier law, reprint notes,
    # and outlines of earlier Acts kept in <end> (Income Tax Act).
    "cf": "compare-note",
    "reprint.note": "reprint-note",
    "reprint.notes": "reprint-note",
    "cover.reprint-note": "reprint-note",
    "end.reprint-note": "reprint-note",
    "skeletons": "skeleton",
    "skeleton.act": "skeleton",
    # The cover repeats the title and reprint information.
    "cover": "cover",
    # Secondary legislation (AUDIT-5 item 2). An explanatory note "is not
    # part of the regulations"; the promulgation statement (issuing
    # authority, Gazette date, administering office) is publication
    # information; the outline of an old regulation in <skeletons> is the
    # regulation counterpart of skeleton.act; a PCO note is about the release.
    "explnote": "explnote",
    "promulgation": "promulgation",
    "skeleton.reg": "skeleton",
    "pcnote": "pco-note",
    # Words an amendment struck out are not the current text. Of the
    # corpus's 7,725 struckoutwords elements one holds words, and a
    # reference: SR 1999/238 form EA 4 (AUDIT-5 item 3).
    "struckoutwords": "struck-out",
    # Non-operative matter (below): a convention's end matter (its
    # signatures, annexed schedules and protocols, after its articles) and a
    # signature block.
    "conv.end": "convention-end",
    "signature-block": "signature-block",
}

# Non-operative matter (parent decision of 2026-12-15, queue 06 addendum A6
# item 4): text an instrument prints that is not its own operative
# provisions. Four blocks: a convention's end matter (``conv.end``), a
# ``signature-block``, a provision marked ``skeleton="yes"``, and words an
# amendment struck out (``struckoutwords``). They are not host text, like
# the other blocks above, but they are a class of their own: every count
# that splits host from non-host text gives them separately, so what the
# rule moved out of the host stays visible. A block of another kind wins
# over them (``apply_block``), so the class holds exactly the text that
# would be the host's but for this rule: amending text inside a
# convention's end matter stays amending text.
NON_OPERATIVE_BLOCKS = frozenset({"convention-end", "signature-block", "skeletonised", "struck-out"})
# The DTD gives prov, subprov and label-para ``skeleton (yes | no) 'no'``
# (nzcore.dtd, %skeleton.meta.att;). The corpus has 285,381 "no" and 113
# "yes"; 110 of the "yes" are inside other non-host text, and the other 3
# are paragraphs: Care of Children Act 2004 s 139(a) and (b), and Income
# Tax Act 2007 s FE 2(1)(cd). Any other value refuses the file
# (``unseen-value``).
SKELETON_VALUES = {"no": False, "yes": True}
SKELETONISED = "skeletonised"


def non_operative(record: dict) -> bool:
    """True for a provision, reference or id record in non-operative
    matter, and in no other non-host block (``NON_OPERATIVE_BLOCKS``)."""

    return record.get("block") in NON_OPERATIVE_BLOCKS


def resolvable(state: "State") -> bool:
    """True where a host reference may land: host text, and non-operative
    matter. The rule above moves a convention's end matter out of the
    instrument's own provisions and references, not out of its structure.
    Host clauses cite the schedules and annexes kept there (the Takeovers
    Code in SR 2000/210 cites its own schedules, which sit in its conv.end),
    so its elements stay targets and definitions a host reference resolves
    to, as an amendment schedule's groups do. A target in other non-host
    text (quoted or amending text, a note) is not one."""

    return (state.host and state.block == "operative") or state.block in NON_OPERATIVE_BLOCKS

# Elements that carry an href, and what kind of reference each is.
REFERENCE_KINDS = {
    "intref": "internal",
    "extref": "external",
    "leg-title": "act-citation",
    "term": "defined-term",
    "amending-provision": "amending-provision",
    "pageref": "page-reference",
}

# A quoted inline title that carries a link (queue 07 item 0). The corpus has
# one: SR 2016/225, in a form's paragraph, inside inserted words,
# ``<citation><quote.in href="DLM6174502" id="DLM6955623">Te Ture mō Te Reo
# Māori 2016/the Māori Language Act 2016</quote.in></citation>``. Its href
# is the root id of that Act (act_public_2016_17). It is read as a reference
# of kind ``quote.in``, so the link is recorded instead of the file being
# refused. ``quote.in`` stays a non-host block (``NON_HOST_TAGS``), so the
# reference is never the host's own and never a Lean claim. Only ``quote.in``
# and only an attribute named ``href``: any other element with a link
# attribute is still refused (``unread-href``).
QUOTED_LINK_TAGS = frozenset({"quote.in"})
QUOTED_CITATION = "quoted-citation"

LABELLED = {"prov", "subprov", "label-para"}

# The amendment-schedule containers. The groups themselves are the host
# instrument's structure ("Part 2 of Schedule 12" is a group1 element, and
# 19 host intrefs in the pilot point at one); what they hold is amending
# text.
AMEND_GROUPS = frozenset(
    {"schedule.amendments.group1", "schedule.amendments.group2", "schedule.amendments.group3"}
)
AMEND_SCHEDULE_TAGS = frozenset({"schedule.amendments"}) | AMEND_GROUPS

# Element kinds a reference may point at (AUDIT-2 item 1). Measured on the
# 25 pilot Acts, host intrefs hit only prov, part, subpart, schedule, head1,
# form, preamble and group1. The other id-bearing elements (history notes,
# references, defined terms, tables, equations: about 156,000 ids) are not
# targets; indexing them made links to them resolve as live.
STRUCTURAL_TARGETS = LABELLED | AMEND_GROUPS | frozenset(
    {
        "part", "subpart", "schedule",
        "head1", "head2", "head3", "head4", "head5", "head6",
        "crosshead", "form", "preamble", "def-para",
    }
)

# Unlabelled elements that give a reference its site when no labelled
# provision encloses it. 1,023 host intrefs, 881 host extrefs and 267 host
# Act citations in the 25 pilot Acts sit only in these: table cells
# (entry), schedules' empowering provisions, schedule.misc, headings,
# Part-level text, forms and preambles (review N02, AUDIT-1 A6). They are
# host references unless a non-host block encloses them. ``body`` and
# ``schedule`` reset the container: the context then names the site.
SITE_CONTAINERS = frozenset(
    {
        "part", "subpart", "crosshead", "head1", "head2", "head3", "head4", "head5", "head6",
        "form", "preamble", "long-title", "entry", "empowering-prov", "schedule.misc",
        # A regulation's enacting words ("Pursuant to section 5 of the ...
        # Act, ... makes the following regulations"): host text, like an
        # Act's long title and preamble (AUDIT-5 item 2).
        "pursuant",
    }
)
# Parts of an instrument outside its body and schedules; their name is the site.
OUTER_PARTS = frozenset({"cover", "front", "end"})

# head6 occurs 1,461 times in the corpus, not in the pilot. It marks, among
# other things, the "Alternative A" / "Alternative B" texts of a treaty
# article (Civil Aviation Act 2023 Sch 8, Protocol Article XI), whose
# paragraphs are numbered afresh (AUDIT-A2 addendum 5).
HEAD_LEVELS = {"head1": 1, "head2": 2, "head3": 3, "head4": 4, "head5": 5, "head6": 6}
# Scope steps are "<kind>:<id>"; labels never contain a colon.
HEAD_STEP = re.compile(r"head([1-6]):")


def holds_list(block: ET.Element) -> bool:
    """True if the element has label-para children: it holds an (a)/(i) list."""

    return any(local(child.tag) == "label-para" for child in block)


def has_lead_in(block: ET.Element) -> bool:
    """True if words come before the block's first label-para (its lead-in)."""

    if collapse(block.text or ""):
        return True
    for child in block:
        if local(child.tag) == "label-para":
            return False
        if collapse("".join(child.itertext())) or collapse(child.tail or ""):
            return True
    return False


def is_or_line(el: ET.Element) -> bool:
    """True for a ``para`` or ``text`` whose whole text is the word "or"."""

    return local(el.tag) in {"para", "text"} and collapse("".join(el.itertext())).lower() == "or"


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

YEAR_NUMBER = re.compile(r"\((\d{4})\s+No\.?\s+(\d+[A-Za-z]*)\)")
# Instrument identifiers in a history note: "(1986 No 114)", "(SR 2019/7)",
# "(LI 2021/12)", "(SL 2024/195)". The note's structure puts one after its
# amending-leg. SL (secondary legislation) numbers replaced LI numbers in
# 2021; 34 history links in the 25 pilot Acts carry one (AUDIT-4 item 8).
SR_IDENTIFIER = re.compile(r"\((SR|LI|SL)\s+(\d{4})/(\d+[A-Za-z]*)\)")
# Local and private Acts are numbered in series of their own each year:
# "(2001 No 2 (L))", "(1996 No 1 (P))", also written "(1996 No 2(P))". The
# letter stays in the identifier ("Act 1996 No 1 (P)"), so such a note never
# names the public Act 1996 No 1 (queue 06 item 5). YEAR_NUMBER does not
# match these, and the history note's year and number fields stay as they
# were.
LOCAL_PRIVATE_IDENTIFIER = re.compile(r"\((\d{4})\s+No\.?\s+(\d+[A-Za-z]*)\s*\(([LP])\)\)")


def note_identifiers(text: str) -> list[str]:
    """The instrument identifiers a history note's text carries, in order:
    ``Act 1986 No 114``, ``Act 1996 No 1 (P)`` (a private Act), ``Act 2001
    No 2 (L)`` (a local Act), ``SR 2019/7``, ``SL 2024/195``. Leading zeros
    are dropped."""

    found = [f"Act {year} No {number.lstrip('0') or '0'}" for year, number in YEAR_NUMBER.findall(text)]
    found += [f"Act {year} No {number.lstrip('0') or '0'} ({series})"
              for year, number, series in LOCAL_PRIVATE_IDENTIFIER.findall(text)]
    found += [f"{series} {year}/{number.lstrip('0') or '0'}" for series, year, number in SR_IDENTIFIER.findall(text)]
    return list(dict.fromkeys(found))


def local(tag: str) -> str:
    if tag.startswith("{"):
        return tag.split("}", 1)[1]
    return tag


def xml_lang(el: ET.Element) -> str | None:
    return el.get(XML_LANG) or el.get("xml:lang")


def collapse(text: str) -> str:
    # U+FEFF (zero-width no-break space) sits between labels in real
    # citation text: "14(2)", U+FEFF, "(b)". NBSP is whitespace to \s.
    return re.sub(r"\s+", " ", text.replace("\ufeff", "")).strip()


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
    # element that restarts numbering. Only the duplicate-label check uses it.
    scope: tuple[str, ...] = ()
    host: bool = True
    block: str = "operative"
    status: str = "live"
    lang: str = "en-NZ"
    # True while every non-host block around this point is an amendment
    # schedule container (``schedule.amendments`` and its groups). A group
    # element is then a host target although its contents are not.
    group_host: bool = True
    # The innermost unlabelled element that names a reference's site when
    # no labelled provision encloses it (a table cell, a schedule's
    # empowering provision, a Part heading, a form: review N02, AUDIT-1 A6).
    container: str = ""
    container_id: str | None = None
    # Inside a history note: the instrument identifiers the note carries
    # ("Act 2019 No 4"), so its amending-provision link can be checked
    # against the instrument the note names (AUDIT-3 item 5, M13); the
    # hrefs of its leg-title and citation elements, which name an
    # instrument when one is a root id (AUDIT-5 item 5); and the text of
    # each of its amending-leg elements, for the title route, its own
    # category (queue 09 item 6).
    note_identifiers: tuple[str, ...] = ()
    note_cited_hrefs: tuple[str, ...] = ()
    note_amending_legs: tuple[str, ...] = ()
    # Inside a history note. The history block also holds ``amends-note``,
    # whose amending-provision cites the enactment the instrument amends,
    # not the provision that amended it (queue 09 item 3).
    in_history_note: bool = False
    # For the canonical extract (queue 07 item 2, docs/EXTRACT-FORMAT.md):
    # the id of the nearest enclosing element that is the root or a
    # reference target and has an id (a reference's site_id), and the id of
    # the nearest enclosing prov (None if it has none; a note's provision_id).
    site_target: str | None = None
    prov_id: str | None = None


def _flag(el: ET.Element, attr: str, values: dict[str, bool]) -> bool:
    raw = el.get(attr)
    if raw is None:
        return False
    value = raw.strip().lower()
    if value == "":
        return False
    if value not in values:
        raise UnknownMarkup(
            f"<{local(el.tag)} {attr}={raw!r}> (id {el.get('id')!r}): unseen value; "
            "add it to the parser's table after checking what it means",
            elements=[local(el.tag)], attributes=[f"{attr}={raw}"], ident=el.get("id"),
        )
    return values[value]


def apply_block(el: ET.Element, state: State) -> State:
    """The state inside ``el``: host text or not, and which block decides.

    The first non-host block met on the way down decides, with one
    exception: a block of non-operative matter (``NON_OPERATIVE_BLOCKS``)
    gives way to any other non-host block inside it, so that only text that
    would otherwise be the host's is non-operative."""

    tag = local(el.tag)
    host = state.host
    block = state.block
    quoted = _flag(el, "quote", QUOTE_VALUES)
    amended = _flag(el, "in.amend", IN_AMEND_VALUES)
    skeletonised = _flag(el, "skeleton", SKELETON_VALUES)
    # Non-operative matter leaves an amendment-schedule group the host's
    # structure, as it leaves every target there (``resolvable``).
    group_host = state.group_host and not (
        quoted or amended or (tag in NON_HOST_TAGS and tag not in AMEND_SCHEDULE_TAGS
                              and NON_HOST_TAGS[tag] not in NON_OPERATIVE_BLOCKS)
    )
    opened = [name for name in (NON_HOST_TAGS.get(tag), "quote" if quoted else None,
                                "amend" if amended else None, SKELETONISED if skeletonised else None) if name]
    if opened:
        others = [name for name in opened if name not in NON_OPERATIVE_BLOCKS]
        opens = (others or opened)[0]
        if host:
            host = False
            block = opens
        elif block in NON_OPERATIVE_BLOCKS and opens not in NON_OPERATIVE_BLOCKS:
            block = opens
    if host == state.host and block == state.block and group_host == state.group_host:
        return state
    return replace(state, host=host, block=block, group_host=group_host)


def deletion_status_of(el: ET.Element) -> str | None:
    raw = el.get("deletion-status")
    if raw is None:
        return None
    if raw not in DELETION_STATUS:
        raise UnknownMarkup(
            f"<{local(el.tag)} deletion-status={raw!r}> (id {el.get('id')!r}): unseen value",
            elements=[local(el.tag)], attributes=[f"deletion-status={raw}"], ident=el.get("id"),
        )
    return raw


def body_deletion_status(el: ET.Element) -> str | None:
    """The ``deletion-status`` of a ``prov``'s body when that body is one
    unlabelled ``subprov`` (no label, or an empty one) that carries it: the
    deletion of the provision's whole text, marked on its body. Income Tax
    Act 2007 s MB 14 has no status of its own; its one unlabelled subsection
    is ``repealed`` (queue 09 item 1, bug 4; 11 provisions in the corpus).
    None otherwise."""

    body = next((child for child in el if local(child.tag) == "prov.body"), None)
    if body is None:
        return None
    subs = [child for child in body if local(child.tag) == "subprov"]
    if len(subs) != 1 or direct_text(subs[0], "label"):
        return None
    return subs[0].get("deletion-status") or None


def combine_status(inherited: str, raw: str | None) -> tuple[str, str | None]:
    """Return ``(status, raw deletion-status)``.

    A repealed or expired ancestor's status is inherited by its whole
    subtree: everything inside a repealed Part is repealed, whatever its
    own markup says. Otherwise the element's own value decides.
    ``expired`` is kept apart from ``repealed`` (review finding N16).
    """

    if inherited in {"repealed", "expired"}:
        return inherited, raw
    if raw is None:
        return inherited, None
    return DELETION_STATUS[raw], raw


def instrument_status(root: ET.Element) -> tuple[str, str | None, str | None]:
    """Real PCO roots carry ``date.terminated`` ("nulldate" while the Act is
    live). The synthetic fixtures use ``terminated`` and ``stage``."""

    terminated = root.get("terminated") or root.get("date.terminated")
    if terminated in {"nulldate", ""}:
        terminated = None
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


def note_identifiers_in_order(text: str) -> list[str]:
    """The identifiers ``note_identifiers`` reads, in text order with repeats
    kept, as the canonical extract lists them (docs/EXTRACT-FORMAT.md)."""

    hits = [(m.start(), f"Act {m.group(1)} No {m.group(2).lstrip('0') or '0'}") for m in YEAR_NUMBER.finditer(text)]
    hits += [(m.start(), f"Act {m.group(1)} No {m.group(2).lstrip('0') or '0'} ({m.group(3)})")
             for m in LOCAL_PRIVATE_IDENTIFIER.finditer(text)]
    hits += [(m.start(), f"{m.group(1)} {m.group(2)}/{m.group(3).lstrip('0') or '0'}")
             for m in SR_IDENTIFIER.finditer(text)]
    return [value for _, value in sorted(hits)]


def texts_of(el: ET.Element, tag: str) -> list[str]:
    """The collapsed text of every ``tag`` element inside ``el``, in document
    order, repeats kept."""

    return [collapse("".join(node.itertext())) for node in el.iter() if local(node.tag) == tag]


def maori_tags(root: ET.Element, position: dict) -> list[dict]:
    """Every element whose own ``xml:lang`` is ``mi-NZ``, in document order:
    its kind, its id or else its nearest id-bearing ancestor's, and its
    document position (the extract's ``lang`` records)."""

    found = []
    stack = [(root, None)]
    while stack:
        el, above = stack.pop()
        own = el.get("id") or None
        if xml_lang(el) == "mi-NZ":
            found.append({"id": own or above, "kind": readable_name(el.tag), "order": position[el]})
        stack.extend((child, own or above) for child in reversed(list(el)))
    return found


OPERATION_DATE = re.compile(r"\d{1,2} (?:January|February|March|April|May|June|July|August|September|October|"
                            r"November|December) \d{4}")


def history_events(el: ET.Element) -> list[dict]:
    """The events a history note records, in document order (queue 09 item
    1, bug 2). One note can record several, each with its own operation,
    dates, link and amending instrument: "Section 85B was inserted, as from
    17 October 1960, by section 29 Cook Islands Amendment Act 1960 (1960 No
    32) and repealed, as from 1 January 1967, by section 2(2) Cook Islands
    Amendment Act 1966 (1966 No 39)". A new event begins at each
    ``amending-operation`` after the first; the first event also holds the
    text before its operation. Each event has its operation, the text of
    every ``amendment-date`` in it, its first ``amending-provision`` link and
    ``amending-leg``, and its own text (``raw``). Five corpus notes mark
    their date as an operation ("inserted, on <amending-operation>5 December
    1951</amending-operation>"): such an element is read as a date of the
    event, not a new one."""

    def fresh() -> dict:
        return {"amending_operation": None, "amendment_dates": [], "amending_provision_href": None,
                "amending_leg": None}

    events: list[dict] = []
    current, texts, operated = fresh(), [], False

    def visit(node: ET.Element, root: bool = False) -> None:
        nonlocal current, texts, operated
        tag = local(node.tag)
        if tag == "amending-operation" and OPERATION_DATE.fullmatch(collapse("".join(node.itertext()))):
            tag = "amendment-date"
        if not root:
            if tag == "amending-operation":
                if operated:
                    events.append({**current, "raw": collapse("".join(texts))})
                    current, texts = fresh(), []
                operated = True
                current["amending_operation"] = collapse("".join(node.itertext())) or None
            elif tag == "amendment-date":
                current["amendment_dates"].append(collapse("".join(node.itertext())))
            elif tag == "amending-provision" and current["amending_provision_href"] is None:
                current["amending_provision_href"] = node.get("href")
            elif tag == "amending-leg" and current["amending_leg"] is None:
                current["amending_leg"] = collapse("".join(node.itertext())) or None
        if node.text:
            texts.append(node.text)
        for child in node:
            visit(child)
            if child.tail:
                texts.append(child.tail)

    visit(el, root=True)
    events.append({**current, "raw": collapse("".join(texts))})
    return events


def parse_history_note(el: ET.Element) -> dict:
    """A history note's fields: its text, and the first of each element PCO
    marks up in it. A note with more than one ``amending-operation`` or
    ``amendment-date`` also has ``events`` (``history_events``); the others
    are their own single event."""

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
    note = {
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
    events = history_events(el)
    if len(events) > 1 or len(events[0]["amendment_dates"]) > 1:
        note["events"] = events
    return note


def following_text(el: ET.Element, parents: dict) -> str:
    """Up to ``FOLLOW_LIMIT`` characters of text after a reference.

    The text runs on through enclosing inline elements and stops at the end
    of the first block-level ancestor, so it never reaches the next
    paragraph.
    """

    parts: list[str] = []
    size = 0
    node = el
    while size <= FOLLOW_LIMIT:
        if node.tail:
            parts.append(node.tail)
            size += len(node.tail)
        parent = parents.get(node)
        if parent is None:
            break
        siblings = list(parent)
        for sibling in siblings[siblings.index(node) + 1:]:
            if size > FOLLOW_LIMIT:
                break
            text = "".join(sibling.itertext()) + (sibling.tail or "")
            parts.append(text)
            size += len(text)
        if local(parent.tag) not in INLINE_TAGS:
            break
        node = parent
    return collapse("".join(parts))[:FOLLOW_LIMIT]


def cited_act(el: ET.Element, parents: dict) -> dict | None:
    """The "of (the) <Act>" phrase that continues a citation, if any.

    The reference's own words come first ("section 9 of the X Act" inside
    one element), then the words after it ("section 9" then "of the X
    Act"). Recorded as text only: ``nzlaw.faults`` matches it against the
    titles of the loaded instruments, which the parser cannot know.
    """

    own = collapse("".join(el.itertext()))
    phrase = first_act_phrase(own + " " + following_text(el, parents))
    if phrase is None:
        return None
    kind, name, rest = phrase
    return {"kind": kind, "name": name, "rest": rest[:160]}


def citation_titles(el: ET.Element, parents: dict) -> list[str]:
    """The hrefs of the ``leg-title`` elements in the citation around a
    reference, in order, each once ("" for a leg-title with no href).

    Structure, not words: when an extref's id is nowhere in the corpus, a
    single root id here names the instrument it points into (AUDIT-5 item
    5; Astra's ``cited_root``). Empty when no citation encloses the
    reference, when the citation is not a New Zealand one, or when it holds
    a nested citation, as in Astra's rule.
    """

    node = parents.get(el)
    while node is not None and local(node.tag) != "citation":
        node = parents.get(node)
    if node is None or (node.get("jurisdiction") or "nz") != "nz":
        return []
    if any(local(inner.tag) == "citation" for inner in node.iter() if inner is not node):
        return []
    return list(dict.fromkeys(inner.get("href") or "" for inner in node.iter() if local(inner.tag) == "leg-title"))


def note_cited_hrefs(note: ET.Element) -> list[str]:
    """The hrefs of a history note's ``leg-title`` elements and of anything
    inside its citations (a citation's own href too), its
    amending-provision links left out; in order, each once. One that is an
    instrument's root id names the amending instrument of a note with no
    identifier (AUDIT-5 item 5): structure only, never the title text.
    """

    found: list[str] = []
    for node in note.iter():
        name = local(node.tag)
        if name == "leg-title" and node.get("href"):
            found.append(node.get("href"))
        elif name == "citation":
            found.extend(inner.get("href") for inner in node.iter()
                         if inner.get("href") and local(inner.tag) != "amending-provision")
    return list(dict.fromkeys(found))


def site_of(state: State) -> str:
    if not state.path:
        return state.ctx
    return state.ctx + ":" + "/".join(state.path)


def container_site(state: State) -> str:
    """The site of a reference that no labelled provision encloses:
    ``sch1#empowering-prov``, ``sch52#entry``, ``body#part:3``, ``front``."""

    if state.container in OUTER_PARTS:
        return state.container
    if not state.container:
        return state.ctx
    return state.ctx + "#" + state.container


def with_container(el: ET.Element, tag: str, state: State) -> State:
    if tag in {"body", "schedule"}:
        return replace(state, container="", container_id=el.get("id"))
    if tag in OUTER_PARTS:
        return replace(state, container=tag, container_id=el.get("id"))
    if tag not in SITE_CONTAINERS:
        return state
    name = tag
    if tag in {"part", "subpart", "form"}:
        label = direct_text(el, "label")
        if label:
            name = f"{tag}:{label}"
    return replace(state, container=name, container_id=el.get("id"))


def is_quoted_link(el: ET.Element) -> bool:
    """True for a ``quote.in`` that carries an ``href`` (``QUOTED_LINK_TAGS``)."""

    return local(el.tag) in QUOTED_LINK_TAGS and el.get("href") is not None


def _check_href_bearing(el: ET.Element) -> None:
    tag = local(el.tag)
    if tag in REFERENCE_KINDS:
        return
    quoted_link = is_quoted_link(el)
    for name in el.attrib:
        if quoted_link and name == "href":
            continue
        if "href" in local(name).lower():
            raise UnknownMarkup(
                f"<{tag} {local(name)}=...> (id {el.get('id')!r}): an element this parser does not "
                "read carries a link; it would be dropped silently",
                reason="unread-href", elements=[tag], attributes=[local(name)], ident=el.get("id"),
            )


# Every element and attribute name in the 25 pilot Acts, the synthetic
# fixtures and the golden excerpt (130 elements, 52 attributes;
# docs/review/vocab.py). Names only, no text.
PILOT_ELEMENTS = frozenset("""
act admin-office amend amend.in amended-provision amending-instruction amending-leg amending-operation
amending-provision amendment-date amends-affect amends-effective amends-note amends-text assent authority
body brk cf citation colspec commencement contents contents-note conv conv.body conv.end cover
cover.reprint-note crosshead date def-para def-term description editorial-note emphasis empowering-prov
enactment end end.reprint-note entry eqn eqn-line event example extref field figure follow-text form
form.body front graphic graphic.inline head1 head2 head3 head4 head5 heading history history-item
history-note insertwords intref ird-crosshead ird.aids item label label-para label-para.crosshead
leg-history leg-title legtable list long-title ministry notes pageref para part preamble preamble-block
prov prov.body proviso quote quote.in readers-notes reprint-date reprint.amend reprint.index reprint.note
reprint.notes row schedule schedule.amendments schedule.amendments.group1 schedule.amendments.group2
schedule.amendments.group3 schedule.forms schedule.group schedule.misc schedule.provisions sig.para
signature-block skeleton.act skeleton.act.body skeleton.act.cover skeleton.act.front skeletons
struckoutwords subheading subpart subprov subprov.crosshead summary superscript table tbody term
term.list text tgroup thead title title.alt toc variable variable-def
""".split())
PILOT_ATTRIBUTES = frozenset("""
act.no act.type align alt-text border colname colnum cols colsep colwidth date.as.at date.assent
date.first.valid date.terminated deletion-status denominator display document fileref fill fill-length
fontsize frame href id increment indented irdnumbering jurisdiction leading morerows nameend namest
orientation pgwide prov-type quote restart.at rowsep scaletofit schedule.heading.continue skeleton
space-before stage style terminated toc type valign year year.imprint
""".split()) | {XML_LANG}
ATIDLM = "{http://www.arbortext.com/namespace/atidlm}"
ATICT = "{http://www.arbortext.com/namespace/atict}"

# Names decided one by one over the 8,890-file corpus (AUDIT-5 item 2). The
# survey behind each decision is docs/review/vocab_survey.py; the table in
# docs/DESIGN.md is generated from these entries by docs/review/vocab_table.py.
# Each element's rule says how the walk reads it:
#   root      an instrument root: ``act``'s status rules (date.terminated, stage)
#   non-host  a block whose text is not the instrument's (``NON_HOST_TAGS``)
#   host      host text with a rule of its own (a site, a numbering scope)
#   inline    read through, and a citation's following words run on through it
#   inherit   read through like a pilot element with no rule: host or not,
#             live or not, as the element it sits in
#   link      link metadata, read as a ``link-metadata-only`` reference
#   metadata  editor or publication metadata that holds no text
DECIDED_ELEMENTS = {
    "regulation": ("root", "secondary legislation; same status attributes as act"),
    "pursuant": ("host", "enacting words in front; site and numbering scope 'pursuant'"),
    "promulgation": ("non-host", "issuing authority, Gazette date, administering office"),
    "gazette-date": ("inherit", "in promulgation"),
    "issue-authority": ("inherit", "in promulgation; cites the publication Act"),
    "explnote": ("non-host", "'not part of the regulations'"),
    "explnote.group": ("inherit", "in explnote"),
    "explnote.subhead1": ("inherit", "in explnote"),
    "explnote.subhead2": ("inherit", "in explnote"),
    "explnote.crosshead": ("inherit", "in explnote"),
    "explnote.part": ("inherit", "in explnote"),
    "explnote.ris": ("inherit", "in explnote (regulatory impact statement)"),
    "gg": ("inherit", "in cover (non-host)"),
    "made": ("inherit", "in cover (non-host)"),
    "made.at": ("inherit", "in made"),
    "made.present": ("inherit", "in made"),
    "title.former": ("inherit", "in cover (non-host)"),
    "sig.officer": ("inherit", "in signature-block"),
    "sig.separator": ("inherit", "empty, in signature-block"),
    "authorisation": ("inherit", "in form: the form's own words"),
    "proclamation": ("inherit", "closing words in end"),
    "pcnote": ("non-host", "PCO note on the release"),
    "skeleton.reg": ("non-host", "outline of an old regulation, in skeletons"),
    "skeleton.reg.cover": ("inherit", "in skeleton.reg"),
    "skeleton.reg.front": ("inherit", "in skeleton.reg"),
    "skeleton.reg.body": ("inherit", "in skeleton.reg"),
    "skeleton.reg.end": ("inherit", "in skeleton.reg"),
    "conv.front": ("inherit", "front of a convention, like conv.body"),
    "preamble.headlev2": ("inherit", "heading in a preamble block"),
    "preamble.headlev3": ("inherit", "heading in a preamble block"),
    "quoted-heading": ("inherit", "in quote (non-host)"),
    "date.text": ("inherit", "in history-item (non-host)"),
    "changeable": ("inline", "wraps a citation"),
    "subscript": ("inherit", "formatting"),
    "leader": ("inherit", "formatting (dot leader)"),
    "fraction": ("inherit", "formatting"),
    "numerator": ("inherit", "in fraction"),
    "denominator": ("inherit", "in fraction"),
    "graphic-text": ("inherit", "text of a graphic"),
    "external-document": ("metadata", "fileref names a PDF; its text is not in the XML"),
    "info": ("metadata", "editor information, empty"),
    "user": ("metadata", "editor user, empty"),
    ATICT + "info": ("metadata", "editor information, empty"),
    ATICT + "user": ("metadata", "editor user, empty"),
    ATIDLM + "link": ("link", "a link with no href; kind and target from its pair"),
    ATIDLM + "linkcontent": ("link", "the link's visible text"),
    ATIDLM + "resourcepair": ("link", "the link's kind (markupType) and target (targetXmlId)"),
    ATIDLM + "metadata": ("link", "name/value metadata in a pair"),
    ATIDLM + "delete": ("link", "empty link-manager marker"),
    "resourcepair": ("link", "a resource pair outside a link"),
    "metadata": ("link", "name/value metadata in a pair"),
    "delete": ("link", "empty link-manager marker"),
}
# Each attribute's rule:
#   metadata  changes nothing the parser reads
#   checked   metadata only with the value(s) seen; another value refuses the file
#   link      link metadata, read only on a link's pair (atidlm:xmlId on the link)
_INSTRUMENT_METADATA = "instrument metadata, repeated below the root"
_DRAFTING = "drafting-office metadata"
_LINK = "link-manager metadata"
DECIDED_ATTRIBUTES = {
    "series": ("metadata", _INSTRUMENT_METADATA),
    "gazette-only": ("metadata", _INSTRUMENT_METADATA),
    "imperial": ("metadata", _INSTRUMENT_METADATA),
    "sr.type": ("metadata", _INSTRUMENT_METADATA),
    "date.gazetted": ("metadata", _INSTRUMENT_METADATA),
    "date.signed": ("metadata", _INSTRUMENT_METADATA),
    "rule-after": ("metadata", "a rule printed after an explanatory note"),
    "rule-before": ("metadata", "a rule printed before an explanatory note"),
    "auto.number": ("metadata", "label numbered by the editor; an empty label stays empty"),
    "date.instructed": ("metadata", _DRAFTING),
    "instructing.office": ("metadata", _DRAFTING),
    "hard.copy.reprint": ("metadata", _DRAFTING),
    "sonz": ("metadata", _DRAFTING),
    "description": ("metadata", _DRAFTING),
    "footer": ("metadata", "printed page footer"),
    "charoff": ("metadata", "table alignment"),
    "char": ("metadata", "table alignment"),
    "ref": ("metadata", "editor information"),
    "tracking": ("metadata", "editor information"),
    "fullname": ("metadata", "editor user (a name; never printed)"),
    "user": ("metadata", "editor user (an id; never printed)"),
    "color": ("metadata", "editor user"),
    "prospective.consolidation": ("checked", "'F' only: not a prospective consolidation"),
    "prospective.consolidation.based.on": ("checked", "empty only"),
    "prospective.consolidation.base.version": ("checked", "empty only"),
    "amend.level1": ("checked", "struck out at a bill stage; only on an element with no text"),
    ATIDLM + "markupType": ("link", "read: the reference element the link stands for (link_kind)"),
    ATIDLM + "targetXmlId": ("link", "read: the link's target (href)"),
    ATIDLM + "sourceXmlId": ("link", "recorded as link_source"),
    ATIDLM + "xmlId": ("link", "recorded as link_id"),
    **{ATIDLM + name: ("link", _LINK) for name in (
        "key", "branchLabel", "name", "state", "isIncludeOrRef", "seqNum", "targetKey", "targetName",
        "sourceName", "targetLocator", "sourceLocator", "value", "locale", "parentFolderId",
    )},
}
# Values a checked attribute may have. Anything else refuses the file
# (``unseen-value``): prospective.consolidation="T" would mark text that is
# not yet in force, and struck-out text would be read as host text.
CHECKED_VALUES = {
    "prospective.consolidation": {"F"},
    "prospective.consolidation.based.on": {""},
    "prospective.consolidation.base.version": {""},
}
STRUCK_OUT = "amend.level1"

# Names the parser's tables handle although the pilot lacks them (head6,
# footnote), attributes it reads (in.amend, sr.no, bill.no), and the decided
# names above.
KNOWN_ELEMENTS = (
    PILOT_ELEMENTS | set(NON_HOST_TAGS) | set(REFERENCE_KINDS) | LABELLED | AMEND_SCHEDULE_TAGS
    | STRUCTURAL_TARGETS | SITE_CONTAINERS | OUTER_PARTS | set(HEAD_LEVELS) | INLINE_TAGS
    | set(DECIDED_ELEMENTS)
)
KNOWN_ATTRIBUTES = PILOT_ATTRIBUTES | {"in.amend", "sr.no", "bill.no"} | set(DECIDED_ATTRIBUTES)

# Link metadata (AUDIT-5 item 2).
LINK_METADATA_ONLY = "link-metadata-only"
LINK_TAG = ATIDLM + "link"
LINK_CONTENT_TAG = ATIDLM + "linkcontent"
LINK_PAIR_TAGS = frozenset({ATIDLM + "resourcepair", "resourcepair"})
LINK_DATA_TAGS = frozenset({ATIDLM + "metadata", "metadata"})
LINK_DELETE_TAGS = frozenset({ATIDLM + "delete", "delete"})
# What a link may stand for: the reference elements it replaces.
LINK_KINDS = frozenset({"intref", "extref", "leg-title", "amending-provision"})
# Readable prefixes for namespaced names in a refusal.
NAMESPACE_PREFIXES = {
    "http://www.arbortext.com/namespace/atidlm": "atidlm",
    "http://www.arbortext.com/namespace/atict": "atict",
    "http://www.w3.org/XML/1998/namespace": "xml",
}


def readable_name(name: str) -> str:
    """``{uri}local`` -> ``prefix:local`` for the namespaces above."""

    if name.startswith("{"):
        uri, local_name = name[1:].split("}", 1)
        prefix = NAMESPACE_PREFIXES.get(uri)
        return f"{prefix}:{local_name}" if prefix else name
    return name


def check_vocabulary(root: ET.Element) -> None:
    """Refuse a document with element or attribute names outside the known
    vocabulary, naming every unknown one (AUDIT-3 item 7)."""

    problem = vocabulary_problem(root)
    if problem is not None:
        raise problem


def vocabulary_problem(root: ET.Element) -> UnknownMarkup | None:
    """The ``unseen-markup`` refusal for a document, or ``None``."""

    elements: dict[str, int] = {}
    attributes: dict[str, int] = {}
    first_id = None
    last_id = None
    for el in root.iter():
        if el.get("id"):
            last_id = el.get("id")
        bad = False
        if el.tag not in KNOWN_ELEMENTS:
            elements[readable_name(el.tag)] = elements.get(readable_name(el.tag), 0) + 1
            bad = True
        for name in el.attrib:
            if name not in KNOWN_ATTRIBUTES:
                attributes[readable_name(name)] = attributes.get(readable_name(name), 0) + 1
                bad = True
        if bad and first_id is None:
            first_id = el.get("id") or last_id
    if not (elements or attributes):
        return None
    listed = ", ".join([f"<{name}> x{count}" for name, count in sorted(elements.items())]
                       + [f"@{name} x{count}" for name, count in sorted(attributes.items())])
    return UnknownMarkup(
        f"markup outside the checked vocabulary (near id {first_id!r}): {listed}",
        reason="unseen-markup", elements=sorted(elements), attributes=sorted(attributes), ident=first_id,
    )


def _blank(text: str | None) -> bool:
    return not (text or "").strip()


def classify_link(el: ET.Element) -> tuple[str, str, str | None, ET.Element | None]:
    """``(link kind, target id, source id, visible text element)`` of an
    ``atidlm:link`` or of a resource pair outside any link.

    A link classifies when it holds exactly one resource pair and at most one
    ``atidlm:linkcontent``, and nothing else (no text outside them); the pair's
    ``atidlm:markupType`` is a reference element a link may replace
    (``LINK_KINDS``), its ``atidlm:targetXmlId`` is not empty, and it holds
    only empty metadata elements. Anything else raises ``UnknownMarkup``
    (``unclassified-link``): the file is refused rather than a link guessed at.
    """

    if el.tag == LINK_TAG:
        pairs = [child for child in el if child.tag in LINK_PAIR_TAGS]
        contents = [child for child in el if child.tag == LINK_CONTENT_TAG]
        ok = (len(pairs) == 1 and len(contents) <= 1 and len(el) == len(pairs) + len(contents)
              and _blank(el.text) and all(_blank(child.tail) for child in el))
        pair = pairs[0] if pairs else None
        content = contents[0] if contents else None
    else:
        ok, pair, content = True, el, None
    kind = target = None
    if ok:
        kind = pair.get(ATIDLM + "markupType")
        target = pair.get(ATIDLM + "targetXmlId")
        ok = (kind in LINK_KINDS and bool(target) and _blank(pair.text)
              and all(child.tag in LINK_DATA_TAGS and len(child) == 0 and _blank(child.text) and _blank(child.tail)
                      for child in pair))
    if not ok:
        raise UnknownMarkup(
            f"<{readable_name(el.tag)}> (link id {el.get(ATIDLM + 'xmlId')!r}): not one resource pair of a "
            f"known kind with a target (kind {kind!r}, target {target!r}); the link cannot be classified",
            reason="unclassified-link", elements=[readable_name(el.tag)], ident=el.get("id"),
        )
    return kind, target, pair.get(ATIDLM + "sourceXmlId"), content


def _checked_value_problems(el: ET.Element) -> list[UnknownMarkup]:
    """Values of the checked attributes (``CHECKED_VALUES``, ``amend.level1``)
    that nobody has looked at."""

    found = []
    for attr, allowed in CHECKED_VALUES.items():
        raw = el.get(attr)
        if raw is not None and raw not in allowed:
            found.append(UnknownMarkup(
                f"<{readable_name(el.tag)} {attr}={raw!r}> (id {el.get('id')!r}): unseen value",
                elements=[readable_name(el.tag)], attributes=[f"{attr}={raw}"], ident=el.get("id"),
            ))
    if el.get(STRUCK_OUT) is not None and (len(el) or not _blank("".join(el.itertext()))):
        found.append(UnknownMarkup(
            f"<{readable_name(el.tag)} {STRUCK_OUT}={el.get(STRUCK_OUT)!r}> (id {el.get('id')!r}): "
            "struck-out markup on an element that holds text or elements",
            elements=[readable_name(el.tag)], attributes=[f"{STRUCK_OUT}={el.get(STRUCK_OUT)}"],
            ident=el.get("id"),
        ))
    return found


def markup_problems(root: ET.Element, vocabulary: bool = True) -> list[UnknownMarkup]:
    """Every reason to refuse a document, the vocabulary first, then each
    offending element in document order (the order the walk would meet them).

    * ``unseen-markup``: names outside the vocabulary (skipped with
      ``vocabulary=False``);
    * ``unread-href``: a link attribute on an element not read as a reference;
    * ``unseen-value``: a value of ``quote``, ``in.amend``, ``skeleton``,
      ``deletion-status`` or a checked attribute (``CHECKED_VALUES``) that is not in the parser's
      tables, or ``amend.level1`` on an element that holds text;
    * ``unclassified-link``: link metadata that does not classify
      (``classify_link``), a link's visible text or metadata outside a link,
      or a link-manager delete marker that holds text.
    """

    problems: list[UnknownMarkup] = []
    if vocabulary:
        problem = vocabulary_problem(root)
        if problem is not None:
            problems.append(problem)
    # The root is not walked, but its checked attributes count:
    # prospective.consolidation sits on 1,633 corpus roots.
    problems.extend(_checked_value_problems(root))
    stack = [(child, root) for child in reversed(list(root))]
    while stack:
        el, parent = stack.pop()
        found: list[UnknownMarkup] = []
        try:
            _check_href_bearing(el)
        except UnknownMarkup as error:
            found.append(error)
        for attr, values in (("quote", QUOTE_VALUES), ("in.amend", IN_AMEND_VALUES), ("skeleton", SKELETON_VALUES)):
            try:
                _flag(el, attr, values)
            except UnknownMarkup as error:
                found.append(error)
        try:
            deletion_status_of(el)
        except UnknownMarkup as error:
            found.append(error)
        found.extend(_checked_value_problems(el))
        if el.tag == LINK_TAG or (el.tag in LINK_PAIR_TAGS and parent.tag != LINK_TAG):
            try:
                classify_link(el)
            except UnknownMarkup as error:
                found.append(error)
        elif ((el.tag == LINK_CONTENT_TAG and parent.tag != LINK_TAG)
              or (el.tag in LINK_DATA_TAGS and parent.tag not in LINK_PAIR_TAGS)
              or (el.tag in LINK_DELETE_TAGS and (len(el) or not _blank(el.text)))):
            found.append(UnknownMarkup(
                f"<{readable_name(el.tag)}> in <{readable_name(parent.tag)}> (id {el.get('id')!r}): "
                "link metadata out of place, or a delete marker that holds text",
                reason="unclassified-link", elements=[readable_name(el.tag)], ident=el.get("id"),
            ))
        problems.extend(found)
        stack.extend((child, el) for child in reversed(list(el)))
    return problems


def unvetted_ids(root: ET.Element) -> set[str]:
    """Ids of elements below the root that sit in, or are, markup outside the
    vocabulary (the element's own or an ancestor's name or attribute).

    What the parser makes of an element (host or non-host text, its status,
    target or not) depends only on the element and its ancestors. For every
    other id of a refused file that reading is the checked one. The root is
    left out: its name and attributes say what the instrument is (a
    ``regulation``, its gazette dates), not which text is the host's. The
    corpus index uses this (``nzlaw.corpus``); ingest never does.
    """

    found: set[str] = set()
    stack = [(child, False) for child in reversed(list(root))]
    while stack:
        el, outside = stack.pop()
        outside = outside or el.tag not in KNOWN_ELEMENTS or any(name not in KNOWN_ATTRIBUTES for name in el.attrib)
        if outside and el.get("id"):
            found.add(el.get("id"))
        stack.extend((child, outside) for child in reversed(list(el)))
    return found


def parse_instrument(
    raw: str | bytes,
    source_path: str,
    classification: str | None = None,
    api: dict | None = None,
    vocabulary: bool = True,
) -> dict:
    """Normalize one instrument. ``vocabulary=False`` skips the vocabulary
    gate; only the corpus index uses it, and only together with
    ``unvetted_ids``. A refused document raises ``UnknownMarkup`` for its
    first problem, with every problem in ``reasons``."""

    if isinstance(raw, bytes):
        text = raw.decode("utf-8")
    else:
        text = raw
    kind = classify_source(text, classification)
    root = ET.fromstring(text)
    problems = markup_problems(root, vocabulary)
    if problems:
        first = problems[0]
        first.reasons = problems
        raise first
    status, stage, terminated = instrument_status(root)
    title = ""
    for el in root.iter():
        if local(el.tag) == "cover":
            title = direct_text(el, "title")
            break
    if not title:
        title = direct_text(root, "title")

    number = root.get("act.no") or root.get("sr.no") or root.get("bill.no")
    root_lang = xml_lang(root) or "en-NZ"
    state = State(lang=root_lang, site_target=root.get("id") or None)
    # Each element's place in document order (the root is 0). Records carry
    # it as "order", so the canonical extract can number them in document
    # order across the lists they are kept in.
    position = {el: index for index, el in enumerate(root.iter())}
    notes: list[dict] = []
    provisions: list[dict] = []
    non_host_provisions: list[dict] = []
    targets: list[dict] = []
    non_targets: list[dict] = []
    refs: list[dict] = []
    defs: list[str] = []
    tree: list[dict] = []
    def_para_seq = [0]
    scope_seq = [0]
    # Each def-para's scope step, for the label-paras that run on after it.
    def_steps: dict = {}
    # Runs of labelled children that look like parallel texts without
    # xml:lang: (label sequence, children). See walk_children.
    label_runs: list[tuple[tuple[str, ...], list]] = []
    record_of: dict = {}

    def add_target(el: ET.Element, tag: str, st: State, label: str) -> None:
        """Record an id: a reference target if the element is structural."""

        ident = el.get("id")
        if not ident:
            return
        # "host" on a target or non-target says whether a host reference
        # may land on it (``resolvable``): in non-operative matter it may.
        operative = resolvable(st)
        if el.tag.startswith("{"):
            # A namespaced element is named with its prefix (atidlm:link).
            tag = readable_name(el.tag)
        if el is not root and tag not in STRUCTURAL_TARGETS:
            # The status matters for a defined term (a def-term is the target
            # of a defined-term link) and is recorded for every element.
            non_targets.append({"id": ident, "kind": tag, "host": operative, "block": st.block, "status": st.status,
                                "order": position[el]})
            return
        targets.append(
            {
                "id": ident,
                "kind": tag,
                "ctx": st.ctx,
                "path": list(st.path),
                "label": label,
                "status": st.status,
                "deletion_status": el.get("deletion-status"),
                # An amendment-schedule group is the host's own structure
                # unless it sits inside quoted or other non-host text.
                "host": st.group_host if tag in AMEND_GROUPS else operative,
                "block": st.block,
                "lang": st.lang,
                "order": position[el],
            }
        )

    if root.get("id"):
        add_target(root, local(root.tag), state, "")

    def nearest_host(stack: list[dict]) -> dict | None:
        """The provision a history note belongs to: the nearest enclosing
        record in host text or in non-operative matter. A provision in
        non-operative matter keeps its own notes."""

        for entry in reversed(stack):
            if entry["record"] is not None and (entry["host"] or non_operative(entry["record"])):
                return entry["record"]
        return None

    parents: dict = {}

    def parent_map() -> dict:
        # Built on first use: ElementTree elements do not know their parent.
        if not parents:
            for node in root.iter():
                for child in node:
                    parents[child] = node
        return parents

    def ref_site(state: State, stack: list[dict]) -> tuple[bool, str, str | None]:
        """``(host, site, site id)`` of a reference at this point of the walk."""

        node = stack[-1] if stack else None
        if node is not None:
            return state.host and node["host"], node["site"], node["record"]["id"] if node["record"] else None
        # No labelled provision encloses the reference: its site is the
        # innermost container (a table cell, an empowering provision, a
        # heading), and it is host text unless a non-host block encloses
        # it (review N02; before, all of these were dropped as non-host).
        return state.host and state.block == "operative", container_site(state), state.container_id

    def add_link(el: ET.Element, state: State, stack: list[dict]) -> ET.Element | None:
        """Record Arbortext link metadata as a ``link-metadata-only``
        reference; return the link's visible text element, if any."""

        link_kind, target, source, content = classify_link(el)
        host, site, site_id = ref_site(state, stack)
        record = {
            "kind": readable_name(el.tag),
            "ref_kind": LINK_METADATA_ONLY,
            "href": target,
            "ref_id": el.get("id"),
            "document": None,
            "text": "" if content is None else collapse("".join(content.itertext())),
            "cited_act": None,
            "site": site,
            "site_id": site_id,
            "host": host,
            "block": state.block,
            "site_status": state.status,
            # What the link stands for, from its resource pair.
            "link_kind": link_kind,
            "link_source": source,
            "link_id": el.get(ATIDLM + "xmlId"),
            "order": position[el],
            "site_target": state.site_target,
        }
        if link_kind == "amending-provision":
            record["note_identifiers"] = list(state.note_identifiers)
            record["note_cited_hrefs"] = list(state.note_cited_hrefs)
            record["note_amending_legs"] = list(state.note_amending_legs)
            record["in_history_note"] = state.in_history_note
        refs.append(record)
        return content

    def add_ref(el: ET.Element, state: State, stack: list[dict]) -> None:
        host, site, site_id = ref_site(state, stack)
        tag = local(el.tag)
        record = {
            "kind": tag,
            "ref_kind": REFERENCE_KINDS.get(tag) or QUOTED_CITATION,
            "href": el.get("href") or "",
            "ref_id": el.get("id"),
            "document": el.get("document"),
            "text": collapse("".join(el.itertext())),
            # Real extref elements carry only an id; the Act they point
            # into is named, if at all, by the words after the citation.
            "cited_act": cited_act(el, parent_map()) if tag in {"intref", "extref"} else None,
            "site": site,
            "site_id": site_id,
            "host": host,
            "block": state.block,
            "site_status": state.status,
            "order": position[el],
            # The extract's site_id (docs/EXTRACT-FORMAT.md): the nearest
            # enclosing target with an id. "site_id" above is the citing
            # provision or container, as the checks use it.
            "site_target": state.site_target,
        }
        if tag == "amending-provision":
            # The identifiers of the enclosing history note, e.g. "Act 2019
            # No 4": structure, not citation words (AUDIT-3 item 5, M13).
            record["note_identifiers"] = list(state.note_identifiers)
            # The note's leg-title and citation hrefs (AUDIT-5 item 5).
            record["note_cited_hrefs"] = list(state.note_cited_hrefs)
            # The text of each of the note's amending-leg elements: the
            # title route (queue 09 item 6).
            record["note_amending_legs"] = list(state.note_amending_legs)
            # False in an amends-note (queue 09 item 3).
            record["in_history_note"] = state.in_history_note
        elif tag == "extref":
            # The leg-title hrefs of the citation around the extref: if
            # its id is nowhere, a root id here names the instrument it
            # points into (AUDIT-5 item 5, Astra's "cited root").
            titles = citation_titles(el, parent_map())
            if titles:
                record["citation_titles"] = titles
        refs.append(record)

    def walk(el: ET.Element, state: State, tree_parent: list[dict], stack: list[dict]) -> None:
        tag = local(el.tag)
        _check_href_bearing(el)
        state = apply_block(el, state)
        state = with_container(el, tag, state)
        own_deletion = deletion_status_of(el)
        status, _ = combine_status(state.status, own_deletion)
        if status != state.status:
            state = replace(state, status=status)
        lang = xml_lang(el)
        if lang and lang != state.lang:
            state = replace(state, lang=lang)
        ident = el.get("id") or None
        if ident and tag in STRUCTURAL_TARGETS and not el.tag.startswith("{") and ident != state.site_target:
            state = replace(state, site_target=ident)
        if tag == "prov" and ident != state.prov_id:
            state = replace(state, prov_id=ident)
        if el.tag == LINK_TAG or el.tag in LINK_PAIR_TAGS:
            # A link with no href (or a resource pair outside any link): read
            # from its pair. Its visible text can hold inline markup, which
            # is walked like a reference's; the pair holds only metadata.
            content = add_link(el, state, stack)
            # Ids on the link and on what is not walked (the link text
            # element itself, the pair, its metadata) are recorded here, so
            # the extract has a row for every id. The corpus has none.
            walked = set() if content is None else {node for child in content for node in child.iter()}
            for node in el.iter():
                if node.get("id") and node not in walked:
                    add_target(node, readable_name(node.tag), state, "")
            for child in [] if content is None else list(content):
                walk(child, state, tree_parent, stack)
            return
        if tag in REFERENCE_KINDS or is_quoted_link(el):
            if el.get("id"):
                add_target(el, tag, state, "")
            add_ref(el, state, stack)
            # A reference can contain inserted words that hold further
            # references (Income Tax Act s CD 41(5): an intref wraps two
            # more). Those are references too, so the walk goes on.
            for child in list(el):
                walk(child, state, tree_parent, stack)
            return
        if tag == "history-note":
            if el.get("id"):
                add_target(el, tag, state, "")
            note = parse_history_note(el)
            host_rec = nearest_host(stack)
            if host_rec is not None:
                host_rec["history"].append(note)
            # Every history note, wherever it sits, for the extract's note
            # records (a note outside every prov has provision_id None).
            legs = texts_of(el, "amending-leg")
            notes.append({
                "id": el.get("id"),
                "order": position[el],
                "provision_id": state.prov_id,
                "identifiers": note_identifiers_in_order(note["raw"]),
                "titles": legs,
                "dates": texts_of(el, "amendment-date"),
            })
            state = replace(state, note_identifiers=tuple(note_identifiers(note["raw"])),
                            note_cited_hrefs=tuple(note_cited_hrefs(el)), note_amending_legs=tuple(legs),
                            in_history_note=True)
            for child in list(el):
                walk(child, state, tree_parent, stack)
            return
        if tag == "schedule":
            label = direct_text(el, "label")
            if label:
                ctx = "sch" + re.sub(r"\s+", "", label)
            else:
                # An unlabelled schedule gets its own context (review N20).
                ctx = "sch#" + (el.get("id") or str(len(tree_parent)))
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
            if el.get("id"):
                add_target(el, tag, child_state, label)
            walk_children(el, child_state, node["children"], stack)
            return
        if tag == "def-para":
            if resolvable(state):
                for term in defined_terms(el):
                    if term not in defs:
                        defs.append(term)
            def_para_seq[0] += 1
            marker = "def:" + (el.get("id") or f"#{def_para_seq[0]}")
            def_steps[el] = marker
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
        if tag in {"part", "subpart"} and state.ctx != "body":
            # Clause numbering restarts in each Part of a schedule. In the
            # body, section numbers run on across Parts.
            child_state = replace(child_state, scope=child_state.scope + ("part:" + (el.get("id") or tag),))
        if tag in {"variable-def", "entry", "form", "preamble", "preamble-block", "pursuant"}:
            # Formula variables, table cells and forms hold their own (a)/(i)
            # lists. A preamble's recitals are not sections: in 35 corpus
            # files a recital label equals a section label. Each
            # preamble-block numbers afresh: all 8 corpus preambles with two
            # or more labelled blocks restart (parallel English and Māori
            # versions, some without xml:lang, e.g. the Mokomoko Act 2013).
            # A regulation's enacting words (pursuant) number their own
            # (a), (b) list, apart from the regulations they make.
            scope_seq[0] += 1
            child_state = replace(child_state, scope=child_state.scope + (f"{tag}:{el.get('id') or scope_seq[0]}",))
        if tag in LABELLED:
            label = direct_text(el, "label")
            path = state.path + (label,) if label else state.path
            scope = child_state.scope + (label,) if label else child_state.scope
            child_state = replace(child_state, path=path, scope=scope)
            if label or (tag == "prov" and el.get("id")):
                record = {
                    "id": el.get("id") or "",
                    "kind": tag,
                    "ctx": child_state.ctx,
                    "path": list(path),
                    "scope": list(scope),
                    "label": label,
                    "heading": direct_text(el, "heading") or None,
                    "status": child_state.status,
                    "deletion_status": el.get("deletion-status"),
                    "lang": child_state.lang,
                    "host": child_state.host and child_state.block == "operative",
                    "block": child_state.block,
                    "maori_spans": maori_spans(el, child_state.lang),
                    "history": [],
                    "order": position[el],
                }
                if not any(local(child.tag) == "label" for child in el):
                    # No label element at all (the extract's label null), as
                    # against an empty one (""). The corpus has none.
                    record["label_missing"] = True
                if tag == "prov" and not el.get("deletion-status") and child_state.status not in {"repealed",
                                                                                                    "expired"}:
                    # A provision unmarked itself whose one unlabelled
                    # subsection is marked deleted: the chain checks read it
                    # as deleted (queue 09 item 1, bug 4). Not used elsewhere.
                    body_status = body_deletion_status(el)
                    if body_status:
                        record["body_deletion_status"] = body_status
                record_of[el] = record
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
            if el.get("id"):
                add_target(el, tag, child_state, label)
            if not label:
                # An element that carries no number of its own holds its own
                # list: two unnumbered subprovisions introduce two separate
                # (a), (b) lists, not one list that repeats (Astra's request
                # 3 at fcf050a). Its own record keeps the enclosing scope.
                scope_seq[0] += 1
                child_state = replace(
                    child_state, scope=child_state.scope + (f"unnumbered:{el.get('id') or scope_seq[0]}",)
                )
        elif el.get("id"):
            add_target(el, tag, child_state, direct_text(el, "label"))
        walk_children(el, child_state, children_target, stack2)

    def walk_children(el: ET.Element, child_state: State, children_target: list[dict], stack: list[dict]) -> None:
        # Two sibling rules for (a)/(i) lists (AUDIT-3 item 4). All 21 "live"
        # duplicate labels left in the 25 pilot Acts came from them:
        # - a definition's list can run on after its def-para as sibling
        #   label-paras (Income Tax Act 2007 s YA 1, "creditor workout" and
        #   "lines trust"). What follows a def-para takes the definition's
        #   scope, up to the next def-para;
        # - a later block that opens with its own lead-in text starts a new
        #   list ("Policy 3: ... (a)-(d)", then "Policy 5: ... (a), (b)" in
        #   RMA Sch 3B). A block with no lead-in continues the list before
        #   it: Privacy Act 2020 Sch 2 spreads (a)-(o) over 15 para blocks.
        def_step = None
        list_step = None
        lists = 0
        # Parallel texts without xml:lang (AUDIT-A2 section 4): a Māori and
        # an English version numbered alike. Two shapes, at least 2 labels:
        # - one container's labelled children run S and then S again
        #   (Ngāti Awa Claims Settlement Act 2005 preamble, recitals 1-53
        #   twice; Ngati Porou Claims Settlement Act 2012 s 7; Mokomoko Act
        #   2013 ss 1-2);
        # - two containers of one status hold sections with the same run of
        #   labels (Mokomoko Act 2013: ss 3-7 in one Part, ss 3-7 in the
        #   next). Only sections: a repeated (a), (b) list stays a duplicate.
        #   A repealed container beside a live one with the same run is not
        #   two texts, but a number used again after a repeal (Fisheries Act
        #   1996 Part 9A, a repealed subpart 1A and a later live one, each
        #   with ss 186JA-186JI): the container's status is part of the run
        #   (queue 09 item 2, bug 6 of the cross-review of Astra 35b8fd4).
        # The copies are marked after the walk, and the duplicate check
        # reports them as possible parallel text, not as live duplicates.
        labelled = [child for child in el if local(child.tag) in LABELLED and direct_text(child, "label")]
        labels = tuple(direct_text(child, "label") for child in labelled)
        half = len(labels) // 2
        if half >= 2 and len(labels) == 2 * half and labels[:half] == labels[half:]:
            label_runs.append((("halves",) + labels[:half], labelled[:half]))
            label_runs.append((("halves",) + labels[half:], labelled[half:]))
        elif len(labels) >= 2 and all(local(child.tag) == "prov" for child in labelled):
            label_runs.append((("sections", child_state.status) + labels, labelled))
        # Alternatives (cross-review of Astra 9a9b678): a form clause can be
        # given in two versions, with a line that reads only "or" between
        # them, and both carry one number (Public Bodies Leases Act 1969
        # Sch 1 cl 17: "17", "or", "17"). A labelled child whose previous
        # sibling is such a line, and whose sibling before that has the same
        # label, is marked "alternative"; the duplicate check does not count
        # it as a second live copy.
        kids = list(el)
        for position, child in enumerate(kids):
            ctag = local(child.tag)
            if ctag in HEAD_LEVELS:
                # head1..head6 restart numbering for what follows them, up to
                # the next heading of the same or a higher level (pilot rule).
                # head1 and head2 also contain provisions; head3-6 do not.
                level = HEAD_LEVELS[ctag]
                kept = tuple(
                    step for step in child_state.scope
                    if not ((m := HEAD_STEP.match(step)) and int(m.group(1)) >= level)
                )
                ident = child.get("id")
                if not ident:
                    # Two id-less headings must not share a step.
                    scope_seq[0] += 1
                    ident = f"#{scope_seq[0]}"
                child_state = replace(child_state, scope=kept + (f"head{level}:{ident}",))
                def_step, list_step, lists = None, None, 0
            state_for = child_state
            if def_step and ctag != "def-para":
                state_for = replace(state_for, scope=state_for.scope + (def_step,))
            if ctag not in LABELLED and ctag != "def-para" and holds_list(child):
                if lists and has_lead_in(child):
                    scope_seq[0] += 1
                    list_step = f"list:{scope_seq[0]}"
                lists += 1
                if list_step:
                    state_for = replace(state_for, scope=state_for.scope + (list_step,))
            walk(child, state_for, children_target, stack)
            if ctag == "def-para":
                def_step = def_steps.get(child)
            if (
                ctag in LABELLED
                and position >= 2
                and is_or_line(kids[position - 1])
                and local(kids[position - 2].tag) in LABELLED
                and direct_text(kids[position - 2], "label")
                and direct_text(kids[position - 2], "label") == direct_text(child, "label")
                and child in record_of
            ):
                record_of[child]["alternative"] = True

    walk_children(root, state, tree, [])

    # Mark the copies of each label run that occurs at least twice. A copy's
    # parallel_run is its run's number; copies of one label in different
    # runs of the same shape are possible parallel text.
    run_count: dict[tuple, int] = {}
    for signature, _ in label_runs:
        run_count[signature] = run_count.get(signature, 0) + 1
    for run_number, (signature, children) in enumerate(label_runs, 1):
        if run_count[signature] < 2:
            continue
        for child in children:
            record = record_of.get(child)
            if record is not None:
                record["parallel_run"] = run_number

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
        "lang": root_lang,
        # The root's own xml:lang attribute, or None ("lang" is the effective
        # language, en-NZ by default).
        "lang_attr": xml_lang(root),
        "date_as_at": root.get("date.as.at"),
        "api": api_block,
        "defs": defs,
        "provisions": provisions,
        "non_host_provisions": non_host_provisions,
        "targets": targets,
        "non_targets": non_targets,
        "refs": refs,
        "tree": tree,
        # For the canonical extract (queue 07 item 2): every history note,
        # and every element tagged xml:lang="mi-NZ".
        "notes": notes,
        "maori_tags": maori_tags(root, position),
    }
