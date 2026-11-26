"""Daily time series of Antarctic sea ice and Southern Ocean temperature."""
import datetime as dt
import glob
import math
import os
import re
import subprocess
import sys

import numpy as np

from .data import ICE_THRESHOLD, EARTH_R_KM, RES, loader

def cell_area_km2(lats):
    """Area of a 0.25° x 0.25° cell at each latitude (km²)."""
    dlat = math.radians(RES)
    dlon = math.radians(RES)
    return (EARTH_R_KM ** 2) * dlat * dlon * np.cos(np.radians(lats))


def cmd_series(args):
    import pandas as pd
    days, load = loader(args)
    if args.every > 1:
        days = days[::args.every]
    rows = []
    area = None
    for i, (d, p) in enumerate(days):
        f = load(d, p)
        if area is None:
            area = cell_area_km2(f["lat"])[:, None]
        ocean = ~np.isnan(f["sst"])
        ice = np.nan_to_num(f["ice"])
        extent = float((area * (ice >= ICE_THRESHOLD) * ocean).sum()) / 1e6
        ice_area = float((area * ice * ocean).sum()) / 1e6
        # temperature statistics over ice-free ocean (concentration < 15%)
        open_ocean = ocean & (ice < ICE_THRESHOLD)
        w = area * open_ocean
        wsum = float(w.sum())
        sst_mean = float(np.nansum(f["sst"] * w) / wsum) if wsum else np.nan
        anom_mean = float(np.nansum(f["anom"] * w) / wsum) if wsum else np.nan
        rows.append({"date": d.isoformat(), "ice_extent_mkm2": round(extent, 4),
                     "ice_area_mkm2": round(ice_area, 4),
                     "sst_mean_c": round(sst_mean, 4), "sst_anom_c": round(anom_mean, 4)})
        if i % 500 == 0:
            print(f"  {d}  extent {extent:5.2f} M km²  anom {anom_mean:+.2f} °C", flush=True)
    df = pd.DataFrame(rows)
    if args.nsidc:
        # Sea Ice Index CSV: Year, Month, Day, Extent, Missing, Source Data (2nd line is units)
        n = pd.read_csv(args.nsidc, skiprows=[1], skipinitialspace=True)
        n.columns = [c.strip() for c in n.columns]
        n["date"] = pd.to_datetime(n[["Year", "Month", "Day"]]).dt.date.astype(str)
        n = n[["date", "Extent"]].rename(columns={"Extent": "nsidc_extent_mkm2"})
        df = n.merge(df, on="date", how="outer").sort_values("date")
    df.to_csv(args.out, index=False)
    print(f"Wrote {len(df)} days to {args.out}")


