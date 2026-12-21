"""T.5.1 table (SDD_v2, measured 2026-10-06), pinned literally.  Columns of each row:
name, group, raw points, L [m], min total width [m], min wL [m], min wR [m], R_min [m] (uncleaned spline),
crossings, reference-profile mean speed v_i [m/s], raw.csv sha256 first 16 hex.
This file is test data: any change is a change of the ruler (inside the hash scope)."""
COLUMNS = ("name", "group", "n_raw", "L", "min_w", "min_wL", "min_wR", "R_min", "crossings", "vbar", "sha16")
ROWS = (
    ('austin', 'train', 1102, 5508.6, 11.07, 5.46, 5.36, 8.6, 0, 36.9, '60d46180320177ba'),
    ('brandshatch', 'train', 781, 3904.8, 7.45, 3.36, 3.49, 20.0, 0, 36.3, '9c69b09cef717d8a'),
    ('budapest', 'test', 876, 4377.5, 7.64, 3.61, 3.35, 11.7, 0, 35.0, '3c25a55841af6de1'),
    ('catalunya', 'train', 931, 4650.6, 8.57, 4.22, 4.35, 9.5, 0, 38.2, '8d6dc9d50e98bdec'),
    ('hockenheim', 'train', 914, 4569.8, 7.39, 3.38, 3.63, 10.5, 0, 37.1, '5eb6b7d8ff7b9fc9'),
    ('ims', 'val', 805, 4022.3, 15.3, 7.05, 7.36, 183.0, 0, 60.4, '4254dc23f263bbe6'),
    ('melbourne', 'train', 1060, 5299.5, 8.05, 3.51, 3.85, 6.4, 0, 37.9, 'f9ea4395a25dc418'),
    ('mexicocity', 'train', 860, 4298.3, 9.74, 4.29, 4.62, 7.3, 0, 39.2, 'fc16f83e3e81308a'),
    ('montreal', 'train', 872, 4358.2, 8.16, 3.73, 3.9, 9.9, 0, 41.0, '0b27cf74193ea20e'),
    ('monza', 'test', 1159, 5790.7, 7.52, 3.69, 3.64, 8.8, 0, 50.9, '4b5993986e67950d'),
    ('moscowraceway', 'val', 813, 4064.3, 9.72, 4.52, 4.44, 9.1, 0, 33.5, '843c0f47e7210b5c'),
    ('norisring', 'val', 460, 2296.3, 10.3, 4.54, 5.08, 8.8, 0, 35.6, '8857d3c362ad2923'),
    ('nuerburgring', 'train', 1029, 5144.8, 7.62, 3.89, 3.62, 12.7, 0, 37.6, '9fea2a9daa25311b'),
    ('oschersleben', 'train', 739, 3692.8, 8.43, 4.25, 4.11, 18.4, 0, 34.4, '9ce893ee1fde37cc'),
    ('sakhir', 'train', 1082, 5406.6, 10.78, 5.28, 5.1, 8.6, 0, 40.9, 'bc3c23da42f9474d'),
    ('saopaulo', 'train', 862, 4305.2, 8.93, 4.24, 4.46, 14.0, 0, 37.2, '7383caa2b7af9af6'),
    ('sepang', 'train', 1108, 5538.2, 13.6, 6.49, 6.45, 9.4, 0, 38.6, '89ee026fd439e9b4'),
    ('shanghai', 'train', 1090, 5446.4, 10.09, 4.82, 5.09, 5.7, 0, 39.7, '3bef7580e6ec9f8e'),
    ('silverstone', 'val', 1178, 5887.4, 11.27, 5.75, 5.42, 11.3, 0, 38.3, '27c51454e81780a7'),
    ('sochi', 'train', 1169, 5842.0, 11.13, 4.96, 5.0, 5.9, 0, 34.9, 'caf3f00d78a7b54a'),
    ('spa', 'test', 1401, 7000.8, 7.87, 3.87, 3.56, 5.7, 0, 42.2, '952673dfa772427b'),
    ('spielberg', 'train', 864, 4315.9, 10.18, 4.8, 4.74, 6.2, 0, 41.7, '277b2854c4323021'),
    ('suzuka', 'test', 1161, 5803.4, 7.79, 3.88, 3.66, 16.9, 1, 39.4, 'b4d3e325edd1e85e'),
    ('yasmarina', 'train', 1110, 5548.1, 10.0, 4.57, 4.86, 5.7, 0, 38.1, 'befab5a3be5a6ab3'),
    ('zandvoort', 'train', 864, 4317.1, 7.98, 3.87, 3.8, 11.0, 0, 35.5, 'f3f2a82c9f41bcee'),
)
BY_NAME = {r[0]: dict(zip(COLUMNS, r)) for r in ROWS}
NAMES = tuple(r[0] for r in ROWS)
