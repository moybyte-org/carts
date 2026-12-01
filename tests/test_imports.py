# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""Every compiled cart here imports the console's verbs at the types the
console registers them. A console links an import by name AND type, so a
cart whose C still declares a verb at an older type -- Doom's touch(out)
after moy-spec's level 2 made it touch(i, out) -- builds clean and is
refused on every console at its load.

The table is Moybyte's (native/moycore/libmoy/moy_wasm.c's NATIVES, each
row a name and its WAMR signature) at TABLE_COMMIT, read from a moybyte
checkout ($MOYBYTE, else the one beside this repository, scripts/build.py's
--moybyte default) or, when that has no such commit, from GitHub; the test
skips when neither answers.
Bump TABLE_COMMIT when the table changes a type, and rebuild the carts it
names.

Read from the sources: in each carts/<id>/ whose manifest says "runtime":
"wasm", every MOY("name") / MOY_IMPORT(name) declaration of a verb the table
has that the cart's code calls (a declaration nothing calls emits no
import), and every one in a copy of the SDK's header (moy_cart.h), is held
to the row's arity and value types (a WAMR `*`, `~` or `$` is one i32).

    python3 -m unittest discover -s tests
"""

import json
import os
import re
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import build  # noqa: E402

# A moybyte commit whose table is level 2's: touch(i, out) at (ii)i.
TABLE_COMMIT = "d0ace5133f67a11a5ed01762af19282b62cd60db"
TABLE_PATH = "native/moycore/libmoy/moy_wasm.c"

# `MOY(name) ret fn(params);` and `ret fn(params) MOY(name);`
DECL = re.compile(r'\bMOY(?:_IMPORT)?\(\s*"?(\w+)"?\s*\)\s*([\w\s\*]+?)\s*\b(\w+)\s*\(([^)]*)\)\s*;')
DECL_AFTER = re.compile(r'([\w\*]+[ \t\*]+)\b(\w+)\s*\(([^)]*)\)\s*MOY(?:_IMPORT)?\(\s*"?(\w+)"?\s*\)\s*;')
SOURCE = (".c", ".h", ".cpp", ".hpp")


def table():
    """{name: WAMR signature} of the console's import table, or None."""
    checkout = os.environ.get("MOYBYTE") or os.path.join(os.path.dirname(ROOT), "moybyte")
    r = subprocess.run(["git", "-C", checkout, "show", "%s:%s" % (TABLE_COMMIT, TABLE_PATH)],
                       capture_output=True)
    if r.returncode == 0:
        src = r.stdout.decode("utf-8")
    else:
        try:
            src = build._download("https://raw.githubusercontent.com/%s/%s/%s"
                                  % (build.MOYBYTE_REPO, TABLE_COMMIT, TABLE_PATH)).decode("utf-8")
        except Exception:  # noqa: BLE001 -- no network, or the commit is not there
            return None
    block = src[src.index("static const NativeSymbol NATIVES[] = {"):]
    block = block[:block.index("};")]
    return dict(re.findall(r'\{"(\w+)",\s*FN\(w_\w+\),\s*"([^"]*)"', block))


def compiled_carts():
    """{id: [source paths]} of each compiled cart's tracked sources."""
    out = subprocess.run(["git", "ls-files", "--", "carts"], cwd=ROOT, check=True,
                         capture_output=True, text=True).stdout.split()
    carts = {}
    for p in out:
        cid = p.split("/")[1]
        manifest = os.path.join(ROOT, "carts", cid, "manifest.json")
        if not p.endswith(SOURCE) or not os.path.isfile(manifest):
            continue
        with open(manifest) as f:
            if json.load(f).get("runtime") == "wasm":
                carts.setdefault(cid, []).append(p)
    return carts


def _value(c_type):
    t = c_type.strip()
    if "*" in t:
        return "i"
    if re.search(r"\bdouble\b", t):
        return "F"
    if re.search(r"\bfloat\b", t):
        return "f"
    if re.search(r"int64_t|\blong long\b", t):
        return "I"
    return "i"


def signature(ret, params):
    """A C declaration's wasm type, in WAMR's letters."""
    ps = [p.strip() for p in params.split(",")]
    ps = [] if ps == [""] or ps == ["void"] else ps
    args = "".join(_value(re.sub(r"\w+\s*$", "", p) if re.search(r"[\w\*]\s+\**\w+\s*$", p)
                          else p) for p in ps)
    return "(%s)%s" % (args, "" if re.search(r"\bvoid\s*$", ret) else _value(ret))


def declared(rows):
    """[(path, verb, signature)] of each compiled cart's called `moy` verb
    declarations, and every one in its moy_cart.h."""
    out = []
    for files in compiled_carts().values():
        text = {}
        for p in files:
            with open(os.path.join(ROOT, p), encoding="utf-8", errors="replace") as f:
                text[p] = f.read()
        whole = "\n".join(text.values())
        for p, src in text.items():
            found = DECL.findall(src) + [(v, r, fn, ps) for r, fn, ps, v in DECL_AFTER.findall(src)]
            for verb, ret, fn, params in found:
                if verb not in rows:
                    continue
                calls = len(re.findall(r"\b%s\s*\(" % fn, whole))
                defs = len(re.findall(r"\b%s\s*\([^)]*\)\s*[;{]" % fn, whole))
                if calls > defs or os.path.basename(p) == "moy_cart.h":
                    out.append((p, verb, signature(ret, params)))
    return out


class Imports(unittest.TestCase):

    def setUp(self):
        self.rows = table()
        if self.rows is None:
            self.skipTest("no moybyte checkout or network to read the table at %s"
                          % TABLE_COMMIT[:12])

    def test_the_scan_finds_the_carts_imports(self):
        verbs = {v for _, v, _ in declared(self.rows)}
        self.assertLessEqual({"touch", "blit", "cls"}, verbs, sorted(verbs))

    def test_every_called_import_is_declared_at_the_tables_type(self):
        wrong = ["%s: %s %s, the console registers %s" % (p, v, s, self.rows[v])
                 for p, v, s in declared(self.rows)
                 if s != re.sub(r"[*~$]", "i", self.rows[v])]
        self.assertEqual(wrong, [], "\n".join(wrong))

    def test_the_old_touch_is_refused(self):
        self.assertEqual(signature("int32_t", "int32_t *out"), "(i)i")
        self.assertNotEqual(re.sub(r"[*~$]", "i", self.rows["touch"]), "(i)i")


if __name__ == "__main__":
    unittest.main()
