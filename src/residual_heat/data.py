"""Data access: OISST files, synthetic test data and download."""
import datetime as dt
import glob
import math
import os
import re
import subprocess
import sys

import numpy as np

RES = 0.25                      # OISST grid spacing (degrees)
EARTH_R_KM = 6371.0
ICE_THRESHOLD = 0.15            # standard 15% concentration threshold for "extent"


# ----------------------------------------------------------------------------
# Data access
# ----------------------------------------------------------------------------

DATE_RE = re.compile(r"(\d{8})")


def list_oisst(pattern):
    """Return [(date, path)] sorted by date, parsing YYYYMMDD from file names."""
    out = []
    for p in glob.glob(pattern, recursive=True):
        m = DATE_RE.search(os.path.basename(p))
        if m:
            out.append((dt.datetime.strptime(m.group(1), "%Y%m%d").date(), p))
    out.sort()
    if not out:
        sys.exit(f"No OISST files found for pattern: {pattern}")
    return out


def south_grid(edge_lat):
    """Latitude/longitude cell centres of the OISST grid south of edge_lat."""
    lats = np.arange(-90 + RES / 2, edge_lat, RES)
    lons = np.arange(RES / 2, 360, RES)
    return lats, lons


def load_oisst(path, edge_lat):
    """Read one OISST file; return dict of 2-D arrays (lat, lon) south of edge_lat."""
    try:
        import xarray as xr
    except ImportError:
        sys.exit("xarray is needed for real data: pip install xarray netCDF4")
    with xr.open_dataset(path) as ds:
        ds = ds.sel(lat=slice(-90, edge_lat))
        def grab(name):
            a = ds[name].values.squeeze().astype(np.float32)
            return a
        sst, anom = grab("sst"), grab("anom")
        ice = grab("ice") if "ice" in ds else np.full_like(sst, np.nan)
        lats = ds["lat"].values
    # OISST ice is NaN where there is no ice data / open ocean far from ice: treat as 0 over ocean
    ice = np.where(np.isnan(ice) & ~np.isnan(sst), 0.0, ice)
    return {"lat": lats, "sst": sst, "anom": anom, "ice": ice}


# --- synthetic data (for testing without downloads) -------------------------

def synthetic_dates(start="1981-09-01", end="2026-10-31"):
    d0 = dt.date.fromisoformat(start)
    d1 = dt.date.fromisoformat(end)
    return [(d0 + dt.timedelta(days=i), None) for i in range((d1 - d0).days + 1)]


_SYN_CACHE = {}


def load_synthetic(date, edge_lat):
    """Plausible-looking fake fields: seasonal ice cycle, slow decline, warming."""
    lats, lons = south_grid(edge_lat)
    key = edge_lat
    if key not in _SYN_CACHE:
        LON, LAT = np.meshgrid(lons, lats)
        coast = -70 + 4 * np.sin(np.radians(LON) * 2) + 2 * np.sin(np.radians(LON) * 5 + 1)
        land = LAT < coast
        _SYN_CACHE[key] = (LAT, LON, coast, land)
    LAT, LON, coast, land = _SYN_CACHE[key]
    years = (date - dt.date(1981, 1, 1)).days / 365.25
    doy = date.timetuple().tm_yday
    season = math.cos(2 * math.pi * (doy - 260) / 365.25)     # max ~mid-Sep, min ~late Feb
    decline = 0.0 if years < 34 else min(3.0, (years - 34) * 0.6)
    edge = coast + 3.2 + 4.2 * season - decline + 1.2 * np.sin(np.radians(LON) * 3 + years)
    ice = np.clip((edge - LAT) / 1.5 + 0.5, 0, 1).astype(np.float32)
    anom = (0.025 * (years - 20) + 0.6 * np.sin(np.radians(LON) * 2 + years * 0.7)
            * np.exp(-((LAT + 55) / 10) ** 2)).astype(np.float32)
    sst = (-1.8 + 12 * np.clip((LAT - edge) / 30, 0, 1) + anom).astype(np.float32)
    for a in (ice, anom, sst):
        a[land] = np.nan
    return {"lat": lats, "sst": sst, "anom": anom, "ice": ice}


def loader(args):
    if args.synthetic:
        return synthetic_dates(), (lambda d, p: load_synthetic(d, args.edge))
    return list_oisst(args.input), (lambda d, p: load_oisst(p, args.edge))


# ----------------------------------------------------------------------------
# download
# ----------------------------------------------------------------------------

OISST_URL = ("https://www.ncei.noaa.gov/data/sea-surface-temperature-optimum-interpolation/"
             "v2.1/access/avhrr/{ym}/oisst-avhrr-v02r01.{ymd}.nc")


def cmd_download(args):
    """Download OISST daily files (every Nth day) into data/oisst/YYYYMM/."""
    import urllib.request
    d = dt.date.fromisoformat(args.start)
    end = dt.date.fromisoformat(args.end)
    n_ok = n_skip = 0
    while d <= end:
        ym, ymd = d.strftime("%Y%m"), d.strftime("%Y%m%d")
        dest = os.path.join(args.dir, ym, f"oisst-avhrr-v02r01.{ymd}.nc")
        if os.path.exists(dest):
            n_skip += 1
        else:
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            url = OISST_URL.format(ym=ym, ymd=ymd)
            try:
                urllib.request.urlretrieve(url, dest + ".part")
                os.replace(dest + ".part", dest)
                n_ok += 1
            except Exception as e:      # recent days may exist only as '_preliminary'
                try:
                    urllib.request.urlretrieve(url.replace(".nc", "_preliminary.nc"), dest + ".part")
                    os.replace(dest + ".part", dest)
                    n_ok += 1
                except Exception:
                    print(f"  missing {ymd}: {e}")
            if n_ok % 50 == 0:
                print(f"  {ymd}  ({n_ok} downloaded)", flush=True)
        d += dt.timedelta(days=args.every)
    print(f"Done: {n_ok} downloaded, {n_skip} already present, in {args.dir}")


