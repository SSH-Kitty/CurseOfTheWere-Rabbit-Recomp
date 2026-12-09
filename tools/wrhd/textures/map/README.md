# Texture map (Were-Rabbit Recomp HD pack)

Finding a texture without scanning the archives again.

## Fastest: from the game (exact)
1. Stand in front of the poster/sign, press **F3** (dev build, `run.sh` sets `XBE_CAPTURE_DIR`).
2. Open `out/build/win/captures/<time>/`: every texture the frame used is saved as
   `tex_<address>_<WxH>_<packkey>.bmp`. Find the poster by eye.
3. The pack file is `textures/packs/HD/<WxH>_<packkey>_<FORMAT>.png`; `grep <packkey> index.csv` gives its source.

## By eye: contact sheets
- `sheets/<level>.png` + `.txt`: every texture each level (first folder of its OVL path) loads, numbered.
  Label: number, first 6 key digits, status letter (r redrawn, a anime base, u upscaled, s skipped).
- `sheets/_signs_and_posters.png`: the high-contrast textures (signs, posters, faces, decals) of every level.

## By picture: find.py (approximate)
`python3 find.py <crop.png> [n]` ranks textures that contain the crop (~1 min). Unreliable for skewed,
lit screenshots; use it for flat crops (e.g. from a capture BMP or another texture).

## Files
- `index.csv`: texture, width, height, format, status, OVL files it comes from.
- `sources.csv`: raw output of `build_index.py` (slow, ~15 min: re-run only when extraction changes).
- `make_map.py`: rebuilds index.csv and the sheets from sources.csv in seconds (run after redrawing something).
- `thumbs.py` -> `thumbs.npz`: thumbnails find.py searches.

Originals (upright = flip vertically) are in `hd-backup/originals/src2/` (local only, not in the repo).
