"""Verify extracted Git trees offline without a repository or Git index."""
import hashlib
import os
import shutil
import stat
import subprocess
import tempfile
from pathlib import Path

# Original commits remain the report identifiers even after a history replay.
PINS = {
    "58412a15998cb9eca946eadc289c2e8481b429cd": "1df07f456cb8c74366f3c8dcf7d4a99f7dc06fa2",
    "5f12e50fee7ff916961f74dc5aee400a33430f62": "e922c13117b8c3fb9e8c1486df40f1deadad8d06",
    "cce47e283c96341c0719ba80fc37aec52ff7180f": "3607da988635c23fbef6362fa1180120e37ff70b",
    "286bae06c5714f7bf8060ee264000283afd667df": "37c6abf59169768681947cada1869bb51082dffb",
    "bb6f038cbd392eca540aed9bcfd3fc77a1d593b0": "1c6d48927d2f38a24e8adeb9fd4e629f1f3f0d92",
    "c88297e368cb59fdbe1163e39516fa561d18e1b0": "778b2abad4de9ec73132a544b6e62b026b595848",
    "fcf050ad0a417ea4c2e889796123dcacd57c468c": "8bf0e36b14303c41b18f62ad3fc0813d21389d68",
    "1177a5c882de46c321f8cddf87c7941dc4caa522": "ac098db2520ee08ae2f1f645fea87d8ce55fd4e6",
    "82b56a11d05b71b3c96b5878d7612475fd16e250": "9cc16044d0cae1fb4917db1e63d7086f6e02209b",
    "53123f52a8b4d97e4a914e22045677a400175cdb": "210b9e96738394ef8fe2732638d24e98db0787fc",
    "faede6764e1c87b5ffe0cc2f07addc9eed53c597": "90dd73d8e69c53f43db49da3943e428482a140c2",
    "1edf99b8adfb4b26e0f6aa9a7b4719a7f0c3a3fc": "f79f3a474fb2df3a70e1bb436177438e71ccb9e4",
}


def object_hash(kind, payload):
    return hashlib.sha1(f"{kind} {len(payload)}\0".encode() + payload).digest()


def tree_hash(directory):
    """Git's sort key treats a directory as ending with a slash."""
    entries = []
    for path in directory.iterdir():
        name = os.fsencode(path.name)
        bits = path.lstat().st_mode
        if stat.S_ISDIR(bits):
            mode, digest = b"40000", tree_hash(path)
        elif stat.S_ISREG(bits):
            mode = b"100755" if bits & stat.S_IXUSR else b"100644"
            digest = object_hash("blob", path.read_bytes())
        elif stat.S_ISLNK(bits):
            mode = b"120000"
            digest = object_hash("blob", os.readlink(os.fsencode(path)))
        else:
            raise ValueError(f"Unsupported archive member {path.name}")
        key = name + (b"/" if mode == b"40000" else b"")
        entries.append((key, mode + b" " + name + b"\0" + digest))
    return object_hash("tree", b"".join(entry for _, entry in sorted(entries)))


def extract(root, folder, revisions, archives=None):
    """Check all inputs before executing any code. Never build in the supplied trees."""
    for rev in revisions:
        short = rev[:7]
        dest = folder / short
        if archives is None:
            dest.mkdir()
            with tempfile.TemporaryFile() as stream:
                subprocess.run(["git", "archive", rev], cwd=root, stdout=stream, check=True)
                stream.seek(0)
                subprocess.run(["tar", "-xf", "-"], cwd=dest, stdin=stream, check=True)
        else:
            supplied = (archives / (short + ".tree")).read_text(encoding="ascii").strip()
            if supplied != PINS[rev]:
                raise ValueError(f"Wrong declared tree for {short}, expected {PINS[rev]}")
            shutil.copytree(archives / short, dest, symlinks=True)
        actual = tree_hash(dest).hex()
        if actual != PINS[rev]:
            raise ValueError(f"Tree mismatch for {short}, expected {PINS[rev]}, got {actual}")
    return {rev: PINS[rev] for rev in revisions}


def revision(prefix):
    matches = [rev for rev in PINS if len(prefix) >= 7 and rev.startswith(prefix)]
    if len(matches) != 1:
        raise ValueError("Expected a pinned revision (at least seven hex digits)")
    return matches[0]
