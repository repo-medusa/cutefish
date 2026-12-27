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
                     statuses({"cutefish-toolkit": "fallback"}),
                     statuses({"cutefish-video-player": "failed"}),
                     statuses(omit={"xdg-desktop-portal-cutefish"}),
                     statuses(omit={"cutefish-dm"}), statuses() + statuses()):
            with self.subTest(), self.assertRaises(ValueError):
                verify.check_status(io.StringIO(text))

    def test_cohorts_are_exact_reverse_dependency_closures(self):
        repo = Path(__file__).resolve().parents[1]
        graph = {}
        for recipe in (repo / "packaging").glob("*/PKGBUILD"):
            lines = subprocess.check_output(
                ["bash", "-c", 'source "$1"; printf "%s\\n" "${depends[@]}" "${makedepends[@]}"', "_", recipe],
                text=True).splitlines()
            graph[recipe.parent.name] = {d.split(">")[0].split("<")[0].split("=")[0] for d in lines}
        for source, expected in (("cutefish-framework", verify.FRAMEWORK_COHORT),
                                 ("cutefish-toolkit", verify.TOOLKIT_COHORT)):
            closure = {source}
            while True:
                next_set = closure | {name for name, deps in graph.items() if deps & closure}
                if next_set == closure:
                    break
                closure = next_set
            self.assertEqual(closure, expected)
        self.assertEqual(verify.COHORT, verify.FRAMEWORK_COHORT | verify.TOOLKIT_COHORT)

    def test_native_inline_hdr_distinguishes_provider_stub_and_consumer_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            prefix = Path(tmp) / "usr"
            lib = prefix / "lib" / verify.TOOLKIT
            header = prefix / "include/cutefish-toolkit/ui/color_comparison.h"
            settings = prefix / "bin/cutefish-settings"
            viewer = prefix / "lib/cutefish/cutefish-hdr-preview"
            for path in (lib, header, settings, viewer):
                path.parent.mkdir(parents=True, exist_ok=True)
            header.write_text("// synthetic public header for ELF fixture\n")
            viewer.write_text("#!/bin/sh\nexit 0\n")
            viewer.chmod(0o755)
            provider, consumer = Path(tmp)/"toolkit.cpp", Path(tmp)/"settings.cpp"
            public = "namespace cutefish::ui { struct ColorComparison { void hide(); }; void ColorComparison::hide(){} void ordinaryUi(){} }"
            engine = "namespace cutefish::ui::wayland { struct ColorPair { void parentCommitting(); }; void ColorPair::parentCommitting(){} }"
            consumer.write_text("namespace cutefish::ui { struct ColorComparison { void hide(); }; } int main(){cutefish::ui::ColorComparison c;c.hide();return 0;}")

            def build_toolkit(native):
                provider.write_text(public + (engine if native else ""))
                subprocess.run(["c++", "-shared", "-fPIC", provider, "-Wl,-soname," + verify.TOOLKIT,
                                "-o", lib], check=True)

            build_toolkit(True)
            subprocess.run(["c++", consumer, lib, "-o", settings], check=True)
            verify.verify_inline_hdr(prefix)

            # The public ColorComparison API can be available in a stub.
            build_toolkit(False)
            with self.assertRaisesRegex(ValueError, "native ColorComparison engine"):
                verify.verify_inline_hdr(prefix)
            build_toolkit(True)
            verify.verify_inline_hdr(prefix)

            # A built Settings with the fullscreen-only fallback is not
            # evidence that the new inline code was compiled/linked.
            consumer.write_text("namespace cutefish::ui { void ordinaryUi(); } int main(){cutefish::ui::ordinaryUi();return 0;}")
            subprocess.run(["c++", consumer, lib, "-o", settings], check=True)
            with self.assertRaisesRegex(ValueError, "inline ColorComparison consumer"):
                verify.verify_inline_hdr(prefix)

            header.unlink()
            with self.assertRaisesRegex(ValueError, "missing native inline"):
                verify.verify_inline_hdr(prefix)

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
            _, server = compile_link("libwayland-server.so.0", "server")
            good = [("cutefish-framework", "framework", provider), ("cutefish-core", "core", consumer),
                    ("cutefish-settings", "settings", consumer), ("cutefish-compositor", "compositor", server)]
            verify.verify_tags(good)
            for broken in (good + [("unknown-plugin", "plugin", obsolete)], good[:-1], good[1:]):
                with self.subTest(), self.assertRaises(ValueError):
                    verify.verify_tags(broken)


if __name__ == "__main__":
    unittest.main()
