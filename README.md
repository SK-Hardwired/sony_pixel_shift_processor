# Sony Pixel Shift Processor

> **Status: archived.** This repository is read-only and no longer maintained.
> Kept as-is for reference. For real work use:
> - [make_arq](https://github.com/agriggio/make_arq) — builds a pseudo-ARQ file from 4/16 ARW,
>   which can be opened by RawTherapee / ART;
> - [PixelShift2DNG](https://fastrawviewer.com/PixelShift2DNG) (LibRaw) — converts Sony/Pentax
>   pixel-shift shots to DNG (with motion correction);
> - Sony Imaging Edge Desktop.
> Prepared for archival with Hermes Agent.

Own rough implementation of Sony Pixel Shift Multi Shooting (PSMS) processing: assembles 4 RAW
files (tested on ILCE-7RM3) into one 16-bit TIFF.

## Requirements

- Python 3.9+ (64-bit)
- `rawpy` (extract Bayer image and camera data from RAW)
- `numpy`, `opencv-python` (processing and 16-bit TIFF output)
- `tkinter` (standard library, only for the file-open dialog)

Install:

```bash
pip install -r requirements.txt
```

## Usage

```bash
python sony_pixel_shift.py [first_RAW_of_series.ARW]
```

- Without argument a file dialog is shown — select the FIRST RAW file of a 4-file series.
- With an argument (the first file of the series) the script runs without GUI.
- The next 3 `.ARW` files are taken in sorted order from the same folder; the series must contain
  4 consecutive files.
- Result: `<first_file_stem>_PSMS.tiff` — 16-bit RGB TIFF in the same folder.

## How it works

1. `rawpy` decodes the 4 Bayer frames; 1-pixel sensor offsets are compensated with `np.roll`
   (Bayer data and colour map of each frame are shifted relative to the first frame).
2. Per-pixel colour samples from all 4 frames are merged into R, G, B channels; the two green
   samples are averaged (`median` of two arrays is their mean).
3. Black level subtraction / exposure scaling / camera white balance, gamma 1.8, unsharp mask,
   saturation boost and 16-bit stretch are applied; the result is saved as 16-bit TIFF via OpenCV.

## Limitations

- No lens correction, no subpixel edge smoothing filtering.
- ARQ input is not supported (see alternatives above).
- TIFF is written uncompressed and without EXIF metadata.
- Only tested on ILCE-7RM3 PSMS 4-shot series (not on 16-shot series of newer cameras).
- `np.roll` wraps the image edges (1-pixel border may contain wrapped data).

## License

This is free and unencumbered software released into the public domain — see [LICENSE](LICENSE) (Unlicense).
