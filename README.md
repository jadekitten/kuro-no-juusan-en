# Black Thirteen (*Kuro no Juusan* / 黒ノ十三) — English Translation (v1.3)

English fan translation of **Kuro no Juusan** (黒ノ十三 / *Black Thirteen*), Tonkin House / System Sacom, PlayStation (PS1), 1996 (`SLPS-00505`).

## What's Translated
- **All 13 horror sound-novel stories** (complete text, choices, endings, and opening crawl `OP.TXT`):
  - *Iron Bridge* (`TK`) · *Door of Fate* (`UM`) · *Crying in the Rain* (`AU`) · *Lamia* (`RA`) · *The Mask* (`KM`) · *Tales of Demons* (`KK`) · *Misogynist* (`ON`) · *The Hitman* (`KY`) · *Her Library* (`KT`) · *Temperance* (`SS`) · *RUNNER* (`RN`) · *Snow in Darkness* (`YM`) · *Sound of Wings* (`HO`)
- **All menus & UI**: title/chapter select, options, sound test, memory card save/load dialogs, and floating-letter cutscene.
- **Custom English fonts & MIPS R3000A engine patch**:
  - Custom 8×16 4bpp Serif and Sans-Serif ASCII font sheets packed into the game's glyph format.
  - MIPS R3000A dual-character compositor patch so two 8-pixel English characters render per 16-pixel Japanese cell cleanly.
  - Mode 2 Form 1 EDC/ECC recalculation and ISO 9660 directory updates so the disc image remains 100% valid on real hardware and emulators.
- **Redrawn title art**: the title screen, its credit line, and the title card at the start of each story, each in the style of the original.
- **Translated FMV videos** (all 34 FMVs audited; 5 contained Japanese on-screen text):
  - `OP01.STR`, `OP02.STR`, `ED.STR` — the title logo redrawn as *Black Thirteen*, both as the glowing logo and on the book cover.
  - `STROLL.STR` — All 21 ending staff credit cards translated (preserving all split-screen horror artwork untouched via MDEC macroblock partial replacement).
  - `HO/SND2/DEAD.DUS` — All 16 Japanese title and credit cards in the secret System Sacom dev-team easter egg video translated (preserving all staff photos and flash transitions).

### Known Limitations
- In DuckStation, old text can show through pure-black areas of a picture. The original Japanese disc does the same. The redrawn title cards no longer do this.

## Hidden Debug Menu
The developers left a branch-select menu in the game, but nothing opened it. This patch enables it.

1. Choose a story, then hold **L1 + R1** while "Now Loading" is on screen.
2. Let go when **Debug / Off** appears. **Off** starts the story normally.
3. **Debug** lists **Branch 1-6**. Pick one to jump to that point in the story.

| Branches | Stories |
|---|---|
| 6 | The Mask, Door of Fate, Temperance, Tales of Demons, Snow in Darkness |
| 5 | Crying in the Rain, Sound of Wings, Her Library, RUNNER, Iron Bridge |
| 4 | Lamia, Misogynist, The Hitman |

Picking a branch the story does not have starts it from the beginning.

The Japanese disc and v1.1 can show the same menu with this GameShark code. It appears every time a story loads, and there a missing branch freezes the game:

```
8008A064 9DBE
8008A066 0C02
8008A068 0018
8008A06A 8FC4
8008A06C 0018
8008A06E AFC2
8008A168 281D
```

## Secret Staff Video
The original game hides a joke video starring the System Sacom developers. Its captions are translated in this patch.

1. Finish all 13 stories and let the ending play until it stops on "The Beginning".
2. Hold **L1 + L2 + R1 + R2 + Circle + Cross + Square** for about 20 seconds. Do not touch Triangle, Start or the D-pad.
3. Let go when the video starts. It plays again if the buttons are still held when it ends.

The screen stays black after the video, so reset the console to play again.

## Changes in v1.3
- Fixed a freeze in *The Mask* on the walk to the school at night. Pressing a button while the text was still appearing could print script commands on screen and lock the game.
- Fixed the same fault on 17 more pages in *Door of Fate*, *Lamia*, *Misogynist*, *The Hitman*, *Her Library*, *Temperance* and *Snow in Darkness*.
- Translated four short passages that were still in Japanese (three in *Door of Fate*, one in *Sound of Wings*).
- Added `tools/check_scripts.py`, which checks all 13 scripts for this kind of fault.

## Changes in v1.2
- Redrew the title logo in English on the title screen and in the opening, book-opening and ending movies.
- Redrew the 12 Japanese story title cards in English (*RUNNER* was already in English).
- Translated the credit line on the title screen.
- Fixed the loading screen showing through the title cards.
- Enabled the developers' hidden debug menu (hold L1 + R1 while a story loads).

## Changes in v1.1
- Fixed "Crying in the Rain" running off the edge of the story select screen (now "Crying in Rain" on that screen only).
- Corrected the build command in this README.

## Applying the Patch
Download `Kuro_no_Juusan_EN_v1.3.xdelta` (and optionally `Kuro no Juusan (English).cue`) from the [Releases](https://github.com/jadekitten/kuro-no-juusan-en/releases) page.

You need this exact original Redump `.bin` image:

| | |
|---|---|
| File | `Kuro no Juusan (Japan).bin` (Mode 2/2352, Track 01) |
| Size | `429,073,008` bytes |
| MD5 | `6baeb9e43dff1cccfe9f94bcdd8f4dc5` |
| SHA-1 | `a7997386ba6c884f3fce23dd00240a277da1426e` |

Apply the patch with [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher) or `xdelta3`:

```sh
xdelta3 -d -s "Kuro no Juusan (Japan).bin" Kuro_no_Juusan_EN_v1.3.xdelta "Kuro no Juusan (English).bin"
```

Expected patched output (`Kuro no Juusan (English).bin`):

| | |
|---|---|
| Size | `430,594,752` bytes |
| MD5 | `b2a6fef914cae31674450ad94ad2952f` |
| SHA-1 | `093465eb1b6384bf64584aa52c6d2e6ffab6fe93` |

Place `Kuro no Juusan (English).cue` next to `Kuro no Juusan (English).bin` to load it directly in DuckStation or burn/convert it.

### If Your Dump Is a `.chd` File
Extract the `.bin`/`.cue` with `chdman`, apply the xdelta patch, then optionally repack back to `.chd`:

```sh
chdman extractcd -i "Kuro no Juusan (Japan).chd" -o "Kuro no Juusan (Japan).cue" -ob "Kuro no Juusan (Japan).bin"
xdelta3 -d -s "Kuro no Juusan (Japan).bin" Kuro_no_Juusan_EN_v1.3.xdelta "Kuro no Juusan (English).bin"
chdman createcd -i "Kuro no Juusan (English).cue" -o "Kuro no Juusan (English).chd"
```

### Optional: DuckStation Window Title Bar
DuckStation reads the title bar name from its `resources/gamedb.yaml` (`SLPS-00505`). To display `Black Thirteen` instead of `黒ノ十三` in DuckStation's title bar and game list, update `localizedName` under `SLPS-00505` in your DuckStation `resources/gamedb.yaml`:

```yaml
SLPS-00505:
  name: "Kuro no Juusan (Japan)"
  localizedName: "Black Thirteen"
```

Then delete DuckStation's `cache/gamedb.cache` and `cache/gamelist.cache` so DuckStation rebuilds them on next launch.

## Tested On
- **DuckStation** (`0.1-13173`, D3D11 HW, fastboot & full boot) — verified through opening crawl, `OP01.STR` and `OP02.STR` logo, title screen, all 12 redrawn title cards, staff roll, ending movie, secret staff video, menus, story text, choices, and sound test.
- Real PlayStation hardware has not yet been tested.

## Building from Source
1. Place your extracted disc files under `extracted/` and your Japanese BIN/CUE as `kuro.bin` / `kuro.cue`.
2. Run `python tools/build_patch.py --stories` to compile the fonts, MIPS patch, executable strings, opening crawl, and all 13 translated story scripts (`translated_txt/`) into the disc image (`kuro_en.bin`). Without `--stories` the stories are left in Japanese and the output is `kuro_en_test.bin`.
3. To re-encode the 3 subtitled/translated FMVs (`OP01.STR`, `STROLL.STR`, `HO/SND2/DEAD.DUS`), extract their frames with [jPSXdec](https://github.com/m35/jpsxdec) into `video_frames/{OP01,STROLL,DEAD_DUS}/`, run `python tools/subtitle_videos.py`, and apply the generated XMLs via `jpsxdec -replaceframes`.
4. Run `python tools/check_scripts.py` after any change to the story text. It must end with `ALL SCRIPTS OK`.
5. Run `python tools/build_titles.py kuro.bin kuro_en.bin` last. It redraws the title screen, story title cards and the logo in `OP01.STR`, `OP02.STR` and `ED.STR` (replacing the `OP01.STR` subtitle from step 3). It needs `numpy`, `opencv-python` and `Pillow`, plus the fonts named in `tools/title_art.py`.

This repository contains no copyrighted game data; you must supply your own legally obtained copy of *Kuro no Juusan*.
