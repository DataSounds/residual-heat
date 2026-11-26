"""Melting-ice cyanotypes as a visual layer.

Scan each print of the melting series (same ice, same place, a new sheet every few
minutes) and put the files in <workdir>/cyanotypes. The program measures the white
area of each scan: white = paper protected by the ice, blue = paper exposed to the sun.

For every frame, the print whose white area best matches the sea-ice extent of that
day is chosen, with a crossfade to the next one. So the physical image is read as
data: much ice in the data -> a print with much white; little ice -> deep blue.
"""

import os

import numpy as np

EXT = (".png", ".jpg", ".jpeg", ".tif", ".tiff")


def list_images(folder):
    if not folder or not os.path.isdir(folder):
        return []
    return sorted(os.path.join(folder, f) for f in os.listdir(folder)
                  if f.lower().endswith(EXT) and not f.startswith("."))


def white_fraction(path, size=256):
    """Share of the print that stayed white (0..1).

    Cyanotype blue has low red values, white paper has high red values,
    so the red channel separates them well (also for a scan with a pink stain).
    The light blue left by thin meltwater counts as (almost) not white.
    """
    from PIL import Image
    im = Image.open(path).convert("RGB")
    im.thumbnail((size, size))
    a = np.asarray(im, np.float32) / 255
    r, b = a[..., 0], a[..., 2]
    # soft threshold: deep blue -> 0, paper -> 1
    w = np.clip((r - 0.62) / 0.2, 0, 1) * np.clip(b / 0.5, 0, 1)
    return float(w.mean())


def melt_series(folder, order="white"):
    """Return (files, fractions), ordered from most white (solid ice) to most blue.

    order="white": by the measured white area (any file names).
    order="name":  by file name (e.g. melt_00min, melt_05min …), white areas spaced evenly.
    """
    files = list_images(folder)
    if not files:
        return [], np.array([])
    if order == "name":
        return files, np.linspace(1, 0, len(files))
    frac = np.array([white_fraction(f) for f in files])
    idx = np.argsort(-frac, kind="stable")
    return [files[i] for i in idx], frac[idx]


def positions(ice_n, fractions):
    """Float position in the melt series for each ice value (0 = most white print).

    ice_n 1 (most ice) -> the whitest print, ice_n 0 -> the bluest one; values in
    between follow the measured white areas, so uneven steps of melting are respected.
    """
    ice_n = np.asarray(ice_n, float)
    n = len(fractions)
    if n == 0:
        return np.full(ice_n.shape, np.nan)
    if n == 1:
        return np.zeros(ice_n.shape)
    lo, hi = fractions.min(), fractions.max()
    fn = (fractions - lo) / (hi - lo + 1e-12)          # 1 .. 0 (descending)
    # np.interp needs rising x: reverse
    return np.interp(ice_n, fn[::-1], np.arange(n)[::-1].astype(float))


class CyanoLayer:
    """Holds the scans resized to the dome and blends them into a frame."""

    def __init__(self, folder, size, inside, alpha=0.35, mode="screen", order="white"):
        from PIL import Image
        self.files, self.frac = melt_series(folder, order)
        self.alpha, self.mode = alpha, mode
        self.inside = inside
        self.imgs = []
        for f in self.files:
            im = Image.open(f).convert("RGB")
            w, h = im.size
            s = min(w, h)                                  # centre square crop
            im = im.crop(((w - s) // 2, (h - s) // 2, (w - s) // 2 + s, (h - s) // 2 + s))
            self.imgs.append(np.asarray(im.resize((size, size), Image.LANCZOS), np.uint8))

    def __len__(self):
        return len(self.imgs)

    def report(self):
        for f, w in zip(self.files, self.frac):
            print(f"  {os.path.basename(f)}: white {w:.2f}")

    def image_at(self, pos):
        i = int(np.floor(pos))
        j = min(i + 1, len(self.imgs) - 1)
        t = pos - i
        a = self.imgs[i].astype(np.float32)
        if j != i and t > 0:
            a = a * (1 - t) + self.imgs[j].astype(np.float32) * t
        return a

    def blend(self, dome, pos):
        """dome: float RGB 0..255. Returns the blended frame."""
        c = self.image_at(pos) / 255
        d = dome / 255
        if self.mode == "multiply":
            m = d * c
        else:                                             # screen: white paper lights up the dome
            m = 1 - (1 - d) * (1 - c)
        out = d * (1 - self.alpha) + m * self.alpha
        out[~self.inside] = 0
        return out * 255
