# P4 突變測試（車體側傾動態；T-10 精神：每個關鍵算式被改掉都必須被抓到）

`scripts/v3/run_mutants.py B01 … B26`。基準通過。**26 個變異全部被殺，無存活**（B02、B03、B18、B19、B24 第一輪存活，原因是測試用的是導出值本身、路面項只測了零坡度、模擬器的狀態延續沒測；補了導出參數對規格公式的獨立比對、斜坡上的路面強迫加縱向項、模擬器逐步延續測試後全被殺；B26 在補上前後軸符號相反的案例後被殺）。

| id | 檔案 | 改動 |
|---|---|---|
| B01 | ruler_v3/params.py | `kphi = m_ * h_phi / Gr + m_ * g_ * h_phi` → `kphi = m_ * h_phi / Gr` |
| B02 | ruler_v3/params.py | `v[P_CPHI] = 2.0 * p[\"roll_damping_ratio\"] * np.sqrt(kphi * ixs)` → `v[P_CPHI] = p[\"roll_damping_ratio\"] * np.sqrt(kphi * ixs)` |
| B03 | ruler_v3/params.py | `ixs = m_ * p[\"roll_gyration_radius_m\"] ** 2` → `ixs = m_ * p[\"roll_gyration_radius_m\"]` |
| B04 | ruler_v3/params.py | `h_phi = h_ - (p[\"lr\"] * p[\"h_rf\"] + p[\"lf\"] * p[\"h_rr\"]) / L_` → `h_phi = h_ + (p[\"lr\"] * p[\"h_rf\"] + p[\"lf\"] * p[\"h_rr\"]) / L_` |
| B05 | ruler_v3/params.py | `Gr = p[\"roll_gradient_deg_per_g\"] * (np.pi / 180.0) / g_` → `Gr = p[\"roll_gradient_deg_per_g\"] * (np.pi / 180.0)` |
| B06 | ruler_v3/vehicle.py | `rhs = P[P_M] * P[P_HPHI] * ay - P[P_KPHI]` → `rhs = P[P_M] * ay - P[P_KPHI]` |
| B07 | ruler_v3/vehicle.py | `- P[P_CPHI] * T3[T_PHIBD] - P[P_IXS] * phr` → `- P[P_CPHI] * T3[T_PHIBD] + P[P_IXS] * phr` |
| B08 | ruler_v3/vehicle.py | `phr = (vx * vx + vy * vy) * T3[T_D2PHI] + ax * T3[T_DPHI]` → `phr = (vx * vx + vy * vy) * T3[T_D2PHI]` |
| B09 | ruler_v3/vehicle.py | `rhs = rhs + P[P_HPHI] * Ns * T3[T_PHIB]` → `rhs = rhs - P[P_HPHI] * Ns * T3[T_PHIB]` |
| B10 | ruler_v3/vehicle.py | `        if P[P_GROLL] != 0.0:\n            rhs` → `        if True:\n            rhs` |
| B11 | ruler_v3/vehicle.py | `Ns = P[P_M] * (((P[P_G] * T3[T_CMU]) * T3[T_CPHI]) + ((vx * vx + vy * ` → `Ns = P[P_M] * P[P_G]\n        phr` |
| B12 | ruler_v3/vehicle.py | `Mel = P[P_KPHI] * T3[T_PHIB] + P[P_CPHI] * T3[T_PHIBD]` → `Mel = P[P_KPHI] * T3[T_PHIB]` |
| B13 | ruler_v3/vehicle.py | `dFf = rho_f * Mel / P[P_TF] +` → `dFf = Mel / P[P_TF] +` |
| B14 | ruler_v3/vehicle.py | `dFr = rho_r * Mel / P[P_TR] + (lf / L) * m * ay * P[P_HRR] / P[P_TR]` → `dFr = rho_r * Mel / P[P_TR] + (lr / L) * m * ay * P[P_HRR] / P[P_TR]` |
| B15 | ruler_v3/vehicle.py | `T3[T_PHIB] = pb0 + h2 * a1[11]` → `T3[T_PHIB] = pb0` |
| B16 | ruler_v3/vehicle.py | `RS[3] = pb0 + cc * (a1[11] + 2.0 * a2[11] + 2.0 * a3[11] + a4[11])` → `RS[3] = pb0` |
| B17 | ruler_v3/vehicle.py | `            RS[4] = pd0 + cc * (a1[12] + 2.0 * a2[12] + 2.0 * a3[12] +` → `            RS[4] = pd0` |
| B18 | ruler_v3/road.py | `d2 = t[\"cmu\"] * t[\"cmu\"] * d2phi_ds2 - t[\"cmu\"] * t[\"smu\"] * d` → `d2 = d2phi_ds2` |
| B19 | ruler_v3/road.py | `d1 = dphi_ds * t[\"cmu\"] ` → `d1 = dphi_ds ` |
| B20 | ruler_v3/params.py | `v[P_DYNBODY] = 1.0 if (p[\"dyn_body\"] and not p[\"flat\"]) else 0.0` → `v[P_DYNBODY] = 1.0 if p[\"dyn_body\"] else 0.0` |
| B21 | ruler_v3/vehicle.py | `        if P[P_DYNBODY] != 0.0:\n            # SDD v3 s3.5: elastic` → `        if True:\n            # SDD v3 s3.5: elastic` |
| B22 | ruler_v3/vehicle.py | `phibdd = rhs / P[P_IXS]` → `phibdd = rhs / P[P_M]` |
| B23 | ruler_v3/vehicle.py | `phibd_ = T3[T_PHIBD]` → `phibd_ = 0.0` |
| B24 | ruler_v3/sim.py | `        S[S_PHIB] = RS[3]\n` → `        S[S_PHIB] = 0.0\n` |
| B25 | ruler_v3/vehicle.py | `        pos_f = dFf >= 0.0\n        pos_r = dFr >= 0.0` → `        pos_f = ay >= 0.0\n        pos_r = pos_f` |
| B26 | ruler_v3/vehicle.py | `        pos_r = dFr >= 0.0` → `        pos_r = dFf >= 0.0` |