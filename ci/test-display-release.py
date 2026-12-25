"""Run with python3 ci/test-display-release.py from the repository root."""
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("verify", Path(__file__).with_name("verify-display-release.py"))
verify = importlib.util.module_from_spec(spec)
spec.loader.exec_module(verify)


def statuses(override=None, omit=()):
    states = dict.fromkeys(verify.COHORT, "built")
    states.update(override or {})
    return "".join(f"{name}\t{state}\tfixture.pkg.tar.zst\n" for name, state in states.items() if name not in omit)


class TestRelease(unittest.TestCase):
    def test_exact_members_and_unrelated_fallback_allowed(self):
        rows = verify.check_status(io.StringIO(statuses({"cutefish-framework": "cached", "lzfse": "fallback"})))
        self.assertEqual(rows["cutefish-framework"], "cached")

    def test_refuse_old_failed_missing_or_duplicate(self):
        for text in (statuses({"cutefish-core": "fallback"}), statuses({"cutefish-preview": "failed"}),
                     statuses(omit={"cutefish-dm"}), statuses() + statuses()):
            with self.subTest(), self.assertRaises(ValueError):
                verify.check_status(io.StringIO(text))

    def test_cohort_is_framework_reverse_dependency_closure(self):
        repo = Path(__file__).resolve().parents[1]
        graph = {}
        for recipe in (repo / "packaging").glob("*/PKGBUILD"):
            lines = subprocess.check_output(
                ["bash", "-c", 'source "$1"; printf "%s\\n" "${depends[@]}" "${makedepends[@]}"', "_", recipe],
                text=True).splitlines()
            graph[recipe.parent.name] = {d.split(">")[0].split("<")[0].split("=")[0] for d in lines}
        closure = {"cutefish-framework"}
        while True:
            next_set = closure | {name for name, deps in graph.items() if deps & closure}
            if next_set == closure:
                break
            closure = next_set
        self.assertEqual(closure, verify.COHORT)

    def test_real_elf_v2_and_old_consumer(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "lib.c").write_text("int f(void){return 0;}")
            (d / "main.c").write_text("int f(void);int main(void){return f();}")
            def compile_link(lib, out):
                subprocess.run(["cc", "-shared", "-fPIC", d/"lib.c", f"-Wl,-soname,{lib}", "-o", d/lib], check=True)
                subprocess.run(["cc", d/"main.c", d/lib, "-o", d/out], check=True)
                return verify.dynamic_tags(d/lib), verify.dynamic_tags(d/out)
            provider, consumer = compile_link(verify.V2, "v2")
            _, obsolete = compile_link(verify.DISPLAY + ".1", "v1")
            _, lcms = compile_link("liblcms2.so.2", "icc")
            good = [("cutefish-framework", "framework", provider), ("cutefish-core", "core", consumer),
                    ("cutefish-settings", "settings", consumer), ("cutefish-compositor", "compositor", lcms)]
            verify.verify_tags(good)
            for broken in (good + [("unknown-plugin", "plugin", obsolete)], good[:-1], good[1:]):
                with self.subTest(), self.assertRaises(ValueError):
                    verify.verify_tags(broken)


if __name__ == "__main__":
    unittest.main()
