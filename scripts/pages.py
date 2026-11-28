#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""Assemble the site that serves this repository's shelf: index.json, the
files it names beside it, and a checked copy of every release asset and
external file it names a mirror for, in one folder any static host serves.

    python3 scripts/pages.py [--out _site] [--dist DIR]
    python3 scripts/sign_index.py _site/index.json    # then sign it

Moybyte's site serves the folder at https://os.moybyte.com/carts/ (moybyte's
tools/site_local.sh --carts), the index there being Get Carts' default.
Every path the index names relative to itself is a file of this repository
-- the licence texts, the covers -- copied as it is, and the index itself is
copied byte for byte, for sign_index.py to sign.

A release asset's url is Moybyte's release bucket (validate.STORE,
scripts/store.py), whose answers carry `Access-Control-Allow-Origin: *`; the
index also names a second copy beside it, its "mirror" (moy-spec's
cartindex.py says how the field works), at releases/<tag>/<asset>, which a
browser console reads first. This writes those copies: each asset is taken
from a build of this checkout, DIR/<id>/<asset> (default build/dist, where
scripts/build.py leaves them), or else downloaded from its url, and held to
the index's size and sha256 either way; one that does not match is an
error, and nothing is written. An asset neither here nor in the store yet
(its url answers 404) means the index is ahead of its release: nothing is
written, so the site keeps what it had until the release is uploaded.

An external file with a "mirror" (cart.json's, files/<id>/<path>) is one
whose licence lets this repository give it away -- Doom's shareware WAD, which
id's licence lets anyone copy and give to others, unmodified and for nothing.
It never enters git: this downloads its publisher's archive from the index's
urls, holds the archive to the index's size and sha256, takes the member out,
holds that to the file's own size and sha256, and writes it at its mirror,
with its licence text -- the index's, checked by sha256 -- beside it as
<mirror>.txt. The site serves it unmodified and free; nothing here sells it,
and no console comes with it. An archive no url answers for is an error, and
nothing is written.

The folder --out names is replaced whole: it must be absent, empty, or a site
this wrote before (an index.json at its top). Writes ready=true or ready=false
to $GITHUB_OUTPUT when there is one. Python 3.8 or newer, standard library
only.
"""

import argparse
import io
import os
import shutil
import sys
import tarfile
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from validate import INDEX, ROOT, Report, fetch, load, sha256  # noqa: E402


def say_ready(ready):
    out = os.environ.get("GITHUB_OUTPUT")
    if out:
        with open(out, "a") as f:
            f.write("ready=%s\n" % ("true" if ready else "false"))


def external_copy(cart, ext):
    """(mirror, the file's bytes, licence path, licence bytes) for an external
    file the index names a mirror for, each checked; raises ValueError."""
    mirror = ext.get("mirror")
    if not isinstance(mirror, str) or mirror != "files/%s/%s" % (cart.get("id"), ext.get("path")):
        raise ValueError("%s's %s: the mirror %r is not files/%s/%s"
                         % (cart.get("id"), ext.get("path"), mirror, cart.get("id"),
                            ext.get("path")))
    arc = ext["archive"]
    data, why = None, []
    for url in arc["urls"]:
        try:
            data = fetch(url, arc["size"])
        except (urllib.error.URLError, OSError) as exc:
            why.append("%s: %s" % (url, exc))
            continue
        if len(data) == arc["size"] and sha256(data) == arc["sha256"]:
            break
        why.append("%s is %d bytes, sha256 %s; the index says %d bytes, sha256 %s"
                   % (url, len(data), sha256(data), arc["size"], arc["sha256"]))
        data = None
    if data is None:
        raise ValueError("no archive of %s: %s" % (ext["path"], "; ".join(why)))
    if arc.get("format") != "tar.gz":
        raise ValueError("%s: archive format %r" % (ext["path"], arc.get("format")))
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        try:
            member = tar.getmember(arc["member"])
        except KeyError:
            raise ValueError("the archive has no %s" % arc["member"])
        if not member.isfile():
            raise ValueError("%s in the archive is not a file" % arc["member"])
        body = tar.extractfile(member).read()
    if len(body) != ext["size"] or sha256(body) != ext["sha256"]:
        raise ValueError("%s is %d bytes, sha256 %s; the index says %d bytes, sha256 %s"
                         % (arc["member"], len(body), sha256(body), ext["size"],
                            ext["sha256"]))
    lic = ext["licence"]
    with open(os.path.join(ROOT, *lic["url"].split("/")), "rb") as f:
        text = f.read()
    if len(text) != lic["size"] or sha256(text) != lic["sha256"]:
        raise ValueError("%s is not the licence text the index names" % lic["url"])
    return mirror, body, mirror + ".txt", text


def is_url(ref):
    return ref.startswith(("https://", "http://"))


def repo_refs(index):
    """Every path the index names relative to itself that is not a mirror:
    the files of this repository the site serves beside it."""
    refs = set()

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "url" and isinstance(value, str) and not is_url(value):
                    refs.add(value)
                else:
                    walk(value)
        elif isinstance(node, list):
            for value in node:
                walk(value)
    walk(index.get("carts", []))
    return sorted(refs)


def asset_copy(cart, asset, dist):
    """The asset's bytes, from `dist` or else its url, checked; None when
    neither has it yet. Raises ValueError for one that does not match."""
    local = os.path.join(dist, str(cart.get("id")), asset["name"])
    if os.path.isfile(local):
        where = local
        with open(local, "rb") as f:
            data = f.read()
    else:
        where = asset["url"]
        try:
            data = fetch(where, asset["size"])
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            raise ValueError("%s: HTTP %d" % (where, exc.code))
        except (urllib.error.URLError, OSError) as exc:
            raise ValueError("%s: %s" % (where, exc))
    if len(data) != asset["size"] or sha256(data) != asset["sha256"]:
        raise ValueError("%s is %d bytes, sha256 %s; the index says %d bytes, sha256 %s"
                         % (where, len(data), sha256(data), asset["size"], asset["sha256"]))
    return where, data


def fresh(out):
    """Empty `out` for a new site, refusing a folder this did not write."""
    if os.path.isdir(out) and os.listdir(out):
        if not os.path.isfile(os.path.join(out, "index.json")):
            raise ValueError("%s is not empty and holds no index.json: not a site this "
                             "wrote, so it is left as it is" % out)
        shutil.rmtree(out)
    os.makedirs(out, exist_ok=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=os.path.join(ROOT, "_site"),
                    help="the site's folder, replaced whole (default _site)")
    ap.add_argument("--dist", default=os.path.join(ROOT, "build", "dist"),
                    help="where the builds are, DIR/<id>/<asset> (default build/dist)")
    args = ap.parse_args(argv)
    rep = Report()
    index = load(INDEX, rep)
    if not isinstance(index, dict):
        print("pages: %s" % "; ".join(rep.errors), file=sys.stderr)
        return 1
    waiting = []
    written = []
    for cart in index.get("carts", []):
        for asset in cart.get("assets", []):
            mirror = asset.get("mirror")
            if not isinstance(mirror, str) or not mirror.startswith("releases/") \
                    or ".." in mirror.split("/"):
                print("pages: %s's asset %s has no mirror under releases/; run "
                      "scripts/make_index.py" % (cart.get("id"), asset.get("name")),
                      file=sys.stderr)
                return 1
            try:
                got = asset_copy(cart, asset, args.dist)
            except ValueError as exc:
                print("pages: %s" % exc, file=sys.stderr)
                return 1
            if got is None:
                waiting.append(asset["url"])
                continue
            written.append((mirror, got[1], got[0]))
        for ext in cart.get("external", []):
            if "mirror" not in ext:
                continue
            try:
                mirror, body, beside, text = external_copy(cart, ext)
            except (ValueError, OSError, tarfile.TarError) as exc:
                print("pages: %s" % exc, file=sys.stderr)
                return 1
            written += [(mirror, body, ext["archive"]["urls"][0]), (beside, text, ext["licence"]["url"])]
    if waiting:
        print("pages: not assembling -- the index names assets neither built here nor "
              "in the store yet:\n  %s" % "\n  ".join(waiting))
        say_ready(False)
        return 0
    for ref in repo_refs(index):
        if ".." in ref.split("/") or ref.startswith("/"):
            print("pages: %r is not a path beside the index" % ref, file=sys.stderr)
            return 1
        with open(os.path.join(ROOT, *ref.split("/")), "rb") as f:
            written.append((ref, f.read(), ref))
    with open(INDEX, "rb") as f:
        written.append(("index.json", f.read(), "index.json"))
    try:
        fresh(args.out)
    except ValueError as exc:
        print("pages: %s" % exc, file=sys.stderr)
        return 1
    for rel, data, source in written:
        path = os.path.join(args.out, *rel.split("/"))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        print("pages: %s (%d bytes, from %s)" % (rel, len(data), source))
    say_ready(True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
