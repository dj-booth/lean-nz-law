#!/usr/bin/env python3
"""The pre-public privacy, secret and hygiene audit of the repository (queue 15).

It reads the tracked files, every blob and commit reachable from any branch,
and optionally a built site folder. It prints counts and file names only and
never a matched value, so no credential, address or phone number is written
anywhere. docs/PRE-PUBLIC-AUDIT.md records its results.

usage: python3 docs/review/public_audit.py [--site site]
"""

from __future__ import annotations

import argparse
import collections
import re
import subprocess
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

SECRETS = {
    "anthropic key": r"sk-ant-[A-Za-z0-9_-]{10,}",
    "openai-style key": r"\bsk-[A-Za-z0-9]{32,}",
    "github token": r"\bgh[pousr]_[A-Za-z0-9]{20,}",
    "github fine-grained token": r"github_pat_[A-Za-z0-9_]{20,}",
    "aws key id": r"\bAKIA[0-9A-Z]{16}\b",
    "slack token": r"\bxox[abprs]-[A-Za-z0-9-]{10,}",
    "private key block": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "google api key": r"\bAIza[0-9A-Za-z_-]{35}\b",
    "bearer token": r"[Bb]earer\s+[A-Za-z0-9._~+/=-]{20,}",
    "key variable set to a value": r"\b(?:NZ_LEGISLATION_API_KEY|GITHUB_TOKEN|GH_TOKEN|ANTHROPIC_API_KEY|"
                                   r"OPENAI_API_KEY)\s*=\s*['\"]?[A-Za-z0-9_./+-]{8,}",
    "api key header with a value": r"X-Api-Key['\"]?\s*[:=]\s*['\"][A-Za-z0-9_-]{12,}['\"]",
    "password assignment": r"(?i)\bpassword\s*[:=]\s*['\"][^'\"\s]{6,}['\"]",
}
SECRETS = {label: re.compile(pattern) for label, pattern in SECRETS.items()}
EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")
PHONE = re.compile(r"\+64[\s\d()-]{7,}\d|\(0\d\)\s?\d{3}[ -]?\d{4}|\b0800[ -]?\d{3}[ -]?\d{3,4}\b"
                   r"|\b0\d{1,2}[ -]\d{3}[ -]\d{4}\b|\b02\d[ -]?\d{3}[ -]?\d{3,5}\b")
# The working folder beside the repository, written in two parts so this file does not match itself.
CONTEXT = "lean-nz-law" + "-context"
LOCAL_PATHS = {
    "/Users/ path": re.compile(r"/Users/[A-Za-z0-9._-]+"),
    "/home/ path": re.compile(r"/home/[A-Za-z0-9._-]+"),
    "the context folder under ~/": re.compile(re.escape("~/" + CONTEXT)),
    "the context folder's name, anywhere": re.compile(re.escape(CONTEXT)),
    ".local host name": re.compile(r"\b[A-Za-z0-9-]+\.local\b"),
}
CHATTER = re.compile(r"(?i)\bas an ai\b|\bI'll\b|\bI will now\b|\bwatchdog\b|\bheadless\b|\bGrok\b|"
                     r"\bsubagent\b|\bhere's\b|\blet me\b")
NOREPLY = re.compile(r"(?i)^(?:noreply@anthropic\.com|(?:[0-9]+\+)?[A-Za-z0-9-]+@users\.noreply\.github\.com)$")
# The root element or doctype of a whole PCO document, and any PCO markup at all.
DOCUMENT = re.compile(rb"<!DOCTYPE\s+(?:act|regulation)\b|<(?:act|regulation)\s[^>]*\bid=\"(?:DLM|LMS)")
MARKUP = re.compile(rb"<(?:intref|extref|history-note|prov)\b")


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True).stdout.decode(
        "utf-8", "replace")


def kind_of_address(value: str) -> str:
    if NOREPLY.match(value):
        return "noreply"
    domain = value.rsplit("@", 1)[-1].lower()
    if domain.endswith(".local"):
        return "machine-local"
    if domain.endswith(("example.com", "example.org", "example.net", "example.invalid")):
        return "example"
    return "other"


def as_text(data: bytes) -> str | None:
    """The blob as text, or None for a binary blob (a NUL byte near the start, as git decides)."""

    return None if b"\0" in data[:8000] else data.decode("utf-8", "replace")


def blobs():
    """(path, bytes) of every blob reachable from any ref."""

    paths = {}
    for line in git("rev-list", "--objects", "--all").splitlines():
        sha, _, path = line.partition(" ")
        if path:
            paths.setdefault(sha, path)
    proc = subprocess.Popen(["git", "-C", str(ROOT), "cat-file", "--batch"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE)

    def feed():
        # Its own thread, so a full output pipe cannot block the input.
        proc.stdin.write(("\n".join(paths) + "\n").encode())
        proc.stdin.close()

    writer = threading.Thread(target=feed)
    writer.start()
    while header := proc.stdout.readline():
        sha, kind, size = header.decode().split()
        content = proc.stdout.read(int(size))
        proc.stdout.read(1)
        if kind == "blob":
            yield paths[sha], content
    writer.join()
    proc.wait()


def scan(items) -> dict[str, set[str]]:
    """For each pattern, the names whose text matches it."""

    found = collections.defaultdict(set)
    for name, text in items:
        for label, regex in {**SECRETS, **LOCAL_PATHS}.items():
            if regex.search(text):
                found[label].add(name)
        for value in EMAIL.findall(text):
            found[f"address ({kind_of_address(value)})"].add(name)
        if PHONE.search(text):
            found["phone-number pattern"].add(name)
    return found


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--site", type=Path, help="a built site folder to scan as well")
    args = parser.parse_args()
    tracked = [name for name in git("ls-files", "-z").split("\0") if name]
    texts = {name: text for name in tracked if (text := as_text((ROOT / name).read_bytes())) is not None}
    messages = [message for message in git("log", "--all", "--format=%B%x00").split("\0") if message.strip()]
    print(f"tracked files: {len(tracked)} ({len(texts)} text); commits on all branches: {len(messages)}")

    now = scan(texts.items())
    documents, markup, count = collections.Counter(), set(), 0

    def history():
        nonlocal count
        for path, data in blobs():
            count += 1
            if DOCUMENT.search(data):
                documents[path] += 1
            if MARKUP.search(data):
                markup.add(path)
            if (text := as_text(data)) is not None:
                yield path, text

    ever = scan(history())
    labels = [*SECRETS, *LOCAL_PATHS, "phone-number pattern"]
    labels += sorted(label for label in {*now, *ever} if label.startswith("address"))
    print("\npaths matching each pattern: at HEAD / in any version on any branch / only in history")
    for label in labels:
        head, any_version = now.get(label, set()), ever.get(label, set())
        print(f"  {label}: {len(head)} / {len(any_version)} / {len(any_version - head)}")
    print(f"  ({count} blobs read on all branches)")
    for label in labels:
        if label in SECRETS or label in ("address (noreply)", "address (example)"):
            continue
        for name in sorted(now.get(label, set()) | ever.get(label, set())):
            print(f"    {label}: {name}{'' if name in now.get(label, set()) else '  (history only)'}")

    in_messages = {label: sum(1 for message in messages if regex.search(message))
                   for label, regex in {**SECRETS, **LOCAL_PATHS}.items()}
    print("\ncommit messages matching a credential or local-path pattern:",
          {label: hits for label, hits in in_messages.items() if hits} or "none")
    print("addresses in commit messages, by kind:",
          dict(collections.Counter(kind_of_address(value) for message in messages for value in EMAIL.findall(message))))
    print(f"phone-number patterns in commit messages: {sum(len(PHONE.findall(message)) for message in messages)}")
    people = collections.Counter()
    for line in git("log", "--all", "--format=%an%x09%ae%x09%cn%x09%ce").splitlines():
        author, author_mail, committer, committer_mail = line.split("\t")
        people[(author, kind_of_address(author_mail), committer, kind_of_address(committer_mail))] += 1
    print("commits by author and committer (address kinds only):")
    for (author, author_kind, committer, committer_kind), commits in sorted(people.items(), key=lambda item: -item[1]):
        print(f"  {commits}: author {author!r} ({author_kind}), committer {committer!r} ({committer_kind})")

    xml_now = {name: (ROOT / name).stat().st_size for name in tracked if name.lower().endswith(".xml")}
    added = {line for line in git("log", "--all", "--diff-filter=A", "--name-only", "--format=", "--",
                                  "*.xml", "*.XML").splitlines() if line}
    print(f"\nXML files tracked: {len(xml_now)}, {sum(xml_now.values()):,} bytes, the largest "
          f"{max(xml_now.values(), default=0):,}; XML paths ever added: {len(added)}, no longer tracked: "
          f"{len(added - set(xml_now))}")
    print(f"paths with a version holding a whole PCO document (root element or doctype): {len(documents)}")
    for path, versions in sorted(documents.items()):
        print(f"  {path}: {versions} versions")
    print(f"paths with a version holding any PCO markup: {len(markup)}")

    print("\nchatter in the README and docs:")
    for name in sorted(name for name in texts if name == "README.md" or name.startswith("docs/") and name.endswith(".md")):
        if found := CHATTER.findall(texts[name]):
            print(f"  {name}: {len(found)}")

    if args.site:
        files = sorted(path for path in args.site.rglob("*") if path.is_file())
        print(f"\nthe site folder: {len(files)} files")
        for path in files:
            text = path.read_text(encoding="utf-8", errors="replace")
            flags = [label for label, regex in {**SECRETS, **LOCAL_PATHS}.items() if regex.search(text)]
            flags += sorted({f"address ({kind_of_address(value)})" for value in EMAIL.findall(text)})
            flags += ["phone-number pattern"] * bool(PHONE.search(text)) + ["chatter"] * bool(CHATTER.search(text))
            flags += ["XML"] * bool(re.search(r"<\?xml|xmlns[:=]", text))
            if flags:
                print(f"  {path.relative_to(args.site)}: {flags}")
        print("  (no other file flagged)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
