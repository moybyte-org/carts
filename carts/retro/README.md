# Retro

Plays your own game files on a Moybyte console and in the browser: a library
of the files in the console's `Roms` folder, and an emulator for each system.
The cart comes with no games.

| system | files | emulator | the module's licence | plays on |
|---|---|---|---|---|
| Game Boy, Game Boy Color | `.gb` `.gbc` | gnuboy, from Retro-Go | GPL-2.0-only | ESP32-S3, ESP32-P4, browser |
| NES | `.nes` | nofrendo, from Retro-Go | GPL-2.0-only | ESP32-S3, ESP32-P4, browser |
| Master System, Game Gear | `.sms` `.gg` | SMS Plus, from Retro-Go, with MAME's Z80 | GPL-2.0-only | ESP32-S3, ESP32-P4, browser |
| PC Engine | `.pce` | PCE-GO, from Retro-Go | GPL-2.0-only | ESP32-S3, ESP32-P4, browser |
| Super Nintendo | `.sfc` `.smc` | Supafaust | GPL-2.0-only | ESP32-P4, browser |
| Game Boy Advance | `.gba` | gpSP | GPL-3.0-or-later | ESP32-P4, browser |
| Mega Drive | `.gen` `.smd` `.md` `.bin` | clownmdemu, with Musashi and MAME's Z80 | AGPL-3.0-only | ESP32-P4, browser |
| PlayStation (experimental) | `.cue` `.iso` `.pbp` | PCSX ReARMed | GPL-3.0-or-later | ESP32-P4, browser |

A console without a module for a system says it needs a faster console. The
PlayStation is experimental: 3D games run below their speed, with gaps in the
sound. Super Nintendo games with a Super FX or an SA-1 chip are refused.

A game's battery memory, or its memory card, is kept in the cart's own
`saves/` folder and follows the game file when it is renamed or moved. A row
on the pause card, Choose another game, goes back to the list. Two consoles
play a two-player game together over the network (Multiplayer in the list).

It needs a console with API level 20: a game's own row on the pause card, a
frame the console scales, a match's check, and the memory each system states
for its start are the newest it uses.

**Licences.** Each module is a program of its own under its own licence:
[NOTICE](NOTICE) says whose each part is, and
[licenses/texts.txt](licenses/texts.txt) holds the licences' texts. The
library and the port are MIT.

**The source.** [`src/`](src/) is the port: `fetch.sh` takes each emulator at
a pinned commit and applies its patch, `build.py` builds the modules,
`match_number.py` gives the number two consoles compare before a match
(`--write` puts it in a manifest), and `licences.py` holds every file of
every module to its module's licence. [`recipe.py`](recipe.py) runs them for
`scripts/build.py`, and each release carries the complete source as one file.
