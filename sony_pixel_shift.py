#  Sony pixel shift multi-frame processor
#  Assembles 4 RAW files (Pixel Shift Multi Shooting) from Sony cameras
#  (tested on ILCE-7RM3) into one 16-bit TIFF.
#  SK-Hardwired
#
#  Usage: python sony_pixel_shift.py [first_file_of_series.ARW]
#  (without argument a file dialog is shown; select the FIRST RAW of 4-file series)

import sys
from pathlib import Path
import cv2
import numpy as np
import rawpy

# Function gamma correction
def gc(img, correction):
    img = img/(2.0**16-1)
    img = np.power(img, 1/correction)
    return np.uint16(img*(2.0**16-1))

# Function for making exposure and apply white balance
def scale(bayr, wbs, bl, auto_bright):
    black = bl[0]#proc.imgdata.color.black
    if auto_bright == 1:
        saturation = 16320
    bayr = np.clip(bayr, black, uint14_max)                    # black subtraction
    bayr -= black
    bayr = np.float32(bayr)
    bayr *= (np.float16(uint14_max/(saturation - black)))
    bayr = np.clip(np.float32(bayr), 0, uint14_max)  # clip to range
    bayr = np.float32(bayr)
    bayr *= np.float32(wbs) #apply wb coeff red
    bayr = np.clip(bayr, 0, 2**14-1)
    return np.float32(bayr)

# Function for saturation adjustment
def sat(bayr, K, sat_bit):
    # NOTE: R, G and B source values must be taken from the ORIGINAL pixel,
    # not from values already overwritten in the previous line (old bug),
    # so compute all three channels from copies and store results afterwards.
    r = bayr[:, :, 0].copy()
    g = bayr[:, :, 1].copy()
    b = bayr[:, :, 2].copy()
    hi = 2**sat_bit-1
    bayr[:, :, 0] = np.clip(r*(0.114 + 0.886*K) + g*(0.587*(1-K)) + b*(0.299*(1-K)), 0, hi)
    bayr[:, :, 1] = np.clip(g*(0.587 + 0.413*K) + b*(0.299*(1-K)) + r*(0.114*(1-K)), 0, hi)
    bayr[:, :, 2] = np.clip(b*(0.299 + 0.701*K) + g*(0.587*(1-K)) + r*(0.114*(1-K)), 0, hi)
    return np.float32(bayr)


def select_first_file():
    """Return path to the first ARW of a series (CLI argument or Tk dialog)."""
    if len(sys.argv) > 1:
        return sys.argv[1]
    import tkinter as tk
    import tkinter.filedialog as tkFileDialog
    root = tk.Tk()
    root.withdraw()
    ofile = tkFileDialog.askopenfilename(filetypes=[('RAW from Sony Camera', '*.ARW')])
    root.destroy()
    return ofile


def main():
    global uint14_max
    uint14_max = 2**14 - 1

    ofile = select_first_file()
    if not ofile:
        print('Canceled')
        return

    first = Path(ofile)
    folder = first.parent
    print(str(first))

    # List of files for processing (4 RAW files in Pixel-Shift series):
    # take the selected file and the following 3 files in sorted order.
    dirlist = sorted(p for p in folder.iterdir()
                     if p.is_file() and p.suffix.lower() == '.arw')
    if first not in dirlist:
        dirlist.append(first)
        dirlist.sort()
    ffidx = dirlist.index(first)
    if ffidx + 3 >= len(dirlist):
        print('Error: not enough ARW files after', first.name,
              'to form a 4-shot Pixel Shift series')
        sys.exit(1)
    F = [str(p) for p in dirlist[ffidx:ffidx+4]]
    print(F)

    bayr = []
    cm = []
    wb = None
    bl = None
    # Getting Bayer images from all 4 images
    for f in F:
        print('Opening file ', f)
        with rawpy.imread(f) as raw:
            print('Decoding bayer image from RAW')
            bayr.append(raw.raw_image_visible.copy())
            print('Done')
            cm.append(raw.raw_colors_visible)
            wb = np.float16(raw.camera_whitebalance)
            bl = raw.black_level_per_channel
    wb = wb/1000
    auto_bright = 1

    # Aligning 1-pixel sensor offsets of images and bayer RGB colors to picture 1
    print('Aligning 1-pixel sensor offsets of PSMS shots and bayer RGB colors to first shot')
    bayr[1] = np.roll(bayr[1], 1, axis=0)
    cm[1] = np.roll(cm[1], -1, axis=0)

    bayr[2] = np.roll(bayr[2], (1, -1), axis=(0, 1))
    cm[2] = np.roll(cm[2], (-1, 1), axis=(0, 1))

    bayr[3] = np.roll(bayr[3], -1, axis=1)
    cm[3] = np.roll(cm[3], 1, axis=1)

    # Getting color pixels from all 4 images to RGB channels
    print('Getting color pixels from all 4 source RAW images for RGB channels')
    r = []
    g1 = []
    b = []
    g2 = []
    for i in range(0, 4):
        r.append(bayr[i]*(cm[i] == 0).astype(int))
        g1.append(bayr[i]*(cm[i] == 1).astype(int))
        b.append(bayr[i]*(cm[i] == 2).astype(int))
        g2.append(bayr[i]*(cm[i] == 3).astype(int))

    # Clearing temporary bayer images and color maps
    bayr = None
    cm = None

    # Combining pixels to color channels
    print('Combining pixels to color channels')
    r = r[0]+(r[1])+r[2]+r[3]
    g1 = g1[0]+g1[1]+g1[2]+g1[3]
    g2 = g2[0]+g2[1]+g2[2]+g2[3]

    # median of the two green frames equals their mean; compute directly (saves memory)
    g = np.float32((g1 + g2) / 2.0)
    b = b[0]+b[1]+b[2]+b[3]

    r = np.float32(r)
    g = np.float32(g)
    b = np.float32(b)
    print('Applying White Balance...')
    r = scale(r, wb[0], bl, auto_bright)
    g = scale(g, wb[1], bl, auto_bright)
    b = scale(b, wb[2], bl, auto_bright)

    r = np.clip(r, 0, 65535)
    g = np.clip(g, 0, 65535)
    b = np.clip(b, 0, 65535)

    # Merging color channels to one picture (BGR order for OpenCV)
    print('Merging color channels to RGB image')
    img = np.dstack((b, g, r))

    # Clearing temp color channels
    r = None
    g = None
    b = None

    img = np.float32(img)

    # Applying gamma correction
    print('Applying gamma correction')
    img = gc(img, 1.8)

    ###Sharpening (USM)###  (NB: the +3 offset was in original code, kept as is)
    print('Applying Unsharp Mask')
    gaussian_3 = cv2.GaussianBlur(img, (3, 3), 3)
    img = cv2.addWeighted(img, 3, gaussian_3, -2, 3)

    print('Img max,min after USM = ', np.max(img), np.min(img))

    # Saturation adjustment
    print('Applying saturation adjustment')
    img = sat(img, 2, 16)

    # Stretching brightness to cover 16 bit per channel range
    print('Stretching brightness to cover 16 bit per channel range')
    img *= 4
    img = np.clip(img, 0, 2**16-1)
    img = np.uint16(img)

    # Write image to 16-bit TIFF file (same folder as RAW files)
    outfile = folder / (first.stem + '_PSMS.tiff')
    print('Writing the PSMS file to ', str(outfile))
    cv2.imwrite(str(outfile), img)
    print('Done')


if __name__ == '__main__':
    main()
