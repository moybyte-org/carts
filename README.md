# Moybyte carts

Carts for [Moybyte](https://github.com/moybyte-org/moybyte) consoles: compiled
("runtime": "wasm") carts built by recipe, Lua apps and games ("runtime": "lua") and
theme packages ("runtime": "theme"). They're free, and never come preinstalled
on a console.

**Each cart is under the licence in its own folder**, `carts/<id>/`, which
its index entry names too. The carts here are under different licences, side
by side: don't assume one cart's licence from another's. The tooling around
them -- `scripts/`, `install.py`, `tests/` and the workflows -- is MIT
([LICENSE](LICENSE)). CI holds every cart to its own licence file and keeps
source from passing between carts.

## Install

With [moy](https://github.com/moybyte-org/moy-spec/releases/tag/player-latest):

```
moy install --index https://os.moybyte.com/carts/index.json --list
moy install --index https://os.moybyte.com/carts/index.json doom /path/to/sdcard/moybyte/carts
```

From a checkout of this repository, `python3 install.py doom /path/to/sdcard/moybyte/carts`
does the same (it runs moy's installer with this index). The installer
downloads the cart, checks every file against its hash, and writes a ready
cart folder. If a cart needs extra files, it shows you their licence and asks
before downloading them. It installs what moy runs, Lua and compiled carts;
a theme package is a Moybyte console's, which installs it with Get Carts. For a board without an SD card, install to a folder
on your computer and copy the cart over with Moybyte's `tools/push_cart.py`.

A Moybyte console installs from the same index with its Get Carts app: it is
the app's default shelf. A release's assets are served from Moybyte's release
bucket, `https://os.moybyte.com/releases/carts/<tag>/<asset>`, and the index
also names a **mirror** of each beside itself, `releases/<tag>/<asset>`,
which a browser console reads first. The bucket stays the canonical copy.
Every link the index names is on os.moybyte.com: its home is the shelf's
page, `https://os.moybyte.com/carts/`, a cart's `source` is its entry there
(`#<id>`), and its `release` is its asset in the bucket.

## Carts

| | cart | licence | notes |
|---|---|---|---|
| ![Doom](carts/doom/cover.png) | [Doom](carts/doom/) | GPL-2.0-or-later ([NOTICE](carts/doom/NOTICE)) | The shareware episode, with saved games. Needs about 3.3 MB of free PSRAM, so some boards run it and others show a notice. |
| ![ESP 88](carts/esp88/cover.png) | [ESP 88](carts/esp88/) | MIT ([LICENSES.txt](carts/esp88/LICENSES.txt)) | A two-minute neon city film in twelve cuts, played in a loop. Needs about 2.7 MB, so a board that cannot fit it shows a notice. |
| ![Jet Teapot](carts/teapot/cover.png) | [Jet Teapot](carts/teapot/) | MIT ([LICENSES.txt](carts/teapot/LICENSES.txt)) | The Utah teapot, lit and depth-buffered, with the camera yours. Runs on every console board. |
| ![Moy Party Pack](carts/partypack/cover.png) | [Moy Party Pack](carts/partypack/) | MIT ([LICENSE.txt](carts/partypack/LICENSE.txt)) | Wireless party games for up to eight players over ESP-NOW: a quiz buzzer with a scoreboard, a quick-draw reaction game and a hurdle sprint, with consoles, browsers and Zeros in Button Mode as the players' buttons. A Lua game. |
| ![Retro](carts/retro/cover.png) | [Retro](carts/retro/) | MIT, GPL-2.0-only, GPL-3.0-or-later and AGPL-3.0-only, a module each ([NOTICE](carts/retro/NOTICE)) | Plays your own game files from the console's Roms folder: a library, and an emulator for each of ten systems, four of them on an ESP32-P4 and in the browser alone, the PlayStation's experimental. It comes with no games. |
| | [Moy Mesh](carts/moymesh/) | MIT ([LICENSE.txt](carts/moymesh/LICENSE.txt)) | Text messages on the LoRa radio, on Meshtastic's channels and directly to a node under its key, its service listening through a game; it works with Meshtastic. A Lua app; a console without a LoRa radio does not install it. |

Each picture is the cart's `cover.png`, the one a console's store and shelf
show (moy-spec's SPEC.md 3.6). The index points at it on this site, so a new
cover shows without a new release; the next release carries it in the cart too.
Doom's is lettering drawn by [`carts/doom/cover.py`](carts/doom/cover.py), not
a frame of the game: every frame shows the WAD's art, which is id Software's.

## Doom's game data

Doom plays id Software's shareware `doom1.wad` (DOOM v1.9), under id's
[licence](carts/doom/licenses/doom1.wad.txt): anyone may copy it and give it
to others, unmodified, and nobody may charge or receive anything for it. So
this repository's site hosts it **free, unmodified, beside that licence**:
`files/doom/doom1.wad`, with the licence at `files/doom/doom1.wad.txt`. It is
never preloaded on a console, never seeded into one, and never sold.

The WAD never enters git (`scripts/validate.py` checks the whole history) and
is not in any release. Assembling the site downloads Debian's
`doom-wad-shareware` archive, checks it, takes the WAD out and checks that,
and publishes it with the licence beside it (`scripts/pages.py`). Doom's
index entry names both the copy here (its `mirror`) and Debian's archive: an
installer takes the file from here, and from Debian's archive when it cannot.

## Credits

Doom is id Software's. This port is built on ozkl's
[doomgeneric](https://github.com/ozkl/doomgeneric).

Jet, JetExamples and the scenes the Jet carts port are by
[CubeCoders](https://github.com/CubeCoders/Jet) (PhonicUK).

## Source and licences

A cart is built by `scripts/build.py`, one build for every cart: it runs the
cart's `recipe.py` (Doom's fetches doomgeneric at a pinned commit and patches
it; the Jet carts' run Moybyte's `tools/jet_cart.py` at a pinned moybyte
commit, through `scripts/jet_recipe.py`), compiles a module per chip and packs
the release: the cart, and its complete source as one archive, which says
whose each part is. A compiled cart whose manifest names native chips
(`"moybyte": {"native": [...]}`) carries, beside each chip's AOT module, a
native module per named chip, `main.<chip>.elf`, compiled from the same C by
Moybyte's `tools/elf_cart.py` at the same pinned commit with the ESP-IDF
toolchain release `scripts/build.py` pins; the console picks which runs. A
cart of several programs (`"modules"`; Retro's) carries each one's
`<stem>.wasm` and `<stem>.<chip>.elf` the same way, and its recipe builds
them. Moybyte keeps a stamped copy of the Jet carts' folders for
its own tests and on-glass guards (its `ports/jet/`); this repository is where
the carts change.

```
python3 scripts/build.py doom --unsigned -o ~/doom-build
python3 install.py doom /path/to/sdcard/moybyte/carts --build ~/doom-build
python3 scripts/build.py doom --verify-release doom.moy.zip doom-v4-source.tar.gz
```

A Lua app or game ("runtime": "lua") is its folder: `carts/<id>/` holds its
scripts (its `main` and the services its manifest's `moybyte.entries` name,
each a `.lua`), its manifest and config, its licence, a README, a cover and
a game's data under moy-spec's names (`sprites.moygfx`, `map.moymap`,
`flags.moyflags`, `sounds.json`), flat, and nothing else that is code. It has no recipe, chips or source bundle:
`scripts/build.py <id>` packs the committed folder, `cart.json` aside, byte
for byte, and the zip is its source, with each script's signed chunk beside
it (`x.luac`: the script compiled by Moybyte's Lua VM, signed with
Moybyte's Lua signing key), which lets a console run its code in place from
flash. The build reads the VM from a local moybyte checkout (`--moybyte`)
and refuses to make a Lua cart without the key; `--unsigned` makes one with
no chunks, whose scripts a console runs from RAM, and `scripts/store.py`
publishes no Lua cart without them. `scripts/validate.py`'s `check_lua`
says the rest.

A theme package is data a console's theme loader validates, and nothing in
it runs: `carts/<name>/` holds `theme.json` (its `name` is the folder's,
at most 4096 bytes, no `inherits`), its fonts (`*.fnt`, each with its
licence's full text beside it as `*.txt`), its sprite sheets (`*.moygfx`),
its licence and a cover, and a manifest that says `"runtime": "theme"`,
`"main": "theme.json"` and `"moybyte": {"type": "theme"}`. It has no
recipe, chips or source bundle: `scripts/build.py <name>` packs the
committed folder, `cart.json` aside, byte for byte, and needs no key,
compiler or moybyte checkout. `scripts/validate.py`'s `check_theme` says
the rest.

`--verify-release` rebuilds the cart from the checkout it runs in, so check a
release from the commit it was built from (the index's `build.commit`).

Only maintainers can sign a release. A cart you built yourself is unsigned, so
turn on Unknown sources in the console's Settings to run it.

The shelf's site -- `index.json`, the covers, the licence texts and the
mirrors -- is one folder that `scripts/pages.py` assembles, and that
os.moybyte.com serves at `/carts/` (Moybyte's `tools/site_local.sh --carts`).
It takes each release asset the index names from a build here (`build/dist/`)
or from the bucket, checks it against the index's size and sha256, and
publishes Doom's WAD as above; an index ahead of its release assembles
nothing. The folder's `index.json` is then signed with Moybyte's release key
(`tools/ota_sign.py sign-index` in a Moybyte checkout), which every console
holds and reads as reviewed; `scripts/sign_index.py` signs with the review key
instead, which lived only as this repository's GitHub secret. `scripts/store.py` puts a release's assets in the bucket, and
`scripts/make_index.py` writes the index after `scripts/build.py`, mirrors
included: an entry for each cart built here, from its
`build/dist/<id>/build.json`, and the entry the index already has for each
cart that is not. The index is Moybyte's store format, which a console's Get
Carts reads; `moy install` reads its common fields. The script's docstring
says where each field comes from.

```
python3 scripts/make_index.py
python3 scripts/store.py              # wrangler, signed in to the bucket
python3 scripts/pages.py --out _site
python3 ../moybyte/tools/ota_sign.py sign-index _site/index.json --key ~/.moybyte-ota-signing-key.pem
```

Then Moybyte's `tools/site_local.sh --carts ../carts/_site` and
`tools/site_deploy_cf.sh`, from a checkout of its master, publish the folder.
