#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""Write index.json: every cart this repository offers, and how to install it.

    python3 scripts/make_index.py          # after scripts/build.py <id>

This is moy's index maker (`moy index`, moy-spec's cartindex.py), which every
Moybyte carts repository shares, run on this repository with its name, its
home and its MIRROR folder: each release asset is named again at
releases/<tag>/<asset>, where scripts/pages.py puts a checked copy beside the
index for browsers. An external file's mirror is the one its cart.json names
(files/<id>/<path>), which pages.py puts there too. It finds moy the way
install.py does.

moy names a release asset under the home's GitHub release downloads; this
repository's releases are served from Moybyte's release bucket instead
(validate.STORE/<tag>/<asset>, scripts/store.py), so every asset url moy
wrote under the home is rewritten to the store's, the rest of the file byte
for byte as moy wrote it.
"""

import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from install import find_moy  # noqa: E402
from validate import INDEX, STORE  # noqa: E402

NAME = "Moybyte carts"
HOME = "https://github.com/moybyte-org/carts"
MIRROR = "releases"
DOWNLOAD = HOME + "/releases/download/"


def to_store(text):
    """index.json's text with every asset url under the home's release
    downloads moved to the store; a JSON string, so a plain replace of the
    quoted prefix touches nothing else."""
    return text.replace(json.dumps(DOWNLOAD)[:-1], json.dumps(STORE + "/")[:-1])


def main():
    moy = find_moy()
    if moy is None:
        print("make_index: this is moy's index maker, and moy is not here (see "
              "install.py)", file=sys.stderr)
        return 2
    code = subprocess.call(moy + ["index", ROOT, "--name", NAME, "--home", HOME,
                                  "--mirror", MIRROR])
    if code:
        return code
    with open(INDEX, encoding="utf-8") as f:
        text = f.read()
    with open(INDEX, "w", encoding="utf-8", newline="\n") as f:
        f.write(to_store(text))
    return 0


if __name__ == "__main__":
    sys.exit(main())
