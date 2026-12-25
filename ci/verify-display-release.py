"""Check the display ABI hand-off. Do not install or execute any inspected binary."""
import argparse
import csv
import os
from pathlib import Path
import re
import subprocess

# Source pins or pkgrel were rolled together: none may fall back to an old
# release or disappear. Unrelated packages retain their normal fallback policy.
COHORT = {"cutefish-" + p for p in (
    "framework", "core", "compositor", "filemanager", "settings", "preview",
    "dm", "computer-use", "installer", "desktop",
)}
DISPLAY = "libcutefish-display-client.so"
V2 = DISPLAY + ".2"


def check_status(stream):
    rows = {}
    for row in csv.reader(stream, delimiter="\t"):
        if len(row) != 3 or row[0] in rows or row[1] not in {"built", "cached", "fallback", "failed"}:
            raise ValueError(f"invalid or duplicate package status: {row!r}")
        name, state, _ = row
        rows[name] = state
    bad = {name: rows.get(name, "missing") for name in sorted(COHORT)
           if rows.get(name) not in {"built", "cached"}}
    if bad:
        raise ValueError(f"display ABI release incomplete (refusing to publish): {bad}")
    return rows


def dynamic_tags(path):
    # Only examine ELF files. Do not run ldd or a program from the package.
    if path.is_symlink() or not path.is_file():
        return []
    with path.open("rb") as f:
        if f.read(4) != b"\x7fELF":
            return []
    text = subprocess.check_output(["readelf", "-dW", path], encoding="utf8",
                                   errors="replace", env={**os.environ, "LC_ALL": "C"})
    return re.findall(r"\((NEEDED|SONAME)\)[^\n]*?\[([^\]]+)\]", text)


def verify_tags(catalog):
    found = set()
    for package, path, tags in catalog:
        for tag, lib in tags:
            if lib == DISPLAY or lib.startswith(DISPLAY + "."):
                if lib != V2:
                    raise ValueError(f"{package}: {path}: {tag} {lib}; expected {V2}")
                if (package == "cutefish-framework" and tag == "SONAME") or (
                    package in {"cutefish-core", "cutefish-settings"} and tag == "NEEDED"
                ):
                    found.add(package)
            if tag == "NEEDED" and lib.startswith("liblcms2.so.") and package == "cutefish-compositor":
                found.add(package)
    required = {"cutefish-framework", "cutefish-core", "cutefish-settings", "cutefish-compositor"}
    if required - found:
        raise ValueError("missing expected display ABI/ICC ELF evidence for " + ", ".join(sorted(required - found)))


def installed_tags(rows):
    for package, state in rows.items():
        if state == "failed":
            continue
        paths = subprocess.check_output(["pacman", "-Qql", package], encoding="utf8").splitlines()
        for path in paths:
            yield package, path, dynamic_tags(Path(path))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--installed", action="store_true", help="inspect the just-built Arch package set")
    parser.add_argument("status", type=Path)
    args = parser.parse_args()
    with args.status.open() as f:
        rows = check_status(f)
    if args.installed:
        verify_tags(installed_tags(rows))
    print("Display release cohort: OK" + ("; installed ELF ABI and ICC linkage: OK" if args.installed else ""))
