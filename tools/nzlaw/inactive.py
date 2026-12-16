"""Classes for references to repealed, expired and revoked targets (backlog B4).

Each reference on the report's repealed and expired provision lists, and
each external reference whose instrument the corpus manifest lists as
repealed, revoked or expired, gets one class:

  a  stale operative text: live text cites the target with no word or
     heading that marks the citation as transitional, saved or historical
  b  deliberate: a transitional, savings or commencement provision, a
     spent amending provision, enacting words, a recital, or a historical
     table (a heading or the words say so); the old law named beside the
     new; or a target the citing instrument itself repealed
  c  the words around the link acknowledge the repeal or cite the earlier
     text ("as it read before", "despite the repeal of", "is repealed")
  d  the citing site is itself repealed, expired or not in force
  e  unclear: the cited label is held by a live provision of the same
     container, so the words may mean that provision and only the link be
     stale

The first rule that fires decides, in the order of ``RULES``. The rules
read the published words around the link and the headings above it; they
are mechanical, and whether a citation is really stale is a reading
question (docs/INACTIVE-REFS.md measures the rules against a hand-checked
sample). Structural checks of published text, not legal advice.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from xml.etree import ElementTree as ET

from nzlaw.cite import clean, fold

CLASSES = {
    "a": "stale operative text",
    "b": "deliberate transitional, savings or commencement provision",
    "c": "words acknowledge the repeal or cite the earlier text",
    "d": "citing site itself repealed, expired or not in force",
    "e": "unclear",
}

# (rule, class, what it means), in the order they are tried.
RULES = (
    ("site-inactive", "d", "the citing site is repealed, expired or not in force"),
    ("amending-words", "b", "the citing sentence is an amendment instruction, or sits under an amending heading"),
    ("acknowledged", "c", "words in the same sentence name the repeal, expiry or revocation, or the earlier text"),
    ("repeal-heading", "c", "the citing provision's heading is about a repeal, expiry or revocation"),
    ("commencement", "b", "the citing provision is headed as a commencement provision, or the citing sentence "
                          "brings a list of provisions into force"),
    ("enacting-words", "b", "the citing words are the enacting words of secondary legislation (the power it was "
                            "made under)"),
    ("recital", "b", "the citing sentence is a recital (\"Whereas ...\")"),
    ("transitional-heading", "b", "a heading above the site is transitional, savings, terminating, background or a "
                                  "historical table"),
    ("transition-words", "b", "the citing sentence turns on this instrument's commencement or a moment before it"),
    ("savings-words", "b", "the citing sentence says something continues to apply or remains in force"),
    ("alternative-act", "b", "the citing sentence or its list also names the target instrument's title with "
                             "another year"),
    ("successor-act", "b", "the citing instrument has the target instrument's title with a later year"),
    ("repealed-here", "b", "the citing instrument itself repealed, revoked or ended the target"),
    ("label-live", "e", "a live provision of the same container holds the cited label"),
    ("no-cue", "a", "live text with none of the above"),
)
RULE_CLASS = {rule: cls for rule, cls, _ in RULES}

INACTIVE_SITES = frozenset({"repealed", "expired", "not-in-force"})

# Words that acknowledge the repeal, expiry or revocation, or the earlier
# text, within the sentence of the link (the link's own words left out).
# Case-sensitive: lower-case "repeal" is the operative word, while
# capitalised "Repeal" is part of a title ("Companies Act Repeal Act 1993",
# "Legislation (Repeals and Amendments) Act 2019").
UNITS = (r"(?i:section|sections|subsection|subsections|clause|clauses|regulation|regulations|rule|rules|part|parts|"
         r"subpart|subparts|schedule|schedules|provision|provisions|act)")
ACK_ALWAYS = (
    r"\brepeal(?:s|ed|ing)?\b",
    r"\b[Aa]s (?:it|they|that \w+|those \w+|these \w+|the \w+|" + UNITS + r" [\w()]+) "
    r"(?:read|stood|was|were|existed|applied)\b",
    r"\b[Aa]s in force\b",
    r"\bwhile (?:it was |they were )?in force\b",
    r"\b[Ff]ormer " + UNITS + r"\b",
    r"\bcorresponding (?:provision|provisions|section|sections|enactment|enactments)\b",
    r"\b(?:previous|former|earlier) enactments?\b|\bpredecessor\b",
    r"\b(?:was|were|is|are|been|being) replaced\b|\breplaces the\b",
    # te reo Māori: whakakore (repeal, revoke), whakakapi (replace)
    r"\bwhakakore(?:ngia|nga|tia)?\b",
    r"\bwhakakapi(?:a|hia|nga)?\b",
)
ACK_BY_STATUS = {
    "expired": (r"\bexpir(?:y|ed|ation|es)\b",),
    "revoked": (r"\brevo(?:ked|cation)\b",),
}
ACK_GUARDED = (
    r"\b(?:[Dd]espite|[Nn]otwithstanding)\s+(?:the|its|their)\s+(?:revocation|expiry|expiration)\b",
    r"\b(?:before|on)\s+(?:its|their)\s+(?:revocation|expiry|expiration)\b",
    r"\b(?:had|has|have) not (?:been revoked|expired)\b",
)
REPEAL_HEADING = re.compile(r"^(?:repeals?|revocations?|expiry|expiration)\b|\b(?:repeal|repeals|revocation|expiry|"
                            r"expiration) of\b|\beffect of repeals?\b|\b(?:repealed|revoked|expired)\b",
                            re.IGNORECASE)
# An amendment instruction, in its own words ("Repeal section 25A.",
# "After section 29, insert:", "In regulation 15(2), replace ...") or by
# the headings of an amending instrument ("Section 25A repealed (...)",
# "Regulation 15 amended (...)", "New sections 29A to 29D inserted", Part
# "Amendments to Income Tax Act 2007").
INSTRUCTION_START = re.compile(r"^(?:Repeal|Revoke|Omit|Insert|Replace|Substitute)\b")
INSTRUCTION_WORDS = re.compile(
    r",\s*(?:insert|replace|omit|substitute|repeal|revoke)\b|\b(?:is|are) (?:consequentially |further )?amended\b|"
    # the editorial note that replaces a spent amendment: "This paragraph
    # amended s 19(1)(b)(i) of the principal Act."
    r"\b(?:amended|substituted|inserted|added|repealed|revoked) (?:the )?(?:s|ss|section|sections|reg|regs|"
    r"regulation|regulations|r|rr|rule|rules|cl|cls|clause|clauses|Part|Parts|Schedule|Schedules|paragraph|"
    r"definition)\b|"
    # the editorial note that stands for a spent amending provision in a
    # reprint: "Amendment(s) incorporated in the Act(s)."
    r"\bAmendment\(s\) incorporated in the\b|"
    # a one-off act done on enactment: "is hereby declared", "are hereby validated"
    r"\bhereby\b")
HEADING_UNITS = (r"(?:section|sections|regulation|regulations|rule|rules|clause|clauses|part|parts|subpart|subparts|"
                 r"schedule|schedules|form|forms|item|items|heading|headings|cross-heading|cross-headings|definition|"
                 r"definitions|subsection|subsections|principal)")
AMENDING_HEADING = re.compile(
    r"^" + HEADING_UNITS + r"\b[^()]*?\b(?:amended|replaced|inserted|substituted|added|omitted|repealed|revoked)"
    r"(?:\s*\(|\s*$)|^new " + HEADING_UNITS + r"\b", re.IGNORECASE)
# "Amendments to ...", "Consequential amendments", "Minor amendments to ..."
AMENDMENTS_CONTAINER = re.compile(r"^(?:[a-z]+ )?amendments?\b", re.IGNORECASE)
# The enacting words of secondary legislation ("Pursuant to section 44 of
# the ... Act", "These regulations are made under section 27(1)") record
# the power the instrument was made under.
ENACTING = re.compile(r"^(?:pursuant to|these [\w ()]+ (?:are|is) made under|this [\w ()]+ is made under)\b",
                      re.IGNORECASE)
# "Commencement", "Short Title and commencement", "Short Title,
# commencement, etc", "Commencement of Legislation Act 2019",
# "Commencement of provisions" -- not "Commencement of liquidation". Every
# citation in a provision so headed is part of the commencement.
COMMENCEMENT_HEADING = re.compile(
    r"^(?:(?:short )?title,? (?:and )?)?commencement(?:,? etc\.?)?$|"
    r"^commencement of .*\b(?:act|acts|regulations|rules|order|notice|bylaws|provisions?|sections?|parts?)\b"
    r"(?: \(no \d+\))?(?: \d{4})?$", re.IGNORECASE)
INTO_FORCE = re.compile(r"\b(?:comes?|came|shall come|come) into (?:force|operation)\b", re.IGNORECASE)
# A recital: "And whereas section 19(1) of the Forests Act 1949 prohibits ...".
RECITAL = re.compile(r"\b[Ww]hereas\b")
# Words that pin the sentence to this instrument's commencement or a moment
# before it: "immediately before the commencement of this Act", "existing
# at the commencement of this section", "immediately before 8 August 1990".
TRANSITION_WORDS = re.compile(
    r"\bcommencement of (?:this|these)\b|"
    r"\bimmediately before (?:the (?:commencement|date|day|repeal|revocation|expiry)\b|that (?:date|day)\b|"
    r"\d{1,2} [A-Z][a-z]+ \d{4})", re.IGNORECASE)
# The words a list of provisions is made of ("Sections 5, 6, and 7,
# subparts 1 to 3 of Part 6, and Schedule 2"), so that "come into force"
# is said of the list the link is in.
LIST_WORDS = frozenset({"and", "or", "of", "to", "this", "the", "act", "section", "sections", "subsection",
                        "subsections", "part", "parts", "subpart", "subparts", "schedule", "schedules", "clause",
                        "clauses", "shall", "will"})
TRANSITIONAL_HEADING = re.compile(
    r"\btransitional\b(?!\s+residents?\b)|\btransition\b|\bsavings?\b|\bterminating provisions?\b|\bvalidation\b|"
    r"\bapplication of amendments?\b|\bcomparative tables?\b|\bidentified changes\b|\bderivation tables?\b|"
    r"\bdestination tables?\b|\btables? of amendments\b|\bdisestablish\w*\b|\bhistorical\b|\bbackground\b|"
    r"\bfor transitional purposes\b", re.IGNORECASE)
SAVINGS_WORDS = re.compile(
    r"\bcontinue[sd]? (?:to apply|to have effect|to be in force|in force)\b|\bremains? in force\b|"
    r"\b(?:is|are) continued\b|\bas preserved\b", re.IGNORECASE)
# Another version of the target instrument named in the same sentence
# ("registered under the Incorporated Societies Act 1908 or the
# Incorporated Societies Act 2022"), or a citing instrument that is a later
# version of the target (the Arms Act 2026 citing the Arms Act 1983): the
# old law is cited beside, or by, the new on purpose. Only the same title
# with another year counts; a list of other Acts may hold a stale entry.
TITLE = r"[A-Z][\w'’()\-]*(?: [\w'’()\-]+)*? (?:Act|Regulations|Rules|Order|Notice)(?: \(No \d+\))? \d{4}"
YEAR = re.compile(r"\s*(?:\(No \d+\)\s*)?(\d{4})$")
SENTENCE_END = re.compile(r"[.;:](?:\s|$)")
BEFORE_CHARS = 150
AFTER_CHARS = 200
EXCERPT_BEFORE = 90
EXCERPT_AFTER = 110

BLOCK_TAGS = frozenset({"text", "heading", "head1", "head2", "head3", "head4", "empowering-prov", "entry", "title",
                        "crosshead", "para"})
STRUCTURE_TAGS = frozenset({"prov", "part", "subpart", "schedule", "form", "head1", "head2", "head3", "head4"})
CONTAINER_TAGS = frozenset({"part", "subpart", "schedule"})
FLAT_HEADINGS = frozenset({"crosshead", "head1", "head2", "head3", "head4"})
PROVISION_KINDS = frozenset({"prov"})


def local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def squash(text: str) -> str:
    return clean(text or "")


@dataclass
class Context:
    """The words around one link and the headings above it."""

    before: str = ""
    link: str = ""
    after: str = ""
    headings: list = field(default_factory=list)  # (kind, label, heading), innermost first
    site: str = ""  # the report's site string, e.g. "body:5/1" or "body#pursuant"
    ancestors: frozenset = frozenset()  # the element names above the link
    # The words of the list the link's paragraph is in ("(e) ... under
    # section 554 of the Local Government Act 1974; or (f) ... under the
    # Local Government Act 2002"), or "" if the link is in no lettered
    # paragraph.
    list_text: str = ""

    @property
    def before_sentence(self) -> str:
        ends = list(SENTENCE_END.finditer(self.before + " "))
        return self.before[ends[-1].end():] if ends else self.before

    @property
    def after_sentence(self) -> str:
        end = SENTENCE_END.search(self.after)
        return self.after[:end.start()] if end else self.after

    @property
    def window(self) -> str:
        """The words either side of the link in its sentence, the link's own
        words replaced by a mark."""
        return self.before_sentence[-BEFORE_CHARS:] + " «» " + self.after_sentence[:AFTER_CHARS]

    @property
    def sentence(self) -> str:
        return self.before_sentence + " " + self.link + " " + self.after_sentence

    @property
    def excerpt(self) -> str:
        before = self.before[-EXCERPT_BEFORE:]
        after = self.after[:EXCERPT_AFTER]
        return ("…" if len(self.before) > EXCERPT_BEFORE else "") + before + " «" + self.link + "» " + after + \
            ("…" if len(self.after) > EXCERPT_AFTER else "")

    @property
    def provision_heading(self) -> str:
        return next((heading for kind, _, heading in self.headings if kind == "prov"), "")


def _label_heading(el: ET.Element) -> tuple[str, str]:
    label = el.find("label")
    heading = el.find("heading")
    return (squash("".join(label.itertext())) if label is not None else "",
            squash("".join(heading.itertext())) if heading is not None else "")


def context_of(link: ET.Element, parents: dict) -> Context:
    """The sentence around ``link`` and the headings above it."""

    block = parents.get(link)
    while block is not None and local(block.tag) not in BLOCK_TAGS:
        block = parents.get(block)
    if block is None:
        block = parents.get(link, link)
    before: list[str] = []
    after: list[str] = []
    side = [before]

    def walk(node: ET.Element) -> None:
        if node is link:
            side[0] = after
            after.append(node.tail or "")
            return
        side[0].append(node.text or "")
        for child in node:
            walk(child)
        if node is not block:
            side[0].append(node.tail or "")

    walk(block)
    if side[0] is not after:  # the link is not inside its block (cannot happen for a parent)
        before, after = [], []
    headings: list[tuple[str, str, str]] = []
    ancestors: set[str] = set()
    list_text = ""
    node = parents.get(link)
    while node is not None and local(node.tag) != "label-para":
        node = parents.get(node)
    if node is not None and parents.get(node) is not None:
        list_text = squash("".join(parents[node].itertext()))
    node = link
    while node is not None:
        ancestors.add(local(node.tag))
        parent = parents.get(node)
        tag = local(node.tag)
        if tag in STRUCTURE_TAGS and node is not link:
            if tag in FLAT_HEADINGS:
                headings.append((tag, "", squash("".join(node.itertext()))))
            else:
                headings.append((tag, *_label_heading(node)))
        if parent is not None and tag not in CONTAINER_TAGS:
            # A crosshead or schedule heading governs the provisions after
            # it in its container, never a Part or schedule that follows.
            siblings = list(parent)
            for sibling in reversed(siblings[:siblings.index(node)]):
                if local(sibling.tag) in FLAT_HEADINGS:
                    headings.append((local(sibling.tag), "", squash("".join(sibling.itertext()))))
                    break
        node = parent
    return Context(squash("".join(before)), squash("".join(link.itertext())), squash("".join(after)), headings,
                   ancestors=frozenset(ancestors - {local(link.tag)}), list_text=list_text)


def amending(context: Context) -> str | None:
    """The words or heading that make the link's sentence an amendment
    instruction, if any."""

    start = context.before_sentence.strip() or context.window.strip()
    if INSTRUCTION_START.search(start):
        return INSTRUCTION_START.search(start).group(0)
    found = INSTRUCTION_WORDS.search(context.sentence)
    if found:
        return found.group(0)
    for kind, label, heading in context.headings:
        if (kind in {"prov"} | CONTAINER_TAGS and AMENDING_HEADING.search(heading)) or (
                kind in CONTAINER_TAGS | FLAT_HEADINGS and AMENDMENTS_CONTAINER.search(heading)):
            return f"{kind} {label}: {heading}".replace("  ", " ")
    return None


def is_list(text: str) -> bool:
    """True if ``text`` holds only provision labels and list words."""

    for word in re.findall(r"[A-Za-z]+", text):
        if word.lower() not in LIST_WORDS and not (word.isupper() and len(word) <= 3):
            return False
    return True


def acknowledgement(context: Context, target_status: str) -> str | None:
    """The words in the link's sentence that acknowledge the repeal, if any."""

    patterns = ACK_ALWAYS + ACK_BY_STATUS.get(target_status, ()) + ACK_GUARDED
    window = context.window
    for pattern in patterns:
        found = re.search(pattern, window)
        if found:
            return found.group(0)
    return None


# Titles a series of different Acts share, one a year, which are not
# versions of one another: amendment Acts, the annual Maori Purposes, Local
# Legislation and Reserves and Other Lands Disposal Acts, and the like.
RECURRING_TITLE = re.compile(r"\bamendment\b|^maori purposes act$|^local legislation act$|^reserves and other lands "
                             r"disposal|^finance act$|^appropriation|^imprest supply|^statutes")


def same_title_other_year(title: str, target_title: str) -> bool:
    """True if ``title`` is ``target_title`` with another year ("Road User
    Charges Act 2012" and "Road User Charges Act 1977"). A longer match
    counts only if the words before the title end in "the" or "of"
    ("section 9 of the Fisheries Act 1996"): "Maritime Crimes Act 1999" is
    not a version of the Crimes Act 1961. Titles of a yearly series
    (``RECURRING_TITLE``) never count."""

    mine, theirs = YEAR.search(title), YEAR.search(target_title)
    if not mine or not theirs or mine.group(1) == theirs.group(1):
        return False
    base, named = fold(YEAR.sub("", target_title)), fold(YEAR.sub("", re.sub(r"^(?:[Tt]he )", "", title)))
    if RECURRING_TITLE.search(base):
        return False
    return named == base or (named.endswith(" " + base) and
                             re.search(r"(?:^|\s)(?:the|of)\s$", named[:-len(base)]) is not None)


def alternative_version(text: str, target_title: str | None) -> str | None:
    """A title in ``text`` that is the target instrument's title with
    another year (the new Act named beside the old); None if none."""

    if not target_title:
        return None
    for found in re.finditer(TITLE, text):
        if same_title_other_year(found.group(0), target_title):
            return found.group(0)
    return None


def classify(context: Context, site_status: str, target_status: str, label_live: bool,
             target_title: str | None = None, citing_title: str | None = None,
             repealed_here: bool = False) -> tuple[str, str, str]:
    """(class, rule, cue): the first rule of ``RULES`` that fires, and the
    words or heading that made it fire. ``target_title`` is the title of the
    target instrument (named through the manifest, or the instrument that
    holds a target provision), if known; ``citing_title`` the citing
    instrument's; ``repealed_here`` says the citing instrument itself
    repealed, revoked or ended the target."""

    if site_status in INACTIVE_SITES:
        return "d", "site-inactive", site_status
    cue = amending(context)
    if cue:
        return "b", "amending-words", cue
    cue = acknowledgement(context, target_status)
    if cue:
        return "c", "acknowledged", cue
    for kind, label, heading in context.headings:
        if REPEAL_HEADING.search(heading):
            return "c", "repeal-heading", f"{kind} {label}: {heading}".replace("  ", " ")
    if COMMENCEMENT_HEADING.search(context.provision_heading):
        return "b", "commencement", "prov heading: " + context.provision_heading
    into_force = INTO_FORCE.search(context.after_sentence)
    if into_force and is_list(context.before_sentence) and is_list(context.after_sentence[:into_force.start()]):
        return "b", "commencement", into_force.group(0)
    if context.site.endswith("#pursuant") or "pursuant" in context.ancestors or \
            ENACTING.search(context.before_sentence.strip()):
        return "b", "enacting-words", context.before_sentence.strip()[:60] or "pursuant"
    found = RECITAL.search(context.sentence)
    if found:
        return "b", "recital", found.group(0)
    for kind, label, heading in context.headings:
        found = TRANSITIONAL_HEADING.search(heading)
        if found:
            return "b", "transitional-heading", f"{kind} {label}: {heading}".replace("  ", " ")
    found = TRANSITION_WORDS.search(context.sentence)
    if found:
        return "b", "transition-words", found.group(0)
    found = SAVINGS_WORDS.search(context.sentence)
    if found:
        return "b", "savings-words", found.group(0)
    other = alternative_version(context.window, target_title) or alternative_version(context.list_text, target_title)
    if other:
        return "b", "alternative-act", other
    if target_title and citing_title and same_title_other_year(citing_title, target_title) and \
            YEAR.search(citing_title).group(1) > YEAR.search(target_title).group(1):
        return "b", "successor-act", citing_title
    if repealed_here:
        return "b", "repealed-here", "the citing instrument repealed the target"
    if label_live:
        return "e", "label-live", "live provision with the same label"
    return "a", "no-cue", ""


# Whole instruments an instrument repeals or revokes: "The Orakei Act 1991
# (1991 No 122) is repealed.", a provision headed "Orakei Act 1991 repealed"
# or "Repeal of ...", and the titles in a provision or schedule headed
# "Repeals", "Revocations", "Enactments repealed" and the like.
REPEAL_STATEMENT = re.compile(r"(?:^|[.:;]\s+)(?:The |the )?(" + TITLE + r")(?: \([^)]*\))? (?:is|are) "
                              r"(?:hereby )?(?:repealed|revoked)\b")
TITLE_REPEALED_HEADING = re.compile(r"^(?:The )?(" + TITLE + r")(?: \([^)]*\))? (?:repealed|revoked)$|"
                                    r"^(?:Repeal|Revocation)s? of (?:the )?(" + TITLE + r")")
REPEALS_HEADING = re.compile(r"^(?:repeals?|revocations?|repeals? and revocations?|(?:enactments?|acts?|regulations?|"
                             r"orders?|rules?|instruments?|legislation|notices?) (?:repealed|revoked))$", re.IGNORECASE)


def repealed_titles(root: ET.Element) -> set[str]:
    """The folded titles of the instruments ``root`` repeals or revokes as
    a whole, by its own words (``REPEAL_STATEMENT``, ``TITLE_REPEALED_HEADING``,
    ``REPEALS_HEADING``)."""

    titles: set[str] = set()

    def add(title: str) -> None:
        titles.add(fold(re.sub(r"^(?:The|the) ", "", title)))

    for el in root.iter():
        tag = local(el.tag)
        if tag in BLOCK_TAGS - {"heading"}:
            for found in REPEAL_STATEMENT.finditer(squash("".join(el.itertext()))):
                add(found.group(1))
        elif tag in {"prov", "schedule"}:
            heading = el.find("heading")
            text = squash("".join(heading.itertext())) if heading is not None else ""
            found = TITLE_REPEALED_HEADING.search(text)
            if found:
                add(found.group(1) or found.group(2))
            if REPEALS_HEADING.search(text):
                for found in re.finditer(TITLE, squash("".join(el.itertext()))):
                    add(found.group(0))
    return titles


def names_title(titles: set[str], title: str) -> bool:
    """True if ``titles`` holds ``title``, alone or at the end of a longer
    match that does not make it part of something else: "Enactments
    repealed War Pensions Act 1954" names the Act, "Section 5 of the War
    Pensions Act 1954" (a repeal of one section) does not."""

    wanted = fold(re.sub(r"^(?:The|the) ", "", title))
    for found in titles:
        if found == wanted:
            return True
        if found.endswith(" " + wanted) and not re.search(r"\bof(?: the)? $", found[:-len(wanted)]):
            return True
    return False


class LabelIndex:
    """The provisions of one instrument by id, and which (context, parent
    path, label) places a live provision holds, from its normalized JSON.
    Only the instrument's own operative provisions (``provisions``) hold a
    place: the outline of an earlier Act kept in a ``skeleton`` block, which
    ``targets`` also lists, is not a live provision."""

    def __init__(self, instrument: dict):
        self.title: str = instrument.get("title") or ""
        self.by_id: dict[str, dict] = {}
        self.live: set[tuple] = set()
        for record in instrument.get("provisions", []) + instrument.get("targets", []):
            ident = record.get("id")
            if ident and ident not in self.by_id:
                self.by_id[ident] = record
        for record in instrument.get("provisions", []):
            if record.get("kind") in PROVISION_KINDS and record.get("label") and record.get("host", True) and \
                    record.get("status") in {"live", "not-in-force"}:
                self.live.add(self.place(record))

    def ended_by(self, ident: str) -> str | None:
        """The title of the instrument whose amendment repealed, revoked or
        ended the record (its last such history entry), "" if the instrument
        did it itself ("by section 38(1)"), None if no entry says."""

        record = self.by_id.get(ident) or {}
        for entry in reversed(record.get("history") or []):
            if entry.get("amending_operation") in {"repealed", "revoked", "expired"}:
                return entry.get("amending_leg") or ""
        return None

    @staticmethod
    def place(record: dict) -> tuple:
        return (record.get("kind"), record.get("ctx"), tuple((record.get("path") or [])[:-1]), record.get("label"))

    def repealed_by(self, ident: str, citing_title: str, internal: bool) -> bool:
        """True if the citing instrument itself repealed, revoked or ended
        the record: its history names the citing instrument, or, for the
        instrument's own provision, no other instrument."""

        ended = self.ended_by(ident)
        if ended is None:
            return False
        return (ended == "" and internal) or (ended != "" and fold(ended) == fold(citing_title))

    def target(self, ident: str) -> dict | None:
        return self.by_id.get(ident)

    def label_live(self, ident: str) -> bool:
        record = self.by_id.get(ident)
        if record is None or record.get("kind") not in PROVISION_KINDS or not record.get("label"):
            return False
        if record.get("status") in {"live", "not-in-force"}:
            return False
        return self.place(record) in self.live
