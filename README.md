# Black Thirteen (*Kuro no Juusan* / 黒ノ十三) — English Translation (v1.1)

English fan translation of **Kuro no Juusan** (黒ノ十三 / *Black Thirteen*), Tonkin House / System Sacom, PlayStation (PS1), 1996 (`SLPS-00505`).

## What's Translated
- **All 13 horror sound-novel stories** (complete text, choices, endings, and opening crawl `OP.TXT`):
  - *Iron Bridge* (`TK`) · *Door of Fate* (`UM`) · *Crying in the Rain* (`AU`) · *Lamia* (`RA`) · *The Mask* (`KM`) · *Tales of Demons* (`KK`) · *Misogynist* (`ON`) · *The Hitman* (`KY`) · *Her Library* (`KT`) · *Temperance* (`SS`) · *RUNNER* (`RN`) · *Snow in Darkness* (`YM`) · *Sound of Wings* (`HO`)
- **All menus & UI**: title/chapter select, options, sound test, memory card save/load dialogs, and floating-letter cutscene.
- **Custom English fonts & MIPS R3000A engine patch**:
  - Custom 8×16 4bpp Serif and Sans-Serif ASCII font sheets packed into the game's glyph format.
  - MIPS R3000A dual-character compositor patch so two 8-pixel English characters render per 16-pixel Japanese cell cleanly.
  - Mode 2 Form 1 EDC/ECC recalculation and ISO 9660 directory updates so the disc image remains 100% valid on real hardware and emulators.
- **Subtitled & translated FMV videos** (all 34 FMVs audited; 3 contained Japanese on-screen text):
  - `OP01.STR` — English `"Black Thirteen"` subtitle beneath the glowing title logo.
  - `STROLL.STR` — All 21 ending staff credit cards translated (preserving all split-screen horror artwork untouched via MDEC macroblock partial replacement).
  - `HO/SND2/DEAD.DUS` — All 16 Japanese title and credit cards in the secret System Sacom dev-team easter egg video translated (preserving all staff photos and flash transitions).

### Known Limitations
- The title logo and the title card shown at the start of each story are images and are still in Japanese.
- In DuckStation, old text can show through pure-black areas of a picture. The original Japanese disc does the same.

## Changes in v1.1
- Fixed "Crying in the Rain" running off the edge of the story select screen (now "Crying in Rain" on that screen only).
- Corrected the build command in this README.

## Applying the Patch
Download `Kuro_no_Juusan_EN_v1.1.xdelta` (and optionally `Kuro no Juusan (English).cue`) from the [Releases](https://github.com/jadekitten/kuro-no-juusan-en/releases) page.

You need this exact original Redump `.bin` image:

| | |
|---|---|
| File | `Kuro no Juusan (Japan).bin` (Mode 2/2352, Track 01) |
| Size | `429,073,008` bytes |
| MD5 | `6baeb9e43dff1cccfe9f94bcdd8f4dc5` |
| SHA-1 | `a7997386ba6c884f3fce23dd00240a277da1426e` |

Apply the patch with [Delta Patcher](https://github.com/marco-calautti/DeltaPatcher) or `xdelta3`:

```sh
xdelta3 -d -s "Kuro no Juusan (Japan).bin" Kuro_no_Juusan_EN_v1.1.xdelta "Kuro no Juusan (English).bin"
```

Expected patched output (`Kuro no Juusan (English).bin`):

| | |
|---|---|
| Size | `430,594,752` bytes |
| MD5 | `fc868d514f4d443ef37053274c945d91` |
| SHA-1 | `558321c9fe4944a28ff6fa203cec03c5c0fd7818` |

Place `Kuro no Juusan (English).cue` next to `Kuro no Juusan (English).bin` to load it directly in DuckStation or burn/convert it.

### If Your Dump Is a `.chd` File
Extract the `.bin`/`.cue` with `chdman`, apply the xdelta patch, then optionally repack back to `.chd`:

```sh
chdman extractcd -i "Kuro no Juusan (Japan).chd" -o "Kuro no Juusan (Japan).cue" -ob "Kuro no Juusan (Japan).bin"
xdelta3 -d -s "Kuro no Juusan (Japan).bin" Kuro_no_Juusan_EN_v1.1.xdelta "Kuro no Juusan (English).bin"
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
- **DuckStation** (`0.1-13173`, D3D11 HW, fastboot & full boot) — verified through opening crawl, `OP01.STR` subtitle, title screen, menus, story text, choices, and sound test.
- Real PlayStation hardware has not yet been tested.

## Building from Source
1. Place your extracted disc files under `extracted/` and your Japanese BIN/CUE as `kuro.bin` / `kuro.cue`.
2. Run `python tools/build_patch.py --stories` to compile the fonts, MIPS patch, executable strings, opening crawl, and all 13 translated story scripts (`translated_txt/`) into the disc image (`kuro_en.bin`). Without `--stories` the stories are left in Japanese and the output is `kuro_en_test.bin`.
3. To re-encode the 3 subtitled/translated FMVs (`OP01.STR`, `STROLL.STR`, `HO/SND2/DEAD.DUS`), extract their frames with [jPSXdec](https://github.com/m35/jpsxdec) into `video_frames/{OP01,STROLL,DEAD_DUS}/`, run `python tools/subtitle_videos.py`, and apply the generated XMLs via `jpsxdec -replaceframes`.

This repository contains no copyrighted game data; you must supply your own legally obtained copy of *Kuro no Juusan*.
