# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""A compiled cart's native modules: the manifest names its chips in
"moybyte": {"native": [...]}, scripts/build.py builds one module a named chip
(main.<chip>.elf, Moybyte's tools/elf_cart.py) and records it in build.json's
"native", and scripts/validate.py holds the manifest and the cart's zip to
that. Doom's recipe names the C and the flags for them; a Jet cart's builds
its module with moybyte's tools/jet_cart.py, and its source bundle says how.

    python3 -m unittest discover -s tests

Standard library only; nothing here compiles.
"""

import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import build  # noqa: E402
import validate  # noqa: E402

WASM = {"format": "moy-2", "title": "T", "runtime": "wasm", "main": "main.wasm", "memory": 2}
META = {"chips": ["esp32s3", "esp32p4"]}


def _built(*chips):
    return {"native": {c: {"name": "main.%s.elf" % c, "unsigned_size": 1,
                           "unsigned_sha256": "0" * 64} for c in chips}}


class Native(unittest.TestCase):

    def manifest_errors(self, manifest):
        rep = validate.Report()
        validate.check_manifest("t", manifest, rep)
        return rep.errors

    def test_a_wasm_cart_names_its_native_chips(self):
        self.assertEqual(self.manifest_errors(
            dict(WASM, moybyte={"native": ["esp32s3", "esp32p4"]})), [])
        self.assertEqual(build.native_chips(dict(WASM, moybyte={"native": ["esp32p4"]})),
                         ["esp32p4"])
        self.assertEqual(build.native_chips(WASM), [])

    def test_native_chips_are_known_chips_each_once(self):
        for native in (["esp32c3"], [], ["esp32s3", "esp32s3"], "esp32s3"):
            self.assertTrue(self.manifest_errors(dict(WASM, moybyte={"native": native})),
                            native)

    def test_only_a_compiled_cart_has_native_modules(self):
        lua = {"format": "moy-2", "title": "T", "runtime": "lua", "main": "main.lua",
               "moybyte": {"native": ["esp32s3"]}}
        self.assertTrue(any("native" in e for e in self.manifest_errors(lua)))

    def test_the_zip_holds_each_named_chip_s_module(self):
        rep = validate.Report()
        got = validate.native_modules(dict(WASM, moybyte={"native": ["esp32s3", "esp32p4"]}),
                                      META, _built("esp32s3", "esp32p4"), "t", rep)
        self.assertEqual(rep.errors, [])
        self.assertEqual(got, ["main.esp32s3.elf", "main.esp32p4.elf"])

    def test_a_module_the_build_did_not_record_is_an_error(self):
        rep = validate.Report()
        validate.native_modules(dict(WASM, moybyte={"native": ["esp32s3", "esp32p4"]}),
                                META, _built("esp32s3"), "t", rep)
        self.assertEqual(len(rep.errors), 1)
        self.assertIn("esp32p4", rep.errors[0])

    def test_a_recorded_module_the_manifest_does_not_name_is_an_error(self):
        rep = validate.Report()
        validate.native_modules(WASM, META, _built("esp32s3"), "t", rep)
        self.assertEqual(len(rep.errors), 1)

    def test_a_native_chip_outside_the_cart_s_chips_is_an_error(self):
        rep = validate.Report()
        validate.native_modules(dict(WASM, moybyte={"native": ["esp32p4"]}),
                                {"chips": ["esp32s3"]}, _built("esp32p4"), "t", rep)
        self.assertEqual(len(rep.errors), 1)

    def test_doom_s_recipe_names_the_flags_of_its_native_modules(self):
        recipe = build.load_recipe("doom")
        flags = recipe.native_cflags(1)
        self.assertIn("-DDG_ZONE_MB=1", flags)
        self.assertFalse([f for f in flags if f.startswith("-O")],
                         "the optimisation level is elf_cart's, per chip")
        wraps = [f for f in flags if f.startswith("-Wl,")]
        self.assertEqual(wraps, ["-Wl," + ",".join("--wrap=" + w for w in recipe.NATIVE_WRAP)])

    def test_the_bundle_says_whose_the_native_build_path_is(self):
        recipe = build.load_recipe("doom")
        meta = {"id": "doom", "licence": {"spdx": "GPL-2.0-or-later", "file": "NOTICE"}}
        paths = list(build.MOYBYTE_FILES) + list(build.MOYBYTE_NATIVE_FILES) + [
            "sdk/src/moycart.c", "sdk/libc/lc_stdio.c"]
        groups = {name: ps for name, ps, _notes in
                  build._licence_groups(meta, {"sources": {}}, recipe, paths)}
        mit = groups["MIT (Moybyte)"]
        for p in ("tools/elf_cart.py", "tools/elf_xip.py", "sdk/src/moycart.c",
                  "sdk/libc/lc_stdio.c", "tools/wasm_module.py", "tools/key_source.py"):
            self.assertIn("moybyte/" + p, mit)
        fsl = groups["FSL-1.1-MIT (Moybyte)"]
        self.assertEqual(sorted(fsl), ["moybyte/native/moy_elf/moy_elf.h",
                                       "moybyte/native/moy_net/moy_ota.h",
                                       "moybyte/native/os_calls.json",
                                       "moybyte/runtime/carts/rsa_check.py"])
        libmoy = groups["MIT (moy-spec's libmoy, vendored into Moybyte)"]
        self.assertIn("moybyte/native/moy_gfx/libmoy/moy_canvas.c", libmoy)
        everything = {p for ps in groups.values() for p in ps}
        for p in paths:
            if p.startswith("LICENSES/"):
                continue
            self.assertIn("moybyte/" + p, everything, p)


    def test_a_recipe_s_own_native_build_is_the_bundle_s_rebuild(self):
        """A C++ cart's native module is its recipe's build ("native":
        {"module"}, Jet's through moybyte's jet_cart.py): the bundle's README
        gives that build's line once a chip, unsigned, and where it leaves
        each module."""
        recipe = build.load_recipe("teapot")
        meta = {"id": "teapot", "name": "Jet Teapot", "release": "teapot-v9",
                "folder": "teapot.moy", "licence": {"spdx": "MIT", "file": "LICENSES.txt"}}
        made = {"rebuild": {"lines": ["make it"], "wasm": "out/teapot.moy/main.wasm"},
                "native": {"module": None, "rebuild": {
                    "lines": ["python3 moybyte/tools/jet_cart.py out --cart teapot "
                              "--native {chip} --unsigned"],
                    "modules": "out/teapot.moy/"}}}
        native = _built("esp32s3", "esp32p4")["native"]
        text = build.bundle_readme(meta, "0" * 40, made, "0" * 64, {}, "r", recipe, native)
        for chip in ("esp32s3", "esp32p4"):
            self.assertIn("jet_cart.py out --cart teapot --native %s --unsigned" % chip, text)
        self.assertIn("which leaves each in out/teapot.moy/.", text)
        self.assertNotIn("elf_cart.py module", text)


if __name__ == "__main__":
    unittest.main()
