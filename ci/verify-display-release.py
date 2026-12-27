"""Check display ABI and native HDR client artifacts; never execute inspected binaries."""
import argparse
import csv
import os
from pathlib import Path
import re
import subprocess

# Source pins or pkgrel were rolled together: none may fall back to an old
# release or disappear. Unrelated packages retain their normal fallback policy.
FRAMEWORK_COHORT = {"cutefish-" + p for p in (
    "framework", "core", "compositor", "filemanager", "settings", "preview",
    "dm", "computer-use", "installer", "desktop",
)}
# Exact reverse closure over both runtime and build recipe dependencies.
# The Toolkit change is ABI-additive, but rebuild its consumers anyway:
# unchanged SONAME alone does not guarantee private C++/inline compatibility.
TOOLKIT_COHORT = FRAMEWORK_COHORT | {"cutefish-" + p for p in (
    "toolkit", "calculator", "calendar", "clock", "disk-utility", "system-monitor",
    "terminal", "text-editor", "video-player",
)} | {"xdg-desktop-portal-cutefish"}
COHORT = FRAMEWORK_COHORT | TOOLKIT_COHORT
DISPLAY = "libcutefish-display-client.so"
V2 = DISPLAY + ".2"
TOOLKIT = "libcutefish-toolkit.so.1"
INLINE_API = "cutefish::ui::ColorComparison::hide()"
INLINE_ENGINE = "cutefish::ui::wayland::ColorPair::parentCommitting()"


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
        raise ValueError(f"Toolkit/display ABI release incomplete (refusing to publish): {bad}")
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
            # The current compositor is a Wayland server, not the old ICC
            # implementation. Keep a real compositor linkage check without
            # requiring capabilities absent from its current source tree.
            if (tag == "NEEDED" and lib.startswith("libwayland-server.so.")
                    and package == "cutefish-compositor"):
                found.add(package)
    required = {"cutefish-framework", "cutefish-core", "cutefish-settings", "cutefish-compositor"}
    if required - found:
        raise ValueError("missing expected display ABI/Wayland server ELF evidence for " + ", ".join(sorted(required - found)))


def dynamic_symbols(path, defined):
    # nm reads the dynamic symbol table, including stripped packages. Do
    # not invoke ldd or load the libraries/executable as a runtime probe.
    return subprocess.check_output(
        ["nm", "-D", "--defined-only" if defined else "--undefined-only", "--demangle", path],
        encoding="utf8", errors="replace", env={**os.environ, "LC_ALL": "C"})


def verify_inline_hdr(prefix=Path("/usr")):
    header = prefix / "include/cutefish-toolkit/ui/color_comparison.h"
    toolkit = prefix / "lib" / TOOLKIT
    settings = prefix / "bin/cutefish-settings"
    viewer = prefix / "lib/cutefish/cutefish-hdr-preview"
    for path in (header, toolkit, settings, viewer):
        if not path.is_file():
            raise ValueError(f"missing native inline/fullscreen HDR artifact: {path}")
    if not os.access(viewer, os.X_OK):
        raise ValueError("native fullscreen HDR viewer is not executable")
    if ("SONAME", TOOLKIT) not in dynamic_tags(toolkit.resolve()):
        raise ValueError("unexpected Toolkit SONAME")
    if ("NEEDED", TOOLKIT) not in dynamic_tags(settings):
        raise ValueError("Settings does not link the expected Toolkit")
    provider = dynamic_symbols(toolkit, defined=True)
    if INLINE_API not in provider or INLINE_ENGINE not in provider:
        raise ValueError("Toolkit lacks linked native ColorComparison engine (stub build?)")
    if INLINE_API not in dynamic_symbols(settings, defined=False):
        raise ValueError("Settings lacks the native inline ColorComparison consumer (fallback build?)")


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
        verify_inline_hdr()
    print("Toolkit/display release cohort: OK" +
          ("; installed ELF ABI, Wayland server and native HDR client linkage: OK" if args.installed else ""))
