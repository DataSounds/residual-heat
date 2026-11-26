"""Working folder: ~/live/residual-heat-work by default, created when needed.

Change it with --workdir or the RESIDUAL_HEAT_HOME environment variable.
"""

import os
import shutil
from importlib import resources
from pathlib import Path

DEFAULT_HOME = Path.home() / "live" / "residual-heat-work"

SUBDIRS = ("data/oisst", "data/nsidc", "frames", "output")


def workdir(path=None, create=True):
    """Return the working folder, creating ~/live and the project folders if needed."""
    p = Path(path or os.environ.get("RESIDUAL_HEAT_HOME") or DEFAULT_HOME).expanduser().resolve()
    if create:
        for sub in SUBDIRS:
            (p / sub).mkdir(parents=True, exist_ok=True)
    return p


def default_paths(home):
    """Default input and output locations inside the working folder."""
    return {
        "oisst_dir": home / "data" / "oisst",
        "oisst_glob": str(home / "data" / "oisst" / "**" / "*.nc"),
        "nsidc_csv": home / "data" / "nsidc" / "S_seaice_extent_daily_v3.0.csv",
        "series": home / "output" / "antarctic_series.csv",
        "frames": home / "frames",
        "frames_csv": home / "frames" / "frames.csv",
        "controls": home / "output" / "sound_controls.csv",
        "wav": home / "output" / "sketch.wav",
        "mp4": home / "output" / "antarctic_dome.mp4",
        "scd": home / "play_controls.scd",
    }


def install_supercollider_file(home, overwrite=False):
    """Copy play_controls.scd into the working folder (keeps your
    edits unless overwrite).
    Handle this automatic install with care. SuperCollider depends as well
    by SuperDirt and its better to install it separatedlly.
    """
    dest = home / "play_controls.scd"
    if dest.exists() and not overwrite:
        return dest, False
    src = resources.files("residual_heat") / "supercollider" / "play_controls.scd"
    with resources.as_file(src) as f:
        shutil.copyfile(f, dest)
    return dest, True
