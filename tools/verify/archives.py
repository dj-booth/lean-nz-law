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
    "4e3f1b3811749742c57c3a15f6994cc5b97449d0": "6591b72b8a7ee1d83b1274e706d4bc39fb60195f",
    "9e566edf2ab8a37c5f39ce7d3de57df12ab87c49": "37d5ed11124530e8dbbea564f4a2e1218c4c706e",
    "fdaadd5538d7cb1cb72dfcf2632e72952045582c": "d027850c14c9bd610639c69146ce1cd9ef312500",
    "3a17c733a28e14681c41264f19eaf0c1012b4dc0": "76fe0343a1b88b4c01923201c721a0f34c7ee061",
    "6a4e16a35e8fc78a7f0611370cfa4116b755ce89": "58a7a482892844033be1045ece57e502021b64f5",
    "280cdca36bec0a459d1e861059c4ddea8da07690": "64a42c994e10f18814103fd780beb7f551abd2b1",
    "6ad420b21b88f0f8b9018da09135bc1e98f80222": "9528cdcf7e069897e575c8988accf3d46979e58d",
    "9f4b9ff42aad70d2d171297fca94ad1d557bf2c9": "449535c2453701be3f72f81c3fc1f972bd7b9cb4",
    "79fb26acd2c19f167481a48dbd0c8081f7b1b65d": "58ace3c6918706643f55725667f836efb0223c31",
    "35e8ac564356a216bb0cee1e76b474cdf122109a": "dff7e71f18560528dc2fe79b8609f2c6a0836672",
    "15e05506e3b0854e7b96d5b52f3191af289bb705": "ee0d65b14a25bd274e0fd21d2b0d48a735b9ad42",
    "42db77eedd94e1978fd8866b1416b24e5a87de01": "f08cbf94abe9a725c595ceacc709273943674554",
    "3a6ed75627b22b0094548a65cca2440c173dc90f": "8abdccb34921e5b1decc94335e77408e095729f0",
    # Canonical comparison and historical adapter replay.
    "6094348da8aa8c273e9d74d14a9bcfc054eff7ed": "49e4b2ecd8580a9b2d50755a83597f7e3f56f7d0",
    "82bed040fb02b989d4c291f1ff788de32863bc65": "a922dc38eaf57056a0bd47efd0403f71d5e7e0d0",
    "41a4de9bbc05f02bcb0f11fb3988f12510a6025c": "940882a62d33ad751f2e5e9b1bcd6085547057bc",
    "1b280c259f95507f3afd1b1bba02737c6aa433dd": "b159620198730e38ba0cab249e982a10231e7508",
    "d8a75be182f29f566290007837a5f535651dd863": "d218bc0353b8850af804c527bf81c069e3bcf981",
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


def supplied_tree(archives, rev):
    """A full commit directory needs no sidecar. Accept legacy exports too."""
    path = archives / rev
    if path.exists() or path.is_symlink():
        return path
    return archives / rev[:7]


def extract(root, folder, revisions, archives=None):
    """Check all inputs before executing any code. Never build in the supplied trees."""
    revisions = tuple(revisions)
    for rev in revisions:
        short = rev[:7]
        dest = folder / short
        if archives is None:
            dest.mkdir(parents=True)
            with tempfile.TemporaryFile() as stream:
                subprocess.run(["git", "archive", rev], cwd=root, stdout=stream, check=True)
                stream.seek(0)
                subprocess.run(["tar", "-xf", "-"], cwd=dest, stdin=stream, check=True)
        else:
            src = supplied_tree(archives, rev)
            if src.is_symlink() or not src.is_dir():
                raise ValueError(f"Needs pinned tree {rev}")
            if src.name == short:
                declared = (archives / (short + ".tree")).read_text(encoding="ascii").strip()
                if declared != PINS[rev]:
                    raise ValueError(f"Wrong declared tree for {short}, expected {PINS[rev]}")
            shutil.copytree(src, dest, symlinks=True)
        actual = tree_hash(dest).hex()
        if actual != PINS[rev]:
            raise ValueError(f"Tree mismatch for {short}, expected {PINS[rev]}, got {actual}")
    return {rev: PINS[rev] for rev in revisions}


def revision(prefix):
    matches = [rev for rev in PINS if len(prefix) >= 7 and rev.startswith(prefix)]
    if len(matches) != 1:
        raise ValueError("Expected a pinned revision (at least seven hex digits)")
    return matches[0]


def export(root, folder):
    """Make a fresh, portable set. Never update or build in existing exports."""
    folder.mkdir(parents=True)
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        scratch = Path(tmp)
        for rev in PINS:
            extract(root, scratch, [rev])
            (scratch / rev[:7]).rename(folder / rev)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, required=True, help="new directory for all pinned trees")
    export(Path(__file__).resolve().parents[2], parser.parse_args().export)
