"""Test the pin planner with local API fixtures, no network or real repository writes."""
import json
import os
from pathlib import Path
import re
import runpy
import shutil
import subprocess
import tempfile
import unittest

REPO = Path(__file__).resolve().parents[1]
POLICY = runpy.run_path(REPO / "ci/verify-display-release.py")
FRAMEWORK_COHORT = POLICY["FRAMEWORK_COHORT"]
TOOLKIT_COHORT = POLICY["TOOLKIT_COHORT"]
TRACKED = {
    "cutefish-toolkit": "os-medusa/cutefish-toolkit",
    "cutefish-framework": "os-medusa/cutefish-framework",
    "cutefish-compositor": "cutefishos/cutefish-compositor",
    "cutefish-compositor-test": "os-medusa/cutefish-compositor",
    "cutefish-core": "os-medusa/cutefish-core",
    "cutefish-filemanager": "os-medusa/filemanager",
    "cutefish-settings": "os-medusa/settings",
}


def version(text):
    return re.search(r"^pkgver=(.+)$", text, re.M)[1], int(re.search(r"^pkgrel=(\d+)$", text, re.M)[1])


class TestPinBump(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        shutil.copytree(REPO / "packaging", self.root / "packaging")
        (self.root / "ci").mkdir()
        for name in ("bump-pins.sh", "verify-display-release.py"):
            shutil.copy2(REPO / "ci" / name, self.root / "ci" / name)
        self.original = self.snapshot()
        self.pins = {slug: re.search(r"#commit=([0-9a-f]{40})", self.original[pkg])[1]
                     for pkg, slug in TRACKED.items()}
        (self.root / "curl").write_text("""#!/usr/bin/env python3
import json, os, re, sys
slug = re.search(r"/repos/(.+)/commits/main$", sys.argv[-1])[1]
print(json.dumps({"sha": json.loads(os.environ["FAKE_PINS"])[slug]}))
""")
        (self.root / "curl").chmod(0o755)

    def snapshot(self):
        return {p.parent.name: p.read_text() for p in (self.root / "packaging").glob("*/PKGBUILD")}

    def plan(self, changes=(), dry=False):
        pins = self.pins.copy()
        for i, pkg in enumerate(changes):
            pins[TRACKED[pkg]] = str(i+1) * 40
        env = dict(os.environ, PATH=f"{self.root}:{os.environ['PATH']}",
                   FAKE_PINS=json.dumps(pins), DRY_RUN="1" if dry else "0", GITHUB_OUTPUT="")
        result = subprocess.run(["bash", self.root / "ci/bump-pins.sh"], env=env,
                                capture_output=True, text=True, check=True)
        return result.stdout

    def test_framework_rebuilds_all_consumers_except_own_source_bump(self):
        own = {"cutefish-framework", "cutefish-settings"}
        out = self.plan(tuple(sorted(own)))
        self.assertIn("changed=true", out)
        after = self.snapshot()
        self.assertEqual({n for n in after if after[n] != self.original[n]}, FRAMEWORK_COHORT)
        for pkg in FRAMEWORK_COHORT:
            old_ver, old_rel = version(self.original[pkg])
            new_ver, new_rel = version(after[pkg])
            if pkg in own:
                self.assertNotEqual(old_ver, new_ver)
                self.assertEqual(new_rel, 1)
            else:
                self.assertEqual(new_ver, old_ver)
                self.assertEqual(new_rel, old_rel+1)
                self.assertEqual(after[pkg], self.original[pkg].replace(f"pkgrel={old_rel}\n", f"pkgrel={new_rel}\n"))
        # A subsequent run with the same pins must do nothing.
        self.plan(tuple(sorted(own)))
        self.assertEqual(self.snapshot(), after)

    def assert_rebuild_cohort(self, own, cohort):
        after = self.snapshot()
        self.assertEqual({n for n in after if after[n] != self.original[n]}, cohort)
        for pkg in cohort:
            old_ver, old_rel = version(self.original[pkg])
            new_ver, new_rel = version(after[pkg])
            if pkg in own:
                self.assertNotEqual(old_ver, new_ver)
                self.assertEqual(new_rel, 1)
            else:
                self.assertEqual(new_ver, old_ver)
                self.assertEqual(new_rel, old_rel+1)
                self.assertEqual(after[pkg], self.original[pkg].replace(
                    f"pkgrel={old_rel}\n", f"pkgrel={new_rel}\n"))
        self.plan(tuple(sorted(own)))
        self.assertEqual(self.snapshot(), after)

    def test_toolkit_rebuilds_entire_reverse_closure_except_own_source(self):
        own = {"cutefish-toolkit", "cutefish-settings"}
        self.assertIn("Toolkit rebuild pkgrel", self.plan(tuple(sorted(own))))
        self.assert_rebuild_cohort(own, TOOLKIT_COHORT)

    def test_both_sources_union_rebuild_without_duplicate_pkgrel(self):
        own = {"cutefish-toolkit", "cutefish-framework", "cutefish-settings"}
        self.assertIn("Toolkit/Framework rebuild pkgrel", self.plan(tuple(sorted(own))))
        self.assert_rebuild_cohort(own, TOOLKIT_COHORT | FRAMEWORK_COHORT)

    def test_toolkit_dry_run_does_not_write_or_bump_source_changed_members(self):
        out = self.plan(("cutefish-toolkit", "cutefish-settings"), dry=True)
        self.assertIn("cutefish-calculator: Toolkit rebuild pkgrel", out)
        self.assertIn("xdg-desktop-portal-cutefish: Toolkit rebuild pkgrel", out)
        self.assertNotIn("cutefish-settings: Toolkit rebuild pkgrel", out)
        self.assertEqual(self.snapshot(), self.original)

    def test_compositor_pins_advance_independently(self):
        for pkg in ("cutefish-compositor", "cutefish-compositor-test"):
            before = self.snapshot()
            self.plan((pkg,))
            after = self.snapshot()
            self.assertEqual({name for name in after if after[name] != before[name]}, {pkg})
            # Subsequent fixture requests retain the now-current source pin.
            self.pins[TRACKED[pkg]] = "1" * 40

    def test_another_pin_change_alone_does_not_bump_cohort(self):
        self.plan(("cutefish-core",))
        after = self.snapshot()
        self.assertEqual({n for n in after if after[n] != self.original[n]}, {"cutefish-core"})

    def test_dry_run_has_no_recipe_writes_but_reports_rebuilds(self):
        out = self.plan(("cutefish-framework", "cutefish-core"), dry=True)
        self.assertIn("cutefish-preview: Framework rebuild pkgrel", out)
        self.assertNotIn("cutefish-core: Framework rebuild pkgrel", out)
        self.assertEqual(self.snapshot(), self.original)

    def test_no_pin_change_leaves_every_recipe_alone(self):
        out = self.plan()
        self.assertIn("changed=false", out)
        self.assertEqual(self.snapshot(), self.original)


if __name__ == "__main__":
    unittest.main()
