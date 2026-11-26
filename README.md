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

## Sound

`output/sound_controls.csv` has, for each frame: date, ice extent, anomaly and the same values scaled
from 0 to 1. Open `play_controls.scd` in SuperCollider to play it at 30 values per second and live-code over it.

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
