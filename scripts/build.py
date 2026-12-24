#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""Build a cart from its recipe, reproducibly.

    python3 scripts/build.py doom               # -> build/dist/doom/
    python3 scripts/build.py doom --twice       # ...then again from scratch; every byte must match
    python3 scripts/build.py doom --moybyte ~/src/moybyte
    python3 scripts/build.py doom --unsigned -o ~/doom-build   # no key needed
    python3 scripts/build.py doom --verify-release doom.moy.zip doom-v4-source.tar.gz

One build for every cart, whatever its licence. A cart is carts/<id>/:
cart.json (what the index says about it), manifest.json and config.json
(copied into the cart byte for byte), its own source and data, recipe.py, and
its licences. This script runs the recipe, compiles and signs one module per
chip with Moybyte's tools/wasm_module.py at MOYBYTE_COMMIT -- and, for each
chip the manifest names in "moybyte": {"native": [...]}, a native module from
the C the recipe names ("native": {"sources", "cflags"}; or its own build,
"native": {"module"}, a C++ cart's) with Moybyte's
tools/elf_cart.py at the same commit and the ESP-IDF toolchain release
NATIVE_TOOLCHAINS pins -- writes SOURCE.txt (every pin the build used), and
packs the folder:

    build/out/<id>/<folder>/          the cart folder, without its external files
    build/dist/<id>/<folder>.zip      the release asset: the cart
    build/dist/<id>/<tag>-source.tar.gz   the release asset: its complete source
    build/dist/<id>/SHA256SUMS        both assets' sha256
    build/dist/<id>/build.json        what scripts/make_index.py reads

Every download and every product stays under build/ (gitignored). No .wasm,
.aot, zip, WAD or key is ever committed.

THE RECIPE is everything one cart's build has that another's has not, so a
cart differs from the next in its own folder and never in a second copy of
this script. `build(ctx, folder)` writes the cart's files into `folder` and
returns {"wasm": main.wasm's bytes, "pins": {...} (what SOURCE.txt names),
"rebuild": {"lines": [...], "wasm": path} (the shell lines, run from the
source bundle's top and ending there, that make main.wasm at `path` from the
bundle alone, with $WASI_SDK standing for wasi-sdk's directory), and
optionally "sources": {path: bytes} (files the bundle carries beside the
repository's, e.g. a fetched upstream as clang saw it)}. A recipe may also
name what its build takes beyond this script's: MOYBYTE_FILES (more of
moybyte, at the same commit) with MOYBYTE_SHA256 (their tree hash) and
MOYBYTE_LICENCES (whose each of them is), and TOOLING (files of this
repository outside carts/<id>/ it imports, which are MIT like this script).

THE MOYBYTE TOOLS are read at a pinned commit, never from a working tree:
from a local moybyte checkout's object store (`git show <commit>:<path>`,
read-only; --moybyte, default ../moybyte) or, when that checkout does not
have the commit, from GitHub at that commit. MOYBYTE_FILES is the module
build path every cart takes -- compile, key, sign -- MIT but for two
generated pin files and moy_ota.h (FSL-1.1-MIT, the trailer's magic), and
checked against MOYBYTE_TREE_SHA256 (a recipe's own MOYBYTE_FILES against
its MOYBYTE_SHA256) before anything imports it; a cart with native modules
adds the native build path (MOYBYTE_NATIVE_FILES and _DIRS: elf_cart.py and
the SDK a module links, MIT like the wasm tools, with libmoy's raster and
two FSL files read for a constant each) against MOYBYTE_NATIVE_TREE_SHA256.
The cart's whole set goes into its source bundle, whose README says whose
each file is. MOYBYTE_CHECK,
device/moy_ota.py (FSL-1.1-MIT), is pinned by its own sha256, kept apart,
and only gives the public keys the signatures are checked against after the
build (read out of its source, never imported); it is never bundled. The
compilers are the ones the tools pin by sha256 (the fork's wamrc release,
whose default build is a module that runs in place: its key's `xip 1`), and
the ESP-IDF's toolchain release NATIVE_TOOLCHAINS names.

SIGNING. The modules are signed with the Moybyte OTA signing key, which
tools/wasm_module.py finds itself ($MOYBYTE_OTA_SIGNING_KEY, else
~/.moybyte-ota-signing-key.pem); this script never reads, prints or copies
it, and each module is checked against the public keys the firmware at
MOYBYTE_COMMIT trusts. RSA PKCS#1 v1.5 signatures are deterministic, so a
rebuild signed with the same key is byte-identical. Without the key,
--unsigned builds the same cart with no signature on its modules: a console
runs it while its owner has Settings -> Unknown sources on, and
`install.py --build <out>` installs it. A module signed with any other key is
refused whatever that setting says, so a build of your own stays unsigned.
--verify-release builds the modules unsigned too and holds the released assets
to them: every file identical, each module this build's module plus a
signature the firmware trusts, and the source bundle's tar identical.

THE SOURCE BUNDLE is the cart's complete source as one file in the release,
so a rebuild does not depend on any other repository staying up: the
recipe's "sources"; carts/<id>/ as committed, its licences with it;
scripts/build.py and the recipe's TOOLING; LICENSE, the tooling's MIT text;
the cart's moybyte files under moybyte/; and a README that says whose each
part is and gives the commands that make main.wasm and each per-chip
module, up to its signature, from the bundle alone.

A THEME ("runtime": "theme", moybyte's docs/theming_2026-09.md) and a LUA
CART ("runtime": "lua") have no recipe: the folder as committed, cart.json
aside, is the cart, copied byte for byte and packed as any cart is. A theme
needs no key, no wasi-sdk and no moybyte checkout. A Lua cart's zip carries
beside each script `x.lua` its signed chunk `x.luac` (LUA_COMMIT): the script
dumped by moybyte's Lua VM, read from a local moybyte checkout (--moybyte)
and compiled with this machine's C compiler, and signed with Moybyte's Lua
signing key ($MOYBYTE_LUA_SIGNING_KEY, else ~/.moybyte-lua-signing-key.pem;
never read out, printed or copied), which lets a console run it in place
from flash. The build refuses to make a Lua cart without that key, or with
another; --unsigned makes it with no chunks, whose scripts a console runs
from RAM. Neither has a source bundle (the zip is its source) and its
build.json names the commit with no modules or pins (a Lua cart's `keys`
names the commit its chunks' VM is). scripts/validate.py's check_theme and
check_lua refuse a folder before it is packed, and --verify-release holds a
released zip to this build's byte for byte, a Lua cart's chunks each to this
VM's dump of its script and a signature the consoles trust.

REPRODUCIBLE: the engine's __FILE__ strings are mapped to bare file names,
the zip's entries are sorted and STORED with a fixed time and mode, the
bundle's tar entries are sorted with a fixed time, owner and mode and its
gzip header carries no name or time, and no pin floats, so the output
depends on the inputs and not on where, when or by whom it was built. (The
bundle's gzip bytes also depend on the zlib that compressed them; the tar
inside does not, and --verify-release compares that.)
"""

import argparse
import gzip
import hashlib
import importlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CARTS = os.path.join(ROOT, "carts")
BUILD = os.path.join(ROOT, "build")
CACHE = os.path.join(BUILD, "cache")
TOOLCHAIN = os.path.join(BUILD, "toolchain")

REPO_URL = "https://gitlab.com/moybyte-group/carts"
# Where a release's assets are served (scripts/validate.py's STORE).
STORE = "https://os.moybyte.com/releases/carts"
# The carts whose folder is their zip (scripts/validate.py's FOLDER_RUNTIMES:
# the source bundle carries this script alone, so it names them itself).
FOLDER_RUNTIMES = ("theme", "lua")

# Moybyte's module build path -- compile, key and sign -- at the commit this
# build takes it from. The tree hash is every file's path and sha256, sorted,
# one per line. Every file here goes into each source bundle under moybyte/:
# the tools are MIT, with the key_source.py and rsa_check.py ota_sign.py
# imports (tools/wat.py is moy-spec's, vendored into moybyte), the two pin
# files are generated data naming the runtime fork, and moy_ota.h is
# FSL-1.1-MIT (MOYBYTE_FSL_FILES).
MOYBYTE_REPO = "moybyte-org/moybyte"
MOYBYTE_COMMIT = "d5babda0fc31d69d926c13d996d8e1118e3386a9"
MOYBYTE_FILES = (
    "LICENSES/FSL-1.1-MIT.md",              # the licence of the files MOYBYTE_FSL_FILES names
    "LICENSES/MIT.md",                      # the MIT text the tools' headers name
    "native/moy_net/moy_ota.h",             # the module file's signature trailer (its magic)
    "native/moy_wasm/moy_wasm_key.h",       # each chip's compiler flags and the signature layout
    "native/moy_wasm/wamr_pin.h",           # data: the runtime fork moybyte vendored
    "native/moy_wasm/wamr_vendor.json",     # data: the same fork commit, as the tools read it
    "runtime/carts/rsa_check.py",           # a signature's check, imported by ota_sign.py
    "tools/key_source.py",                  # where the signing key comes from, for ota_sign.py
    "tools/ota_sign.py",                    # the signature scheme, imported by wasm_module.py
    "tools/wasm_cart.py",                   # aot_name: where a board looks for its module
    "tools/wasm_module.py",                 # compile, key and sign a module per chip
    "tools/wat.py",                         # imported by wasm_cart.py
)
MOYBYTE_TREE_SHA256 = "9e1db54ed7056f46065007ddc83f1287fb9dd001b08ecb6ed826cfe0c5d3c152"
MOYBYTE_MIT = ("runtime/carts/rsa_check.py", "tools/key_source.py", "tools/ota_sign.py",
               "tools/wasm_cart.py", "tools/wasm_module.py", "tools/wat.py",
               "native/moy_wasm/moy_wasm_key.h")
MOYBYTE_DATA = ("native/moy_wasm/wamr_pin.h", "native/moy_wasm/wamr_vendor.json")
# Whose the moybyte files a bundle carries beyond MOYBYTE_MIT are: the SDK a
# native module links and the tools that build it are MIT (moybyte's
# LICENSE.md, owner 2026-12-12), libmoy's raster is moy-spec's (MIT), and
# what the tools read a constant from -- the trailer's magic, the signature
# scheme, the OS table's length -- is FSL-1.1-MIT, compiled into nothing.
MOYBYTE_NATIVE_MIT = ("sdk/", "runtime/host/native_build.py", "tools/elf_cart.py",
                      "tools/elf_xip.py")
MOYBYTE_LIBMOY = "native/moy_gfx/libmoy/"
MOYBYTE_FSL_FILES = ("native/moy_net/moy_ota.h",)

# Moybyte's native module build path -- tools/elf_cart.py, which compiles,
# links, strips and signs a module per chip, the SDK runtime and C library a
# compiled cart's module links (sdk/: the adapter sdk/src/moycart.c, the OS
# table's stubs, sdk/libc/ and its libm), libmoy's raster, and what the tool
# reads (the OS table, the signature scheme) -- taken by a cart whose manifest
# names native chips ("moybyte": {"native": [...]}). MOYBYTE_NATIVE_DIRS are
# read whole, as the commit's tree lists them; the set's tree hash pins them.
MOYBYTE_NATIVE_FILES = (
    "native/moy_elf/moy_elf.h",             # the native modules' signature scheme
    "native/moy_gfx/libmoy/LICENSE",        # libmoy's (moy-spec's) MIT text
    "native/moy_gfx/libmoy/moy.h",          # libmoy's raster, which a module links
    "native/moy_gfx/libmoy/moy_canvas.c",
    "native/moy_gfx/libmoy/moy_data.c",
    "native/moy_gfx/libmoy/moy_pixel.h",
    "native/moy_gfx/libmoy/moy_sprite.c",
    "native/os_calls.json",                 # data: the OS table's rows
    "runtime/host/native_build.py",         # the lock elf_cart.py's cache takes
    "tools/elf_cart.py",                    # compile, link, strip and sign a module per chip
    "tools/elf_xip.py",                     # a P4 module made to run in place
)
MOYBYTE_NATIVE_DIRS = ("sdk/include", "sdk/libc", "sdk/src", "sdk/sysroot")
MOYBYTE_NATIVE_TREE_SHA256 = "e8e9311ab7e9df1289e8e5c3432e7b60f8970df0a40ae7f4ed78bf781ebe1117"
# The toolchains a native module is compiled with: the ESP-IDF's, by release
# (tools/elf_cart.py takes the newest under ~/.espressif). Another release
# compiles other bytes, so a build refuses one that is not this.
NATIVE_TOOLCHAINS = {"xtensa-esp-elf": "esp-14.2.0_20260121",
                     "riscv32-esp-elf": "esp-14.2.0_20260121"}

# The signature check after the build, and nothing else: the public keys a
# board trusts, which ota_sign.public_keys reads out of its source. It is
# FSL-1.1-MIT, so it is never in the source bundle, and nothing imports it.
MOYBYTE_CHECK = ("device/moy_ota.py",
                 "193e9cd600aac8467c4da7103953f41b8460d560d6db8dedd9f64be49ccd72f3")

# A Lua cart's signed chunks (moybyte's tools/lua_sign.py): each script `x.lua`
# compiled by moybyte's Lua VM and dumped stripped and aligned (tools/lua_dump.c),
# its Ed25519 signature under Moybyte's Lua signing key after it, as `x.luac`
# beside it, which a console commits into its code area and runs in place from
# flash (a script without one, or one its image's key refuses, runs from RAM).
# The chunk's format is the VM's, so the tools are read at the commit whose VM
# the consoles run, the files below it held to their tree hash; the Lua VM's
# own sources are listed from that commit (native/moy_lua/lua/, MIT, Lua.org).
LUA_COMMIT = "1a17d3cc23d32ad3449f4b7bb75f8446eb65db8c"
LUA_TOOLS = ("tools/lua_sign.py", "tools/lua_dump.c", "native/moy_lua/moy_strtof.c")
LUA_VM = "native/moy_lua/lua/"
LUA_TREE_SHA256 = "3fc7b1ee366e5dd7c9e196a8104cb8acbd9703a06c7ca253914eb29c42a45895"
LUA_KEY_ENV = "MOYBYTE_LUA_SIGNING_KEY"
LUA_PUB_ENV = "MOYBYTE_CODE_LUA_PUB"     # a test's key's public half, as moybyte's tests set it

# wasi-sdk 24: clang 18 and wasi-libc.
WASI_SDK_VERSION = "24.0"
WASI_SDK_URL = ("https://github.com/WebAssembly/wasi-sdk/releases/download/"
                "wasi-sdk-24/wasi-sdk-24.0-x86_64-linux.tar.gz")
WASI_SDK_SHA256 = "c6c38aab56e5de88adf6c1ebc9c3ae8da72f88ec2b656fb024eda8d4167a0bc5"

ZIP_TIME = (1980, 1, 1, 0, 0, 0)
SOURCE_TIME = 315532800                  # the same instant, for the source bundle's tar


class BuildError(RuntimeError):
    pass


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def tree_sha256(files):
    """The sha256 of a set of files: every "path sha256", sorted, one per line."""
    return sha256("\n".join(sorted("%s %s" % (p, sha256(d)) for p, d in files.items())).encode())


def _download(url):
    req = urllib.request.Request(url, headers={"User-Agent": "moybyte-carts-build"})
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()


def fetch(url, pin, name):
    """The bytes at `url`, cached as build/cache/`name`. With a `pin` they are
    refused unless they hash to it; without one the caller checks them (a
    GitHub source tarball, whose bytes GitHub does not promise)."""
    path = os.path.join(CACHE, name)
    if not os.path.isfile(path):
        os.makedirs(CACHE, exist_ok=True)
        print("fetching %s" % url)
        data = _download(url)
        if pin and sha256(data) != pin:
            raise BuildError("%s hashes to %s; the pin is %s" % (url, sha256(data), pin))
        with open(path + ".part", "wb") as f:
            f.write(data)
        os.replace(path + ".part", path)
    with open(path, "rb") as f:
        data = f.read()
    if pin and sha256(data) != pin:
        raise BuildError("%s hashes to %s; the pin is %s (delete it to refetch)"
                         % (path, sha256(data), pin))
    return data


def git(*args):
    return subprocess.run(["git", "-C", ROOT] + list(args), capture_output=True,
                          text=True, check=True).stdout.strip()


def source_commit(allow_dirty):
    """This repository's commit, which SOURCE.txt names. A tree with changes is
    refused: the cart would name a commit it was not built from."""
    commit = git("rev-parse", "HEAD")
    if git("status", "--porcelain"):
        if not allow_dirty:
            raise BuildError("the working tree has changes; commit them (the cart names "
                             "the commit it was built from) or pass --allow-dirty")
        return commit + "+dirty"
    return commit


# -- Moybyte's tools --------------------------------------------------------------


def _moybyte_file(checkout, path):
    if checkout:
        r = subprocess.run(["git", "-C", checkout, "show", "%s:%s" % (MOYBYTE_COMMIT, path)],
                           capture_output=True)
        if r.returncode == 0:
            return r.stdout
    return _download("https://raw.githubusercontent.com/%s/%s/%s"
                     % (MOYBYTE_REPO, MOYBYTE_COMMIT, path))


def lua_signer(checkout):
    """moybyte's tools/lua_sign.py at LUA_COMMIT, imported from build/moybyte-lua/
    once its files (LUA_TOOLS and the VM's) hash to LUA_TREE_SHA256. Its
    dumper compiles the VM there with this machine's C compiler. Read from a
    local moybyte checkout only: the VM's file list is that commit's tree."""
    root = os.path.join(BUILD, "moybyte-lua", LUA_COMMIT[:12])
    marker = os.path.join(root, ".checked")
    if not os.path.isfile(marker):
        if not checkout or subprocess.run(["git", "-C", checkout, "cat-file", "-e",
                                           LUA_COMMIT], capture_output=True).returncode:
            raise BuildError("a Lua cart's chunks are dumped by moybyte's VM at %s, which "
                             "the moybyte checkout %r does not have (--moybyte)"
                             % (LUA_COMMIT[:12], checkout))
        vm = subprocess.run(["git", "-C", checkout, "ls-tree", "-r", "--name-only",
                             LUA_COMMIT, "--", LUA_VM], capture_output=True, text=True,
                            check=True).stdout.split()
        have = {}
        for path in LUA_TOOLS + tuple(vm):
            r = subprocess.run(["git", "-C", checkout, "show", "%s:%s" % (LUA_COMMIT, path)],
                               capture_output=True, check=True)
            have[path] = r.stdout
        got = tree_sha256(have)
        if got != LUA_TREE_SHA256:
            raise BuildError("moybyte %s: the Lua tools hash to %s; the pin is %s"
                             % (LUA_COMMIT[:12], got, LUA_TREE_SHA256))
        if os.path.isdir(root):
            shutil.rmtree(root)
        for path, data in have.items():
            p = os.path.join(root, path)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data)
        with open(marker, "w") as f:
            f.write(LUA_TREE_SHA256 + "\n")
    spec = importlib.util.spec_from_file_location(
        "moybyte_lua_sign", os.path.join(root, "tools", "lua_sign.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def lua_key(lua_sign):
    """The Lua signing key's PEM (lua_sign.signing_key: $MOYBYTE_LUA_SIGNING_KEY,
    else ~/.moybyte-lua-signing-key.pem), held to the public half the consoles
    verify a chunk under; never read out, printed or copied."""
    key = lua_sign.signing_key()
    if key is None:
        raise BuildError("no Lua signing key ($%s or %s); only Moybyte signs a release. "
                         "--unsigned builds the cart without its chunks, whose scripts a "
                         "console runs from RAM" % (LUA_KEY_ENV, lua_sign.DEFAULT_KEY))
    trusted = os.environ.get(LUA_PUB_ENV) or lua_sign.PUBLIC_KEY
    if lua_sign.public_hex(key) != trusted:
        raise BuildError("the Lua signing key is not the one the consoles trust (its "
                         "public half is not %s...)" % trusted[:16])
    return key


def moybyte_native_paths(checkout):
    """MOYBYTE_NATIVE_FILES and every file under MOYBYTE_NATIVE_DIRS at
    MOYBYTE_COMMIT: the local checkout's tree, else GitHub's."""
    if checkout and not subprocess.run(["git", "-C", checkout, "cat-file", "-e",
                                        MOYBYTE_COMMIT], capture_output=True).returncode:
        listed = subprocess.run(["git", "-C", checkout, "ls-tree", "-r", "--name-only",
                                 MOYBYTE_COMMIT, "--"] + list(MOYBYTE_NATIVE_DIRS),
                                capture_output=True, text=True, check=True).stdout.split()
    else:
        tree = json.loads(_download("https://api.github.com/repos/%s/git/trees/%s?recursive=1"
                                    % (MOYBYTE_REPO, MOYBYTE_COMMIT)))
        listed = [t["path"] for t in tree["tree"] if t["type"] == "blob"
                  and t["path"].startswith(tuple(d + "/" for d in MOYBYTE_NATIVE_DIRS))]
    return tuple(sorted(set(MOYBYTE_NATIVE_FILES) | set(listed)))


def native_chips(manifest):
    """The chips a cart's manifest names native modules for."""
    ven = manifest.get("moybyte")
    return list(ven.get("native") or ()) if isinstance(ven, dict) else []


def native_modules(manifest):
    """[(stem, chip)] of every native module a cart's manifest names: its
    main's, then each of its other modules' ("moybyte": {"modules": {stem:
    {"native": [...]}}}, a program of its own for the file types it opens)."""
    out = [("main", chip) for chip in native_chips(manifest)]
    ven = manifest.get("moybyte")
    more = ven.get("modules") if isinstance(ven, dict) else None
    for stem in sorted(more or ()):
        out += [(stem, chip) for chip in more[stem].get("native") or ()]
    return out


def native_key(stem, chip):
    """A native module's key in build.json's and the index's "native": its
    chip for the cart's main, <stem>.<chip> for another module."""
    return chip if stem == "main" else "%s.%s" % (stem, chip)


def moybyte_sets(recipe, native=()):
    """[(files, tree pin, what)]: the moybyte files a cart's build takes --
    this script's MOYBYTE_FILES, the native build path's `native` paths
    (moybyte_native_paths) for a cart with native modules, and the recipe's
    when it names more -- each set held to its own pin."""
    sets = [(MOYBYTE_FILES, MOYBYTE_TREE_SHA256, "scripts/build.py's MOYBYTE_FILES")]
    if native:
        sets.append((tuple(native), MOYBYTE_NATIVE_TREE_SHA256, "the native build path"))
    extra = tuple(getattr(recipe, "MOYBYTE_FILES", ()))
    if extra:
        pin = getattr(recipe, "MOYBYTE_SHA256", None)
        if not pin:
            raise BuildError("the recipe names MOYBYTE_FILES and no MOYBYTE_SHA256")
        sets.append((extra, pin, "the recipe's MOYBYTE_FILES"))
    return sets


def moybyte_tools(checkout, recipe, native=False):
    """(wasm_module, wasm_cart, elf_cart, root, files, check): the build path
    imported from the cart's moybyte files at MOYBYTE_COMMIT (moybyte_sets;
    elf_cart, the native one, where `native`, else None), written under
    build/moybyte/<commit>-<set> after each set's tree hash checks.
    `files` is {path: bytes}, the set the source bundle carries under
    moybyte/; `check` is MOYBYTE_CHECK's file, kept apart under
    build/moybyte-check/, whose public keys verify() reads."""
    sets = moybyte_sets(recipe, moybyte_native_paths(checkout) if native else ())
    paths = sorted(set(p for files, _pin, _what in sets for p in files))
    root = os.path.join(BUILD, "moybyte", "%s-%s" % (
        MOYBYTE_COMMIT[:12], sha256("\n".join(paths).encode())[:8]))

    def checked(have):
        return len(have) == len(paths) and all(
            tree_sha256({p: have[p] for p in files}) == pin for files, pin, _what in sets)

    have = {}
    for path in paths:
        p = os.path.join(root, path)
        if os.path.isfile(p):
            with open(p, "rb") as f:
                have[path] = f.read()
    if not checked(have):
        have = {path: _moybyte_file(checkout, path) for path in paths}
        for files, pin, what in sets:
            got = tree_sha256({p: have[p] for p in files})
            if got != pin:
                raise BuildError("moybyte %s: %s hash to %s; the pin is %s"
                                 % (MOYBYTE_COMMIT[:12], what, got, pin))
        if os.path.isdir(root):
            shutil.rmtree(root)
        for path, data in have.items():
            p = os.path.join(root, path)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                f.write(data)
    check = os.path.join(BUILD, "moybyte-check", MOYBYTE_COMMIT[:12], *MOYBYTE_CHECK[0].split("/"))
    data = None
    if os.path.isfile(check):
        with open(check, "rb") as f:
            data = f.read()
    if data is None or sha256(data) != MOYBYTE_CHECK[1]:
        data = _moybyte_file(checkout, MOYBYTE_CHECK[0])
        if sha256(data) != MOYBYTE_CHECK[1]:
            raise BuildError("moybyte %s: %s hashes to %s; the pin is %s" % (
                MOYBYTE_COMMIT[:12], MOYBYTE_CHECK[0], sha256(data), MOYBYTE_CHECK[1]))
        os.makedirs(os.path.dirname(check), exist_ok=True)
        with open(check, "wb") as f:
            f.write(data)
    for var in ("MOYBYTE_WAMRC_XTENSA", "MOYBYTE_WAMRC_RISCV32"):
        if os.environ.get(var):
            raise BuildError("$%s is set: a release is built with the pinned compilers only"
                             % var)
    if root not in sys.path:
        sys.path.insert(0, root)
    wasm_module = importlib.import_module("tools.wasm_module")
    wasm_cart = importlib.import_module("tools.wasm_cart")
    if os.path.dirname(os.path.abspath(wasm_module.__file__)) != os.path.join(root, "tools"):
        raise BuildError("tools.wasm_module was imported from %s, not the pinned copy"
                         % wasm_module.__file__)
    # The pinned compilers are cached once per compiler release, which the
    # tool names; it still refuses one whose sha256 is not its pin.
    wasm_module.DIST = os.path.join(TOOLCHAIN, "wamrc", os.path.basename(wasm_module.RELEASE))
    elf_cart = None
    if native:
        elf_cart = importlib.import_module("tools.elf_cart")
        if os.path.dirname(os.path.abspath(elf_cart.__file__)) != os.path.join(root, "tools"):
            raise BuildError("tools.elf_cart was imported from %s, not the pinned copy"
                             % elf_cart.__file__)
    if any(os.path.basename(getattr(m, "__file__", None) or "") == "moy_ota.py"
           for m in list(sys.modules.values())):
        raise BuildError("the build path imported moy_ota.py")
    pin_h = have["native/moy_wasm/wamr_pin.h"].decode()
    if '"%s"' % wasm_module.fork_commit() not in pin_h:
        raise BuildError("moybyte %s: wamr_pin.h and wamr_vendor.json name different forks"
                         % MOYBYTE_COMMIT[:12])
    return wasm_module, wasm_cart, elf_cart, root, have, check


def verify(wasm_module, check, data, chip, scheme=None):
    """None when `data`, a module file, carries a signature a board built at
    MOYBYTE_COMMIT trusts, over the text its scheme signs (`scheme`: an AOT
    module's by default, a native module's elf_cart.sig_scheme()); else why
    not. The public keys are moy_ota.OTA_PUBLIC_KEYS, read out of the check
    file's source (ota_sign.public_keys), which nothing imports."""
    module, sig = wasm_module.split(data)
    if sig is None:
        return "unsigned module"
    if not sig:
        return "malformed signature"
    text = wasm_module.signed_text(module, chip, scheme)
    ota_sign = wasm_module.ota_sign
    if not any(ota_sign._verify_bytes(text, sig.hex(), int(n, 16) if isinstance(n, str) else n, e)
               for n, e in ota_sign.public_keys(check)):
        return "bad signature"
    return None


def native_toolchain(elf_cart, chip):
    """The ESP-IDF toolchain release elf_cart compiles `chip` with, refused
    unless it is NATIVE_TOOLCHAINS'."""
    spec = elf_cart.CHIPS[chip]
    try:
        cc = elf_cart.toolchain(chip)[0]
    except elf_cart.ToolError as exc:
        raise BuildError(str(exc))
    release = os.path.relpath(cc, os.path.expanduser("~/.espressif/tools/%s" % spec["tools"]))
    release = release.split(os.sep)[0]
    want = NATIVE_TOOLCHAINS.get(spec["tools"])
    if release != want:
        raise BuildError("%s: elf_cart compiles it with %s %s; the pin is %s (install it with "
                         "the ESP-IDF's tools, or remove the newer one)"
                         % (chip, spec["tools"], release, want))
    return release


def wasi_sdk():
    """The pinned wasi-sdk, fetched and unpacked under build/toolchain."""
    home = os.path.join(TOOLCHAIN, "wasi-sdk-" + WASI_SDK_VERSION)
    if os.path.isfile(os.path.join(home, "bin", "clang")):
        return home
    data = fetch(WASI_SDK_URL, WASI_SDK_SHA256, os.path.basename(WASI_SDK_URL))
    tmp = home + ".part"
    if os.path.isdir(tmp):
        shutil.rmtree(tmp)
    os.makedirs(tmp)
    with tarfile.open(fileobj=io.BytesIO(data), mode="r:gz") as tar:
        top = tar.getmembers()[0].name.split("/")[0]
        kwargs = {"filter": "tar"} if hasattr(tarfile, "tar_filter") else {}
        tar.extractall(tmp, **kwargs)
    os.replace(os.path.join(tmp, top), home)
    shutil.rmtree(tmp)
    return home


# -- the build -----------------------------------------------------------------------


class Context:
    """What a recipe is handed: where to stage, the toolchain, the fetcher,
    and the pinned moybyte tree the module build path came from."""

    def __init__(self, cart_id, cart_dir, stage, sdk, wasm_module, file_prefix,
                 moybyte_root):
        self.cart_id = cart_id
        self.cart_dir = cart_dir
        self.stage = stage
        self.wasi_sdk = sdk
        self.wasm_module = wasm_module
        self.file_prefix = file_prefix
        self.moybyte = moybyte_root
        self.error = BuildError

    def fetch(self, url, pin, name):
        return fetch(url, pin, name)

    def read(self, name):
        with open(os.path.join(self.cart_dir, name), "rb") as f:
            return f.read()


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_recipe(cart_id):
    path = os.path.join(CARTS, cart_id, "recipe.py")
    spec = importlib.util.spec_from_file_location("recipe_" + cart_id, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def asset_url(meta, name):
    return "%s/%s/%s" % (STORE, meta["release"], name)


def source_text(meta, commit, pins, bundle):
    lines = [
        "%s for Moybyte consoles: where every byte of this cart comes from." % meta["name"],
        "",
        "Its complete source is one file in the same release:",
        "",
        "  %s" % asset_url(meta, bundle["name"]),
        "  %d bytes, sha256 %s" % (bundle["size"], bundle["sha256"]),
        "",
        "This cart was built by scripts/build.py from:",
        "",
        "  carts         %s/-/tree/%s/carts/%s" % (REPO_URL, commit, meta["id"]),
        "                commit %s" % commit,
    ]
    for key in sorted(pins):
        pin = pins[key]
        lines.append("  %-13s %s" % (key, pin["url"]))
        for field in ("commit", "tree_sha256", "sha256", "version", "note"):
            if field in pin:
                lines.append("                %s %s" % (field.replace("_", " "), pin[field]))
    lines += [
        "",
        "To rebuild it, byte for byte:",
        "",
        "  git clone %s && cd carts" % REPO_URL,
        "  git checkout %s" % commit,
        "  python3 scripts/build.py %s" % meta["id"],
        "",
        "The per-chip modules are signed with the Moybyte OTA key, which only",
        "Moybyte has. Without it, --unsigned builds the cart with unsigned modules,",
        "which a console runs with Settings -> Unknown sources on, and this checks",
        "a release against the source -- every file identical, each module this",
        "build's plus a signature the firmware trusts, the source bundle's tar",
        "identical:",
        "",
        "  python3 scripts/build.py %s --verify-release %s.zip %s"
        % (meta["id"], meta["folder"], bundle["name"]),
        "",
    ]
    return "\n".join(lines)


def pack(folder, name, out):
    """`folder`'s files as `name`/<file> in a STORED zip at `out`, sorted, with
    a fixed time and mode."""
    with zipfile.ZipFile(out, "w", zipfile.ZIP_STORED) as z:
        for fn in sorted(os.listdir(folder)):
            with open(os.path.join(folder, fn), "rb") as f:
                data = f.read()
            info = zipfile.ZipInfo("%s/%s" % (name, fn), ZIP_TIME)
            info.compress_type = zipfile.ZIP_STORED
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data)


def forbidden(path, data):
    """Why `path` must never ship in a source bundle, or None."""
    if path.lower().endswith((".wad", ".pem", ".key", ".p12", ".pfx")):
        return "its name"
    if data[:4] in (b"IWAD", b"PWAD"):
        return "a WAD's magic"
    if b"PRIVATE" + b" KEY-----" in data:
        return "a private key block"
    return None


def _wrap(argv, first="  ", cont="      ", width=78):
    """A command line as shell text, wrapped with backslashes."""
    out, line = [], first
    for arg in argv:
        if len(line) + len(arg) > width and line.strip():
            out.append(line.rstrip() + " \\")
            line = cont
        line += arg + " "
    out.append(line.rstrip())
    return out


def _licence_groups(meta, made, recipe, moybyte_paths=()):
    """[(name, [paths], [notes])]: whose each part of the source bundle is.
    `moybyte_paths` are the moybyte files it carries."""
    cid = meta["id"]
    lic = meta["licence"]
    sources = made.get("sources", {})
    src_dirs = sorted({p.split("/")[0] for p in sources})
    groups = [
        ("%s (the cart)" % lic["spdx"], ["%s/" % d for d in src_dirs] + ["carts/%s/" % cid],
         ["carts/%s/%s says whose each part is." % (cid, lic["file"])]
         + ["%s/LICENSE is the upstream's own copy." % d for d in src_dirs
            if "%s/LICENSE" % d in sources]),
        ("MIT (this repository's tooling)",
         ["scripts/build.py"] + list(getattr(recipe, "TOOLING", ())) + ["README.txt"],
         ["The text is LICENSE."]),
        ("MIT (Moybyte)", ["moybyte/" + p for p in MOYBYTE_MIT],
         ["The text is moybyte/LICENSES/MIT.md. moybyte/tools/wat.py is moy-spec's,",
          "vendored into moybyte, and MIT there too."]),
    ]
    for name, paths, notes in getattr(recipe, "MOYBYTE_LICENCES", ()):
        paths = ["moybyte/" + p for p in paths]
        for i, (have, hpaths, hnotes) in enumerate(groups):
            if have == name:
                groups[i] = (have, hpaths + paths, hnotes + list(notes))
                break
        else:
            groups.append((name, paths, list(notes)))
    groups.append(("data", ["moybyte/" + p for p in MOYBYTE_DATA],
                   ["Generated records of the runtime fork commit moybyte vendored;",
                    "a module is keyed by its compiled-code format, not by it."]))
    native = set(moybyte_paths) - set(MOYBYTE_FILES)
    mit = sorted(p for p in native if p.startswith(MOYBYTE_NATIVE_MIT))
    if mit:
        i = [g[0] for g in groups].index("MIT (Moybyte)")
        groups[i] = (groups[i][0], groups[i][1] + ["moybyte/" + p for p in mit],
                     groups[i][2] + ["The SDK a native module links (moybyte/sdk/) and the tools",
                                     "that build it are MIT too (moybyte's LICENSE.md)."])
    libmoy = sorted(p for p in native if p.startswith(MOYBYTE_LIBMOY))
    if libmoy:
        groups.append(("MIT (moy-spec's libmoy, vendored into Moybyte)",
                       ["moybyte/" + p for p in libmoy],
                       ["The text is moybyte/%sLICENSE." % MOYBYTE_LIBMOY]))
    fsl = sorted(set(MOYBYTE_FSL_FILES) | {p for p in native if not p.startswith(
        MOYBYTE_NATIVE_MIT + (MOYBYTE_LIBMOY,))})
    groups.append(("FSL-1.1-MIT (Moybyte)", ["moybyte/" + p for p in fsl],
                   ["The text is moybyte/LICENSES/FSL-1.1-MIT.md. Each is read by the",
                    "tools for a constant (the trailer's magic, the signature scheme,",
                    "the OS table's length); none is compiled into a module."]))
    return groups


def bundle_readme(meta, commit, made, main_sha256, modules, compiler_release, recipe,
                  native=None, moybyte_paths=()):
    top = "%s-source" % meta["release"]
    cid = meta["id"]
    src_dirs = sorted({p.split("/")[0] for p in made.get("sources", {})})
    rebuild = made["rebuild"]
    lines = [
        "%s for Moybyte consoles, release %s: its complete source."
        % (meta["name"], meta["release"]),
        "",
        "This is the source of %s.zip, the cart in the same release, built by" % meta["folder"],
        "%s at commit" % REPO_URL,
        "%s." % commit,
        "",
        "  %s/" % top,
    ]
    for d in src_dirs:
        lines += [
            "    %-17s every file the build compiled from it, as clang saw it --" % (d + "/"),
            "    %-17s carts/%s/recipe.py says where it comes from and what it" % ("", cid),
            "    %-17s changed -- and the upstream's licence" % "",
        ]
    lines += [
        "    %-17s the cart as the repository has it: its source or the pins" % ("carts/%s/" % cid),
        "    %-17s that fetch it, data, manifest, recipe and licences" % "",
        "    %-17s the build that produced the cart" % "scripts/",
    ]
    if getattr(recipe, "TOOLING", ()):
        lines.append("    %-17s and the tooling its recipe imports" % "")
    lines += [
        "    %-17s Moybyte's module build path, at moybyte commit" % "moybyte/",
        "    %-17s %s:" % ("", MOYBYTE_COMMIT),
        "    %-17s the tools that compile, key and sign a module per chip," % "",
    ]
    if getattr(recipe, "MOYBYTE_FILES", ()):
        lines.append("    %-17s what else the recipe builds with from moybyte," % "")
    lines += [
        "    %-17s the pin files and the MIT text" % "",
        "    %-17s the MIT licence of scripts/ and this README" % "LICENSE",
        "",
        "Licences:",
        "",
    ]
    for name, paths, notes in _licence_groups(meta, made, recipe, moybyte_paths):
        lines.append("  %s" % name)
        lines += ["    " + p for p in paths]
        lines += ["    " + n for n in notes]
        lines.append("")
    lines += [
        "Nothing in this bundle is under any other licence. Moybyte's",
        "%s (FSL-1.1-MIT) is not here: it only checks, after the build," % MOYBYTE_CHECK[0],
        "that a signature is one a board trusts, and nothing below needs it.",
        "",
        "main.wasm from this bundle alone, with wasi-sdk %s" % WASI_SDK_VERSION,
        "(%s," % WASI_SDK_URL,
        "sha256 %s) and Python 3.8+:" % WASI_SDK_SHA256,
        "",
        "  cd %s" % top,
        "  WASI_SDK=/path/to/wasi-sdk-%s" % WASI_SDK_VERSION,
    ]
    for line in rebuild["lines"]:
        lines += _wrap(line) if isinstance(line, (list, tuple)) else ["  " + line]
    lines += [
        "",
        "That writes %s, the file the cart carries: sha256" % rebuild["wasm"],
        "%s." % main_sha256,
        "",
    ]
    if modules:
        lines += [
            "The per-chip modules from it, up to their signatures. The tool fetches",
            "its pinned compilers (Linux x86-64), checked by sha256, from the WAMR",
            "fork's release",
            compiler_release.replace("/releases/download/", "/releases/tag/"),
            "into moybyte/experiments/wasm_aot/toolchain/dist/:",
            "",
        ]
        for chip in sorted(modules):
            lines += _wrap(["python3", "moybyte/tools/wasm_module.py", "build",
                            rebuild["wasm"], "--chip", chip, "--unsigned",
                            "-o", modules[chip]["name"]])
        lines += [
            "",
            "Each writes the module the cart carries, without its signature. The cart's",
            "file is this module followed by an RSA signature over it, the signature's",
            "length (4 bytes, little-endian) and \"moybyte-sig1\"; moy_wasm_key.h lays",
            "it out. Signing needs Moybyte's update-signing key, which only Moybyte has:",
            "a module signed with any other key is refused by a board. A build from this",
            "bundle is unsigned, and runs on a console with Settings -> Unknown sources on.",
            "",
        ]
        for chip in sorted(modules):
            m = modules[chip]
            lines.append("  %-18s %d bytes, sha256" % (m["name"], m["unsigned_size"]))
            lines.append("    %s" % m["unsigned_sha256"])
        lines.append("")
    if native:
        nb = made["native"]["rebuild"]
        lines += [
            "The native modules, one a chip, from the same source, up to their",
            "signatures, with the ESP-IDF's toolchains, which moybyte/tools/elf_cart.py",
            "finds under ~/.espressif/tools/:",
            "",
        ] + ["  %s %s" % (t, NATIVE_TOOLCHAINS[t]) for t in sorted(NATIVE_TOOLCHAINS)] + [""]
        if nb.get("lines"):
            # the recipe's own build (a C++ cart's), each line once per chip
            for chip in sorted(native):
                if "." not in chip:         # one of the main's, whose lines make them all
                    lines += ["  " + ln.format(chip=chip) for ln in nb["lines"]]
            lines += ["", "which leaves each in %s." % nb["modules"]]
        else:
            lines.append("  cd %s" % nb["dir"])
            for chip in sorted(native):
                lines += _wrap(["python3", "../moybyte/tools/elf_cart.py", "module"]
                               + list(nb["sources"]) + ["--chip", chip, "--cart"]
                               + ["--cflag=%s" % f for f in nb["cflags"]]
                               + ["--unsigned", "-o", native[chip]["name"]])
            lines.append("  cd ..")
        lines.append("")
        for chip in sorted(native):
            m = native[chip]
            lines.append("  %-18s %d bytes, sha256" % (m["name"], m["unsigned_size"]))
            lines.append("    %s" % m["unsigned_sha256"])
        lines.append("")
    lines += [
        "The whole cart, from a checkout of this repository (SOURCE.txt in the cart",
        "names every pin):",
        "",
        "  git clone %s && cd carts" % REPO_URL,
        "  git checkout %s" % commit,
        "  python3 scripts/build.py %s --unsigned" % cid,
        "",
    ]
    for ext in meta.get("external", []):
        lines += [
            "%s is not in this bundle: it is data under its own licence," % ext["path"],
            "carts/%s/%s, and carts/%s/%s says where it comes from."
            % (cid, ext["licence"]["file"], cid, meta["licence"]["file"]),
            "",
        ]
    return "\n".join(lines)


def pack_source(files, top, out):
    """`files` ({path: bytes}) under `top`/ in a tar.gz at `out`: entries sorted,
    directories included, a fixed time, root owner and modes, and a gzip
    header with no name and no time. Returns the tar's bytes."""
    paths = set(files)
    for path in files:
        parts = path.split("/")[:-1]
        paths.update("/".join(parts[:i]) for i in range(1, len(parts) + 1))
    raw = io.BytesIO()
    with tarfile.open(fileobj=raw, mode="w", format=tarfile.USTAR_FORMAT) as tar:
        tar.addfile(_tarinfo(top, None))
        for path in sorted(paths):
            data = files.get(path)
            tar.addfile(_tarinfo("%s/%s" % (top, path), data),
                        io.BytesIO(data) if data is not None else None)
    blob = raw.getvalue()
    with open(out, "wb") as f:
        with gzip.GzipFile(filename="", mode="wb", fileobj=f, mtime=0, compresslevel=9) as gz:
            gz.write(blob)
    return blob


def _tarinfo(name, data):
    info = tarfile.TarInfo(name)
    info.mtime = SOURCE_TIME
    info.uid = info.gid = 0
    info.uname = info.gname = ""
    if data is None:
        info.type = tarfile.DIRTYPE
        info.mode = 0o755
    else:
        info.mode = 0o644
        info.size = len(data)
    return info


def source_bundle(meta, commit, made, main_sha256, modules, moybyte_files, compiler_release,
                  dist, recipe, native=None):
    """Write the release's source bundle into `dist`. Returns its asset entry."""
    files = dict(made.get("sources", {}))
    for path, data in moybyte_files.items():
        files["moybyte/" + path] = data
    tracked = git("ls-files", "-z", "--", "carts/%s" % meta["id"], "scripts/build.py",
                  *(list(getattr(recipe, "TOOLING", ())) + ["LICENSE"])).split("\0")
    for path in tracked:
        if path:
            with open(os.path.join(ROOT, *path.split("/")), "rb") as f:
                files[path] = f.read()
    files["README.txt"] = bundle_readme(meta, commit, made, main_sha256, modules,
                                        compiler_release, recipe, native,
                                        sorted(moybyte_files)).encode()
    for path, data in files.items():
        why = forbidden(path, data)
        if why:
            raise BuildError("%s must never ship in a source bundle (%s)" % (path, why))
    name = "%s-source.tar.gz" % meta["release"]
    tar = pack_source(files, "%s-source" % meta["release"], os.path.join(dist, name))
    with open(os.path.join(dist, name), "rb") as f:
        blob = f.read()
    return {"name": name, "size": len(blob), "sha256": sha256(blob),
            "tar_sha256": sha256(tar), "files": len(files)}


def build(cart_id, out_root, checkout, commit, file_prefix="", signed=True):
    """Build carts/`cart_id` into `out_root`/out and `out_root`/dist. Returns
    build.json's content. `signed=False` leaves the modules' signatures off:
    a cart a console runs with Unknown sources on, and what --verify-release
    compares."""
    cart_dir = os.path.join(CARTS, cart_id)
    meta = load_json(os.path.join(cart_dir, "cart.json"))
    manifest = load_json(os.path.join(cart_dir, "manifest.json"))
    if meta["id"] != cart_id:
        raise BuildError("carts/%s/cart.json says its id is %r" % (cart_id, meta["id"]))
    if manifest.get("runtime") in FOLDER_RUNTIMES:
        return build_folder(cart_id, meta, manifest, out_root, commit, checkout, signed)
    recipe = load_recipe(cart_id)
    chips_native = native_chips(manifest)
    wasm_module, wasm_cart, elf_cart, moybyte_root, moybyte_files, check = moybyte_tools(
        checkout, recipe, native=bool(chips_native))
    ota_sign = wasm_module.ota_sign
    if signed and not (os.environ.get(ota_sign.ENV_KEY) or os.path.isfile(ota_sign.DEFAULT_KEY)):
        raise BuildError("no signing key ($%s or %s); only Moybyte signs a release. "
                         "--unsigned builds the cart without one, for a console with "
                         "Settings -> Unknown sources on" % (ota_sign.ENV_KEY, ota_sign.DEFAULT_KEY))
    sdk = wasi_sdk()

    stage = os.path.join(BUILD, "stage", cart_id)
    if os.path.isdir(stage):
        shutil.rmtree(stage)
    os.makedirs(stage)
    folder = os.path.join(out_root, "out", cart_id, meta["folder"])
    if os.path.isdir(folder):
        shutil.rmtree(folder)
    os.makedirs(folder)

    ctx = Context(cart_id, cart_dir, stage, sdk, wasm_module, file_prefix, moybyte_root)
    made = recipe.build(ctx, folder)
    wasm = made["wasm"]
    if not isinstance(made.get("rebuild"), dict) or not made["rebuild"].get("lines") \
            or not made["rebuild"].get("wasm"):
        raise BuildError("the recipe returned no rebuild: the lines that make main.wasm "
                         "from the source bundle alone")
    main = manifest.get("main", "main.wasm")
    with open(os.path.join(folder, main), "rb") as f:
        if f.read() != wasm:
            raise BuildError("the recipe's %s is not the wasm it returned" % main)

    keys, modules = {}, {}
    for chip in meta["chips"]:
        path = os.path.join(folder, wasm_cart.aot_name(main, chip))
        wasm_module.build(wasm, chip, path, signed=signed)
        with open(path, "rb") as f:
            data = f.read()
        why = verify(wasm_module, check, data, chip) if signed else None
        if why is not None:
            raise BuildError("%s: a board built at moybyte %s refuses it: %s"
                             % (os.path.basename(path), MOYBYTE_COMMIT[:12], why))
        keys[chip] = wasm_module.key_tail(chip)
        module, _sig = wasm_module.split(data)
        modules[chip] = {"name": os.path.basename(path), "unsigned_size": len(module),
                         "unsigned_sha256": sha256(module)}

    native = {}
    toolchains = {}
    if chips_native:
        nat = made.get("native")
        if not isinstance(nat, dict) or not (nat.get("sources") or callable(nat.get("module"))):
            raise BuildError("the manifest names native chips and the recipe returned no "
                             "native sources")
        for stem, chip in native_modules(manifest):
            if chip not in meta["chips"]:
                raise BuildError("the manifest names a native module for %s, which cart.json's "
                                 "chips do not" % chip)
            if stem != "main" and not callable(nat.get("module")):
                raise BuildError("%s.%s.elf: a cart of more than one module needs a recipe that "
                                 "builds each (\"native\": {\"module\"})" % (stem, chip))
            toolchains[elf_cart.CHIPS[chip]["tools"]] = native_toolchain(elf_cart, chip)
            path = os.path.join(folder, elf_cart.module_name(chip) if stem == "main"
                                else "%s.%s.elf" % (stem, chip))
            try:
                if callable(nat.get("module")):
                    nat["module"](chip, path, signed)
                else:
                    elf_cart.build_module(nat["sources"], chip, path, cflags=nat.get("cflags", ()),
                                          signed=signed, cart=True)
            except Exception as exc:
                raise BuildError("%s: %s" % (os.path.basename(path), exc))
            with open(path, "rb") as f:
                data = f.read()
            why = verify(wasm_module, check, data, chip, elf_cart.sig_scheme()) if signed \
                else None
            if why is not None:
                raise BuildError("%s: a board built at moybyte %s refuses it: %s"
                                 % (os.path.basename(path), MOYBYTE_COMMIT[:12], why))
            module, _sig = wasm_module.split(data)
            native[native_key(stem, chip)] = {
                "name": os.path.basename(path), "unsigned_size": len(module),
                "unsigned_sha256": sha256(module)}

    compilers = wasm_module.COMPILERS
    pins = dict(made["pins"])
    pins["moybyte"] = {
        "url": "https://github.com/%s/tree/%s" % (MOYBYTE_REPO, MOYBYTE_COMMIT),
        "commit": MOYBYTE_COMMIT, "tree_sha256": tree_sha256(moybyte_files),
        "note": "the module build path, scripts/build.py's MOYBYTE_FILES and the recipe's "
                "(in the source bundle under moybyte/); device/moy_ota.py only checks the "
                "signatures",
    }
    pins["wasi-sdk"] = {"url": WASI_SDK_URL, "sha256": WASI_SDK_SHA256,
                        "version": WASI_SDK_VERSION}
    for tools in sorted(toolchains):
        pins[tools] = {"url": "https://github.com/espressif/crosstool-NG/releases/tag/%s"
                              % toolchains[tools], "version": toolchains[tools],
                       "note": "the ESP-IDF's toolchain, which compiles the native modules "
                               "(idf_tools.py installs it by this release)"}
    for target in sorted(compilers):
        pins["wamrc-" + target] = {"url": compilers[target]["url"],
                                   "sha256": compilers[target]["sha256"]}
    pins["wamr-fork"] = {
        "url": "https://github.com/moybyte-org/wasm-micro-runtime/tree/%s"
               % wasm_module.fork_commit(),
        "commit": wasm_module.fork_commit(),
        "note": "the runtime fork moybyte vendored at this commit, a record only: a board "
                "takes a module by its compiled-code format, the f<N> in its name",
    }
    dist = os.path.join(out_root, "dist", cart_id)
    if os.path.isdir(dist):
        shutil.rmtree(dist)
    os.makedirs(dist)
    bundle = source_bundle(meta, commit, made, sha256(wasm), modules, moybyte_files,
                           wasm_module.RELEASE, dist, recipe, native)
    with open(os.path.join(folder, "SOURCE.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(source_text(meta, commit, pins, bundle))

    names = sorted(os.listdir(folder))
    for fn in names:
        if fn.lower().endswith(".wad") or fn in [e["path"] for e in meta.get("external", [])]:
            raise BuildError("%s is an external file and must never be in the cart asset" % fn)
    files = {}
    for fn in names:
        with open(os.path.join(folder, fn), "rb") as f:
            data = f.read()
        files[fn] = {"size": len(data), "sha256": sha256(data)}
    for fn in ("manifest.json", "config.json"):
        if fn in files and files[fn]["sha256"] != sha256(ctx.read(fn)):
            raise BuildError("the cart's %s is not carts/%s/%s byte for byte" % (fn, cart_id, fn))

    asset = meta["folder"] + ".zip"
    pack(folder, meta["folder"], os.path.join(dist, asset))
    with open(os.path.join(dist, asset), "rb") as f:
        blob = f.read()
    with open(os.path.join(dist, "SHA256SUMS"), "w", newline="\n") as f:
        for digest, name in sorted([(sha256(blob), asset),
                                    (bundle["sha256"], bundle["name"])], key=lambda x: x[1]):
            f.write("%s  %s\n" % (digest, name))
    info = {
        "id": cart_id,
        "commit": commit,
        "source": "%s/-/tree/%s/carts/%s" % (REPO_URL, commit, cart_id),
        "asset": {"name": asset, "size": len(blob), "sha256": sha256(blob)},
        "source_asset": {k: bundle[k] for k in ("name", "size", "sha256", "tar_sha256")},
        "files": files,
        "memory": manifest.get("memory"),
        "keys": keys,
        "modules": modules,
        "native": native,
        "pins": pins,
    }
    with open(os.path.join(dist, "build.json"), "w", newline="\n") as f:
        json.dump(info, f, indent=2, sort_keys=True)
        f.write("\n")
    print("%s: %s, %d bytes, sha256 %s" % (cart_id, asset, len(blob), sha256(blob)))
    print("%s: %s, %d bytes, sha256 %s (%d files)" % (cart_id, bundle["name"], bundle["size"],
                                                     bundle["sha256"], bundle["files"]))
    for fn in names:
        print("  %-22s %9d  %s" % (fn, files[fn]["size"], files[fn]["sha256"]))
    return info


def folder_files(cart_id):
    """carts/<id>/'s files as git sees them -- committed, or new and not
    ignored, which a tree with changes builds only with --allow-dirty --
    cart.json aside."""
    top = "carts/%s/" % cart_id
    listed = git("ls-files", "--cached", "--others", "--exclude-standard", "--", top)
    names = sorted(set(p[len(top):] for p in listed.splitlines()))
    if not names:
        raise BuildError("carts/%s/ holds no file git knows" % cart_id)
    return [n for n in names if n != "cart.json"]


def build_folder(cart_id, meta, manifest, out_root, commit, checkout=None, signed=True):
    """A theme package or a Lua cart: carts/<id>/ (cart.json aside) into its
    zip, byte for byte, and for a Lua cart each script's signed chunk beside
    it (LUA_COMMIT; `signed` False: none). Returns build.json's content."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import validate
    rep = validate.Report()
    kind = manifest["runtime"]
    validate.check_manifest(cart_id, manifest, rep)
    if kind == "theme":
        validate.check_theme(os.path.join(CARTS, cart_id), cart_id, meta, rep)
    else:
        validate.check_lua(os.path.join(CARTS, cart_id), cart_id, meta, manifest, rep)
    if rep.errors:
        raise BuildError("carts/%s is not a %s cart a console loads:\n  %s"
                         % (cart_id, kind, "\n  ".join(rep.errors)))
    names = folder_files(cart_id)
    if any("/" in n for n in names):
        raise BuildError("carts/%s/ is a %s cart, whose folder is flat" % (cart_id, kind))
    chunks = {}
    if kind == "lua" and signed:
        lua_sign = lua_signer(checkout)
        chunks = lua_sign.signed_chunks(os.path.join(CARTS, cart_id), lua_key(lua_sign))
    folder = os.path.join(out_root, "out", cart_id, meta["folder"])
    if os.path.isdir(folder):
        shutil.rmtree(folder)
    os.makedirs(folder)
    files = {}
    for fn in names:
        with open(os.path.join(CARTS, cart_id, fn), "rb") as f:
            data = f.read()
        with open(os.path.join(folder, fn), "wb") as f:
            f.write(data)
        files[fn] = {"size": len(data), "sha256": sha256(data)}
    for fn, data in sorted(chunks.items()):
        with open(os.path.join(folder, fn), "wb") as f:
            f.write(data)
        files[fn] = {"size": len(data), "sha256": sha256(data)}
    names = sorted(files)
    dist = os.path.join(out_root, "dist", cart_id)
    if os.path.isdir(dist):
        shutil.rmtree(dist)
    os.makedirs(dist)
    asset = meta["folder"] + ".zip"
    pack(folder, meta["folder"], os.path.join(dist, asset))
    with open(os.path.join(dist, asset), "rb") as f:
        blob = f.read()
    with open(os.path.join(dist, "SHA256SUMS"), "w", newline="\n") as f:
        f.write("%s  %s\n" % (sha256(blob), asset))
    info = {
        "id": cart_id,
        "commit": commit,
        "source": "%s/-/tree/%s/carts/%s" % (REPO_URL, commit, cart_id),
        "asset": {"name": asset, "size": len(blob), "sha256": sha256(blob)},
        "files": files,
        "memory": None,
        "keys": {"lua": LUA_COMMIT} if chunks else {},
        "modules": {},
        "pins": {},
    }
    with open(os.path.join(dist, "build.json"), "w", newline="\n") as f:
        json.dump(info, f, indent=2, sort_keys=True)
        f.write("\n")
    print("%s: %s, %d bytes, sha256 %s (a %s cart: its folder%s, no source bundle)"
          % (cart_id, asset, len(blob), sha256(blob), kind,
             ", its scripts' chunks signed" if chunks else ""))
    for fn in names:
        print("  %-22s %9d  %s" % (fn, files[fn]["size"], files[fn]["sha256"]))
    return info


def verify_chunks(cart_id, released, checkout):
    """A released Lua cart's chunks held to this source with no key: each
    `x.luac` this VM's dump of carts/<id>/x.lua plus a signature that verifies
    under the key the consoles trust, and one for every script. Returns the
    released files less the chunks."""
    names = [fn for fn in released if fn.endswith(".luac")]
    if not names:
        return released
    lua_sign = lua_signer(checkout)
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.exceptions import InvalidSignature
    pub = Ed25519PublicKey.from_public_bytes(bytes.fromhex(
        os.environ.get(LUA_PUB_ENV) or lua_sign.PUBLIC_KEY))
    scripts = lua_sign.scripts(os.path.join(CARTS, cart_id))
    if sorted(names) != sorted(s + lua_sign.CHUNK for s in scripts):
        raise BuildError("the release's chunks are %s; this source's scripts make %s"
                         % (sorted(names), sorted(s + lua_sign.CHUNK for s in scripts)))
    for fn in sorted(names):
        data = released[fn]
        chunk, sig = data[:-lua_sign.SIG_BYTES], data[-lua_sign.SIG_BYTES:]
        if chunk != lua_sign.dump(os.path.join(CARTS, cart_id, fn[:-len(lua_sign.CHUNK)])):
            raise BuildError("%s: the released chunk is not this VM's dump of its script" % fn)
        try:
            pub.verify(sig, chunk)
        except InvalidSignature:
            raise BuildError("%s: the chunk is this build's, but its signature is not the "
                             "key the consoles trust" % fn)
        print("  %-22s this build's chunk, plus a trusted signature" % fn)
    return {fn: d for fn, d in released.items() if not fn.endswith(".luac")}


def verify_folder(cart_id, assets, commit, checkout=None):
    """Hold a released theme's or Lua cart's zip to this build's, byte for
    byte, a Lua cart's chunks to this source and the trusted key
    (verify_chunks)."""
    out = os.path.join(BUILD, "verify-release")
    info = build(cart_id, out, None, commit, signed=False)
    with open(os.path.join(out, "dist", cart_id, info["asset"]["name"]), "rb") as f:
        ours = f.read()
    for asset in assets:
        name = os.path.basename(asset)
        if name != info["asset"]["name"]:
            raise BuildError("%s is not an asset of %s, whose one asset is %s"
                             % (name, cart_id, info["asset"]["name"]))
        with open(asset, "rb") as f:
            blob = f.read()
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            if any(n.endswith(".luac") for n in z.namelist()):
                top = z.namelist()[0].split("/", 1)[0]
                released = verify_chunks(cart_id, {n.split("/", 1)[-1]: z.read(n)
                                                   for n in z.namelist()}, checkout)
                with zipfile.ZipFile(io.BytesIO(ours)) as mine:
                    if sorted(mine.namelist()) != sorted(top + "/" + fn for fn in released) \
                            or any(mine.read(top + "/" + fn) != released[fn]
                                   for fn in released):
                        raise BuildError("%s: its files but the chunks are not this build's"
                                         % name)
                print("  %-22s this source's files, its chunks this build's" % name)
                continue
        if blob != ours:
            with zipfile.ZipFile(io.BytesIO(blob)) as z:
                released = {n.split("/", 1)[-1]: z.read(n) for n in z.namelist()}
            differ = sorted(fn for fn in set(released) | set(info["files"])
                            if fn not in released or fn not in info["files"]
                            or sha256(released[fn]) != info["files"][fn]["sha256"])
            raise BuildError("%s is not this build's zip%s" % (
                name, ": %s differ" % ", ".join(differ) if differ else
                " (the same files, packed otherwise)"))
        print("  %-22s identical" % name)
    print("%s: %s correspond to this source" % (cart_id, ", ".join(
        os.path.basename(a) for a in assets)))


def compare(a, b):
    """[relative paths whose bytes differ, or which only one tree has]."""
    def walk(top):
        out = {}
        for d, _dirs, fns in os.walk(top):
            for fn in fns:
                p = os.path.join(d, fn)
                out[os.path.relpath(p, top)] = p
        return out
    wa, wb = walk(a), walk(b)
    diff = sorted(set(wa) ^ set(wb))
    for rel in sorted(set(wa) & set(wb)):
        with open(wa[rel], "rb") as fa, open(wb[rel], "rb") as fb:
            if fa.read() != fb.read():
                diff.append(rel)
    return diff


def verify_release(cart_id, assets, checkout, commit):
    """Build `cart_id` unsigned and hold released assets to it. The cart's zip:
    every file byte for byte, and each module as this build's module plus a
    signature the firmware at MOYBYTE_COMMIT trusts. The source bundle: the
    tar inside it byte for byte (its gzip layer depends on the zlib that
    wrote it). Needs no signing key. A theme's or a Lua cart's one zip is
    held to this build's byte for byte (verify_folder)."""
    manifest = load_json(os.path.join(CARTS, cart_id, "manifest.json"))
    if manifest.get("runtime") in FOLDER_RUNTIMES:
        return verify_folder(cart_id, assets, commit, checkout)
    info = build(cart_id, os.path.join(BUILD, "verify-release"), checkout, commit,
                 signed=False)
    wasm_module, wasm_cart, elf_cart, _root, _files, check = moybyte_tools(
        checkout, load_recipe(cart_id), native=bool(native_chips(manifest)))
    meta = load_json(os.path.join(CARTS, cart_id, "cart.json"))
    main = manifest.get("main", "main.wasm")
    chip_of = {wasm_cart.aot_name(main, chip): (chip, None) for chip in meta["chips"]}
    for chip in native_chips(manifest):
        chip_of[elf_cart.module_name(chip)] = (chip, elf_cart.sig_scheme())
    for stem, chip in native_modules(manifest):
        if stem != "main":
            chip_of["%s.%s.elf" % (stem, chip)] = (chip, elf_cart.sig_scheme())
    out = os.path.join(BUILD, "verify-release")
    folder = os.path.join(out, "out", cart_id, meta["folder"])
    for asset in assets:
        name = os.path.basename(asset)
        if name == info["source_asset"]["name"]:
            with open(asset, "rb") as f:
                blob = f.read()
            with open(os.path.join(out, "dist", cart_id, name), "rb") as f:
                ours = f.read()
            if gzip.decompress(blob) != gzip.decompress(ours):
                raise BuildError("%s: its tar is not this source's" % name)
            print("  %-22s %s" % (name, "identical" if blob == ours else
                                  "the same tar; the gzip layer differs (another zlib)"))
            continue
        if name != info["asset"]["name"]:
            raise BuildError("%s is not an asset of %s (%s, %s)" % (
                name, cart_id, info["asset"]["name"], info["source_asset"]["name"]))
        with zipfile.ZipFile(asset) as z:
            released = {n.split("/", 1)[1]: z.read(n) for n in z.namelist()}
        if sorted(released) != sorted(info["files"]):
            raise BuildError("the release holds %s; this build makes %s"
                             % (sorted(released), sorted(info["files"])))
        for fn in sorted(released):
            with open(os.path.join(folder, fn), "rb") as f:
                ours = f.read()
            data = released[fn]
            if fn.endswith((".aot", ".elf")):
                if fn not in chip_of:
                    raise BuildError("%s is not a module this build names" % fn)
                chip, scheme = chip_of[fn]
                module, sig = wasm_module.split(data)
                if module != ours:
                    raise BuildError("%s: the released module is not this build's" % fn)
                why = verify(wasm_module, check, data, chip, scheme)
                if not sig or why is not None:
                    raise BuildError("%s: the module is this build's, but its signature is "
                                     "refused: %s" % (fn, why or "none"))
                print("  %-22s this build's module, plus a trusted %d-byte signature"
                      % (fn, len(sig)))
            elif data != ours:
                raise BuildError("%s: the released file is not this build's" % fn)
            else:
                print("  %-22s identical" % fn)
    print("%s: %s correspond to this source" % (cart_id, ", ".join(
        os.path.basename(a) for a in assets)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("cart", help="the cart's id: a directory under carts/")
    ap.add_argument("--moybyte", default=os.path.join(os.path.dirname(ROOT), "moybyte"),
                    help="a local moybyte checkout to read the pinned tools from "
                    "(read-only; default ../moybyte; GitHub when it lacks the commit)")
    ap.add_argument("--twice", action="store_true",
                    help="build a second time from scratch and require identical bytes")
    ap.add_argument("-o", "--out", default=BUILD, help="where out/ and dist/ go (default build/)")
    ap.add_argument("--allow-dirty", action="store_true",
                    help="build from a tree with changes (the cart says so)")
    ap.add_argument("--unsigned", action="store_true",
                    help="leave the modules unsigned and a Lua cart without its signed "
                    "chunks: no key needed; a console runs the modules with Settings -> "
                    "Unknown sources on, and the Lua scripts from RAM")
    ap.add_argument("--verify-release", metavar="ASSET", nargs="+",
                    help="build unsigned and check released assets against this source: "
                    "the cart's zip (its modules signed with a key the firmware trusts) "
                    "and the source bundle")
    ap.add_argument("--file-prefix", default="", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    checkout = args.moybyte if os.path.isdir(os.path.join(args.moybyte, ".git")) else None
    try:
        commit = source_commit(args.allow_dirty)
        if args.verify_release:
            verify_release(args.cart, args.verify_release, checkout, commit)
            return 0
        build(args.cart, args.out, checkout, commit, args.file_prefix, not args.unsigned)
        if args.twice:
            again = os.path.join(BUILD, "again")
            build(args.cart, again, checkout, commit, args.file_prefix, not args.unsigned)
            diff = compare(os.path.join(args.out, "out", args.cart),
                           os.path.join(again, "out", args.cart))
            diff += compare(os.path.join(args.out, "dist", args.cart),
                            os.path.join(again, "dist", args.cart))
            if diff:
                raise BuildError("the second build differs: %s" % ", ".join(diff))
            print("%s: the second build is byte-identical" % args.cart)
        if args.unsigned:
            print("%s: the modules are unsigned; a console runs this cart with Settings -> "
                  "Unknown sources on. To install it:" % args.cart)
            print("  python3 install.py %s /path/to/sdcard/moybyte/carts --build %s"
                  % (args.cart, args.out))
    except (BuildError, subprocess.CalledProcessError) as exc:
        print("build: %s" % exc, file=sys.stderr)
        return 2
    except Exception as exc:  # the moybyte tools raise their own ToolError
        if type(exc).__name__ != "ToolError":
            raise
        print("build: %s" % exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
