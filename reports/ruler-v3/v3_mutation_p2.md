# P2 突變測試（T-10：新增變異 ≥ 25，殺死率 100%，存活者須證明等價）

產生：`scripts/v3/run_mutants.py`（每個變異＝在 `ruler_v3` 的私有複本改一處文字，repo 不動；測試＝`ruler_v3/tests_v3` 去掉慢的 V3-D2 25 條掃描與 25 條整圈與雜訊 fuzz）。基準（未突變）通過。

結果：44 個變異；43 個被殺；存活 ['M40']。

| id | 檔案 | 改動 | 結果 |
|---|---|---|---|
| M01 | ruler_v3/vehicle.py | `Ns = m * (((g * T3[T_CMU]) * T3[T_CPHI])` → `Ns = m * ((g * T3[T_CPHI])` | KILLED |
| M02 | ruler_v3/vehicle.py | `Ns = m * (((g * T3[T_CMU]) * T3[T_CPHI])` → `Ns = m * ((g * T3[T_CMU])` | KILLED |
| M03 | ruler_v3/vehicle.py | `((vx * vx + vy * vy) * T3[T_KN]))\n    else:` → `((vx * vx) * T3[T_KN]))\n    else:` | KILLED |
| M04 | ruler_v3/vehicle.py | `T3[T_CPHI]) + ((vx * vx + vy * vy) * T3[T_KN]))` → `T3[T_CPHI]) - ((vx * vx + vy * vy) * T3[T_KN]))` | KILLED |
| M05 | ruler_v3/vehicle.py | `gx = -P[P_G] * smu ` → `gx = P[P_G] * smu ` | KILLED |
| M06 | ruler_v3/vehicle.py | `gy = P[P_G] * cmu * sphi ` → `gy = -P[P_G] * cmu * sphi ` | KILLED |
| M07 | ruler_v3/vehicle.py | `gy = P[P_G] * cmu * sphi ` → `gy = P[P_G] * sphi ` | KILLED |
| M08 | ruler_v3/vehicle.py | `tx = gx * cpr + gy * spr` → `tx = gx * cpr - gy * spr` | KILLED |
| M09 | ruler_v3/vehicle.py | `ty = -gx * spr + gy * cpr` → `ty = gx * spr + gy * cpr` | KILLED |
| M10 | ruler_v3/vehicle.py | `psirel = psi - T3[T_TH] ` → `psirel = psi + T3[T_TH] ` | KILLED |
| M11 | ruler_v3/vehicle.py | `vt = vx * cpr - vy * spr ` → `vt = vx * cpr + vy * spr ` | KILLED |
| M12 | ruler_v3/vehicle.py | `vl = vx * spr + vy * cpr` → `vl = vx * spr - vy * cpr` | KILLED |
| M13 | ruler_v3/vehicle.py | `exh0 = cmu * cth` → `exh0 = cth` | KILLED |
| M14 | ruler_v3/vehicle.py | `eyh0 = smu * sphi * cth - cphi * sth` → `eyh0 = smu * sphi * cth + cphi * sth` | KILLED |
| M15 | ruler_v3/vehicle.py | `eyh1 = smu * sphi * sth + cphi * cth` → `eyh1 = smu * sphi * sth - cphi * cth` | KILLED |
| M16 | ruler_v3/vehicle.py | `ldot = vt / (1.0 - T3[T_N] * oz)` → `ldot = vt / (1.0 + T3[T_N] * oz)` | KILLED |
| M17 | ruler_v3/vehicle.py | `sdot = ldot * cmu ` → `sdot = ldot / cmu ` | KILLED |
| M18 | ruler_v3/vehicle.py | `thd = T3[T_KH] * sdot ` → `thd = T3[T_KH] * ldot ` | KILLED |
| M19 | ruler_v3/vehicle.py | `corr = sdot * (T3[T_KH] - oz / cmu)` → `corr = sdot * (T3[T_KH] - oz)` | KILLED |
| M20 | ruler_v3/vehicle.py | `if smu != 0.0 or sphi != 0.0:` → `if smu != 0.0:` | KILLED |
| M21 | ruler_v3/vehicle.py | `f = (sw - i * ds) / ds` → `f = 0.0` | KILLED |
| M22 | ruler_v3/vehicle.py | `RS[0] = s0 + cc * (a1[8] + 2.0 * a2[8] + 2.0 * a3[8] + a4[8]` → `RS[0] = s0` | KILLED |
| M23 | ruler_v3/vehicle.py | `road_at(E, ds, N, L, s0 + h2 * a1[8], T3)` → `road_at(E, ds, N, L, s0, T3)` | KILLED |
| M24 | ruler_v3/vehicle.py | `RS[1] = n0 + cc * (a1[9] + 2.0 * a2[9] + 2.0 * a3[9] + a4[9]` → `RS[1] = n0` | KILLED |
| M25 | ruler_v3/vehicle.py | `Fzr = Ns * lf / L +` → `Fzr = m * g * lf / L +` | KILLED |
| M26 | ruler_v3/vehicle.py | `ndot = vl ` → `ndot = vt ` | KILLED |
| M27 | ruler_v3/road.py | `kg = kappa_h * (cmu * cmu)` → `kg = kappa_h * cmu` | KILLED |
| M28 | ruler_v3/road.py | `Oz = kg * cphi - kappa_v * sphi` → `Oz = kg * cphi + kappa_v * sphi` | KILLED |
| M29 | ruler_v3/road.py | `kn = kappa_v * cphi + kg * sphi` → `kn = kappa_v * cphi - kg * sphi` | KILLED |
| M30 | ruler_v3/road.py | `Ox = None if dphi_ds is None else dphi_ds * cmu - kg * np.ta` → `Ox = None if dphi_ds is None else dphi_ds - kg * np.tan(mu)` | KILLED |
| M31 | ruler_v3/params.py | `v[P_GRAV] = 1.0 if p[\"gravity\"] else 0.0` → `v[P_GRAV] = 1.0` | KILLED |
| M32 | ruler_v3/sim.py | `phi = e[\"phi\"] if p[\"bank\"] else zeros` → `phi = e[\"phi\"]` | KILLED |
| M33 | ruler_v3/sim.py | `kv = e[\"kappa_v\"] if p[\"normal_curv\"] else zeros` → `kv = e[\"kappa_v\"]` | KILLED |
| M34 | ruler_v3/sim.py | `mu = e[\"mu\"] if p[\"gravity\"] else zeros` → `mu = e[\"mu\"]` | KILLED |
| M35 | ruler_v3/sim.py | `<= 0.0:\n                S[S_AIR] += 1.0` → `< -1e30:\n                S[S_AIR] += 1.0` | KILLED |
| M36 | ruler_v3/sim.py | `S[S_AIR] += 1.0` → `S[S_AIR] += 0.0` | KILLED |
| M37 | ruler_v3/vehicle.py | `        if P[P_GRAV] != 0.0:\n            gx` → `        if True:\n            gx` | KILLED |
| M39 | ruler_v3/vehicle.py | `            if tx != 0.0:\n                vxd = vxd + tx` → `            vxd = vxd + tx` | KILLED |
| M40 | ruler_v3/vehicle.py | `            if ty != 0.0:\n                vyd = vyd + ty` → `            vyd = vyd + ty` | SURVIVED |
| M41 | ruler_v3/vehicle.py | `        if corr != 0.0:\n            psid = r + corr` → `        psid = r + corr` | KILLED |
| M42 | ruler_v3/sim.py | `if self.P[prm.P_USE3D] != 0.0:\n            if getattr(track` → `if False:\n            if getattr(track, 'elev', None) is No` | KILLED |
| M43 | ruler_v3/track.py | `if a.shape != (N,):` → `if False:` | KILLED |
| M44 | ruler_v3/track.py | `if not np.isfinite(a.astype(np.float64)).all():` → `if False:` | KILLED |
| M38 | ruler_v3/vehicle.py | `    if P[P_USE3D] != 0.0:\n        Ns = m` → `    if False:\n        Ns = m` | KILLED |

**M40（vy_dot 的 `if ty != 0.0` 守衛改成無條件相加）是等價變異，不是漏洞：** `vyd = SFY/m − vx·r`。`sumFyb` 從 +0.0 起算，`0.0 + (−0.0) = +0.0`，所以 `SFY` 不可能是 −0.0；`SFY/m` 要是 −0.0 只能靠負數下溢，輪胎力在 `lim ≤ 1e-9` 時是精確的 +0.0；`lim > 1e-9` 時的非零力要小到除以 m 下溢，需要滑移角小於最小非正規數，做不到（論證，非窮舉證明；fuzz 見下）；`vx·r = −0.0` 時 `(+0.0) − (−0.0) = +0.0`。故 `vyd` 在 v2 算術下不會是 −0.0，額外加上 ±0.0 不改變位元組。佐證：`test_V3_D1_vyd_cannot_be_negative_zero`（5000 組極端質量／摩擦／狀態的 fuzz，v2 的 vyd 從未為 −0.0）。對照：vx_dot 的守衛可以到 −0.0（`SFX/m` 對負的微小阻力下溢），M39 被 `test_V3_D1_vxd_negative_zero_guard` 殺死。