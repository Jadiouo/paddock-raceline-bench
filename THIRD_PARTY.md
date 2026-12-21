# Third-party material

This file lists every kind of material in this repository that the project did not create itself. For each one it
gives the source, the licence as recorded inside the project, what attribution is required, and the file in this
repository where that record lives. Nothing here was checked again against the upstream sites when this file was
written. Where the project holds no licence record, the entry says **not found**.

The project's own code is MIT (`LICENSE`). The project's own documents, reports and figures are CC BY 4.0
(`LICENSE-docs.md`). Neither licence applies to the third-party material below.

## 1. Track centrelines and widths: TUMFTM racetrack-database

- **Where:** `code/data/tracks/{monza,suzuka}/`, `code/data_v2/tracks/*/` (25 tracks), `code/data_v3/tracks/*/` (21 tracks; the
  4 test tracks are withheld). `raw.csv` is the upstream file unchanged. `processed.npz`, `curvature_clean.npz`,
  `meta.json` and (v3) `elevation.npz` are derived from it.
- **Source:** https://github.com/TUMFTM/racetrack-database, pinned to commit
  `e59595d1f3573b30d1ded6a08984935b957688e0`. Download dates and the SHA-256 of each `raw.csv` are in each
  `SOURCE.md`.
- **Licence:** LGPL-3.0. The full text is in each track's `LICENSE`, copied from the upstream repository root at the
  same commit.
- **Attribution:** keep `LICENSE` and `SOURCE.md` next to the data. The derived files are modified versions of the
  upstream data.
- **Record in the project:** `code/data*/tracks/*/SOURCE.md`, `code/data*/tracks/*/LICENSE`, `code/data_v3/ATTRIBUTION.md`,
  `code/docs/SDD_v2.md` (data source section).
- **Derived data, also LGPL-3.0:** the project does not record whether LGPL-3.0 reaches data computed from the
  tracks. To be safe, this repository treats the following as LGPL-3.0 derived data of the TUMFTM
  racetrack-database, not as CC BY 4.0 material:
  - the benchmark plans in `code/studies/B_study/plans*` (optimal laps computed on these tracks);
  - the teacher's plans for Melbourne and Sepang in `code/methods/G/teacher/plans/` (the same kind of data);
  - the track figures `reports/figures/f01_tracks.png` and `reports/student/rg2_tracks/shapes_train.png`, which draw these
    centrelines;
  - `docs/figures/silverstone_plan.gif`, `docs/figures/failure_melbourne.png` and `docs/figures/failure_sepang.png`, which draw
    track edges or the optimal plan on them;
  - `reports/student/rg2_tracks/shapes_gen.png`, which draws generated tracks whose generator was calibrated on statistics of
    these tracks.

  The licence text is the same `LICENSE` file that sits next to each track.
- **Trained weights:** `code/studies/rg2_eval/run/v_w8*/policy_alone.npz` are the project's own work, under MIT. They contain
  no track data, but the network was trained on these tracks and on extra tracks, some of them derived from OpenStreetMap
  (section 3). The project does not record whether either data licence reaches trained weights.
- **If removed:** all three rulers fail their hash check (`RULER.sha256`, `RULER_V2.sha256`, `RULER_V3.sha256` cover
  these files).

## 2. Elevation (ruler v3 only): `code/data_v3/tracks/*/elevation.npz`

Raw elevation tiles are not in the repository. Only processed profiles along the track centreline are. Each track's
`PROVENANCE.json` records the source, the licence name, the licence URL, a quote of the licence text, whether the
licence was verified from the primary page, and whether redistribution is allowed.

| Source | Tracks | Licence (as recorded) | Required attribution | Record |
|---|---|---|---|---|
| Copernicus DEM GLO-30 | 20 tracks | Copernicus DEM licence, free, notice required; `redistributable: true`, verified from the primary page | "produced using Copernicus WorldDEM-30 (c) DLR e.V. 2010-2014 and (c) Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved" | `PROVENANCE.json` of each track, `code/data_v3/ATTRIBUTION.md` |
| USGS 3DEP 1 m DEM | austin | "USGS public data, no use restrictions" | none recorded as required | `code/data_v3/tracks/austin/PROVENANCE.json` |
| Environment Agency LIDAR Composite DTM 1 m | silverstone | Open Government Licence v3.0 | "Contains Environment Agency information (c) Environment Agency and/or database right" | `code/data_v3/tracks/silverstone/PROVENANCE.json`, `code/data_v3/ATTRIBUTION.md` |
| AHN4 DTM 0.5 m | zandvoort | CC0 1.0 | none required | `code/data_v3/tracks/zandvoort/PROVENANCE.json` |
| GSI DEM5A | suzuka | GSI terms of use, verified from a secondary source only | not fully recorded | `code/data_v3/ATTRIBUTION.md`. The suzuka v3 files are a withheld test track and are **not** in this repository. |

`sochi` has no elevation source. **If removed:** the v3 hash check fails (`RULER_V3.sha256` covers these files).

## 3. OpenStreetMap

- **Where:** `code/data_v3/_georef/*_georef.json` and `*_resid.npy` (the 4-parameter transform that places each TUMFTM
  centreline on the map, fitted against OpenStreetMap ways, and the fit residuals). Also `reports/student/rg2_tracks.md` and
  `reports/student/rg2_tracks/shapes_osm.png`, which describe and draw 12 of the 150 auxiliary tracks derived from
  OpenStreetMap, identified by way ID. The auxiliary track set itself is not in this repository.
- **Licence:** ODbL 1.0 for OpenStreetMap data.
- **Attribution:** (c) OpenStreetMap contributors.
- **Record in the project:** `code/data_v3/ATTRIBUTION.md` ("no OSM geometry is stored in this repository"),
  `reports/student/rg2_tracks.md` (licence line). The per-track ODbL notices of the auxiliary set live in that set, which is
  not published.
- **Not found:** whether the fit residuals or a figure of derived shapes count as a derived database under ODbL.
- **If removed:** `_georef` files are inside `RULER_V3.sha256`, so removing them breaks the v3 hash. The figure and
  report are outside every hash scope.

## 4. Real GT3 lap times

- **Where:** `reports/realism/gt3_real_laps_v2.md`, `reports/realism/ext_sources_v2.md`, `code/report/fidelity/calibration_laps.csv`,
  `code/report/fidelity/sealed_holdout_laps.csv`, `code/report/fidelity/validation_laps.csv`,
  `reports/realism/phase0_data_audit.md`.
- **Source:** official timing sheets, series websites, motorsport media and Wikipedia. Each row gives the URL and the
  access date.
- **Licence:** **not found.** The project records only the URLs. The repository contains lap times and short
  descriptions taken from those pages, not copies of the pages.
- **Attribution:** the source URL of each lap is kept next to it.
- **If removed:** the three CSV files are sealed by `code/report/fidelity/PROTOCOL.sha256` and
  `code/report/fidelity/PHASE1_FROZEN.sha256` (the calibration's pre-registration). No ruler hash is affected.

## 5. Vehicle parameter sources

- **Where:** `code/params/SOURCES.md`, `code/params_v2/SOURCES.md`, `code/params_v3/SOURCES.md`.
- **Source:** manufacturer press material, FIA Balance of Performance documents and other public pages, given as links
  with short quotes.
- **Licence:** **not found.** The project records links and short quotes only.
- **If removed:** breaks all three rulers' hashes (`code/params*/` are inside the manifests).

## 6. Material that is NOT in this repository

- **Real Formula 1 racing lines** (FastF1, OpenF1, Jolpica/Ergast). The project holds no redistribution licence
  record for them, so they and the demo and replay pages built on them are left out.
- **OpenStreetMap-derived auxiliary tracks** (150) and the teacher plans computed on them. They are a derived
  database under ODbL and are left out.
- **Raw elevation tiles.**

## 7. Software

The repository does not include third-party source code. Python packages are listed by name and version in
`requirements.txt` and are installed separately under their own licences. The optimal-control code calls CasADi and
IPOPT through the `casadi` package.

## 8. Cited papers

Documents in `code/docs/` and `reports/` cite published papers by title, authors and link. No paper PDF is included. The
quotations we looked at are short; not every document was checked for this.
