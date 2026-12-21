# Realism

How the simulated car compares with real GT3 lap times, and the attempt to calibrate it.

- [`gt3_real_laps_v2.md`](gt3_real_laps_v2.md): How do the simulated reference laps compare with real GT3 lap times on the 25 tracks? With sources.
- [`ext_sources_v2.md`](ext_sources_v2.md): Do the sources of those real lap times say what we quoted? A check of each source.
- [`phase0_data_audit.md`](phase0_data_audit.md): Which real lap times and elevation data are good enough to calibrate the car against? (Phase 0)
- [`phase1_config_check.md`](phase1_config_check.md): For 8 tracks whose layout was not stated, does the real lap match the layout in our data?
- [`phase1.md`](phase1.md): What happened when the car parameters were calibrated against real laps (Phase 1), and what was left unchecked?
- [`phase1_k3.json`](phase1_k3.json): Numbers behind phase1.md: the K3 candidate, with the car mass fixed and grip and power fitted.
- [`phase1_loo.json`](phase1_loo.json): Numbers behind phase1.md: leave-one-track-out residuals for the K1 and K2 fits.

Kept in `code/`:

- [`code/report/fidelity/`](../../code/report/fidelity/): The sealed calibration protocol, the split of tracks, the real lap tables, the pre-registered plan and the frozen parameters, with their SHA-256 lists (`PROTOCOL.sha256`, `PHASE1.sha256`, `PHASE1_FROZEN.sha256`). They stay in `code/report/fidelity/` because those lists name them by path.
