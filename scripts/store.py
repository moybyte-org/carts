#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""Put every release asset index.json names into Moybyte's release bucket,
where its url says it is served: the cart's zip and, for a built cart, its
source bundle, each at carts/<tag>/<asset> of the R2 bucket moybyte-releases,
which https://os.moybyte.com/releases/carts/<tag>/<asset> serves
(validate.STORE; moybyte's functions/releases/).

    python3 scripts/store.py [--dist DIR] [--dry-run]

Each asset is taken from a build, DIR/<id>/<asset> (default build/dist, where
scripts/build.py leaves them), and held to the index's size and sha256 before
anything is sent. One the store already serves with those bytes is skipped,
so a run cut short resumes; one it serves with other bytes is an error, and
nothing is sent: a release's assets never change under their names. One the
index names and no build here holds is an error too, unless the store
already has it, and so is a Lua cart's zip without its scripts' signed chunks
(scripts/build.py makes them with Moybyte's Lua signing key): nothing is
published unsigned.

The upload is `wrangler r2 object put --remote` (WRANGLER, the version
moybyte's tools/release_store.py pins), signed in by `wrangler login` or
CLOUDFLARE_API_TOKEN in the environment. --dry-run checks everything and
prints the commands instead of running them.
"""

import argparse
import os
import shlex
import subprocess
import sys
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from validate import (INDEX, ROOT, STORE, Report, fetch, load, lua_chunks,  # noqa: E402
                      sha256)

BUCKET = "moybyte-releases"
FOLDER = "carts"
WRANGLER = "wrangler@4.160.1"


def assets(index):
    """(cart, asset) for every release asset the index names."""
    for cart in index.get("carts", []):
        for asset in cart.get("assets", []):
            yield cart, asset
        if cart.get("source_asset"):
            yield cart, cart["source_asset"]


def unsigned_lua(cart, asset):
    """Why a Lua cart's zip may not be published, or None: it lacks the signed
    chunk of a script (scripts/build.py without the Lua signing key, or
    --unsigned), whose code a console would then run from RAM."""
    if cart.get("runtime") != "lua" or asset is cart.get("source_asset"):
        return None
    names = sorted(asset.get("files") or ())
    missing = sorted(set(lua_chunks(names)) - set(names))
    if missing:
        return ("%s: built without the Lua signing key (no %s); a published Lua cart "
                "carries its scripts' signed chunks (scripts/build.py)"
                % (asset["name"], ", ".join(missing)))
    return None


def key_of(asset):
    """The asset's object key, from its url under the store."""
    if not asset["url"].startswith(STORE + "/"):
        raise ValueError("%s is not under %s/; run scripts/make_index.py"
                         % (asset["url"], STORE))
    return FOLDER + "/" + asset["url"][len(STORE) + 1:]


def served(asset):
    """True when the store serves the asset's bytes, False when it has none;
    raises ValueError when it serves other bytes."""
    try:
        data = fetch(asset["url"], asset["size"])
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            return False
        raise ValueError("%s: HTTP %d" % (asset["url"], exc.code))
    if len(data) != asset["size"] or sha256(data) != asset["sha256"]:
        raise ValueError("%s is already in the store with other bytes (%d, sha256 %s); "
                         "a release's assets never change under their names"
                         % (asset["url"], len(data), sha256(data)))
    return True


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dist", default=os.path.join(ROOT, "build", "dist"),
                    help="where the builds are, DIR/<id>/<asset> (default build/dist)")
    ap.add_argument("--dry-run", action="store_true",
                    help="check everything, print the uploads instead of running them")
    args = ap.parse_args(argv)
    rep = Report()
    index = load(INDEX, rep)
    if not isinstance(index, dict):
        print("store: %s" % "; ".join(rep.errors), file=sys.stderr)
        return 1
    puts = []
    try:
        for cart, asset in assets(index):
            cid = cart["id"]
            key = key_of(asset)
            if served(asset):
                print("store: %s is served already" % asset["url"])
                continue
            why = unsigned_lua(cart, asset)
            if why:
                raise ValueError(why)
            path = os.path.join(args.dist, cid, asset["name"])
            if not os.path.isfile(path):
                raise ValueError("%s: no build here holds it (%s) and the store has none"
                                 % (key, path))
            with open(path, "rb") as f:
                data = f.read()
            if len(data) != asset["size"] or sha256(data) != asset["sha256"]:
                raise ValueError("%s is %d bytes, sha256 %s; the index says %d bytes, "
                                 "sha256 %s" % (path, len(data), sha256(data),
                                                asset["size"], asset["sha256"]))
            puts.append(["npx", "-y", WRANGLER, "r2", "object", "put",
                         "%s/%s" % (BUCKET, key), "--file", os.path.abspath(path),
                         "--remote"])
    except (ValueError, OSError, urllib.error.URLError) as exc:
        print("store: %s" % exc, file=sys.stderr)
        return 1
    env = dict(os.environ, WRANGLER_SEND_METRICS="false")
    for cmd in puts:
        if args.dry_run:
            print(" ".join(shlex.quote(a) for a in cmd))
            continue
        print("store: %s" % cmd[6])
        if subprocess.call(cmd, env=env) != 0:
            print("store: the upload of %s failed" % cmd[6], file=sys.stderr)
            return 1
    print("store: %d to upload%s" % (len(puts), " (dry run)" if args.dry_run else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
