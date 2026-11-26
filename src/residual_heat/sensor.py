"""Bridge: PAM sensor (Arduino serial) -> OSC for SuperCollider, Sardine and Tolvera.

Reads the lines printed by sensor/pam_tsl2591/pam_tsl2591.ino and sends:

  /pam/raw    <phase:str> <full:float> <ir:float>     every sensor reading
  /pam/cycle  <bg> <f0> <fm> <y0> <ym> <fvfm>         one message per PAM cycle
  /pam/fvfm   <fvfm>                                   the main value, alone

It also appends every PAM cycle to <workdir>/output/pam_log.csv.
OSC is encoded here directly (no extra library); only pyserial is needed for a real port.
"""

import csv
import datetime as dt
import os
import socket
import struct
import sys
import time


# ---------------------------------------------------------------- OSC encoding

def _pad(b):
    return b + b"\0" * (4 - len(b) % 4)


def osc_message(address, *args):
    tags, data = ",", b""
    for a in args:
        if isinstance(a, str):
            tags += "s"
            data += _pad(a.encode())
        elif isinstance(a, int) and not isinstance(a, bool):
            tags += "i"
            data += struct.pack(">i", a)
        else:
            tags += "f"
            data += struct.pack(">f", float(a))
    return _pad(address.encode()) + _pad(tags.encode()) + data


class OscOut:
    def __init__(self, targets):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.targets = targets

    def send(self, address, *args):
        msg = osc_message(address, *args)
        for host, port in self.targets:
            self.sock.sendto(msg, (host, port))


def parse_targets(text):
    out = []
    for t in text.split(","):
        host, port = t.strip().rsplit(":", 1)
        out.append((host, int(port)))
    return out


# ---------------------------------------------------------------- line parsing

CYCLE_FIELDS = ["bg", "f0", "fm", "y0", "ym", "fvfm"]


def handle_line(line, osc, log_writer=None, echo=True):
    """Parse one serial line and send it on. Returns the parsed dict or None."""
    line = line.strip()
    if not line:
        return None
    parts = line.split(",")
    kind = parts[0]
    try:
        if kind == "R" and len(parts) >= 5:
            phase, full, ir = parts[1], float(parts[3]), float(parts[4])
            osc.send("/pam/raw", phase, full, ir)
            return {"kind": "raw", "phase": phase, "full": full, "ir": ir}
        if kind == "P" and len(parts) >= 8:
            vals = [float(x) for x in parts[2:8]]
            rec = dict(zip(CYCLE_FIELDS, vals))
            osc.send("/pam/cycle", *vals)
            osc.send("/pam/fvfm", rec["fvfm"])
            if log_writer:
                log_writer.writerow({"time": dt.datetime.now().isoformat(timespec="seconds"), **rec})
            if echo:
                print(f"cycle  F0 {rec['f0']:8.1f}  Fm {rec['fm']:8.1f}  Fv/Fm {rec['fvfm']:.3f}", flush=True)
            return {"kind": "cycle", **rec}
        if kind == "I":
            if echo:
                print("arduino:", ",".join(parts[1:]), flush=True)
            return {"kind": "info", "text": ",".join(parts[1:])}
    except ValueError:
        return None
    return None


def _lines_from_serial(port, baud):
    try:
        import serial
    except ImportError:
        sys.exit("pyserial is needed: pip install 'residual-heat[sensor]'  (or pip install pyserial)")
    with serial.Serial(port, baud, timeout=1) as ser:
        time.sleep(2)                       # the Uno resets when the port opens
        while True:
            raw = ser.readline()
            if raw:
                yield raw.decode(errors="ignore")


def _lines_from_file(path, speed):
    with open(path) as f:
        for line in f:
            yield line
            if speed:
                time.sleep(speed)


def cmd_sensor(args):
    osc = OscOut(parse_targets(args.osc))
    log_path = args.log
    new = not os.path.exists(log_path)
    with open(log_path, "a", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["time"] + CYCLE_FIELDS)
        if new:
            w.writeheader()
        src = _lines_from_file(args.replay, args.replay_delay) if args.replay else \
            _lines_from_serial(args.port, args.baud)
        print(f"Sending OSC to {args.osc}; logging cycles to {log_path}", flush=True)
        try:
            for line in src:
                handle_line(line, osc, w, echo=not args.quiet)
                fh.flush()
        except KeyboardInterrupt:
            print("stopped")
