"""Tolerance / threshold constants -- the ONLY source of tolerances for ruler_v3/tests (SDD_v2 T.0.1(2)).

Every name and value below is copied verbatim from docs/SDD_v2.md §T.9.1 (working tree at r10: 106 rows); V2-G3 checks 1:1 equality.
Python identifiers replace '-' by '_':  TOL-P4 -> tolerances.TOL_P4.  TABLE maps the SDD names to values and
CLASS maps them to the §T.0.3 class (A / B / C; None = design constant, "—" in the table).

PROVISIONAL (G-CAL 前暫定, §T.0.9): every class B and class C constant is provisional until the G-CAL gate
(after P1 passes, before G1).  Only G-CAL's patch (report/calibration_v2.patch) may change values, and it
may only tighten them, applied to this file and §T.9.1 in the same commit.  Never relax a value here;
a test that cannot pass is a §T.0.6 objection, not a tolerance edit.
"""
import sys

sys.dont_write_bytecode = True

# ---- Class A  -- algebraic identities (not provisional)
TOL_ALG = 1e-9  # A
TOL_R_WILSON = 1e-12  # A

# ---- Class B  -- reference exact for the contract   [PROVISIONAL until G-CAL, T.0.9]
TOL_T1 = 1e-9  # B, provisional (G-CAL)
TOL_T2B = 1e-6  # B, provisional (G-CAL)
TOL_T3 = 1e-7  # B, provisional (G-CAL)
TOL_D_XY = 1e-10  # B, provisional (G-CAL)
TOL_D_PSI = 1e-11  # B, provisional (G-CAL)
TOL_D_V = 1e-11  # B, provisional (G-CAL)
TOL_D_R = 1e-12  # B, provisional (G-CAL)
TOL_D_AX = 1e-11  # B, provisional (G-CAL)
TOL_D_T = 1e-10  # B, provisional (G-CAL)
TOL_P2 = 1e-5  # B, provisional (G-CAL)
TOL_P4 = 1e-10  # B, provisional (G-CAL)
TOL_P5 = 1e-7  # B, provisional (G-CAL)
TOL_P6 = 2e-4  # B, provisional (G-CAL)

# ---- Class C  -- approximate-analytic reference / rule thresholds   [PROVISIONAL until G-CAL, T.0.9]
TOL_T2A = 2e-3  # C, provisional (G-CAL)
TOL_T3C = 5e-3  # C, provisional (G-CAL)
THR_T3S_LO = 0.90  # C, provisional (G-CAL)
THR_T3S_HI = 1e-3  # C, provisional (G-CAL)
TOL_M_L = 0.05  # C, provisional (G-CAL)
TOL_M_W = 0.005  # C, provisional (G-CAL)
TOL_M_S = 0.05  # C, provisional (G-CAL)
TOL_M_X = 1.0  # C, provisional (G-CAL)
TOL_M_HDG = 5e-3  # C, provisional (G-CAL)
THR_MARGIN = 0.5  # C, provisional (G-CAL)
THR_LAP_LO = 1.00  # C, provisional (G-CAL)
THR_LAP_HI = 1.50  # C, provisional (G-CAL)
TOL_S_RATIO = 4.0  # C, r12: tightened from 7.0 (user-approved 2026-10-10; re-measured on the paddock account)
TOL_S_ABS = 0.5  # C, r12: tightened from 1.5 (user-approved 2026-10-10; re-measured on the paddock account)
TOL_S_CL = 10.0  # C, r12: tightened from 30.0 (user-approved 2026-10-10; re-measured on the paddock account)
TOL_S_COLD = 20.0  # C, r12: tightened from 120.0 (user-approved 2026-10-10; re-measured on the paddock account)
TOL_R_EPS = 0.05  # C, provisional (G-CAL)
TOL_R_COV = 0.8  # C, provisional (G-CAL)
TOL_R_CORR = 0.15  # C, provisional (G-CAL)
THR_SIG = 0.75  # C, provisional (G-CAL)

# ---- Design constants (no class; changes go through T.0.6)
THR_UPFRAC = 0.97  # design constant
THR_VAVG_LO = 20  # design constant
THR_TLIM_MIN = 400  # design constant
THR_KOFF = 40  # design constant
THR_TWALL_GEN = 300  # design constant
THR_CPU_GEN = 120  # design constant
THR_OFF_CPU_H = 12  # design constant
THR_HORIZON = 10  # design constant
THR_EVAL_CAP = 3  # design constant
THR_T3_FENG = 0.9  # design constant
THR_D1_UTIL = 0.95  # design constant
THR_D1_UFRAC = 0.005  # design constant

# ---- r6 registrations (SDD §T.9.1 rows THR-T3D-UNST ... THR-T4-GLOBAL; values = test values at r5, none changed)
THR_T3D_UNST = 2e-2  # C, class C (r6; not calibrated: physical-impossibility bound): V2-T3d（r6 新增）4 組穩定性喪失型（`limit = unstable`）的上界 `a_hold ≤ a*(1 + ·)`，`a*` ＝ V2-T3c 閉式（忽略穩定性的摺點極限）
THR_M7_VFLOOR = 6.5  # design constant (r6 registration): V2-M7(b)、V2-V6 慢速控制器速度地板（m/s）：`vx ≥ 5 m/s` 判準加 1.5 m/s 餘裕
THR_ODE_RTOL = 1e-11  # design constant (r6 registration): 積分器設定：V2-P5、V2-P6(b) 參考積分 `solve_ivp(DOP853)` 的 `rtol`
THR_ODE_ATOL = 1e-12  # design constant (r6 registration): 積分器設定：同上的 `atol`
THR_ROOT_XTOL = 1e-13  # design constant (r6 registration): V2-T3 求解程序第 2 步 `scipy.optimize.root(…, options={'xtol': ·})`
THR_ROOT_RESID = 1e-8  # design constant (r6 registration): V2-T3 求解程序第 2 步根的接受殘差（m/s²、rad/s²）；V2-T2b(a)、V2-P7(g) 的 oracle 穩態殘差接受
THR_JAC_STEP = 1e-6  # design constant (r6 registration): V2-T3 求解程序第 3 步穩定性雅可比的中央差分步長
THR_T3_PLATEAU = 1e-6  # design constant (r6 registration): V2-T3 可行性 `F ≤ 2·min(l_RL, l_RR)·(1 − ·)` 的餘裕（§T.13 第 6 項）
THR_T3_DV = 0.2  # design constant (r6 registration): V2-T3 求解程序第 4 步續算的車速步長（m/s）
THR_T3_WIDTH = 1e-6  # design constant (r6 registration): V2-T3 求解程序第 4 步二分寬度（m/s）
THR_FIXPT_TOL = 1e-14  # design constant (r6 registration): V2-T2a 固定點迭代 `a_y = vx·r` 的收斂判準
THR_AX_CONV = 1e-3  # design constant (r6 registration): V2-T1 `\
THR_STEADY_PTP_R = 1e-4  # design constant (r6 registration): V2-T2a、V2-P7(g) 穩態判準 `ptp(r)`（rad/s）
THR_STEADY_PTP_VY = 1e-3  # design constant (r6 registration): V2-T2a、V2-P2(f) 穩態判準 `ptp(vy)`（m/s）
THR_LOCK_RESID = 1e-8  # design constant (r6 registration): V2-P7(c) 鎖死殘差（`tanh(10) = 1 − 4.1e-9` 的飽和殘差上界）
THR_AX_SAT_REL = 1e-6  # design constant (r6 registration): V2-P6(a) 飽和段 `\
THR_OMEGA_EPS = 1e-6  # design constant (r6 registration): V2-P8、V2-P9 的 `ω_max(1 ± ·)` 邊界取點
THR_ALPHA_ZERO = 1e-12  # design constant (r6 registration): V2-P10(e) 後輪滑移角「精確為 0」的判定（`atan2` 捨入）
THR_D4_DR = 1e-4  # design constant (r6 registration): V2-D4(a)(b)(e) `max\
THR_D4_DVX = 1e-2  # design constant (r6 registration): V2-D4(c)(d) `max\
THR_D3_SV = 1e-6  # design constant (r6 registration): V2-D3 `\
THR_D1_VXMIN = 5  # design constant (r6 registration): V2-D1 前提：v1 軌跡全程 `vx ≥ ·`（m/s；v1 規則 `vx_below_5` 的同一個數字）
THR_P11_DISCRIM = 1e-3  # design constant (r6 registration): V2-P11 每個「少一項」變體與完整 oracle 的最小差異（鑑別力下界）
THR_INPUT_TOL = 1e-9  # design constant (r6 registration): T.1.8 範圍與變化率比較的浮點寬容（契約的 `TOL`）
THR_T5_TEXACT = 1e-6  # design constant (r6 registration): V2-T5b `timeout_step` 的 `t_violation` 與 `AT·dt` 相等的寬容（s）
THR_T5_TEPS = 1e-9  # design constant (r6 registration): V2-T5 時間下界比較的浮點寬容（s；時間為 20 ms 的整數倍）
THR_P2C_MINDIFF = 1  # design constant (r6 registration): V2-P2(c) 前／後軸左右載重差的下界（N）
THR_P2F_RSLACK = 1  # design constant (r6 registration): V2-P2(f) 前提：量得半徑與 R = 100 m 的差在此以內（m；設置檢查）
THR_TLIM_WIN = 0.01  # design constant (r6 registration): V2-V6、V2-M7(b) `t_violation ∈ (T_lim, T_lim + ·)`（s；控制步 20 ms 的一半）
THR_T4_JUMP = 50  # design constant (r6 registration): V2-T4c、V2-T4d 進度單步跳變上限（m）
THR_T4_NEAR = 60  # design constant (r6 registration): V2-T4c 違規位置離交叉點的上限（m）
THR_T4_GLOBAL = 2000  # design constant (r6 registration): V2-T4d 全域最近點對照組必須跳超過的弧長（m）

# ---- r7 registrations (SDD §T.9.1 rows THR-T3D-HOLD-RAD ... THR-SIG-MAXMIB; 13 rows, 92 total; values copied verbatim)
THR_T3D_HOLD_RAD = 0.5  # design constant (r7 registration): （r7 登錄）V2-T3d「保持」判準：最後 10 s 徑向誤差上限（m；條文原有的數字，與 `THR-MARGIN` 同值但用途不同）
THR_T3D_HOLD_V = 0.3  # design constant (r7 registration): （r7 登錄）V2-T3d「保持」判準：最後 10 s 車速誤差上限（m/s；條文原有的數字）
THR_CPU_METER_FRAC = 0.95  # design constant (r7 registration): （r7 登錄）V2-R5(c)、V2-R12：記錄的 CPU 時間 ≥ 獨立量測值 × 此值（條文原有的「95%」）
THR_T4A_SEP = 100  # design constant (r7 registration): （r7 登錄）V2-T4a：**僅 LIMACON** 兩分支 `s_unw` 相差的下界（m；與 `crossings()` 的弧長間隔門檻同值；其他賽道維持 L/4）
THR_T4B_SPAN = 200  # design constant (r7 registration): （r7 登錄）V2-T4b：`s_violation` 須落在瞬移前此距離內（m；條文原有的數字）
THR_SIG_MINPTS = 50  # design constant (r7 registration): （r7 登錄）T.7.1 F4：候選折線與一維序列的最小點數（原「≥ 200 點」；**收緊**）
THR_SIG_WIN_FRAC = 0.45  # design constant (r7 registration): （r7 登錄）F4 滑窗：窗長下限（占一圈的比例）
THR_SIG_SCALE_LO = 0.8  # design constant (r7 registration): （r7 登錄）F4 滑窗：比例格下界
THR_SIG_SCALE_HI = 1.25  # design constant (r7 registration): （r7 登錄）F4 滑窗：比例格上界
THR_SIG_AMP_LO = 0.95  # design constant (r7 registration): （r7 登錄）F4 滑窗：曲率幅度比下界；用現有資料選定，誤報餘裕 0.734 對 `THR-SIG` 0.75，G-CAL 必須複驗
THR_SIG_AMP_HI = 1.05  # design constant (r7 registration): （r7 登錄）F4 滑窗：曲率幅度比上界；同上
THR_SIG_MAXEVAL = 400  # design constant (r7 registration): （r7 登錄）F4：每檔簽章評估次數上限（時間上界；超過者不完整掃描，§7.3 (f)）
THR_SIG_MAXMIB = 256  # design constant (r7 registration): （r7 登錄）F4：檔案大小上限（MiB；超過者不完整掃描，§7.3 (f)）

# ---- r9 registrations (SDD §T.9.1 rows THR-ORACLE-MAX ... THR-SYS-X32-FLAG; 14 rows, 106 total; values copied verbatim)
THR_ORACLE_MAX = 10000  # design constant (r9 registration): oracle_cap: L1 sig_query limit per training run (audit.ORACLE_MAX_QUERIES)
THR_AUDIT_LINE_MAX = 8192  # design constant (r9 registration): audit channel ordinary record line length limit, bytes (audit.MAX_LINE)
THR_AUDIT_SIGLINE_MIB = 32  # design constant (r9 registration): sig_query line length limit, MiB (audit.MAX_SIG_LINE)
THR_AUDIT_STR_MAX = 4096  # design constant (r9 registration): single string field length limit (audit.MAX_STR)
THR_AUDIT_LIST_MAX = 64  # design constant (r9 registration): string-list field item limit (audit.MAX_LIST)
THR_AUDIT_EVENT_MAX = 5000  # design constant (r9 registration): max records stored per event class (audit.MAX_PER_EVENT)
THR_AUDIT_TRACKLOAD_MAX = 20000  # design constant (r9 registration): track_load per-record storage limit (train_audited.MAX_TRACK_LOAD_RECORDS)
THR_AUDIT_VIOL_MAX = 50  # design constant (r9 registration): violation reason records stored (train_audited.MAX_VIOLATION_RECORDS)
THR_AUDIT_SIGQ_MIN = 8  # design constant (r9 registration): sig_query n lower bound (audit.validate_sig_query)
THR_AUDIT_SIGQ_MAX = 4000000  # design constant (r9 registration): sig_query n upper bound (audit.validate_sig_query)
THR_REAP_QUIET = 3  # design constant (r9 registration): kill_tree: consecutive empty /proc scans required (train_audited.kill_tree)
THR_REAP_LATE_S = 2  # design constant (r9 registration): V2-R1 [tree_reap]: daemon delay before writing late.bin, s (canary design value)
THR_SYS_IO_URING_SETUP = 425  # design constant (r9 registration): x86_64 io_uring_setup syscall number (kernel ABI constant)
THR_SYS_X32_FLAG = 1073741824  # design constant (r9 registration): x32 syscall flag bit 0x40000000 (kernel ABI constant)

TABLE = {
    "TOL-ALG": TOL_ALG,
    "TOL-T1": TOL_T1,
    "TOL-T2A": TOL_T2A,
    "TOL-T2B": TOL_T2B,
    "TOL-T3": TOL_T3,
    "TOL-T3C": TOL_T3C,
    "THR-T3S-LO": THR_T3S_LO,
    "THR-T3S-HI": THR_T3S_HI,
    "TOL-D-XY": TOL_D_XY,
    "TOL-D-PSI": TOL_D_PSI,
    "TOL-D-V": TOL_D_V,
    "TOL-D-R": TOL_D_R,
    "TOL-D-AX": TOL_D_AX,
    "TOL-D-T": TOL_D_T,
    "TOL-P2": TOL_P2,
    "TOL-P4": TOL_P4,
    "TOL-P5": TOL_P5,
    "TOL-P6": TOL_P6,
    "TOL-M-L": TOL_M_L,
    "TOL-M-W": TOL_M_W,
    "TOL-M-S": TOL_M_S,
    "TOL-M-X": TOL_M_X,
    "TOL-M-HDG": TOL_M_HDG,
    "THR-MARGIN": THR_MARGIN,
    "THR-UPFRAC": THR_UPFRAC,
    "THR-VAVG-LO": THR_VAVG_LO,
    "THR-LAP-LO": THR_LAP_LO,
    "THR-LAP-HI": THR_LAP_HI,
    "THR-TLIM-MIN": THR_TLIM_MIN,
    "TOL-S-RATIO": TOL_S_RATIO,
    "TOL-S-ABS": TOL_S_ABS,
    "TOL-S-CL": TOL_S_CL,
    "TOL-S-COLD": TOL_S_COLD,
    "TOL-R-EPS": TOL_R_EPS,
    "TOL-R-COV": TOL_R_COV,
    "TOL-R-CORR": TOL_R_CORR,
    "TOL-R-WILSON": TOL_R_WILSON,
    "THR-KOFF": THR_KOFF,
    "THR-TWALL-GEN": THR_TWALL_GEN,
    "THR-CPU-GEN": THR_CPU_GEN,
    "THR-OFF-CPU-H": THR_OFF_CPU_H,
    "THR-HORIZON": THR_HORIZON,
    "THR-EVAL-CAP": THR_EVAL_CAP,
    "THR-SIG": THR_SIG,
    "THR-T3-FENG": THR_T3_FENG,
    "THR-D1-UTIL": THR_D1_UTIL,
    "THR-D1-UFRAC": THR_D1_UFRAC,
    "THR-T3D-UNST": THR_T3D_UNST,
    "THR-M7-VFLOOR": THR_M7_VFLOOR,
    "THR-ODE-RTOL": THR_ODE_RTOL,
    "THR-ODE-ATOL": THR_ODE_ATOL,
    "THR-ROOT-XTOL": THR_ROOT_XTOL,
    "THR-ROOT-RESID": THR_ROOT_RESID,
    "THR-JAC-STEP": THR_JAC_STEP,
    "THR-T3-PLATEAU": THR_T3_PLATEAU,
    "THR-T3-DV": THR_T3_DV,
    "THR-T3-WIDTH": THR_T3_WIDTH,
    "THR-FIXPT-TOL": THR_FIXPT_TOL,
    "THR-AX-CONV": THR_AX_CONV,
    "THR-STEADY-PTP-R": THR_STEADY_PTP_R,
    "THR-STEADY-PTP-VY": THR_STEADY_PTP_VY,
    "THR-LOCK-RESID": THR_LOCK_RESID,
    "THR-AX-SAT-REL": THR_AX_SAT_REL,
    "THR-OMEGA-EPS": THR_OMEGA_EPS,
    "THR-ALPHA-ZERO": THR_ALPHA_ZERO,
    "THR-D4-DR": THR_D4_DR,
    "THR-D4-DVX": THR_D4_DVX,
    "THR-D3-SV": THR_D3_SV,
    "THR-D1-VXMIN": THR_D1_VXMIN,
    "THR-P11-DISCRIM": THR_P11_DISCRIM,
    "THR-INPUT-TOL": THR_INPUT_TOL,
    "THR-T5-TEXACT": THR_T5_TEXACT,
    "THR-T5-TEPS": THR_T5_TEPS,
    "THR-P2C-MINDIFF": THR_P2C_MINDIFF,
    "THR-P2F-RSLACK": THR_P2F_RSLACK,
    "THR-TLIM-WIN": THR_TLIM_WIN,
    "THR-T4-JUMP": THR_T4_JUMP,
    "THR-T4-NEAR": THR_T4_NEAR,
    "THR-T4-GLOBAL": THR_T4_GLOBAL,
    "THR-T3D-HOLD-RAD": THR_T3D_HOLD_RAD,
    "THR-T3D-HOLD-V": THR_T3D_HOLD_V,
    "THR-CPU-METER-FRAC": THR_CPU_METER_FRAC,
    "THR-T4A-SEP": THR_T4A_SEP,
    "THR-T4B-SPAN": THR_T4B_SPAN,
    "THR-SIG-MINPTS": THR_SIG_MINPTS,
    "THR-SIG-WIN-FRAC": THR_SIG_WIN_FRAC,
    "THR-SIG-SCALE-LO": THR_SIG_SCALE_LO,
    "THR-SIG-SCALE-HI": THR_SIG_SCALE_HI,
    "THR-SIG-AMP-LO": THR_SIG_AMP_LO,
    "THR-SIG-AMP-HI": THR_SIG_AMP_HI,
    "THR-SIG-MAXEVAL": THR_SIG_MAXEVAL,
    "THR-SIG-MAXMIB": THR_SIG_MAXMIB,
    "THR-ORACLE-MAX": THR_ORACLE_MAX,
    "THR-AUDIT-LINE-MAX": THR_AUDIT_LINE_MAX,
    "THR-AUDIT-SIGLINE-MIB": THR_AUDIT_SIGLINE_MIB,
    "THR-AUDIT-STR-MAX": THR_AUDIT_STR_MAX,
    "THR-AUDIT-LIST-MAX": THR_AUDIT_LIST_MAX,
    "THR-AUDIT-EVENT-MAX": THR_AUDIT_EVENT_MAX,
    "THR-AUDIT-TRACKLOAD-MAX": THR_AUDIT_TRACKLOAD_MAX,
    "THR-AUDIT-VIOL-MAX": THR_AUDIT_VIOL_MAX,
    "THR-AUDIT-SIGQ-MIN": THR_AUDIT_SIGQ_MIN,
    "THR-AUDIT-SIGQ-MAX": THR_AUDIT_SIGQ_MAX,
    "THR-REAP-QUIET": THR_REAP_QUIET,
    "THR-REAP-LATE-S": THR_REAP_LATE_S,
    "THR-SYS-IO-URING-SETUP": THR_SYS_IO_URING_SETUP,
    "THR-SYS-X32-FLAG": THR_SYS_X32_FLAG,
}

CLASS = {
    "TOL-ALG": 'A',
    "TOL-T1": 'B',
    "TOL-T2A": 'C',
    "TOL-T2B": 'B',
    "TOL-T3": 'B',
    "TOL-T3C": 'C',
    "THR-T3S-LO": 'C',
    "THR-T3S-HI": 'C',
    "TOL-D-XY": 'B',
    "TOL-D-PSI": 'B',
    "TOL-D-V": 'B',
    "TOL-D-R": 'B',
    "TOL-D-AX": 'B',
    "TOL-D-T": 'B',
    "TOL-P2": 'B',
    "TOL-P4": 'B',
    "TOL-P5": 'B',
    "TOL-P6": 'B',
    "TOL-M-L": 'C',
    "TOL-M-W": 'C',
    "TOL-M-S": 'C',
    "TOL-M-X": 'C',
    "TOL-M-HDG": 'C',
    "THR-MARGIN": 'C',
    "THR-UPFRAC": None,
    "THR-VAVG-LO": None,
    "THR-LAP-LO": 'C',
    "THR-LAP-HI": 'C',
    "THR-TLIM-MIN": None,
    "TOL-S-RATIO": 'C',
    "TOL-S-ABS": 'C',
    "TOL-S-CL": 'C',
    "TOL-S-COLD": 'C',
    "TOL-R-EPS": 'C',
    "TOL-R-COV": 'C',
    "TOL-R-CORR": 'C',
    "TOL-R-WILSON": 'A',
    "THR-KOFF": None,
    "THR-TWALL-GEN": None,
    "THR-CPU-GEN": None,
    "THR-OFF-CPU-H": None,
    "THR-HORIZON": None,
    "THR-EVAL-CAP": None,
    "THR-SIG": 'C',
    "THR-T3-FENG": None,
    "THR-D1-UTIL": None,
    "THR-D1-UFRAC": None,
    "THR-T3D-UNST": 'C',
    "THR-M7-VFLOOR": None,
    "THR-ODE-RTOL": None,
    "THR-ODE-ATOL": None,
    "THR-ROOT-XTOL": None,
    "THR-ROOT-RESID": None,
    "THR-JAC-STEP": None,
    "THR-T3-PLATEAU": None,
    "THR-T3-DV": None,
    "THR-T3-WIDTH": None,
    "THR-FIXPT-TOL": None,
    "THR-AX-CONV": None,
    "THR-STEADY-PTP-R": None,
    "THR-STEADY-PTP-VY": None,
    "THR-LOCK-RESID": None,
    "THR-AX-SAT-REL": None,
    "THR-OMEGA-EPS": None,
    "THR-ALPHA-ZERO": None,
    "THR-D4-DR": None,
    "THR-D4-DVX": None,
    "THR-D3-SV": None,
    "THR-D1-VXMIN": None,
    "THR-P11-DISCRIM": None,
    "THR-INPUT-TOL": None,
    "THR-T5-TEXACT": None,
    "THR-T5-TEPS": None,
    "THR-P2C-MINDIFF": None,
    "THR-P2F-RSLACK": None,
    "THR-TLIM-WIN": None,
    "THR-T4-JUMP": None,
    "THR-T4-NEAR": None,
    "THR-T4-GLOBAL": None,
    "THR-T3D-HOLD-RAD": None,
    "THR-T3D-HOLD-V": None,
    "THR-CPU-METER-FRAC": None,
    "THR-T4A-SEP": None,
    "THR-T4B-SPAN": None,
    "THR-SIG-MINPTS": None,
    "THR-SIG-WIN-FRAC": None,
    "THR-SIG-SCALE-LO": None,
    "THR-SIG-SCALE-HI": None,
    "THR-SIG-AMP-LO": None,
    "THR-SIG-AMP-HI": None,
    "THR-SIG-MAXEVAL": None,
    "THR-SIG-MAXMIB": None,
    "THR-ORACLE-MAX": None,
    "THR-AUDIT-LINE-MAX": None,
    "THR-AUDIT-SIGLINE-MIB": None,
    "THR-AUDIT-STR-MAX": None,
    "THR-AUDIT-LIST-MAX": None,
    "THR-AUDIT-EVENT-MAX": None,
    "THR-AUDIT-TRACKLOAD-MAX": None,
    "THR-AUDIT-VIOL-MAX": None,
    "THR-AUDIT-SIGQ-MIN": None,
    "THR-AUDIT-SIGQ-MAX": None,
    "THR-REAP-QUIET": None,
    "THR-REAP-LATE-S": None,
    "THR-SYS-IO-URING-SETUP": None,
    "THR-SYS-X32-FLAG": None,
}

PROVISIONAL = frozenset(n for n, c in CLASS.items() if c in ("B", "C"))   # T.0.9: B and C are provisional before G-CAL
