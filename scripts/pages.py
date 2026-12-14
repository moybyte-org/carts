#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""Assemble the site that serves this repository's shelf: index.json, the
files it names beside it, and a checked copy of every release asset and
external file it names a mirror for, in one folder any static host serves.

    python3 scripts/pages.py [--out _site] [--dist DIR]
    python3 ../moybyte/tools/ota_sign.py sign-index _site/index.json --key KEY    # then sign it

Moybyte's site serves the folder at https://os.moybyte.com/carts/ (moybyte's
tools/site_local.sh --carts), the index there being Get Carts' default.
Every path the index names relative to itself is a file of this repository
-- the licence texts, the covers -- copied as it is, and the index itself is
copied byte for byte, for Moybyte's release key to sign. Beside it, index.html is the
shelf for a person: each cart's cover, name, version, licence and
description (the index's, or else the first paragraph of the cart's
README.md), and how to install it. Each cart's entry is anchored at its id,
which makes it the "source" the index names for the cart (validate.HOME#<id>).

A release asset's url is Moybyte's release bucket (validate.STORE,
scripts/store.py), whose answers carry `Access-Control-Allow-Origin: *`; the
index also names a second copy beside it, its "mirror" (scripts/make_index.py
says how the field works), at releases/<tag>/<asset>, which a browser
console reads first. This writes those copies: each asset is taken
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
import html
import io
import os
import re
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


def blurb(cart):
    """A cart's description: the index's, or else the first paragraph of its
    README.md, as plain text without its licence pointer."""
    if isinstance(cart.get("description"), str):
        return cart["description"]
    try:
        with open(os.path.join(ROOT, "carts", cart["id"], "README.md"), encoding="utf-8") as f:
            paras = re.split(r"\n\s*\n", f.read())
    except OSError:
        return ""
    para = next((p for p in paras if p.strip() and not p.lstrip().startswith(("#", "|"))), "")
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", " ".join(para.split()))
    text = text.replace("`", "").replace(" -- ", " \u2014 ")
    return re.sub(r"\s*\S+, see \S+$", "", text).strip()


RUNTIMES = {"wasm": "compiled", "lua": "Lua", "theme": "theme"}
CHIPS = {"esp32s3": "ESP32-S3", "esp32p4": "ESP32-P4", "esp32c3": "ESP32-C3"}

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Moybyte carts</title>
<style>
:root{--bg:#f6f4ef;--fg:#1d1b18;--mute:#5d5850;--card:#fffdf8;--line:#ddd7cc;--accent:#b4441c}
@media (prefers-color-scheme:dark){:root{--bg:#16140f;--fg:#ece7dd;--mute:#a59e91;--card:#201d17;--line:#38332a;--accent:#f08a5d}}
body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.5 system-ui,sans-serif}
main{max-width:46rem;margin:0 auto;padding:2rem 16px 3rem}
h1{font-size:1.8rem;margin:0 0 .25rem}
a{color:var(--accent)}
p.lead,footer{color:var(--mute)}
code{font-size:.9em;background:var(--card);border:1px solid var(--line);border-radius:4px;padding:0 .25em;overflow-wrap:anywhere}
ul{list-style:none;padding:0;margin:1.5rem 0}
li{display:flex;gap:1rem;background:var(--card);border:1px solid var(--line);border-radius:8px;padding:1rem;margin:0 0 .75rem}
li img{width:64px;height:64px;image-rendering:pixelated;flex:none;border-radius:4px}
h2{font-size:1.15rem;margin:0}
.meta{color:var(--mute);font-size:.9rem;margin:.1rem 0 .4rem}
li p{margin:0}
</style></head>
<body><main>
<h1>Moybyte carts</h1>
<p class="lead">Free carts for <a href="https://os.moybyte.com/">Moybyte</a> consoles. Each is under the licence in its own folder, and none comes preinstalled.</p>
<p>On a console, open <b>Get Carts</b>: this shelf is its default. With <a href="https://spec.moybyte.com/">moy</a>: <code>moy install --index https://os.moybyte.com/carts/index.json ID FOLDER</code>.</p>
<ul>
%s
</ul>
<footer>The list a console reads is <a href="index.json">index.json</a>. Moybyte signs it once every cart on it has been checked, and a console refuses the list if that signature does not match.</footer>
</main></body></html>
"""


def shelf_page(index):
    """index.html: the shelf for a person, from the index's entries."""
    rows = []
    for cart in index.get("carts", []):
        e = lambda v: html.escape(str(v), quote=True)  # noqa: E731
        cover = cart.get("cover") or {}
        lic = cart.get("licence") or {}
        meta = ["version %s" % e(cart.get("version")),
                RUNTIMES.get(cart.get("runtime"), e(cart.get("runtime")))]
        chips = [CHIPS.get(c, e(c)) for c in cart.get("chips", [])]
        if chips:
            meta.append(" and ".join([", ".join(chips[:-1]), chips[-1]] if len(chips) > 1 else chips))
        if lic.get("url"):
            meta.append('<a href="%s">%s</a>' % (e(lic["url"]), e(lic.get("spdx", "licence"))))
        rows.append('<li id="%s">%s<div><h2>%s</h2><p class="meta">%s &middot; id <code>%s</code>'
                    '</p><p>%s</p></div></li>'
                    % (e(cart.get("id")),
                       '<img src="%s" alt="">' % e(cover["url"]) if cover.get("url") else "",
                       e(cart.get("name")), " &middot; ".join(meta), e(cart.get("id")),
                       e(blurb(cart))))
    return (PAGE % "\n".join(rows)).encode("utf-8")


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
    written.append(("index.html", shelf_page(index), "index.json"))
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
