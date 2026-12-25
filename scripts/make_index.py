#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""Write index.json: every cart this repository offers, and how to install it.

    python3 scripts/make_index.py          # after scripts/build.py <id>

The index is Moybyte's store format: a Moybyte console's Get Carts reads it
(moybyte's runtime/carts/cart_index.py), and `moy install` (moy-spec's
cartindex.py, which install.py runs) reads its common fields. Each entry
comes from carts/<id>/cart.json (name, version, release tag, licence, chips,
external files), carts/<id>/manifest.json (runtime, memory) and what
scripts/build.py recorded in build/dist/<id>/build.json (the asset's size,
sha256 and files, the source bundle, the pins). A cart with no build.json
keeps the entry index.json already has, so rebuilding one cart leaves the
others as they are; a cart in neither is left out.

Some fields are the repository's files, served from the shelf's site and not
from a release, so they are read on every run, built or not:

  - the cover, carts/<id>/cover.png (moy-spec SPEC.md 3.6), after the
    licence; one outside the profile (validate.py's cover_problem) stops the
    index, since every console would ignore it;
  - the manifest's description, genre and tags (SPEC.md 3.7), after the name,
    each written as a host reads it -- a genre off the list or a tag off the
    rule dropped, a long description cut -- and left out when absent;
  - the console API level the manifest names (`"moybyte": {"api": N}`), as
    `"moybyte": {"api": N}` after the chips, which a console below it lists
    as needing a newer firmware (moybyte's cart_index.newer_why); nothing
    else of the manifest's `moybyte` object, and nothing when it names no
    level;
  - an external file's "mirror", copied from its entry in cart.json: where
    the shelf's site serves the file bare (files/<id>/<path>), for a file whose
    licence lets this repository give it away. The external's "archive"
    stays, and a reader that cannot have the mirror fetches the archive.

A release asset's "url" is Moybyte's release bucket, STORE/<tag>/<asset name>
(validate.STORE; scripts/store.py puts it there), the canonical copy. Every
release asset also has a MIRROR, releases/<tag>/<asset name>: a second copy
the shelf's site serves beside the index (scripts/pages.py), which a browser
console reads first.

Every link is on os.moybyte.com, as validate.py's schema check holds it: the
index's home is the shelf's page (validate.HOME, which pages.py writes as
the site's index.html), a cart's "source" its entry there (HOME#<id>), and
its "release" its release asset's url in the store. A kept entry gets them
too.

Paths inside the repository (the licence texts, the cover, the mirrors) are
relative to index.json, which is how the shelf's site serves them beside it;
everything else is an absolute URL. The index is held to validate.py's
schema check before it is written.

Python 3.8 or newer, standard library only.
"""

import hashlib
import json
import os
import sys
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

from validate import (COVER_SIZE, HOME, STORE, Report, check_schema, cover_problem,  # noqa: E402
                      shelf_link)

INDEX_VERSION = 1
NAME = "Moybyte carts"
MIRROR = "releases"

SPDX_NAMES = {
    "GPL-2.0-or-later": "GNU General Public License v2.0 or later",
    "GPL-3.0-or-later": "GNU General Public License v3.0 or later",
    "MIT": "MIT License",
    "Apache-2.0": "Apache License 2.0",
    "BSD-3-Clause": "BSD 3-Clause License",
    "CC0-1.0": "Creative Commons Zero v1.0 Universal",
}

# moy-spec SPEC.md 3.7: what a list says about a cart. Each reader below
# degrades a value outside its rule to absent and never raises.
DESCRIPTION_MAX = 240        # bytes of UTF-8
GENRES = ("action", "adventure", "arcade", "music", "platformer", "puzzle",
          "racing", "rpg", "shooter", "sports", "strategy", "toy")
TAGS_MAX = 8
TAG_MAX = 16                 # characters, each one byte
TAG_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789-"


class IndexProblem(Exception):
    pass


def _load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# -- SPEC.md 3.7's listing --------------------------------------------------------

def normalize_description(value):
    """A manifest `description` as a host reads it, or None: its first
    DESCRIPTION_MAX bytes, ending on a character boundary, with control
    characters drawn as spaces. Not a string, or nothing but spaces, is
    absent."""
    if not isinstance(value, str):
        return None
    text = value
    raw = text.encode("utf-8")
    if len(raw) > DESCRIPTION_MAX:
        raw = raw[:DESCRIPTION_MAX]
        lead = len(raw) - 1
        while lead > 0 and (raw[lead] & 0xC0) == 0x80:
            lead -= 1
        b = raw[lead]
        need = 4 if b >= 0xF0 else 3 if b >= 0xE0 else 2 if b >= 0xC0 else 1
        if len(raw) - lead < need:                   # the cut split a character
            raw = raw[:lead]
        text = raw.decode("utf-8")
    text = "".join(" " if ord(c) < 32 or ord(c) == 127 else c for c in text).strip()
    return text or None


def normalize_genre(value):
    """A manifest `genre`, or None when it is not exactly one of GENRES."""
    return value if isinstance(value, str) and value in GENRES else None


def tag_ok(tag):
    """One tag under SPEC.md 3.7's rule: 1-16 of a-z, 0-9 and '-'."""
    return isinstance(tag, str) and 1 <= len(tag) <= TAG_MAX \
        and all(c in TAG_CHARS for c in tag)


def normalize_tags(value):
    """A manifest `tags` as a host reads it: of the first TAGS_MAX entries,
    the ones that are tags, each once, in order. Not an array is no tags."""
    if not isinstance(value, (list, tuple)):
        return []
    out = []
    for tag in value[:TAGS_MAX]:
        if tag_ok(tag) and tag not in out:
            out.append(tag)
    return out


def listing(manifest):
    """The description, genre and tags a manifest gives, as an index entry
    carries them: each read the way a host reads it, and left out when
    absent."""
    out = {}
    desc = normalize_description(manifest.get("description"))
    if desc is not None:
        out["description"] = desc
    genre = normalize_genre(manifest.get("genre"))
    if genre is not None:
        out["genre"] = genre
    tags = normalize_tags(manifest.get("tags"))
    if tags:
        out["tags"] = tags
    return out


# -- one entry ----------------------------------------------------------------------

def _repo_file(root, cart_id, rel, name):
    """A licence reference: a file in carts/<id>/, by URL, size and sha256."""
    path = os.path.join(root, "carts", cart_id, *rel.split("/"))
    with open(path, "rb") as f:
        data = f.read()
    return {"name": name, "url": "carts/%s/%s" % (cart_id, rel), "size": len(data),
            "sha256": hashlib.sha256(data).hexdigest()}


def mirror_path(directory, url):
    """The mirror of the release asset at `url`: DIR/<tag>/<name>, the last two
    segments of its path, STORE/<tag>/<name>."""
    tail = urllib.parse.urlsplit(url).path.rstrip("/").split("/")[-2:]
    return "/".join([directory.strip("/")] + tail)


def cover_entry(root, cart_id):
    """carts/<id>/cover.png as the index names it, or None when there is none."""
    rel = "carts/%s/cover.png" % cart_id
    path = os.path.join(root, *rel.split("/"))
    if not os.path.isfile(path):
        return None
    with open(path, "rb") as f:
        data = f.read()
    why = cover_problem(data)
    if why:
        raise IndexProblem("%s is outside SPEC.md 3.6's profile (%s); `moy build "
                          "carts/%s` rewrites it" % (rel, why, cart_id))
    return {"url": rel, "size": len(data), "sha256": hashlib.sha256(data).hexdigest(),
            "w": COVER_SIZE, "h": COVER_SIZE}


def with_cover(root, entry):
    """`entry` with its cover as the repository has it now: added, replaced,
    or gone."""
    entry = dict(entry)
    entry.pop("cover", None)
    found = cover_entry(root, entry["id"])
    if found is None:
        return entry
    out = {}
    for key, value in entry.items():
        out[key] = value
        if key == "licence":
            out["cover"] = found
    if "cover" not in out:
        out["cover"] = found
    return out


def with_listing(root, entry):
    """`entry` with the description, genre and tags its manifest gives now,
    after its name. A cart with no manifest keeps the entry as it is."""
    path = os.path.join(root, "carts", entry["id"], "manifest.json")
    if not os.path.isfile(path):
        return entry
    found = listing(_load(path))
    out = {}
    for key, value in entry.items():
        if key in ("description", "genre", "tags"):
            continue
        out[key] = value
        if key == "name":
            out.update(found)
    return out


def api_level(manifest):
    """The console API level a manifest names (`moybyte.api`), or None."""
    mb = manifest.get("moybyte")
    return mb.get("api") if isinstance(mb, dict) else None


def with_api(root, entry):
    """`entry` with the API level its manifest names now, after its chips."""
    path = os.path.join(root, "carts", entry["id"], "manifest.json")
    level = api_level(_load(path)) if os.path.isfile(path) else None
    out = {}
    for key, value in entry.items():
        if key == "moybyte":
            continue
        out[key] = value
        if key == "chips" and level is not None:
            out["moybyte"] = {"api": level}
    if level is not None and "moybyte" not in out:
        out["moybyte"] = {"api": level}
    return out


def with_mirror(entry, directory):
    """`entry` with every asset's mirror under `directory` (DIR/<tag>/<name>)."""
    entry = dict(entry)
    assets = []
    for asset in entry.get("assets", []):
        out = {}
        for key, value in asset.items():
            if key == "mirror":
                continue
            out[key] = value
            if key == "url":
                out["mirror"] = mirror_path(directory, value)
        assets.append(out)
    entry["assets"] = assets
    return entry


def external_entry(root, cart_id, ext):
    """An external file's index entry, from its entry in cart.json."""
    return {"path": ext["path"], "size": ext["size"], "sha256": ext["sha256"],
            "licence": _repo_file(root, cart_id, ext["licence"]["file"], ext["licence"]["name"]),
            "archive": ext["archive"]}


def with_external_mirrors(root, entry):
    """`entry` with each external file's mirror as carts/<id>/cart.json names it
    now: added, replaced, or gone."""
    path = os.path.join(root, "carts", entry["id"], "cart.json")
    want = {}
    if os.path.isfile(path):
        for ext in _load(path).get("external", []):
            if ext.get("mirror"):
                want[ext["path"]] = ext["mirror"]
    entry = dict(entry)
    exts = []
    for ext in entry.get("external", []):
        out = {}
        for key, value in ext.items():
            if key == "mirror":
                continue
            out[key] = value
            if key == "sha256" and ext["path"] in want:
                out["mirror"] = want[ext["path"]]
        exts.append(out)
    entry["external"] = exts
    return entry


def index_entry(root, cart_id, built):
    """One cart's index entry, from its cart.json, its manifest and its build."""
    meta = _load(os.path.join(root, "carts", cart_id, "cart.json"))
    manifest = _load(os.path.join(root, "carts", cart_id, "manifest.json"))
    spdx = meta["licence"]["spdx"]
    licence = _repo_file(root, cart_id, meta["licence"]["file"], SPDX_NAMES.get(spdx, spdx))
    licence = dict({"spdx": spdx}, **licence)
    asset = built["asset"]
    download = "%s/%s/" % (STORE, meta["release"])
    entry = {
        "id": meta["id"],
        "name": meta["name"],
        "version": meta["version"],
        "folder": meta["folder"],
        "runtime": manifest.get("runtime", "lua"),
        "memory": manifest.get("memory"),
        "chips": meta.get("chips", []),
        "licence": licence,
        "source": shelf_link(cart_id),
        "release": download + asset["name"],
        "assets": [{
            "name": asset["name"],
            "url": download + asset["name"],
            "size": asset["size"],
            "sha256": asset["sha256"],
            "files": built["files"],
        }],
        "source_asset": None,
        "external": [external_entry(root, cart_id, ext) for ext in meta.get("external", [])],
        "build": {"commit": built["commit"], "keys": built.get("keys", {}),
                  "modules": built.get("modules", {}), "pins": built.get("pins", {})},
    }
    if built.get("native"):
        entry["build"]["native"] = built["native"]
    if built.get("source_asset"):
        entry["source_asset"] = {
            "name": built["source_asset"]["name"],
            "url": download + built["source_asset"]["name"],
            "size": built["source_asset"]["size"],
            "sha256": built["source_asset"]["sha256"],
        }
    else:
        del entry["source_asset"]
    return entry


def with_links(entry):
    """`entry` with its source and release on os.moybyte.com, as index_entry
    writes them: its entry on the shelf's page, and its release asset's url."""
    entry = dict(entry)
    entry["source"] = shelf_link(entry["id"])
    entry["release"] = entry["assets"][0]["url"]
    return entry


# -- the index ----------------------------------------------------------------------

def write_index(root=ROOT, log=print):
    """Write `root`/index.json. Returns the index."""
    path = os.path.join(root, "index.json")
    old = _load(path) if os.path.isfile(path) else {}
    kept = {c["id"]: c for c in old.get("carts", [])}
    carts = []
    carts_dir = os.path.join(root, "carts")
    if not os.path.isdir(carts_dir):
        raise IndexProblem("%s has no carts/ folder" % root)
    for cart_id in sorted(os.listdir(carts_dir)):
        if not os.path.isfile(os.path.join(carts_dir, cart_id, "cart.json")):
            continue
        built = os.path.join(root, "build", "dist", cart_id, "build.json")
        if os.path.isfile(built):
            entry = index_entry(root, cart_id, _load(built))
            log("%s: from %s" % (cart_id, os.path.relpath(built, root)))
        elif cart_id in kept:
            entry = with_links(kept[cart_id])
            log("%s: kept (not built here)" % cart_id)
        else:
            log("%s: not built and not in the index; left out" % cart_id)
            continue
        entry = with_api(root, with_listing(root, with_cover(root, entry)))
        carts.append(with_mirror(with_external_mirrors(root, entry), MIRROR))
    index = {"version": INDEX_VERSION, "name": NAME, "home": HOME, "carts": carts}
    rep = Report()
    check_schema(index, rep)
    if rep.errors:
        raise IndexProblem("the index would not be valid:\n  %s" % "\n  ".join(rep.errors))
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(index, f, indent=2)
        f.write("\n")
    log("wrote %s: %d cart(s)" % (os.path.relpath(path), len(carts)))
    return index


def main():
    try:
        write_index()
    except (IndexProblem, OSError, ValueError, KeyError) as exc:
        print("make_index: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
