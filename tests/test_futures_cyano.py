"""Futures (ensemble spread) and melting-ice cyanotypes on generated data."""
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw

from residual_heat.cli import main
from residual_heat.cyano import melt_series, positions


def fake_cyanotypes(folder, n=5):
    """Blue sheets with a white 'ice stone' that gets smaller (saved in random order)."""
    folder.mkdir(parents=True, exist_ok=True)
    for k, name in zip(range(n), ["c", "a", "e", "b", "d"]):
        im = Image.new("RGB", (300, 240), (20, 50, 120))
        r = 110 * (1 - k / n)
        ImageDraw.Draw(im).ellipse((150 - r, 120 - r, 150 + r, 120 + r), fill=(235, 225, 225))
        im.save(folder / f"{name}.jpg")


def test_melt_order(tmp_path):
    fake_cyanotypes(tmp_path / "cy")
    files, frac = melt_series(tmp_path / "cy")
    assert [f[-5] for f in files] == ["c", "a", "e", "b", "d"]
    assert np.all(np.diff(frac) < 0)
    p = positions([1.0, 0.0], frac)
    assert p[0] == 0 and p[1] == len(files) - 1


def test_futures_and_cyano(tmp_path):
    wd = tmp_path / "wd"
    main(["--workdir", str(wd), "series", "--synthetic", "--every", "30"])
    fake_cyanotypes(wd / "cyanotypes")
    main(["--workdir", str(wd), "render", "--synthetic", "--size", "96", "--seconds", "2",
          "--fps", "10", "--ghost", ""])
    f = pd.read_csv(wd / "frames" / "frames.csv")
    assert "cyano_pos" in f and f["cyano_pos"].between(0, 4).all()

    main(["--workdir", str(wd), "sound", "--ensemble", "synthetic"])
    c = pd.read_csv(wd / "output" / "sound_controls.csv")
    assert {"spread_n", "cyano_pos"} <= set(c.columns)
    # runs drift apart: more spread at the end than at the start
    assert c["spread_n"].iloc[-3:].mean() > c["spread_n"].iloc[:3].mean()
