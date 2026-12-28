# Legendary Upgrade

A Rayman Legends mod pack for the PC (Steam) version, part of [Legends Enhanced](https://github.com/RE4L1/legends-enhanced).
It is built from the original GameBanana downloads of the mods in the
[Legendary Upgrade collection](https://gamebanana.com/collections/240656), as **one Rayman Control Panel mod per
GameBanana mod** (plus a few small mods of its own), and every resulting file is checked against a pinned SHA-256.

## Install

Install [Legends Enhanced](https://legends-enhanced.pages.dev) (one Steam launch option, or `version.dll` next to the
game). At its first start choose **Install Modpack**. If you chose "Not now", the overlay's **Ask about mods again**
(F1 > Options) brings the question back at the next start. It needs no Python or 7-Zip: `version.dll` downloads the signed patch set from this repository's releases,
fetches the mods from GameBanana, checks every file and installs them into the game's mod library.

- The mods go into `<game>\.rcp_mods`, the same library Rayman Control Panel uses. The original of every file a mod
  changes is kept there, so each mod can be turned off again (the game files come back) and on again.
- Turn mods on and off in the overlay (F1 > **Mods**, applied at the next start, because the game keeps its files open
  while it runs) or in Rayman Control Panel's Mod Loader.
- Your saves are never touched. It needs about 640 MB of downloads and about 9 GB free on the game drive while a
  change is applied.
- Steam's "Verify integrity of game files" puts the original files back; the next start applies the mods again.

## The mods

| Mod (highest priority first) | From |
|---|---|
| Profile Button | The pack's own (`local_mods/profilebutton`): the text "Profile" in 13 languages from the Switch build. With Legends Enhanced's version.dll the console Profile button shows on My Card and opens your Steam profile in the Steam overlay; without it, nothing changes. |
| Plucked Bubble | The pack's own (`local_mods/pluckedbubble`): as on Switch and PS4, naked Rayman and naked Globox get the plucked bird in their co-op death bubble (4 textures, 2 animation packs from the Switch build; the 2 naked bubble actors point at them). |
| Blue Player Cards | The pack's own (`local_mods/blueplayercards`): as on Switch and PS4, other players' cards (from a leaderboard) get the blue suitcase background; your own My Stuff card stays brown. The Switch texture (lossless) and one changed reference in PC's card screen. The Statistics page stays brown. |
| DualShock 3 HUD | GameBanana 34283, used as downloaded. PlayStation 3 prompts: the Xbox prompt files point at the PS3 ones the game already has. Installed **off**; Legends Enhanced's Button prompts switch (Options) turns it on. Only one prompt mod (PS3, PS4, Switch Pro Controller, Switch Handheld) can be on. |
| PlayStation 4 button prompts | Built on your PC by `tools/ps4_prompts.py` from the game's own files and the PS4 button art of GameBanana 761435 (DualShock 4 HUD download; only its 7 art files are used, so the pack's L2 is added here too). As on the PS4 version, the PS4 files sit in their own folders next to the PS3 ones (`buttonsps4`, `classicpadtutops4`, PS4 copies of the PlayStation tutorial texts), and the Xbox prompt files point at them. Installed **off** (Xbox prompts, as stock); Legends Enhanced's Button prompts switch (Options) turns it on. |
| Switch Pro Controller HUD | GameBanana 763898 (Pro Controller file), used as downloaded. Switch prompts in their own folders (`buttonsswitchpro`, `switch_propadtuto`). Installed **off**; Legends Enhanced's Button prompts switch (Options) turns it on. |
| Switch Handheld HUD | GameBanana 763898 (Handheld file), used as downloaded. Switch prompts in their own folders (`buttonsswitch`, `switch_handheldtuto`). Installed **off**; Legends Enhanced's Button prompts switch (Options) turns it on. |
| Uncompressed Music + HD Rayman Stele (Switch/PS4) | GameBanana 761425 |
| Legendary Upgrade compatibility | F&I 2.0 and All Exclusive Characters both change `costumeteensy_rosebonbon`; this holds the file with both changes. It is applied only while both are on (its `requires.txt`). In Rayman Control Panel, turn it off yourself when you turn either of them off. |
| Definitive Edition title screen (with subtext) | GameBanana 532904 |
| All Exclusive Characters Added [Switch Lightning] | GameBanana 656436 (locally patched) |
| Fixes & Improvements 2.0.0 Alpha 5 | GameBanana 483956 (2 files left out) |
| Fixes & Improvements 1.3.2 (Fixed Assets) | GameBanana 483956 |
| Uncompressed PS4 Assets | GameBanana 490773 (locally patched) |

Each mod keeps its GameBanana name; "(modified)" after it in the Mods tab means its files differ from that GameBanana
release (the build log says how: patched, left out or moved files). All costumes and every change of All Exclusive
Characters: [docs/all_exclusive_characters.md](docs/all_exclusive_characters.md).

## How the pack is built

1. **Download.** It fetches 5 files from `https://gamebanana.com/dl/<file id>`. Before each download it asks the GameBanana API to confirm the file ID's name and size, and afterwards it checks the pinned SHA-256. On any mismatch it aborts.

   | Layer | GameBanana mod | File ID | File |
   |---|---|---|---|
   | ps4 | [490773](https://gamebanana.com/mods/490773) Uncompressed PS4 Assets | 1123887 | uncompressed_ps4_assets.7z |
   | fa132 | [483956](https://gamebanana.com/mods/483956) Fixes & Improvements 1.3.2 | 1239740 | fa132.zip |
   | fai | [483956](https://gamebanana.com/mods/483956) Fixes & Improvements 2.0.0 Alpha 5 | 1946642 | fai200_alpha5_194_.7z |
   | aeca | [656436](https://gamebanana.com/mods/656436) All Exclusive Characters Added 1.2.1 (Switch Lightning) | 1816499 | aeca_switch_lightning__8ce13.7z |
   | title | [532904](https://gamebanana.com/mods/532904) Definitive Edition title screen (with subtext) | 1250843 | definitive_edition_titlescreen_withsubtext.zip |

2. **Extract.** Each archive goes into its own empty folder under `%TEMP%\rl_rebuild_*`, which is deleted at the end unless you pass `--keep-work`.
3. **Patch.** These steps run as scripts in `tools\`:
   - `patch_ps4assets.py`: changes texture/sound headers to the PC versions (TEX 0x17→0x0D, RAKI 15→11, "Orbi"→"Win "). It removes 49 PS4-only sounds that are never loaded, and 2 sounds that are different edits from the PC versions.
   - `patch_aeca.py`: changes the version byte in 82 animation packs from 0x12 to 0x10 and gives 4 Splinter Ray textures PC headers. In the gameconfig it sets the Ray Vaas and Far Glob name IDs and fixes Avelina's unlock condition. It restores the Switch bone sets in 11 character files (Ray Plumber's wings, Glob Plumber's piece swaps; the byte strings are in `aeca_actor_patches.json`). All costumes and every change: [docs/all_exclusive_characters.md](docs/all_exclusive_characters.md).
   - `fix_texture_stats.py` (on AECA): corrects the pixel statistics in the texture headers.
4. **Mods.** `split_mods.py` writes one mod per layer, in priority order: compatibility > title > aeca > fai > fa132 > ps4.
   - Button prompts are left stock (Xbox). Since 1.8.0 the pack no longer includes DualShock 3 HUD, which rewrote the Xbox prompt files; PlayStation prompts are a switch in Legends Enhanced's `version.dll`, which points the game at the PlayStation prompt files instead.
   - It leaves out 2 lower-resolution F&I textures (a half-resolution Switch copy and a texture shrunk to 16×32).
   - `costumeteensy_rosebonbon` gets the edits from both F&I and AECA, merged byte by byte against the stock file, in the compatibility mod.
   - Animation files still in Switch versions get the PC version byte.
   - Afterwards `fix_texture_stats.py` and `fix_mipmaps.py` run on each mod.
5. **Verify.** Every file is compared against `expected_sha256.txt`. The script fails on any missing, extra or different file.

`tools/emit_patches.py` turns the result into the patch set `version.dll` installs (only the differences from the
game's own files, so no game files are shipped), and `tools/rcp_library.py` applies a mod library the way Rayman
Control Panel 14 does (`install`, `apply [--pending <file>]`, `check`, `list`, `uninstall`, `recover`).

## Build it by hand

```
python build.py --game "C:\Program Files (x86)\Steam\steamapps\common\Rayman Legends"
```

- Python 3.8+ with no extra packages, and 7-Zip (`7z`, `7zz`, `7za` or `7zr` on PATH, or `--seven-zip <path>`).
- Rayman Legends PC, Steam v1.3.140380, unmodified or modded only through a Rayman Control Panel mod library: the
  stock files are read from `Bundle_PC.ipk` and `persistentLoading_PC.ipk` (through `.rcp_mods\file_history` for files
  a mod replaced) and never written to.
- About 630 MB of downloads and 4 GB of free space. Runs on Windows, Linux and macOS.
- The output goes to `RL_Merged_Pack` (one folder per mod and `pack.json`); `python build.py --help` lists the options.
  Existing folders are never overwritten.

## Credits

The mods belong to their authors: Michu0204 (Fixes & Improvements), raypro (All Exclusive Characters), Blaster 3800
(Definitive Edition title screen), icup321 (Uncompressed PS4 Assets) and the authors of the prompt and console-file
mods listed above. The mod library format is Rayman Control Panel's (RayCarrot). Rayman, Rayman Legends and Ubisoft
are trademarks of Ubisoft Entertainment; no game files are included here.
