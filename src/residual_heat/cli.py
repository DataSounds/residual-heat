"""Command line: residual-heat <command> [options]

  init      create the working folder (~/live/residual-heat-work) and copy the SuperCollider file
  download  download NOAA OISST daily files
  series    OISST files -> daily CSV (sea-ice extent/area, mean SST, mean anomaly)
  render    OISST files -> domemaster PNG frames (South Pole at the zenith)
  sound     series CSV  -> per-frame sound controls (+ optional WAV sketch)
  encode    frames + WAV -> MP4 (H.264, 30 fps) + low-res copy
  all       series + render + sound + encode in one go
  sensor    PAM sensor (Arduino serial) -> OSC + log

Every data command accepts --synthetic to run with generated test data.
"""

import argparse
import datetime as dt

from . import __version__
from .paths import default_paths, install_supercollider_file, workdir
from .cyano import list_images


def _fill(args, name, value):
    if getattr(args, name, None) in (None, ""):
        setattr(args, name, str(value))


def cmd_init(args):
    home = workdir(args.workdir)
    scd, copied = install_supercollider_file(home, overwrite=args.force)
    print(f"Working folder: {home}")
    for sub in ("data/oisst", "data/nsidc", "frames", "output"):
        print(f"  {home / sub}")
    print(f"SuperCollider file: {scd}" + ("" if copied else " (kept, use --force to replace)"))


def cmd_download(args):
    from .data import cmd_download as run
    run(args)


def cmd_series(args):
    from .series import cmd_series as run
    run(args)


def cmd_render(args):
    from .dome import cmd_render as run
    run(args)


def cmd_sound(args):
    from .sound import cmd_sound as run
    run(args)


def cmd_encode(args):
    from .encode import cmd_encode as run
    run(args)


def cmd_sensor(args):
    from .sensor import cmd_sensor as run
    run(args)


def build_parser():
    ap = argparse.ArgumentParser(prog="residual-heat", description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--version", action="version", version=f"residual-heat {__version__}")
    ap.add_argument("--workdir", help="working folder (default ~/live/residual-heat-work, "
                                      "or the RESIDUAL_HEAT_HOME environment variable)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def data_opts(p):
        p.add_argument("--input", help="glob for OISST files (default: <workdir>/data/oisst/**/*.nc)")
        p.add_argument("--edge", type=float, default=-40.0, help="northern limit / dome rim, e.g. -40")
        p.add_argument("--synthetic", action="store_true", help="use generated test data")

    def render_opts(p):
        p.add_argument("--size", type=int, default=2048, help="2048 for preselection, 4096 for master")
        p.add_argument("--seconds", type=float, default=300)
        p.add_argument("--fps", type=int, default=30)
        p.add_argument("--start")
        p.add_argument("--end")
        p.add_argument("--field", choices=["anom", "sst"], default="anom")
        p.add_argument("--range", type=float, default=3.0, help="± °C for the anomaly colours")
        p.add_argument("--cmap", default="ocean_heat", help="'ocean_heat' (dark) or any matplotlib name")
        p.add_argument("--ghost", default="1981-1990", help="baseline years for the ghost ice edge ('' = off)")
        p.add_argument("--rotate", type=float, default=0.0)
        p.add_argument("--mirror", action="store_true", help="mirror for viewing from inside the dome")
        p.add_argument("--label", action="store_true", help="print the year near the rim")
        p.add_argument("--cyanotypes", help="folder of scanned melting-ice cyanotypes "
                       "(default: <workdir>/cyanotypes if it has images; '' = off)")
        p.add_argument("--cyano-alpha", type=float, default=0.35, help="strength of the cyanotype layer 0..1")
        p.add_argument("--cyano-mode", choices=["screen", "multiply"], default="screen")
        p.add_argument("--cyano-order", choices=["white", "name"], default="white",
                       help="order the prints by measured white area or by file name")
        p.add_argument("--cyano-follow", choices=["season", "trend"], default="season",
                       help="cyanotypes follow the daily ice (season) or the long-term loss (trend)")

    p = sub.add_parser("init", help="create the working folder")
    p.add_argument("--force", action="store_true", help="replace play_controls.scd")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("download", help="download OISST daily files")
    p.add_argument("--start", default="1981-09-01")
    p.add_argument("--end", default=dt.date.today().isoformat())
    p.add_argument("--every", type=int, default=1, help="every Nth day (e.g. 7 for a prototype)")
    p.add_argument("--dir", help="default: <workdir>/data/oisst")
    p.set_defaults(func=cmd_download)

    p = sub.add_parser("series", help="daily time series CSV")
    data_opts(p)
    p.add_argument("--nsidc", help="NSIDC S_seaice_extent_daily CSV (used automatically if in data/nsidc)")
    p.add_argument("--every", type=int, default=1, help="use every Nth day")
    p.add_argument("--out", help="default: <workdir>/output/antarctic_series.csv")
    p.set_defaults(func=cmd_series)

    p = sub.add_parser("render", help="domemaster PNG frames")
    p.add_argument("--series", help="default: <workdir>/output/antarctic_series.csv (ice for the cyanotypes)")
    data_opts(p)
    render_opts(p)
    p.add_argument("--out", help="default: <workdir>/frames")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("sound", help="sound controls (+ WAV sketch)")
    p.add_argument("--series", help="default: <workdir>/output/antarctic_series.csv")
    p.add_argument("--frames-csv", help="default: <workdir>/frames/frames.csv")
    p.add_argument("--seconds", type=float, default=300)
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--ensemble", help="CSV with a date column and one column per model run "
                   "(default: <workdir>/output/ensemble.csv if it exists; 'synthetic' = test data)")
    p.add_argument("--out", help="default: <workdir>/output/sound_controls.csv")
    p.add_argument("--wav", help="default: <workdir>/output/sketch.wav ('' = no WAV)")
    p.add_argument("--sr", type=int, default=48000)
    p.set_defaults(func=cmd_sound)

    p = sub.add_parser("encode", help="frames + WAV -> MP4")
    p.add_argument("--frames", help="default: <workdir>/frames")
    p.add_argument("--wav", help="default: <workdir>/output/sketch.wav")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--crf", type=int, default=16)
    p.add_argument("--preview", type=int, default=1024, help="also a low-res copy (0 = no)")
    p.add_argument("--out", help="default: <workdir>/output/antarctic_dome.mp4")
    p.set_defaults(func=cmd_encode)

    p = sub.add_parser("all", help="series + render + sound + encode")
    data_opts(p)
    render_opts(p)
    p.add_argument("--nsidc")
    p.add_argument("--ensemble")
    p.add_argument("--every", type=int, default=1)
    p.add_argument("--crf", type=int, default=16)
    p.add_argument("--preview", type=int, default=1024)
    p.add_argument("--sr", type=int, default=48000)
    p.set_defaults(func=None)

    p = sub.add_parser("sensor", help="PAM sensor (Arduino serial) -> OSC")
    p.add_argument("--port", default="/dev/ttyACM0", help="serial port of the Arduino")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--osc", default="127.0.0.1:57120",
                   help="OSC targets host:port, comma separated (57120 = SuperCollider)")
    p.add_argument("--log", help="default: <workdir>/output/pam_log.csv")
    p.add_argument("--replay", help="read lines from a text file instead of the serial port")
    p.add_argument("--replay-delay", type=float, default=0.0, help="seconds between replayed lines")
    p.add_argument("--quiet", action="store_true")
    p.set_defaults(func=cmd_sensor)
    return ap


def resolve_paths(args):
    """Fill every path the user did not give with its place in the working folder."""
    home = workdir(args.workdir)
    d = default_paths(home)
    cmd = args.cmd
    if cmd != "init":
        install_supercollider_file(home)
    if cmd == "download":
        _fill(args, "dir", d["oisst_dir"])
    if cmd in ("series", "render", "all"):
        _fill(args, "input", d["oisst_glob"])
    if cmd in ("series", "all"):
        if not getattr(args, "nsidc", None) and d["nsidc_csv"].exists():
            args.nsidc = str(d["nsidc_csv"])
    if cmd == "series":
        _fill(args, "out", d["series"])
    if cmd in ("render", "all"):
        if args.cyanotypes is None:
            args.cyanotypes = str(d["cyanotypes"]) if list_images(d["cyanotypes"]) else ""
    if cmd in ("sound", "all"):
        if args.ensemble is None and d["ensemble"].exists():
            args.ensemble = str(d["ensemble"])
    if cmd == "render":
        _fill(args, "out", d["frames"])
        _fill(args, "series", d["series"])
    if cmd == "sound":
        _fill(args, "series", d["series"])
        _fill(args, "frames_csv", d["frames_csv"])
        _fill(args, "out", d["controls"])
        if args.wav is None:
            args.wav = str(d["wav"])
    if cmd == "sensor":
        _fill(args, "log", home / "output" / "pam_log.csv")
    if cmd == "encode":
        _fill(args, "frames", d["frames"])
        if args.wav is None:
            args.wav = str(d["wav"]) if d["wav"].exists() else None
        _fill(args, "out", d["mp4"])
    if cmd == "all":
        # each step reads its own names: keep them apart
        args.out_series = str(d["series"])
        args.series = str(d["series"])
        args.frames = str(d["frames"])
        args.frames_csv = str(d["frames_csv"])
        args.wav = str(d["wav"])
        args.out = None
    return home


def main(argv=None):
    args = build_parser().parse_args(argv)
    resolve_paths(args)
    if args.cmd == "all":
        run_all(args)
    else:
        args.func(args)


def run_all(args):
    from .dome import cmd_render
    from .encode import cmd_encode
    from .series import cmd_series
    from .sound import cmd_sound
    base = dict(vars(args))
    cmd_series(argparse.Namespace(**{**base, "out": args.out_series}))
    cmd_render(argparse.Namespace(**{**base, "out": args.frames}))
    cmd_sound(argparse.Namespace(**{**base, "series": args.out_series, "out": str(
        default_paths(workdir(args.workdir))["controls"])}))
    cmd_encode(argparse.Namespace(**{**base, "out": str(default_paths(workdir(args.workdir))["mp4"])}))


if __name__ == "__main__":
    main()
