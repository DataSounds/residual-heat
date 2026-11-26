"""Sound controls per frame and a WAV sketch."""
import datetime as dt
import glob
import math
import os
import re
import subprocess
import sys

import numpy as np

def norm(x):
    x = np.asarray(x, float)
    lo, hi = np.nanpercentile(x, 1), np.nanpercentile(x, 99)
    return np.clip((x - lo) / (hi - lo + 1e-12), 0, 1)


def cmd_sound(args):
    import pandas as pd
    s = pd.read_csv(args.series)
    s["date"] = pd.to_datetime(s["date"])
    ice_col = "ice_extent_mkm2" if s["ice_extent_mkm2"].notna().any() else "nsidc_extent_mkm2"
    s = s.dropna(subset=[ice_col, "sst_anom_c"]).reset_index(drop=True)

    if args.frames_csv and os.path.exists(args.frames_csv):
        f = pd.read_csv(args.frames_csv)
        f["date"] = pd.to_datetime(f["date"])
        fps = 1 / (f["time_s"].iloc[1] - f["time_s"].iloc[0]) if len(f) > 1 else args.fps
        ctrl = pd.merge_asof(f.sort_values("date"), s, on="date").sort_values("frame")
    else:
        n = int(round(args.seconds * args.fps))
        pick = np.round(np.linspace(0, len(s) - 1, n)).astype(int)
        ctrl = s.iloc[pick].reset_index(drop=True)
        ctrl.insert(0, "frame", np.arange(n))
        ctrl.insert(1, "time_s", ctrl["frame"] / args.fps)
        fps = args.fps

    # long-term anomaly trend (smoothed over ~1 year of frames) and the seasonal "breath"
    win = max(3, int(len(ctrl) / max(1, (ctrl["date"].iloc[-1] - ctrl["date"].iloc[0]).days / 365)))
    ctrl["ice_n"] = norm(ctrl[ice_col])
    ctrl["anom_n"] = norm(ctrl["sst_anom_c"])
    ctrl["anom_trend_n"] = norm(ctrl["sst_anom_c"].rolling(win, center=True, min_periods=1).mean())
    ctrl["ice_trend_n"] = norm(ctrl[ice_col].rolling(win, center=True, min_periods=1).mean())

    # Futures: disagreement between model runs -> more voices, more detune
    ens = getattr(args, "ensemble", None)
    if ens:
        e = synthetic_ensemble(s) if ens == "synthetic" else pd.read_csv(ens)
        e["date"] = pd.to_datetime(e["date"]).astype("datetime64[ns]")
        ctrl["date"] = ctrl["date"].astype("datetime64[ns]")
        runs = [c for c in e.columns if c != "date"]
        e["spread"] = e[runs].std(axis=1, ddof=0)
        ctrl = pd.merge_asof(ctrl.sort_values("date"), e[["date", "spread"]].sort_values("date"),
                             on="date", direction="nearest").sort_values("frame").reset_index(drop=True)
        ctrl["spread_n"] = norm(ctrl["spread"])
        print(f"Ensemble: {len(runs)} runs, spread {ctrl['spread'].min():.3g}–{ctrl['spread'].max():.3g}")
    else:
        ctrl["spread"] = 0.0
        ctrl["spread_n"] = 0.0

    # melting-ice cyanotypes: position in the series (from render, or measured here)
    cols_extra = []
    if args.frames_csv and os.path.exists(args.frames_csv) and "cyano_pos" in ctrl.columns:
        cols_extra = ["cyano_pos"]
    elif getattr(args, "cyanotypes", None):
        from .cyano import melt_series, positions
        _, frac = melt_series(args.cyanotypes, getattr(args, "cyano_order", "white"))
        if len(frac):
            ctrl["cyano_pos"] = positions(ctrl["ice_n"], frac)
            cols_extra = ["cyano_pos"]

    cols = ["frame", "time_s", "date", ice_col, "sst_anom_c", "ice_n", "anom_n", "ice_trend_n",
            "anom_trend_n", "spread", "spread_n"] + cols_extra
    ctrl[cols].to_csv(args.out, index=False, date_format="%Y-%m-%d")
    print(f"Wrote {len(ctrl)} control rows ({fps:.0f} fps) to {args.out}")

    if args.wav:
        write_sketch(ctrl, fps, args.wav, args.sr)


def synthetic_ensemble(s, runs=8, seed=3):
    """Test ensemble: runs that agree in the past and drift apart over time."""
    import pandas as pd
    rng = np.random.default_rng(seed)
    t = np.linspace(0, 1, len(s))
    out = pd.DataFrame({"date": s["date"]})
    for r in range(runs):
        drift = rng.normal(0, 1) * t ** 2 + np.cumsum(rng.normal(0, 0.02, len(s))) * t
        out[f"run{r + 1}"] = s["sst_anom_c"].values + drift
    return out


def write_sketch(ctrl, fps, path, sr=48000):
    """A simple data-driven drone (stereo WAV) to hear the timing before SuperCollider.

    ice extent  -> loudness and brightness of a low drone (the 'breath' of the seasons)
    anomaly     -> rising pitch of an upper voice, number/detune of beating partials, noise
    """
    from scipy.io import wavfile
    n = len(ctrl)
    dur = n / fps
    N = int(dur * sr)
    tt = np.arange(N) / sr
    ft = np.arange(n) / fps
    ice = np.interp(tt, ft, ctrl["ice_n"].values)
    anom = np.interp(tt, ft, ctrl["anom_n"].values)
    trend = np.interp(tt, ft, ctrl["anom_trend_n"].values)
    spread = np.interp(tt, ft, ctrl["spread_n"].values) if "spread_n" in ctrl else np.zeros(N)

    rng = np.random.default_rng(1)
    out = np.zeros((N, 2))
    # 1. low drone: A1 + fifth + octave, brightness follows ice
    for f0, g in ((55, 1.0), (82.5, 0.5), (110, 0.35 * 1)):
        out[:, 0] += g * np.sin(2 * np.pi * f0 * tt) * (0.25 + 0.75 * ice)
        out[:, 1] += g * np.sin(2 * np.pi * f0 * 1.001 * tt) * (0.25 + 0.75 * ice)
    # 2. heat voice: pitch glides up with the long-term anomaly, partials detune
    base = 220 * 2 ** (trend * 1.5)
    phase = 2 * np.pi * np.cumsum(base) / sr
    for k, det in enumerate((0, 1, -1, 2, -2)):
        amt = np.clip(trend * 5 - k, 0, 1)                   # more voices as it warms
        ph = phase * (1 + det * 0.004 * (0.3 + anom))
        out[:, k % 2] += 0.18 * amt * np.sin(ph)
    # 3. Futures: one voice per possible future, they split apart when runs disagree
    for k in range(8):
        amt = np.clip(spread * 8 - k, 0, 1) * 0.08
        ph = phase * (1 + (k - 3.5) * 0.01 * spread)
        out[:, k % 2] += amt * np.sin(ph * 2)            # one octave above the heat voice
    # 4. noise: filtered hiss grows with anomaly
    noise = rng.standard_normal((N, 2))
    from scipy.signal import lfilter
    noise = lfilter([0.05], [1, -0.95], noise, axis=0)
    out += noise * (0.05 + 1.2 * trend ** 2)[:, None]
    # fades
    fade = np.minimum(1, np.minimum(tt / 3, (dur - tt) / 4))
    out *= fade[:, None]
    out /= np.max(np.abs(out)) + 1e-9
    wavfile.write(path, sr, (out * 0.9 * 32767).astype(np.int16))
    print(f"Wrote {dur:.1f} s sound sketch to {path}")


