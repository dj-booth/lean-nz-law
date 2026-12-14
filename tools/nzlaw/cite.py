"""Citation text helpers.

Real PCO ``extref`` elements carry only an id. The Act they point into is
named, if at all, in the text after the citation: "section 86 of the
Local Electoral Act 2001", "sections 50, 51(2), and 53 of the Local
Government Act 2002 Amendment Act 2014", "subpart 5 of Part 3 of the Land
Transfer Act 2017", "of that Act". This module reads that text. It only
ever names an Act; it never resolves an id.

Every function here is a heuristic over published wording. Its output is
used to classify references (for example, an id that is absent from an
Act the text names, when that Act is loaded), never to re-target one.
"""

from __future__ import annotations

import re
import unicodedata

# Words that introduce a structural unit, so "of Part 3 of the X Act" skips
# "Part 3" and keeps looking for the Act.
UNIT_WORDS = (
    "part", "parts", "subpart", "subparts", "schedule", "schedules", "section", "sections",
    "subsection", "subsections", "clause", "clauses", "subclause", "subclauses", "paragraph",
    "paragraphs", "subparagraph", "item", "items", "table", "form", "forms", "regulation",
    "regulations", "rule", "rules", "article", "articles", "chapter", "division",
)
ANAPHORS = ("that act", "this act", "the act", "that schedule", "this schedule", "those acts", "that enactment")
OF_THE = re.compile(r"\bof\s+(?:the\s+)?", re.IGNORECASE)
# A generic Act name: capitalised words, optional bracketed words, then a
# legislation noun and a year, or "the 2014 Act" style short forms.
GENERIC_ACT = re.compile(
    r"(?P<name>(?:\d{4}\s+Act)|(?:[A-ZĀ-ſ][\wĀ-ſ'’\-]*"
    r"(?:\s+(?:\([^()]{1,80}\)|[\wĀ-ſ'’\-]+)){0,14}?\s+"
    r"(?:Act|Regulations|Rules|Order|Code|Treaty|Convention)(?:\s+\d{4})?(?:\s*\(No\s*\d+\))?))"
)
SENTENCE_END = re.compile(r"[;:]|\.(?:\s|$)")
# What may stand between a citation and the "of (the) <Act>" that names its
# Act: more labels, list words and unit words ("108A, and 108B", "(2)(b)
# and (c)", "and section 6"). Anything else ("in relation to proceedings
# under section 97 of this Act", ", replace section 218 of the X Act")
# means the "of" belongs to a later citation.
CONNECTIVES = {"and", "or", "to", "and/or", "ss", "s", "cl", "cls", "pt", "pts", "sch", "schs"}
LABEL_TOKEN = re.compile(
    r"^(?:\d[0-9A-Za-z.]*|\([0-9A-Za-z.]{1,8}\)|[A-Z]{1,3}\d*[A-Z]*)(?:\([0-9A-Za-z.]{1,8}\))*$"
)
TOKEN = re.compile(r"\(?[0-9A-Za-zĀ-ſ./]+\)?(?:\([0-9A-Za-z.]{1,8}\))*|\S")
DASHES = {",", "-", "–", "—"}


def continues_citation(between: str) -> bool:
    """True if the text is only more of the same citation (labels, lists)."""

    for token in TOKEN.findall(between):
        low = token.lower()
        if token in DASHES or low in CONNECTIVES or low in UNIT_WORDS:
            continue
        if LABEL_TOKEN.match(token):
            continue
        return False
    return True


def fold(text: str) -> str:
    """Case-, space- and diacritic-insensitive key ("Māori" == "Maori")."""

    text = unicodedata.normalize("NFKD", text.replace("\ufeff", "").replace("\u00a0", " "))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", text).strip().lower()


def clean(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\ufeff", "").replace("\u00a0", " ")).strip()


def first_act_phrase(follow: str) -> tuple[str, str, str] | None:
    """The first "of (the) <Act>" phrase after a citation.

    Returns ``(kind, name, rest)``. ``kind`` is ``"anaphor"`` for "of that
    Act" and the like, ``"name"`` when the words look like an Act name
    ("Crimes Act 1961", "the 2014 Act"), and ``"other"`` for anything else
    after "of" (a title without the word Act, such as "Te Ture mō Te Reo
    Māori 2016", or ordinary words). ``rest`` is the text from the name to
    the end of the clause: ``match_title`` needs it to see "... Amendment
    Act 2014" after a shorter title. None when no "of" phrase continues
    the citation.
    """

    follow = clean(follow)
    stop = SENTENCE_END.search(follow)
    window = follow[: stop.start()] if stop else follow
    start = 0
    for match in OF_THE.finditer(window):
        if not continues_citation(window[start: match.start()]):
            return None
        rest = window[match.end():]
        head = rest.split(" ", 1)[0].lower().strip("(),")
        if head in UNIT_WORDS:
            # "of Part 3 of the X Act": keep looking past the unit.
            start = match.end()
            continue
        low = fold(rest)
        for anaphor in ANAPHORS:
            if low.startswith(anaphor) and not low[len(anaphor):len(anaphor) + 1].isalnum():
                return "anaphor", rest[: len(anaphor)], rest
        named = GENERIC_ACT.match(rest)
        if named:
            return "name", named.group("name"), rest
        return "other", "", rest
    return None


RUNS_ON = re.compile(r"\s*(amendment\b|\(no\b)")


def match_title(phrase: str, titles: dict[str, str]) -> str | None:
    """Return the instrument id whose title the phrase starts with exactly.

    ``titles`` maps a folded title to an instrument id. The match must end
    at a word boundary and must not run on into a longer title ("Local
    Government Act 2002 Amendment Act 2014" is not "Local Government Act
    2002"). The longest such title wins.

    Each prefix of the phrase that ends at a word boundary is looked up in
    the dict, longest first, so the cost grows with the length of the
    phrase (at most a few hundred characters), not with the number of
    titles (about 17,000 in the full corpus; AUDIT-2 item 3e).
    """

    low = fold(phrase)
    for end in range(len(low), 0, -1):
        if end < len(low) and low[end].isalnum():
            continue
        ident = titles.get(low[:end])
        if ident is None:
            continue
        if RUNS_ON.match(low[end:]):
            continue
        return ident
    return None
