# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""The index maker (scripts/make_index.py): an entry from build.json, a cart
not built here kept as the index has it, and the fields read from the
repository on every run -- the cover, the listing, the mirrors -- built or not.

    python3 -m unittest discover -s tests

Each case writes a small repository with one Lua cart, carts/blink/, in a
temporary folder. Standard library only.
"""

import contextlib
import hashlib
import io
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zlib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

import make_index  # noqa: E402
import validate  # noqa: E402

ID = "blink"


def png(w, h):
    """An indexed PNG of one palette entry, every pixel 0."""
    def chunk(tag, body):
        return struct.pack(">I", len(body)) + tag + body + struct.pack(
            ">I", zlib.crc32(tag + body) & 0xFFFFFFFF)
    rows = b"".join(b"\0" + bytes(w) for _ in range(h))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 3, 0, 0, 0))
            + chunk(b"PLTE", b"\0\0\0") + chunk(b"IDAT", zlib.compress(rows))
            + chunk(b"IEND", b""))


def sha(data):
    return hashlib.sha256(data).hexdigest()


class Index(unittest.TestCase):

    def setUp(self):
        self.root = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.root)
        self.cart = os.path.join(self.root, "carts", ID)
        os.makedirs(self.cart)
        self.write("LICENSE.txt", b"MIT, by the test.\n")
        self.meta = {"id": ID, "name": "Blink", "version": 1, "release": "blink-v1",
                     "folder": "blink.moy", "licence": {"spdx": "MIT", "file": "LICENSE.txt"}}
        self.manifest = {"format": "moy-1", "title": "Blink", "runtime": "lua",
                         "main": "main.lua"}
        self.save()
        self.dist = os.path.join(self.root, "build", "dist", ID)
        os.makedirs(self.dist)
        with open(os.path.join(self.dist, "build.json"), "w") as f:
            json.dump({"id": ID, "commit": "a" * 40,
                       "asset": {"name": "blink.moy.zip", "size": 10, "sha256": "b" * 64},
                       "files": {"main.lua": {"size": 1, "sha256": "c" * 64}}}, f)

    def write(self, name, data):
        with open(os.path.join(self.cart, name), "wb") as f:
            f.write(data)

    def save(self):
        self.write("cart.json", json.dumps(self.meta).encode())
        self.write("manifest.json", json.dumps(self.manifest).encode())

    def unbuild(self):
        os.remove(os.path.join(self.dist, "build.json"))

    def run_maker(self):
        with contextlib.redirect_stdout(io.StringIO()):
            index = make_index.write_index(self.root)
        with open(os.path.join(self.root, "index.json")) as f:
            self.assertEqual(json.load(f), index)
        return index["carts"][0] if index["carts"] else None

    def raw(self):
        with open(os.path.join(self.root, "index.json"), "rb") as f:
            return f.read()

    def test_an_entry_from_build_json(self):
        entry = self.run_maker()
        url = "%s/blink-v1/blink.moy.zip" % validate.STORE
        self.assertEqual((entry["runtime"], entry["memory"], entry["chips"]), ("lua", None, []))
        self.assertEqual(entry["licence"]["name"], "MIT License")
        self.assertEqual(entry["licence"]["url"], "carts/blink/LICENSE.txt")
        self.assertEqual(entry["assets"][0]["url"], url)
        self.assertEqual(entry["assets"][0]["mirror"], "releases/blink-v1/blink.moy.zip")
        self.assertEqual(entry["source"], "https://os.moybyte.com/carts/#blink")
        self.assertEqual(entry["release"], url)
        self.assertEqual(list(entry["assets"][0]), ["name", "url", "mirror", "size", "sha256",
                                                    "files"])
        self.assertNotIn("source_asset", entry)
        self.assertNotIn("cover", entry)

    def test_a_cart_not_built_here_keeps_its_entry_byte_for_byte(self):
        self.run_maker()
        first = self.raw()
        self.unbuild()
        self.run_maker()
        self.assertEqual(self.raw(), first)

    def test_a_kept_entry_s_links_move_to_os_moybyte_com(self):
        self.run_maker()
        with open(os.path.join(self.root, "index.json")) as f:
            index = json.load(f)
        github = "https://github.com/moybyte-org/carts"
        index["carts"][0]["source"] = "%s/tree/%s/carts/%s" % (github, "a" * 40, ID)
        index["carts"][0]["release"] = "%s/releases/tag/blink-v1" % github
        with open(os.path.join(self.root, "index.json"), "w") as f:
            json.dump(index, f)
        self.unbuild()
        entry = self.run_maker()
        self.assertEqual(entry["source"], validate.shelf_link(ID))
        self.assertEqual(entry["release"], entry["assets"][0]["url"])

    def test_the_schema_refuses_a_link_off_os_moybyte_com(self):
        entry = self.run_maker()
        github = "https://github.com/moybyte-org/carts"
        for key, value in (("home", github), ("source", github + "/tree/main/carts/blink"),
                           ("release", github + "/releases/tag/blink-v1")):
            index = {"version": 1, "name": "x", "home": validate.HOME, "carts": [dict(entry)]}
            if key == "home":
                index["home"] = value
            else:
                index["carts"][0][key] = value
            rep = validate.Report()
            validate.check_schema(index, rep)
            self.assertTrue(any(key in e for e in rep.errors), (key, rep.errors))

    def test_a_cart_neither_built_nor_indexed_is_left_out(self):
        self.unbuild()
        self.assertIsNone(self.run_maker())

    def test_the_cover_is_read_every_run_built_or_not(self):
        self.run_maker()
        self.unbuild()
        cover = png(128, 128)
        self.write("cover.png", cover)
        entry = self.run_maker()
        self.assertEqual(entry["cover"], {"url": "carts/blink/cover.png", "size": len(cover),
                                          "sha256": sha(cover), "w": 128, "h": 128})
        keys = list(entry)
        self.assertEqual(keys[keys.index("licence") + 1], "cover")
        os.remove(os.path.join(self.cart, "cover.png"))
        self.assertNotIn("cover", self.run_maker())

    def test_a_cover_outside_the_profile_stops_the_index(self):
        self.write("cover.png", png(127, 128))
        with self.assertRaisesRegex(make_index.IndexProblem, "moy build"):
            make_index.write_index(self.root, log=lambda _msg: None)
        self.assertFalse(os.path.exists(os.path.join(self.root, "index.json")))

    def test_the_listing_is_read_as_a_host_reads_it_after_the_name(self):
        self.manifest.update(description="é" * 130 + "\x01tail", genre="rpg",
                             tags=["ok", "BAD", "ok", "x-1", "a", "b", "c", "d", "e", "f"])
        self.save()
        entry = self.run_maker()
        self.assertEqual(entry["description"], "é" * 120)
        self.assertEqual(entry["genre"], "rpg")
        self.assertEqual(entry["tags"], ["ok", "x-1", "a", "b", "c", "d"])
        self.assertEqual(list(entry)[:5], ["id", "name", "description", "genre", "tags"])
        self.unbuild()
        self.manifest.update(genre="nope", tags="x")
        del self.manifest["description"]
        self.save()
        entry = self.run_maker()
        for key in ("description", "genre", "tags"):
            self.assertNotIn(key, entry)

    def test_the_api_level_and_nothing_else_of_moybyte(self):
        self.manifest["moybyte"] = {"type": "app", "permissions": ["prefs"], "api": 3}
        self.save()
        entry = self.run_maker()
        self.assertEqual(entry["moybyte"], {"api": 3})
        keys = list(entry)
        self.assertEqual(keys[keys.index("chips") + 1], "moybyte")
        rep = validate.Report()
        validate.check_schema({"version": 1, "name": "x", "home": validate.HOME,
                               "carts": [entry]}, rep)
        self.assertEqual(rep.errors, [])
        self.unbuild()
        del self.manifest["moybyte"]["api"]
        self.save()
        self.assertNotIn("moybyte", self.run_maker())

    def test_an_api_level_that_is_no_level_stops_the_index(self):
        self.manifest["moybyte"] = {"api": "2"}
        self.save()
        with self.assertRaisesRegex(make_index.IndexProblem, "API level"):
            make_index.write_index(self.root, log=lambda _msg: None)

    def test_an_external_mirror_is_cart_jsons_built_or_not(self):
        self.write("game.txt", b"The game.dat licence.\n")
        ext = {"path": "game.dat", "size": 4, "sha256": "d" * 64, "mirror": "files/blink/game.dat",
               "licence": {"name": "The game.dat licence", "file": "game.txt"},
               "archive": {"urls": ["https://example.invalid/pkg.tar.gz"], "format": "tar.gz",
                           "size": 5, "sha256": "e" * 64, "member": "pkg/game.dat"}}
        self.meta["external"] = [ext]
        self.save()
        got = self.run_maker()["external"][0]
        self.assertEqual(list(got), ["path", "size", "sha256", "mirror", "licence", "archive"])
        self.assertEqual(got["mirror"], "files/blink/game.dat")
        self.unbuild()
        del ext["mirror"]
        self.save()
        self.assertNotIn("mirror", self.run_maker()["external"][0])


if __name__ == "__main__":
    unittest.main()
