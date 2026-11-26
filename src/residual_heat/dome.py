"""Domemaster frames with the South Pole at the zenith."""
import datetime as dt
import glob
import math
import os
import re
import subprocess
import sys

import numpy as np

from .data import ICE_THRESHOLD, RES, loader, south_grid

def dome_lookup(size, edge_lat, lats, rotate_deg=0.0, mirror=False):
    """For each domemaster pixel, the (row, col) index into the source grid.

    Azimuthal equidistant projection centred on the South Pole: the dome
    zenith (image centre) is 90°S and the dome rim is edge_lat.
    Returns (iy, ix, inside) arrays.
    """
    c = (np.arange(size) + 0.5 - size / 2) / (size / 2)
    X, Y = np.meshgrid(c, c)
    if mirror:
        X = -X
    r = np.hypot(X, Y)
    inside = r <= 1.0
    lat = -90.0 + r * (90.0 + edge_lat)                  # edge_lat negative, e.g. -40
    lon = (np.degrees(np.arctan2(X, -Y)) + rotate_deg) % 360.0
    iy = np.clip(np.round((lat - lats[0]) / RES).astype(np.int64), 0, len(lats) - 1)
    ix = np.round((lon - RES / 2) / RES).astype(np.int64) % int(360 / RES)
    return iy, ix, inside


def colormap_lut(name, n=256):
    import matplotlib
    from matplotlib.colors import LinearSegmentedColormap
    if name == "ocean_heat":
        # dark ocean at zero anomaly (domes need dark images), cool blue below, hot orange above
        cmap = LinearSegmentedColormap.from_list("ocean_heat", [
            (0.00, "#2f7fc1"), (0.35, "#123a5e"), (0.50, "#0a1726"),
            (0.65, "#5a2a1e"), (0.85, "#d8572a"), (1.00, "#ffb347")])
    else:
        cmap = matplotlib.colormaps[name]
    return (cmap(np.linspace(0, 1, n))[:, :3] * 255).astype(np.float32)


def edge_of(mask):
    from scipy import ndimage
    return mask & ~ndimage.binary_erosion(mask, iterations=1, border_value=1)


def baseline_ice(days, load, years, edge_lat, bin_days=5):
    """Mean ice concentration per 5-day bin of the year over baseline years -> masks."""
    y0, y1 = years
    sel = [(d, p) for d, p in days if y0 <= d.year <= y1]
    if not sel:
        return None
    nb = math.ceil(366 / bin_days)
    acc = None
    cnt = np.zeros(nb)
    for i, (d, p) in enumerate(sel):
        f = load(d, p)
        if acc is None:
            acc = np.zeros((nb,) + f["ice"].shape, dtype=np.float32)
        b = (d.timetuple().tm_yday - 1) // bin_days
        acc[b] += np.nan_to_num(f["ice"])
        cnt[b] += 1
    cnt[cnt == 0] = 1
    mean = acc / cnt[:, None, None]
    return np.stack([edge_of(m >= ICE_THRESHOLD) for m in mean]), bin_days


def frame_ice(args, days, pick, load):
    """Ice extent of each frame scaled 0..1 (from the series CSV, or measured here)."""
    import pandas as pd
    from .sound import norm
    dates = pd.to_datetime([days[i][0] for i in pick]).astype("datetime64[ns]")
    series = getattr(args, "series", None)
    if series and os.path.exists(series):
        s = pd.read_csv(series, parse_dates=["date"])
        s["date"] = s["date"].astype("datetime64[ns]")
        col = "ice_extent_mkm2" if s["ice_extent_mkm2"].notna().any() else "nsidc_extent_mkm2"
        s = s.dropna(subset=[col]).sort_values("date")
        v = pd.merge_asof(pd.DataFrame({"date": dates}), s[["date", col]], on="date")[col].bfill()
        return norm(follow(v, dates, getattr(args, "cyano_follow", "season")))
    print("No series CSV: measuring ice area frame by frame …", flush=True)
    area = []
    for i in pick:
        f = load(*days[i])
        w = np.cos(np.deg2rad(f["lat"]))[:, None]
        area.append(float(((np.nan_to_num(f["ice"]) >= 0.15) * w).sum()))
    return norm(follow(pd.Series(area), dates, getattr(args, "cyano_follow", "season")))


def follow(v, dates, how="season"):
    """'season': the daily ice (melts and refreezes); 'trend': ~1-year mean (long-term loss)."""
    if how != "trend":
        return np.asarray(v, float)
    years = max(1, (dates[-1] - dates[0]).days / 365)
    win = max(3, int(len(v) / years))
    return v.rolling(win, center=True, min_periods=1).mean().values


def cmd_render(args):
    from PIL import Image, ImageDraw
    from scipy import ndimage
    days, load = loader(args)
    if args.start:
        days = [x for x in days if x[0] >= dt.date.fromisoformat(args.start)]
    if args.end:
        days = [x for x in days if x[0] <= dt.date.fromisoformat(args.end)]
    nframes = int(round(args.seconds * args.fps))
    pick = np.round(np.linspace(0, len(days) - 1, nframes)).astype(int)
    os.makedirs(args.out, exist_ok=True)

    lats, _ = south_grid(args.edge)
    first = load(*days[0])
    lats = first["lat"]
    iy, ix, inside = dome_lookup(args.size, args.edge, lats, args.rotate, args.mirror)

    anom_lut = colormap_lut(args.cmap)
    land_rgb = np.array([28, 30, 34], np.float32)
    ice_rgb = np.array([240, 246, 252], np.float32)
    ghost_rgb = np.array([90, 220, 255], np.float32)

    ghosts = None
    if args.ghost:
        y0, y1 = (int(v) for v in args.ghost.split("-"))
        print(f"Computing baseline ice edge {y0}–{y1} …", flush=True)
        ghosts = baseline_ice(days, load, (y0, y1), args.edge)

    cyano, cpos = None, None
    if getattr(args, "cyanotypes", None):
        from .cyano import CyanoLayer, positions
        cyano = CyanoLayer(args.cyanotypes, args.size, inside,
                           getattr(args, "cyano_alpha", 0.35), getattr(args, "cyano_mode", "screen"),
                           getattr(args, "cyano_order", "white"))
        if len(cyano):
            print(f"Melting-ice cyanotypes ({len(cyano)}), from most white to most blue:")
            cyano.report()
            ice_n = frame_ice(args, days, pick, load)
            cpos = positions(ice_n, cyano.frac)
        else:
            print(f"No images in {args.cyanotypes}: cyanotype layer off")
            cyano = None

    with open(os.path.join(args.out, "frames.csv"), "w") as log:
        log.write("frame,time_s,date" + (",cyano_pos" if cyano else "") + "\n")
        for k, idx in enumerate(pick):
            d, p = days[idx]
            f = load(d, p)
            sst = f["anom"] if args.field == "anom" else f["sst"]
            ice = np.nan_to_num(f["ice"])
            land = np.isnan(f["sst"])

            vmin, vmax = (-args.range, args.range) if args.field == "anom" else (-2, 20)
            t = np.clip((np.nan_to_num(sst) - vmin) / (vmax - vmin), 0, 1)
            rgb = anom_lut[(t * 255).astype(np.int16)]
            a = np.clip(ice, 0, 1)[..., None] ** 0.8
            rgb = rgb * (1 - a) + ice_rgb * a
            rgb[land] = land_rgb
            if ghosts is not None:
                masks, bd = ghosts
                g = masks[(d.timetuple().tm_yday - 1) // bd]
                rgb[g] = rgb[g] * 0.2 + ghost_rgb * 0.8

            dome = rgb[iy, ix]
            dome[~inside] = 0
            if cyano:
                dome = cyano.blend(dome, cpos[k])
            img = Image.fromarray(dome.astype(np.uint8), "RGB")
            if args.label:
                draw = ImageDraw.Draw(img)
                s = max(12, args.size // 60)
                draw.text((args.size / 2, args.size * 0.93), str(d.year), fill=(220, 220, 220),
                          anchor="mm", font_size=s)
            img.save(os.path.join(args.out, f"{k:06d}.png"), compress_level=1)
            log.write(f"{k},{k / args.fps:.4f},{d.isoformat()}"
                      + (f",{cpos[k]:.4f}" if cyano else "") + "\n")
            if k % 100 == 0:
                print(f"  frame {k}/{nframes}  {d}", flush=True)
    print(f"Wrote {nframes} frames to {args.out}")


