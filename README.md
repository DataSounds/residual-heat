# residual-heat

Antarctic sea ice and Southern Ocean temperature, from NOAA OISST daily files to:

1. a **daily time series** (CSV): sea-ice extent and area, mean sea surface temperature and anomaly south of 40°S;
2. **fulldome frames** (domemaster PNG) with the South Pole at the top of the dome;
3. **sound controls** per frame for SuperCollider, and a WAV sketch;
4. an **MP4** that joins images and sound.

Image and sound follow the same day-by-day timeline. Part of the project *Residual Heat* by
[Arnaldo Russo](https://arnaldorusso.space), in the same family as
[DataSounds](https://github.com/DataSounds/DataSounds).

## Install

```bash
pip install git+https://github.com/DataSounds/residual-heat.git
# or, from a local copy:
pip install -e .
```

You also need [ffmpeg](https://ffmpeg.org) for the video and [SuperCollider](https://supercollider.github.io) for the final sound.

## Working folder

By default everything is saved in `~/live/residual-heat-work`, which the tool creates:

```
~/live/residual-heat-work/
├── data/oisst/        OISST daily files (by month)
├── data/nsidc/        optional NSIDC extent CSV
├── cyanotypes/        scans of the melting-ice cyanotypes (optional)
├── frames/            domemaster PNG frames + frames.csv
├── output/            series, sound controls, WAV, MP4
└── play_controls.scd  SuperCollider player
```

Use another folder with `--workdir PATH` or the `RESIDUAL_HEAT_HOME` environment variable.

## Quick test (no download)

```bash
residual-heat init
residual-heat series --synthetic --every 7
residual-heat render --synthetic --size 768 --seconds 8 --label
residual-heat sound
residual-heat encode
```

`--synthetic` makes fake test data. Never use it in a final work.

## With real data

```bash
residual-heat download --start 2015-01-01 --every 7     # quick prototype
residual-heat series
residual-heat render --seconds 60 --mirror --label
residual-heat sound
residual-heat encode
```

For the full series use `download --start 1981-09-01` (tens of GB). Put the NSIDC file
`S_seaice_extent_daily_v3.0.csv` in `data/nsidc/` to extend the ice series back to 1978.
For a 4096 px master: `render --size 4096`.

Main `render` options: `--edge -40` (dome rim latitude), `--field anom|sst`, `--range 3`,
`--ghost 1981-1990` (ice edge of those years as a cyan line), `--mirror`, `--rotate`, `--start/--end`, `--label`.

## Melting-ice cyanotypes

Dyed ice stones (red/orange food colour) lie on a glass plate over a cyanotype in a glass
sandwich, all exposed to the sun. Solid ice blocks the UV and the paper stays white, like
the ice cover; thin meltwater gives light blue; open paper turns deep blue, like open ocean.
Make a new print every few minutes with the same ice and the same position.

Scan the prints (any file names) into `cyanotypes/`. `render` measures the white area of
each scan, orders them from most white to most blue, and for each frame picks the print whose
white area matches the sea-ice extent of that day, with a crossfade to the next print:

```bash
residual-heat render --cyano-alpha 0.35 --cyano-mode screen      # default when cyanotypes/ has images
residual-heat render --cyano-order name                          # order by file name instead (melt_00min, melt_06min …)
residual-heat render --cyano-follow trend                        # follow the long-term loss, not the seasons
residual-heat render --cyanotypes ''                             # no cyanotype layer
```

The position in the series is saved as `cyano_pos` in `frames.csv` and in the sound controls.

## Sound

`output/sound_controls.csv` has, for each frame: date, ice extent, anomaly and the same values scaled
from 0 to 1. Open `play_controls.scd` in SuperCollider to play it at 30 values per second and live-code over it.

| data | sound |
|---|---|
| ice extent `ice_n` | loudness and brightness of a low drone (55 / 82.5 / 110 Hz) |
| long-term anomaly `anom_trend_n` | pitch of the heat voice (220 → 622 Hz), up to 5 beating voices, hiss |
| daily anomaly `anom_n` | detune of the heat voices |
| ensemble spread `spread_n` | **Futures**: up to 8 voices one octave above the heat voice, more out of tune |

**Futures.** Put the model runs (pyNPZD / OceanParcels ensemble) in a CSV with a `date` column
and one column per run, e.g. `output/ensemble.csv` (used automatically):

```
date,run1,run2,run3,...
2026-01-01,0.41,0.39,0.44,...
```

`spread` is the standard deviation between the runs on each day. When the runs agree you hear
one clear voice; when they disagree, more voices enter and drift apart. Try it with
`residual-heat sound --ensemble synthetic`.

To drive the image live (Tolvera / Taichi), set `~visual = NetAddr("127.0.0.1", PORT)` in
`play_controls.scd`: each frame is sent as `/rh/frame ice anom trend spread cyano_pos`.

## PAM sensor (LDR or TSL2591 + blue LED)

A slow, open version of a PAM fluorometer for living phytoplankton cultures. It is an
artistic signal, not a certified measurement: what matters is how it changes over time.

Two versions, same serial format (the same bridge reads both):

- `sensor/pam_ldr/pam_ldr.ino` — first and simplest: a 5 mm LDR module (AO → A0) and a blue LED.
  Cheap and easy to show in a workshop; steps of 1.5 s because the LDR is slow.
  Test: cover the LDR, the value must go down (if not, change `INVERT`).
- `sensor/pam_tsl2591/pam_tsl2591.ino` — more sensitive: TSL2591 light sensor (I2C).

TSL2591 steps:

1. Wiring (Arduino Uno): TSL2591 VIN→5V (or 3V3, check your board), GND→GND, SDA→A4, SCL→A5;
   blue LED on pin 9 with a 220 Ω resistor (a logic-level MOSFET for stronger LEDs).
   Red filter in front of the sensor, everything in a dark box.
2. Arduino IDE: install "Adafruit TSL2591 Library" and "Adafruit Unified Sensor",
   upload `sensor/pam_tsl2591/pam_tsl2591.ino`.
3. Each cycle: dark → weak light (F0) → strong flash (Fm) → dark wait (30 s).
   Send `b` in the serial monitor with water only in the cuvette to record the blank.
4. Bridge to OSC and log:

```bash
pip install -e ".[sensor]"
residual-heat sensor --port /dev/ttyACM0                 # to SuperCollider (57120)
residual-heat sensor --osc 127.0.0.1:57120,127.0.0.1:PORT  # several targets: use the OSC port of your Tolvera / Sardine script
```

OSC messages: `/pam/raw phase full ir`, `/pam/cycle bg f0 fm y0 ym fvfm`, `/pam/fvfm value`.
Cycles are saved in `output/pam_log.csv`. In SuperCollider, open `sensor/pam_osc.scd`.

## Data

- NOAA OISST v2.1 (daily, 0.25°): temperature, anomaly vs 1971–2000, sea-ice concentration.
- NSIDC Sea Ice Index, Antarctic daily extent (optional).

Please cite both sources and check their terms of use.

## Tests

```bash
pip install -e ".[test]"
pytest
```

---

## Em português

Ferramenta do projeto *Residual Heat*: transforma os arquivos diários do NOAA OISST em série temporal,
imagens para cúpula com o Polo Sul no zênite e controles de som para o SuperCollider.
Instale com `pip install -e .`, rode `residual-heat init` e siga os comandos acima.
Tudo fica salvo em `~/live/residual-heat-work`; o código fica em `~/live/residual-heat`.
