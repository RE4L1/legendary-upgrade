# Legendary Upgrade: a Rayman Legends mod pack, built from GameBanana

Part of [Legends Enhanced](https://github.com/RE4L1/legends-enhanced). Builds the Legendary Upgrade mod pack from the original GameBanana downloads of the mods in the [Legendary Upgrade collection](https://gamebanana.com/collections/240656) as **one Rayman Control Panel mod per GameBanana mod** (plus a small compatibility mod), checks every output file by SHA-256, and installs them into the game's Rayman Control Panel mod library. Each mod then shows in Rayman Control Panel's Mod Loader and in Legends Enhanced's **Mods** tab, where it can be turned off (its original files come back) or on again.

## Install through Steam (launch options)

1. Make sure the game files are unmodified. If you installed mods before, use Steam > Rayman Legends > Properties > Installed Files > **Verify integrity of game files**.
2. Paste this into Steam > Rayman Legends > Properties > **Launch Options**:
   ```
   powershell -c "irm https://re4l1.github.io/legends-enhanced|iex" #RLPACK %command%
   ```
3. Start the game from Steam.

The line runs [`docs/boot.ps1`](docs/boot.ps1), which GitHub Pages serves at that address, so it always runs the latest version. That script checks the launcher release against its pinned SHA-256. PowerShell is part of Windows, and the launcher downloads Python and 7-Zip itself.

This short line needs internet on every launch. To play offline as well, use this line instead. It saves the script once, runs the saved copy, and refreshes it after the game closes when online:
```
powershell -ep bypass -w h -c "$f=$env:LOCALAPPDATA+'\rlpack.ps1';if(!(test-path $f)){iwr -useb https://re4l1.github.io/legends-enhanced/boot.ps1 -o $f};& $f" #RLPACK %command%
```

**First launch:** a console window opens and:
- downloads the launcher, portable Python 3.13.17 (python.org) and 7-Zip's `7zr.exe` 26.06 (7-Zip's official GitHub), each checked against a pinned hash
- downloads the 5 mods from GameBanana, then builds and verifies the pack
- adds the 8 mods to the game's mod library `<game>\.rcp_mods` (hidden folder, the same one Rayman Control Panel uses) and applies them: the original of every file a mod changes is kept in `.rcp_mods\file_history`, exactly as Rayman Control Panel keeps it
- then closes the window and starts the game

It takes a few minutes and needs about 2 GB free on the system drive and about 9 GB on the game drive (while a mod change is applied, a new copy of `Bundle_PC.ipk` is written next to the old one).

**Later launches:** the window is hidden and the game starts right away. Only file sizes and dates are compared with the last check. If they changed (Steam restored the game files, or you changed mods in Rayman Control Panel), the library is checked and applied again if needed. Mods you removed in Rayman Control Panel stay removed.

**Turning mods off and on:** in Rayman Control Panel (Mod Loader: untick, Apply), or in the Legends Enhanced overlay (F1 > **Mods**: untick, Restart to apply). The game keeps its archives open while it runs, so the Mods tab saves the change and applies it at the next start, before the game loads anything. **Turn all off** gives back the original game files (the same contents; turned-off files are stored uncompressed, as Rayman Control Panel does it).

| Mod (highest priority first) | From |
|---|---|
| DualShock 3 HUD | GameBanana 34283, used as downloaded. PlayStation 3 prompts: the Xbox prompt files point at the PS3 ones the game already has. Installed **off**; Legends Enhanced's Button prompts switch (Options) turns it on. Only one of this and PlayStation 4 button prompts can be on. |
| PlayStation 4 button prompts | Built on your PC by `tools/ps4_prompts.py` from the game's own files and the PS4 button art of GameBanana 761435 (DualShock 4 HUD download; only its 7 art files are used, so the pack's L2 is added here too). As on the PS4 version, the PS4 files sit in their own folders next to the PS3 ones (`buttonsps4`, `classicpadtutops4`, PS4 copies of the PlayStation tutorial texts), and the Xbox prompt files point at them. Installed **off** (Xbox prompts, as stock); Legends Enhanced's Button prompts switch (Options) turns it on. |
| Uncompressed Music + HD Rayman Stele (Switch/PS4) | GameBanana 761425 |
| Legendary Upgrade compatibility | F&I 2.0 and All Exclusive Characters both change `costumeteensy_rosebonbon`; this holds the file with both changes. It is applied only while both are on (its `requires.txt`). In Rayman Control Panel, turn it off yourself when you turn either of them off. |
| Definitive Edition title screen (with subtext) | GameBanana 532904 |
| All Exclusive Characters Added [Switch Lightning] | GameBanana 656436 (locally patched) |
| Fixes & Improvements 2.0.0 Alpha 5 | GameBanana 483956 (2 files left out) |
| Fixes & Improvements 1.3.2 (Fixed Assets) | GameBanana 483956 |
| Uncompressed PS4 Assets | GameBanana 490773 (locally patched) |

Each mod keeps its GameBanana name; "(modified)" after it means its files differ from that GameBanana release (the build log says how: patched, left out or moved files). The Mods tab lists them under "Modpack - Legendary Upgrade 1.11.0" while they are as installed.

With all 8 on, the game gets the files of the local reference pack 1.7.0 except its 137 DualShock 3 HUD files (the prompt switch does that job) and with the art-only prompt files instead of its single DualShock 4 icon sheet (see below). An earlier single-mod install of the pack (`RaymanLegends.MergedPack.Local`) is turned off, not deleted. A full backup left by launcher 1.0.x (`_RLMergedPack_stock`) is put back first and removed.

**Trust:** `boot.ps1` itself is not hash-checked: whoever controls this GitHub repository controls what runs. Everything it downloads after that is pinned by SHA-256.

**On any error:** the game starts with its files as they were: game files are written as new copies and replaced only once a change is complete (an apply that was cut off is finished at the next start). The log is `%LOCALAPPDATA%\RLMergedPack\launcher.log`.

**To uninstall:** remove the launch options, then run this (adjust the game path if yours is different):
```powershell
powershell -ExecutionPolicy Bypass -File "$env:LOCALAPPDATA\RLMergedPack\launcher-1.1.0\launcher.ps1" -GameCmd '"C:\Program Files (x86)\Steam\steamapps\common\Rayman Legends\Rayman Legends.exe"' -Uninstall
```
It removes the pack's mods from the library and puts the original files back; other mods in the library stay. Alternatively, remove the mods in Rayman Control Panel. To remove everything, also delete `%LOCALAPPDATA%\rlpack.ps1` and `%LOCALAPPDATA%\RLMergedPack`.

`tools\rcp_library.py` applies the library the way Rayman Control Panel 14 does (format 0 library, format 1 mods; checked against Rayman Control Panel's own install of the 1.7.0 pack: every file content, every `file_history` original and the `localisation.loc8` texts are identical; `secure_fat.gf` has the same entries, with folder numbers assigned differently). It also runs on its own: `install`, `apply [--pending <file>]`, `check`, `list`, `uninstall`, `recover`.

## Run the build by hand

```
python build.py --game "C:\Program Files (x86)\Steam\steamapps\common\Rayman Legends"
```

Windows, Linux and macOS (point `--game` at the game folder, e.g. inside a Proton prefix's Steam library). The output goes to `RL_Merged_Pack` (one folder per mod and `pack.json`, the order highest priority first), and the downloads are kept in `rl_downloads`. Add `--archive` to also write `RL_Merged_Pack.7z`; `python build.py --help` lists the options.

## Prerequisites

- **Python 3.8+** with no extra packages.
- **7-Zip** (`7z`, `7zz`, `7za` or `7zr`): found on PATH or in Program Files. Otherwise pass `--seven-zip <path>`.
- **Rayman Legends PC, Steam v1.3.140380**, unmodified, or modded only through a Rayman Control Panel mod library: the script reads the stock files from `Bundle_PC.ipk` and `persistentLoading_PC.ipk` (through `.rcp_mods\file_history` for files a mod replaced, `tools\stock.py`) and never writes to them. Without a library the two IPKs are checked against pinned hashes; with one, every output file is still checked.
- About 630 MB of downloads (the PS4 assets archive alone is 521 MB) and about 4 GB of free space.

## What it does

1. **Download.** It fetches 5 files from `https://gamebanana.com/dl/<file id>`. Before each download it asks the GameBanana API to confirm the file ID's name and size, and afterwards it checks the pinned SHA-256. On any mismatch it aborts.

   | Layer | GameBanana mod | File ID | File |
   |---|---|---|---|
   | ps4 | [490773](https://gamebanana.com/mods/490773) Uncompressed PS4 Assets | 1123887 | uncompressed_ps4_assets.7z |
   | fa132 | [483956](https://gamebanana.com/mods/483956) Fixes & Improvements 1.3.2 | 1239740 | fa132.zip |
   | fai | [483956](https://gamebanana.com/mods/483956) Fixes & Improvements 2.0.0 Alpha 5 | 1946642 | fai200_alpha5_194_.7z |
   | aeca | [656436](https://gamebanana.com/mods/656436) All Exclusive Characters Added 1.2.1 (Switch Lightning) | 1816499 | aeca_switch_lightning__8ce13.7z |
   | title | [532904](https://gamebanana.com/mods/532904) Definitive Edition title screen (with subtext) | 1250843 | definitive_edition_titlescreen_withsubtext.zip |

2. **Extract.** Each archive goes into its own empty folder under `%TEMP%\rl_rebuild_*`, which is deleted at the end unless you pass `-KeepWork`.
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

Existing folders are never overwritten. If the `--out` folder exists, the script stops.

## Difference from the local reference pack

The local reference `RL_Merged_Pack` 1.7.0 also contains 10 files converted from console game dumps (8 uncompressed Switch music pieces, the Switch `stelerayman` texture, the PS4 DualShock 4 icon sheet). Since 1.10.0 they come from GameBanana too (mods 761425 and 761435, published 2026-12-22). The music is byte-identical; the stele and the icon sheet differ only in 3 unused texture-header bytes. The prompts mod adds the PS4 tutorial controller picture (6 files) to the PlayStation slots.

The 137 DualShock 3 HUD prompt files (GameBanana 34283) were removed in 1.8.0: that mod rewrote the Xbox prompt files, while the prompt switch keeps them stock. `expected_sha256.txt` lists every file of the mod folders and `pack.json` (1.9.0: one mod per GameBanana mod; up to 1.8.0 one merged mod; 1.10.0: the two console-file mods added).

`RL_Merged_Pack.7z` from `-Archive` holds the same files, but the archive itself is not byte-identical to ours because 7-Zip stores file timestamps. Compare the extracted files instead.
