# All Exclusive Characters Added: costumes and pack changes

Mod: **All Exclusive Characters Added [Switch Lightning] 1.2.1** by raypro,
GameBanana [656436](https://gamebanana.com/mods/656436), file `aeca_switch_lightning__8ce13.7z`
(sha256 `fd316a6a0c75b61fc4ea787e424b48d5d7d757db417f543611467bbd347d64cf`).
In Legendary Upgrade it is the mod `RLMergedPack.ExclusiveCharacters`.

The mod has 339 files: 336 game files (94 animation packs, 123 textures, 48 templates, 71 actors and others),
texts in 13 languages, a metadata file, a thumbnail and an empty `removed_files.txt`. It replaces no hero;
it adds 14 costumes to the Heroes gallery.

## Costumes

The game then has 48 costumes. The 44 Switch costumes are all there, plus 4 that the Switch version doesn't have.
Every costume's files were followed through the installed game (199 character actors, about 24,000 referenced files):
nothing is missing.

### Added by the mod (14)

All 14 have all four forms: normal, duck, Moskito (shooter levels) and the score HUD.

| In game | Character | File name | From |
|---|---|---|---|
| Assassin Ray | Rayman | `rayman_assassin` | Switch |
| Funky Ray | Rayman | `rayman_bonusappli` (packs: `demo`) | Switch |
| Ray Plumber | Rayman | `rayman_mario` | Switch |
| Ray of Persia | Rayman | `rayman_pop` | Switch |
| Splinter Ray | Rayman | `rayman_splinter` | Switch |
| Ray Vaas | Rayman | `rayman_vaas` | Switch |
| Glob Plumber | Globox | `globox_luigi` | Switch |
| Glob Cell | Globox | `globox_splintercell` | Switch |
| Far Glob | Globox | `globox_vaas` | Switch |
| Avelina | Barbara | `barbara_assassin` | Switch |
| Shadow Ray | Rayman | `rayman_shadow` | not on Switch (added by the mod author) |
| Assassin Ray (PS3) | Rayman | `rayman_assassinps3` | not on Switch (added by the mod author) |
| Green Teensy | Teensy | `teensy_green` | not on Switch (added by the mod author) |
| Dark Teensy | Teensy | `teensy_dark` | not on Switch (added by the mod author) |

### Already in the PC game (34)

Rayman, Raybox, Raymolk, Raymesis, Rayomz, Sir Rayelot, the Ubisoft Rayman costume (no name on PC);
Globox, Red Globox, Globolk, Glombrox, Poglox, Sir Globrax;
Barbara, Aurora, Estelia, Ursula, Olympia, Elysia, Twila, Selena, Emma, Sibylla;
Teensy Hermit (two entries), GlobTeen, Goth Teensy, Teensy Wizard, Ninja Teensy, Teensy Ray, The First King,
Flaming Teensy, Teensy Queen, The Golden Teensy.

## What the pack changes in the mod

The download is used as is, then changed by `tools/patch_aeca.py` (115 changes) and `tools/fix_texture_stats.py`
(32 textures). `tools/split_mods.py` writes it as its own mod; one shared file goes into the compatibility mod.
Compared with the download, 134 files differ and 6 are added; all other files are byte for byte the download's.

### 1. Animation packs: PC version byte (82 files, `patch_aeca.py`)

Byte 3 of 82 `.pbk.ckd` files is the Switch version 0x12; every PC pack uses 0x10. Set to 0x10. The layout is the
same in both versions (checked on the ~1,300 packs both versions share; only internal IDs that link pieces inside
each file differ).

Packs of Assassin Ray, Avelina, Glob Plumber, Glob Cell, Far Glob, Ray Vaas, Ray Plumber, Ray of Persia,
Funky Ray, Splinter Ray, the Ubisoft costume and Assassin Ray (PS3): normal, duck and Moskito forms
(27 of the 82 are Moskito packs).

### 2. Splinter Ray textures: PC header (4 files, `patch_aeca.py`)

`rayman_pack_splinter_001_0/_1` and `rayman_pack_costume_splinter_001_0/_1`: header version 0x17 -> 0x0D, and the
Switch tag `a9aab4d1` -> PC DXT5 tag `3129e667` where present. The image data is unchanged.

### 3. Game config (`gameconfig.isg.ckd`, `patch_aeca.py`)

- Ray Vaas (costume `33cea0b6`) and Far Glob (`7e67e849`) had no name ID (0xFFFFFFFF) -> 6490 and 6492, as on
  Switch. The mod's own texts define those IDs.
- Avelina's unlock rule used condition `3c8ad937` (Selena's) -> `8116da18`, as on Switch and the other added
  costumes.

### 4. Rayman costume bone sets (4 files, `patch_aeca.py`) — tested in game

Each special Rayman costume selects a bone set in its actor file. The IDs are defined in PC's own
`rayman_template1.skl`. The mod gave four costumes the default set `0e28f0a1`:

| File (`world/common/playablecharacter/rayman/`) | Costume | Change |
|---|---|---|
| `rayman_mario.act.ckd` | Ray Plumber | `0e28f0a1` -> `cc507965` |
| `rayman_splinter.act.ckd` | Splinter Ray | `0e28f0a1` -> `bfe58365` |
| `rayman_bonusappli.act.ckd` | Funky Ray | `0e28f0a1` -> `a3c50130` |
| `rayman_pop.act.ckd` | Ray of Persia | no bone set on Switch: switch flag 1 -> 0, ID -> `ffffffff` |

With the default set Ray Plumber's cap wings were not drawn while he floats (reported by several players on the
mod page). Now they are; the other three look normal.

### 5. Glob Plumber and bone-set switches (7 files, `patch_aeca.py` + `tools/aeca_actor_patches.json`) — tested in game

- `globox_luigi.act.ckd` (Glob Plumber): his piece-swap list was a copy from another Globox costume (15 entries,
  bone set `cbe96702`, piece IDs his pack doesn't have). Replaced with the Switch list: 16 entries with his own
  bone set `e7caf546` (all 16 pieces are in his pack; the bone sets are in PC's `globox_template1.skl`).
- `duck_globox_luigi.act.ckd`: his duck form's list was empty -> the Switch's one entry.
- Bone-set switch on where the Switch has it off -> off: `globox_splintercell` (Glob Cell),
  `duck_globox_splinercell`, `shootermoskitoglob_splintercell`, `duck_rayman_pop`, `shootermoskitoray_pop`.

Each replacement is an exact byte string that must match once, or the build stops. After these, every patched actor
differs from its Switch file only by the normal Switch-to-PC conversion and the items under "Left as the mod has it".

### 5b. Teleport trails (6 new files, 9 actors, `patch_aeca.py` + `tools/aeca_trails.json`)

The trail is the coloured light streak a character leaves when the game moves it across the level. The mod gave
the added costumes Globox's, Sir Globrax's or Olympia's trail. Now each uses its Switch trail:

- New: `teleporttrail_raymanmario`, `_raymanassassin`, `_raymanbonusappli`, `_raymansplinter`, `_globoxluigi`,
  `_barbaraassassin` (in `world/common/fx/actors/trails/`). Each Switch trail is a stock trail with other colours,
  so it is built from the stock PC trail plus the Switch colour bytes. The method rebuilt all 380 test pairs
  from the 21 trails both versions have exactly.
- Actors pointed to their Switch trail: Ray Plumber, Assassin Ray, Funky Ray, Splinter Ray, Glob Plumber, Avelina,
  and Ray Vaas and Far Glob (Raymesis's trail) and Ray of Persia (Rayman's), which exist on PC already.

### 6. Texture header statistics (32 files, `fix_texture_stats.py`)

The pixel statistics in the TEX header (bytes 33–39) are recomputed from the image. The image data is unchanged.
Dark Teensy's two textures keep their original header size (`--revert-dims`).

Duck: Avelina `_1`; Glob Plumber `_1`; Glob Cell `_0/_1`; Far Glob `_0/_1`; Assassin Ray `_0/_1`;
Assassin Ray (PS3) `_0/_1`; Funky Ray `_0/_1`; Ray Plumber `_0/_1`; Ray of Persia `_0/_1`; Splinter Ray `_0/_1`;
Ray Vaas `_0/_1`. Rayman: Funky Ray costume `_0/_1`, Ray Vaas `_1`. Moskito: Assassin Ray `_1`,
Assassin Ray (PS3) `_1`. HUD bars: `ui_bar_barbara_a13`, `ui_bar_globox_a10`, `ui_bar_rayman_a9/a10/a13/a14`,
`ui_bar_rayman_ps3`.

### 7. Packaging (`split_mods.py`)

- `costumeteensy_rosebonbon.tpl.ckd` (Teensy Queen) is also changed by Fixes & Improvements. The compatibility mod
  holds a byte-by-byte merge of both mods' edits against the stock file.
- The empty `removed_files.txt` is not copied.
- Metadata: name "(modified)", a description of these changes, and changelog entries. Texts, thumbnail and
  everything else are the download's.

## Left as the mod has it

- **Draw order.** One small draw-order value differs from the Switch on some Globox, Avelina and Moskito forms
  (0.02 instead of about 0.019, or 0 instead of 0.02 on Moskito forms). Not visible.
- **Far Glob** has a backlight texture and material the Switch file doesn't have (part of the mod's "Switch
  Lightning" lighting), and one value of 1.8 where the Switch has 2.0.
- **File names.** Glob Cell's Moskito textures are named `..._splinter_...` instead of `..._splintercell_...`, and the
  duck actor is `duck_rayman_splinter.act` instead of the Switch's `duck_rayman_spinter.act`. The game config uses the
  mod's names, so they load.
- **Game config.** The name table lists Ray Plumber, Glob Plumber, Assassin Ray, Splinter Ray, Avelina and Funky Ray
  twice, and the unlock list has one extra empty entry. Probably harmless.
- **Rayman Legends: Journey (DLC).** Text IDs 6490–6495 are also used by that mod, and it has its own game config, so
  the two can't be used together.

## Checked in game

| Change | Status |
|---|---|
| Ray Plumber's wings (4) | confirmed: wings show while floating (Steam folder, AIO exe, 2026-12-25) |
| Splinter Ray, Funky Ray, Ray of Persia (4) | look normal |
| Glob Plumber, Glob Cell, Ray of Persia's other forms (5) | look normal |
| Teleport trails (5b) | installed 2026-12-26, not yet seen in game |
| Version byte (1) | the pack has always used it; that it caused the Moskito softlock is not confirmed |
| Splinter Ray headers (2) | not compared in game against the old header |
| Names and Avelina's unlock (3) | not checked in game |
| Header statistics (6) | not visible |

Backups of the installed files from before these fixes: `G:\Rayman Work\backups\plumber_wings_2026-12-25`.
