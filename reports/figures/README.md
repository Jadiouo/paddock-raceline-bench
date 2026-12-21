# Figures

Figures of ruler v2: the tracks, lap times, tolerances, vehicle behaviour, robustness and compute time.

- [`f01_tracks.png`](f01_tracks.png): The 25 tracks, split into training, validation and test.
- [`f02_laptimes.png`](f02_laptimes.png): Reference controller on each track: lap time, ratio band, validity and time-limit margin.
- [`f03_degenerate.png`](f03_degenerate.png): With all new features switched off, does v2 reproduce v1? And how much does each new feature change?
- [`f04_steering.png`](f04_steering.png): Understeer gradient and steady-state yaw rate against roll-stiffness distribution.
- [`f05_loads_gg.png`](f05_loads_gg.png): Wheel loads and the g-g diagram on lap 2 at Suzuka.
- [`f06_powertrain.png`](f06_powertrain.png): Torque curve, gear ratios, shift points and acceleration times.
- [`f07_diff.png`](f07_diff.png): Limited-slip against open differential: rear wheel forces against yaw rate.
- [`f08_robust.png`](f08_robust.png): Robustness under seven disturbance scenarios: valid rates, lower bounds and failure locations.
- [`f09_calibration.png`](f09_calibration.png): Each physics or scoring check of ruler v2 with its tolerance and measured error.
- [`f10_compute.png`](f10_compute.png): Compute time: v2 against v1, single lap, closed loop and cold start.
