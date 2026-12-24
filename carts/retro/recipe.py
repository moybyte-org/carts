# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Nikola Jovicic
"""Retro as a compiled Moybyte cart: the recipe scripts/build.py runs.

The cart is nine programs, each a module of its own under its own licence
(NOTICE): a library, main, and an emulator for each system. src/ is the port:
its fetch.sh takes each emulator at a pinned commit and changes it (its
patches), its build.py builds every module, its licences.py judges each by its
own files. They run where they expect to be, moybyte/experiments/retro_go/ of
the pinned moybyte files scripts/build.py hands a recipe.

What the modules are built of is the bundle's upstream/: every file the
compiler reads (licences.py's list), what makes a file it reads, and each
upstream's licence, held together to SOURCES_SHA256. Everything else that was
fetched is taken away before anything is built, so what the bundle lacks no
module has.

It writes main.wasm, each emulator's <stem>.wasm, the manifest, the cover and
LICENSES.txt: NOTICE, then the licences' texts (licenses/texts.txt, which
licences.py makes from the upstreams' own copies). The boards' modules,
<stem>.<chip>.elf, are built as scripts/build.py asks for each.
"""

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile

MOYBYTE_FILES = ("tools/jet_cart.py",)      # finds wasi-sdk for src/build.py
MOYBYTE_SHA256 = "a8438d2239a354b523e1a17d85bd1f8e6901f6cac2c2456dc18de437643eed47"
MOYBYTE_LICENCES = (("MIT (Moybyte)", MOYBYTE_FILES, ()),)

# The tree of upstream/ in the source bundle: every "path sha256", sorted, one
# per line.
SOURCES_SHA256 = "b6b2aa315a8085c7b9d77f6028a6c68eb5dd61c64890b84532671f0eadffb623"

# Binaryen's wasm-opt, whose Asyncify four of the wasm modules go through.
BINARYEN = ("https://github.com/WebAssembly/binaryen/releases/download/version_132/"
            "binaryen-version_132-x86_64-linux.tar.gz",
            "195ddc94f9bc89f45abdabb0b9eea86023d727ba90eac8b35b80f2544fc30572")

HOME = "moybyte/experiments/retro_go"
UPSTREAM = "upstream"
STEMS = ("library", "gbc", "nes", "pce", "sms", "gba", "gen", "ps1", "snes")
# What the compiler does not read and the source is not whole without: the
# licences, what a file it reads is made from, and how.
MORE = (r"\.src/(COPYING|README\.md)",
        r"\.src/retro-core/components/(gnuboy|nofrendo|smsplus|pce-go)/(COPYING|CREDITS)",
        r"\.src/components/retro-go/fonts/LICENSE",
        r"\.nestopia/NstDatabase\.xml",
        r"\.gpsp/(COPYING|bios/.*)",
        r"\.gpsp/libretro/libretro-common/file/file_path\.c",
        r"\.pcsx/(COPYING|README\.md|THIRD_PARTY_NOTICES\.md)",
        r"\.pcsx/components/pcsx/(UPSTREAM|core/COPYING|core/AUTHORS)",
        r"\.clownmdemu/(.*/)?(README\.md|readme\.txt|LICENCE\.txt|licence\.txt)",
        r"\.musashi/(readme\.txt|m68kmake\.c|m68k_in\.c)",
        r"\.faust/(COPYING|README\.md)")


def tree(top):
    """{path under `top`: its file}, less any git folder."""
    out = {}
    for at, dirs, names in os.walk(top):
        dirs[:] = [d for d in dirs if d != ".git"]
        for n in names:
            p = os.path.join(at, n)
            if not os.path.islink(p):
                out[os.path.relpath(p, top).replace(os.sep, "/")] = p
    return out


def tree_sha256(files):
    return hashlib.sha256("\n".join(sorted(
        "%s %s" % (p, hashlib.sha256(d).hexdigest()) for p, d in files.items())).encode()).hexdigest()


def run(ctx, home, *argv, **env):
    r = subprocess.run(argv, cwd=home, env=dict(os.environ, **env), capture_output=True, text=True)
    if r.returncode != 0:
        raise ctx.error("%s:\n%s%s" % (" ".join(argv), r.stdout[-3000:], r.stderr[-3000:]))
    return r.stdout


def wasm_opt(ctx):
    url, pin = BINARYEN
    ctx.fetch(url, pin, "binaryen-132.tar.gz")
    build = os.path.dirname(os.path.dirname(ctx.stage))
    out = os.path.join(build, "toolchain", "binaryen-132", "wasm-opt")
    if not os.path.isfile(out):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        with tarfile.open(os.path.join(build, "cache", "binaryen-132.tar.gz")) as tar:
            data = tar.extractfile("binaryen-version_132/bin/wasm-opt").read()
        with open(out + ".part", "wb") as f:
            f.write(data)
        os.chmod(out + ".part", 0o755)
        os.replace(out + ".part", out)
    return out


def sources(ctx, home):
    """{path: bytes} of what the modules are built of, fetched into `home`,
    and `home` with nothing else of what was."""
    ours = set(tree(home))
    run(ctx, home, "sh", "fetch.sh", "--sources")
    listed = set()
    for ln in run(ctx, home, sys.executable, "licences.py", "--list").splitlines():
        p = ln.strip()
        if ln.startswith("      ") and p.startswith(".") and not p.startswith("../"):
            listed.add(p)
    out = {}
    for path, at in tree(home).items():
        if path in ours or path.startswith(("build/", "__pycache__/")):
            continue
        if path in listed or any(re.fullmatch(m, path) for m in MORE):
            with open(at, "rb") as f:
                out[path] = f.read()
        else:
            os.remove(at)
    if listed - set(out):
        raise ctx.error("listed and not fetched: %s" % ", ".join(sorted(listed - set(out))))
    got = tree_sha256(out)
    if got != SOURCES_SHA256:
        raise ctx.error("what the modules are built of hashes to %s; the pin is %s"
                        % (got, SOURCES_SHA256))
    shutil.rmtree(os.path.join(home, "build"), ignore_errors=True)
    return out


def pins(ctx, home):
    """SOURCE.txt's: each upstream at the commit fetch.sh takes."""
    with open(os.path.join(home, "fetch.sh")) as f:
        at = dict(re.findall(r"(?m)^(\w*PIN)=([0-9a-f]{40})$", f.read()))
    repos = {"retro-go": ("PIN", "ducalex/retro-go"), "nestopia": ("NESTOPIA_PIN", "0ldsk00l/nestopia"),
             "mame": ("MAME_PIN", "mamedev/mame"), "gpsp": ("GPSP_PIN", "midworld/gpsp"),
             "pcsx-esp32": ("PCSX_PIN", "midworld/pcsx-esp32"),
             "clownmdemu": ("CLOWN_PIN", "Clownacy/clownmdemu-core"),
             "musashi": ("MUSASHI_PIN", "kstenerud/Musashi"),
             "supafaust": ("FAUST_PIN", "libretro/supafaust")}
    if set(at) != {pin for pin, _repo in repos.values()}:
        raise ctx.error("fetch.sh's pins are %s" % ", ".join(sorted(at)))
    out = {name: {"url": "https://github.com/%s/tree/%s" % (repo, at[pin]), "commit": at[pin]}
           for name, (pin, repo) in repos.items()}
    out["binaryen"] = {"url": BINARYEN[0], "sha256": BINARYEN[1]}
    return out


def build(ctx, folder):
    root = os.path.join(ctx.stage, "moybyte")
    home = os.path.join(ctx.stage, *HOME.split("/"))
    cart = os.path.join(home, "retro_go.moy")
    shutil.copytree(ctx.moybyte, root, ignore=shutil.ignore_patterns("__pycache__"))
    shutil.copytree(os.path.join(ctx.cart_dir, "src"), home,
                    ignore=shutil.ignore_patterns("__pycache__"))
    os.makedirs(cart)
    shutil.copyfile(os.path.join(ctx.cart_dir, "manifest.json"), os.path.join(cart, "manifest.json"))
    shutil.copyfile(os.path.join(ctx.cart_dir, "NOTICE"), os.path.join(cart, "SOURCE.txt"))
    files = sources(ctx, home)

    differ = [ln for ln in run(ctx, home, sys.executable, "match_number.py").splitlines()
              if "the manifest says" in ln]
    if differ:
        raise ctx.error("manifest.json's match numbers: " + "; ".join(differ))
    env = {"WASI_SDK_PATH": ctx.wasi_sdk, "WASM_OPT": wasm_opt(ctx)}
    run(ctx, home, sys.executable, "build.py", *STEMS, "--chip", "wasm", **env)
    with open(os.path.join(cart, "LICENSES.txt"), encoding="utf-8") as f:
        texts = f.read()
    if texts.encode() != ctx.read("licenses/texts.txt"):
        raise ctx.error("carts/retro/licenses/texts.txt is not what the upstreams' own texts make "
                        "(%s)" % os.path.join(cart, "LICENSES.txt"))

    manifest = json.loads(ctx.read("manifest.json"))
    for stem in ["main"] + sorted(manifest["moybyte"]["modules"]):
        shutil.copyfile(os.path.join(cart, stem + ".wasm"), os.path.join(folder, stem + ".wasm"))
    for name in ("manifest.json", "cover.png"):
        shutil.copyfile(os.path.join(ctx.cart_dir, name), os.path.join(folder, name))
    with open(os.path.join(folder, "LICENSES.txt"), "w", encoding="utf-8", newline="\n") as f:
        f.write(ctx.read("NOTICE").decode() + "\n" + texts)
    with open(os.path.join(folder, "main.wasm"), "rb") as f:
        wasm = f.read()

    def module(chip, path, signed):
        name = os.path.basename(path)
        stem = name.split(".")[0]
        run(ctx, home, sys.executable, "build.py", "library" if stem == "main" else stem, "--chip", chip)
        bad = run(ctx, home, sys.executable, "-c", "import licences; [print(*w) for w in licences.unspoken().items()]")
        if bad:
            raise ctx.error(bad)
        with open(os.path.join(cart, name), "rb") as f:
            data = f.read()
        if signed:
            from tools import elf_cart
            data = ctx.wasm_module.sign(data, chip, ctx.wasm_module.signing_key(),
                                        scheme=elf_cart.sig_scheme())
        with open(path, "wb") as f:
            f.write(data)

    stage = ["mkdir -p %s" % HOME, "cp -r carts/retro/src/. %s/. %s/" % (UPSTREAM, HOME),
             "mkdir %s/retro_go.moy" % HOME,
             "cp carts/retro/manifest.json %s/retro_go.moy/" % HOME,
             "cp carts/retro/NOTICE %s/retro_go.moy/SOURCE.txt" % HOME]
    names = " ".join(STEMS)
    return {
        "wasm": wasm, "pins": pins(ctx, home),
        "sources": {"%s/%s" % (UPSTREAM, p): d for p, d in files.items()},
        "rebuild": {
            "lines": stage + [
                "# wasm-opt is Binaryen 132's (SOURCE.txt in the cart says where it is).",
                "WASI_SDK_PATH=$WASI_SDK WASM_OPT=/path/to/wasm-opt \\",
                "    python3 %s/build.py \\" % HOME, "    %s --chip wasm" % names],
            "wasm": "%s/retro_go.moy/main.wasm" % HOME},
        "native": {"module": module, "rebuild": {
            "lines": ["python3 %s/build.py %s --chip {chip}" % (HOME, names)],
            "modules": "%s/retro_go.moy/" % HOME}}}
