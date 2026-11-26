"""Runs the whole pipeline on generated data in a temporary working folder."""
import subprocess
import sys

import pandas as pd

from residual_heat.cli import main


def test_pipeline_synthetic(tmp_path):
    wd = str(tmp_path / "wd")
    main(["--workdir", wd, "series", "--synthetic", "--every", "30"])
    s = pd.read_csv(tmp_path / "wd" / "output" / "antarctic_series.csv")
    assert len(s) > 100 and s["ice_extent_mkm2"].max() > 0

    main(["--workdir", wd, "render", "--synthetic", "--size", "128", "--seconds", "1",
          "--fps", "10", "--ghost", "1982-1983"])
    assert (tmp_path / "wd" / "frames" / "000009.png").exists()

    main(["--workdir", wd, "sound"])
    c = pd.read_csv(tmp_path / "wd" / "output" / "sound_controls.csv")
    assert len(c) == 10
    assert (tmp_path / "wd" / "output" / "sketch.wav").exists()
    assert (tmp_path / "wd" / "play_controls.scd").exists()
