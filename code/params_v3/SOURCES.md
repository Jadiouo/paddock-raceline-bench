# params_v3/SOURCES.md — provenance of params_v3/gt3.yaml

Target: representative GT3 race car (typical post-BoP), not a specific model. Researched 2026-10-06 (all access dates 2026-10-06). Spec: docs/SDD_v2.md section 5.
Status values (lint enum, SDD_v2 5.3): SOURCED, DERIVED, ESTIMATE, DERIVED-from-ESTIMATE, INHERITED-V1, INHERITED-V1-RECONFIRMED, DESIGN. A SOURCED row only counts pages actually opened (WebFetch or downloaded PDF read with pdftotext); search-result summaries were never used as SOURCED evidence. Pages were read through WebFetch (which returns a model-written summary of the page: quoted fragments are as returned by it; PDFs were additionally read raw with pdftotext).
Quotes use plain ASCII double quotes; the `|` character is not used inside cells (lint splits on it).

## Parameter table

| param | value | status | url | quote | reasoning |
|---|---|---|---|---|---|
| m | 1430.0 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'm', v1 status: DERIVED-from-ESTIMATE inputs (mean 2025 BoP min weight 1303.3 kg + 85 kg driver + 40 kg fuel ESTIMATE). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| Iz | 1980.0 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'Iz', v1 status: ESTIMATE (rests on UNVERIFIED reference). v1 Audit-table verdict preserved below (section 'v1 Audit'). Flagged weak in v1 (k=0.444*L from a non-GT3 snippet). |
| lf | 1.484 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'lf, lr', v1 status: DERIVED (lf = L - lr, L = 2.65). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| lr | 1.166 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'lf, lr', v1 status: ESTIMATE (0.44*L, judgement call). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| h | 0.42 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'h', v1 status: ESTIMATE (rests on UNVERIFIED snippet reference). v1 Audit-table verdict preserved below (section 'v1 Audit'). Flagged weak in v1. |
| width | 2.05 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'width', v1 status: SOURCED (v1 quote: Ferrari 296 GT3 '2,050 mm (80.7 in)'; v2 re-opened the same page 2026-10-06 and it still reads this way). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| CdA | 1.20 | INHERITED-V1-RECONFIRMED | - | - | v1 params/SOURCES.md row CdA: ESTIMATE, effective value from inverting the sourced 'typically in the 280-290 km/h' top speed. Re-confirmation (SDD_v2 5.2 item 1) with the v2 drivetrain (torque_curve x0.93 BoP, eta 0.90, gears x i_f 3.17, R_w 0.341, omega_max 8000 rpm): power-limited top-gear speed = 282.4 km/h at 7,650 rpm (v1 model: 282.1 km/h), top-gear fuel-cut speed 295.7 km/h, so the power-limited root is below cut-off as V2-G4 item 6 requires and >= 210 km/h. Value unchanged. Not tuned to lap time. Caveat: FIA BoP table also lists 'Power gain after 205 kph' = -3.1 % for the Ferrari row; ignored here exactly as in v1 (applying it would lower the top speed to about 279 km/h). Script: scratchpad p0params/check.py. RED-TEAM DISPOSITION: this re-confirmation uses i_f = 3.17, which was itself back-solved from the same 280-290 km/h band, so it is NOT independent evidence; CdA and i_f are jointly calibrated to that band. The -3.1 % 'power gain after 205 kph' is deliberately NOT modelled because CdA is an effective value calibrated to the observed top speed and already absorbs it (modelling both would double count): quantified, top speed 282.4 -> 279.7 km/h if it were applied. |
| ClA | 2.80 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'ClA', v1 status: ESTIMATE (sim-tool documentation example). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| b_aero | 0.42 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'b_aero', v1 status: ESTIMATE (sim-tool documentation example). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| P_max | 370000.0 | INHERITED-V1 | - | - | Bit-identical to v1. v1 params/SOURCES.md row P_max, v1 status DERIVED-from-ESTIMATE (447 kW x 0.93 P7 x 0.90 eta). Only used by engine_model=const_power (D0). SDD_v2 5.2 item 4 consistency: v2 peak wheel power max(eta*T_e(w)*w) = 374.17 kW, ratio to P_max = 1.0113 (within +/-3 %). Because torque_curve was built with the same 0.93 and 0.90 chain, this agreement is by construction, not independent evidence. Power gain after 205 kph (-3.1 %, FIA BoP row for the Ferrari) is NOT modelled (CdA is effective and already absorbs it, see CdA row). Quantified: peak wheel power 374.2 -> about 362.6 kW (x0.969), ratio to P_max 0.980, still within +/-3 %. Inconsistency acknowledged: the 0.93 (P7) factor is applied while the -3.1 % is ignored. |
| Fd_max | 14000.0 | INHERITED-V1-RECONFIRMED | - | - | v1 params/SOURCES.md row Fd_max: ESTIMATE traction ceiling ~1.0 g*m. Re-confirmation (SDD_v2 5.2 item 3): gear-1 F_eng at omega_idle (4000 rpm, T=595.2 N m) = eta*T*g1*i_f/R_w = 15.71 kN > 14.0 kN, so the command ceiling binds at launch; gear-1 F_eng falls below 14 kN at high rpm (12.8 kN at 8000 rpm), where the engine, not Fd_max, limits. V2-G4 item 4: max omega increment per 20 ms step = (Fd_max/m)*dt*g1*i_f/R_w = 5.74 rad/s < 0.03*omega_max = 25.1 rad/s. Value unchanged. |
| Fb_max | 35000.0 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'Fb_max', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). V2-G4 item 2 check: Fb_max >= mu0_f*m*g = 21,035 N, OK. |
| beta_brake | 0.62 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'beta_brake', v1 status: ESTIMATE (derived ideal-bias band 0.60-0.64). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| mu0_f | 1.50 | INHERITED-V1-RECONFIRMED | - | - | Default per SDD_v2 5.2 item 2: equal to v1 mu0 = 1.50 (v1 params/SOURCES.md row mu0, ESTIMATE; no public GT3 slick data). No v2 source found that separates front and rear peak friction, so no split introduced. Not chosen for lap time or for limit balance (limit balance report is deferred to 5.4B). Note v1's own audit: single mu0 + k_mu<0 gave limit oversteer in the single-track model; v2 adds rho_f and mu0_f/mu0_r as degrees of freedom but P0 does not use them. |
| mu0_r | 1.50 | INHERITED-V1-RECONFIRMED | - | - | Same as mu0_f (v1 mu0 = 1.50, SDD_v2 5.2 item 2 default). |
| k_mu | -0.15 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'k_mu', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). A5 requires k_mu < 0: OK. |
| Fz0 | 7012.0 | INHERITED-V1-RECONFIRMED | - | - | v1 params/SOURCES.md row Fz0: DERIVED, = m*g/2 = 7011.75 N. Meaning kept as per-axle reference load (SDD_v2 T.1.1: per-wheel Fz0_w = Fz0/2). V2-5.4A item 4: m*g/2 = 7011.75, value 7012.0 (v1 rounding, kept bit-identical). |
| B_f | 12.5 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'B_f, C_f, E_f', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). Per-axle MF set (A6: same for both wheels of an axle). |
| C_f | 1.4 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'B_f, C_f, E_f', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). Per-axle MF set (A6: same for both wheels of an axle). |
| E_f | -0.5 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'B_f, C_f, E_f', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). Per-axle MF set (A6: same for both wheels of an axle). |
| B_r | 13.5 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'B_r, C_r, E_r', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). Per-axle MF set (A6: same for both wheels of an axle). |
| C_r | 1.4 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'B_r, C_r, E_r', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). Per-axle MF set (A6: same for both wheels of an axle). |
| E_r | -0.5 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'B_r, C_r, E_r', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). Per-axle MF set (A6: same for both wheels of an axle). |
| delta_max | 0.30 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'delta_max', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| delta_dot_max | 0.80 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'delta_dot_max', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| Fx_dot_max | 150000.0 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'Fx_dot_max', v1 status: ESTIMATE. v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| rho | 1.225 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'rho', v1 status: SOURCED (https://en.wikipedia.org/wiki/Density_of_air). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| g | 9.80665 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'g', v1 status: SOURCED (https://en.wikipedia.org/wiki/Standard_gravity). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| F_roll | 210.0 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'F_roll', v1 status: DERIVED (0.015*m*g). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| v0 | 20.0 | INHERITED-V1 | - | - | Bit-identical to v1 params/gt3.yaml. v1 params/SOURCES.md row 'v0', v1 status: SDD-DEFINED (ruler constant). v1 Audit-table verdict preserved below (section 'v1 Audit'). |
| t_f | 1.726 | SOURCED | https://www.ultimatecarpage.com/spec/8284/Ferrari-296-GT3.html | "1,726 mm (68 in) / 1,710 mm (67.3 in)" (page row for track, front / rear) | Ferrari 296 GT3 (race car, mid-engine, same car as v1 wheelbase 2,660 mm) front track; page opened with WebFetch 2026-10-06, not a snippet. Quantity: nominal track width of the homologated race car (not the road 296 GTB). A single car is used as the representative; other GT3s were not found with track data (BMW M4 GT3 / AMG GT3 searched, only overall width 2,040 / 2,049 mm). A second independent page repeated 1726/1710 (gtplanet 296 GT3 thread via search result summary only). Satisfies V2-G4 t_f != t_r and the 1.6-1.7 m range. Note: the quote merges two table rows (front/rear) of the page into one string; the numbers 1,726 and 1,710 were verified verbatim. |
| t_r | 1.710 | SOURCED | https://www.ultimatecarpage.com/spec/8284/Ferrari-296-GT3.html | "1,726 mm (68 in) / 1,710 mm (67.3 in)" (rear value) | Same row as t_f. Rear track of the Ferrari 296 GT3 race car. Single-car value; see t_f. Quote merges two table rows (see t_f); numbers verified verbatim. |
| h_rf | 0.05 | ESTIMATE | - | - | No public GT3 roll-centre data found (searches 2026-10-06 returned only a road-car example: Ford Focus 95.8 mm front / 170.9 mm rear, not usable). Reasoning: GT3 cars have double-wishbone front and multi-link/double-wishbone rear axles (SDD_v2 5.3 guidance); race cars run low front roll centres (tens of mm) and a higher rear. 0.05 m front is a low-front-RC judgement. Required: h_rf >= 0, h_rf != h_rr, h_phi = h - h_ra = 0.342 m > 0 (checked). No source; sensitivity untested; road-car example values (Ford Focus front 95.8 mm, rear 170.9 mm roll-centre height) are not GT3. |
| h_rr | 0.10 | ESTIMATE | - | - | As h_rf: rear roll centre set higher than front (rear axle carries the larger geometric share), 0.10 m judgement. h_ra = (lr*h_rf + lf*h_rr)/L = 0.078 m, h_phi = 0.342 m > 0. Choice not based on lap time or limit balance. No source; sensitivity untested; road-car example values (Ford Focus front 95.8 mm, rear 170.9 mm roll-centre height) are not GT3. |
| roll_dist_f | 0.55 | ESTIMATE | - | - | No source; pure engineering judgement; sensitivity untested. Reasoning: static front weight fraction 0.44 (v1 lr/L) and the common idea that front LLTD sits a few percent above it; rho_f = 0.55 chosen. Total front LLTD recomputed with SDD_v2 T.1.3: dF_f = m*a_y*(rho_f*h_phi + lr/L*h_rf)/t_f, dF_r = m*a_y*(rho_r*h_phi + lf/L*h_rr)/t_r; front share dF_f/(dF_f+dF_r) = 0.498 (moment-weighted share dF_f*t_f/(m*a_y*h) = 0.500) with h_phi = 0.342 m. (An earlier text formula t_f*(...)/h was wrong and dimensionally inconsistent: it gave 0.863; withdrawn.) Within (0.2,0.8); rho_f +/-0.08 stays in (0.47,0.63). Conceptual context only, NOT support for the number: HP Academy (https://hpacademy.com/courses/suspension-tuning-and-optimization/lateral-load-transfer-basics-why-load-transfer-is-important) says that in practice the ideal LLTD is not generally equal to the static weight distribution; it gives no figure. Not chosen for lap time; limit-balance report is in 5.4B.  |
| lat_transfer | "on" | DESIGN | - | - | Default on (SDD_v2 5.3). 'off' is only for D0 and V2-D4. Written as a quoted string in yaml because unquoted on parses as boolean in YAML 1.1. |
| engine_model | torque_curve | DESIGN | - | - | Default engine model for v2; const_power only via D0 overrides (SDD_v2 T.1.11). |
| torque_curve | 12 nodes [rad/s, N m]: (314.16,483.6) ... (890.12,437.1); see gt3.yaml | DERIVED-from-ESTIMATE | https://www.ultimatecarpage.com/spec/8284/Ferrari-296-GT3.html ; https://api.fia.com/system/files/documents/2025-11-14_fia_bop_gt3_gtwc_v4_0.pdf ; https://api.fia.com/system/files/documents/2026_lmgt3_technical_regulations_2025.10.16_published_2025.10.17_marked_up_version.pdf | "599 bhp / 447 kW @ 7,250 rpm" ; "710 Nm / 524 ft lbs @ 5,500 rpm" (ultimatecarpage 296 GT3) ; BoP row "GT3-056 Ferrari 296 GT3 Base - Jan. 2023 1275 20 1295 P7 -3.1" (FIA BoP v4.0, pdftotext, whitespace collapsed) ; "With 'P0' as the maximum power" / "From 'P1' to 'P20' 'P15' the reduced power in step of 1%" (LMGT3 technical regs) | Quantity: CRANK torque (eta applied separately in F_eng). Anchors (SOURCED, Ferrari 296 GT3 race car, pre-BoP homologation): 710 N m at 5,500 rpm and 447 kW at 7,250 rpm (=> 588.8 N m at 7,250). Post-BoP: v1's chain kept: Ferrari row is P7 = power curve reduced 7 % (step definition quoted from the LMGT3 regs, applied by analogy to GT3 BoP as v1 did), so the whole curve is scaled by 0.93 (assumption: BoP scales torque proportionally at all rpm; the FIA only publishes the P index). Curve SHAPE between and beyond the two anchors (rpm: 3000->520, 4000->640, 4500->690, 5000->710, 5500->710, 6000->690, 6500->650, 7000->603, 7250->588.8, 7500->568, 8000->520, 8500->470 N m, all before x0.93) is an ESTIMATE of a flat-topped turbo V6; peak crank power before BoP is exactly 447.0 kW at 7,250 rpm. Resulting peak wheel power eta*0.93*447 kW = 374.2 kW. Table starts at 3000 rpm (below omega_idle) and ends at 8500 rpm (> omega_max). CONFLICT: Wikipedia (F163 engine) gives '600 PS (441 kW; 592 hp) at 6250 rpm' for the 296 GT3 engine, i.e. a different peak-power rpm; ultimatecarpage (and Ferrari's press figures via search summaries) say 7,250; the 7,250 figure is kept for consistency with v1. Derivation script: scratchpad p0params/derive.py. RED-TEAM DISPOSITION: values kept. (a) The P-step definition (1 % per step) comes from the LMGT3 technical regulations, whose text is garbled in the PDF (it reads "From 'P1' to 'P20' 'P15' the reduced power in step of 1%"); it is applied to GT3 by analogy. (b) The BoP table used is the single-event '2025 FIA GT World Cup' (Macau) version, not a typical season value. (c) P0 = 447 kW (pre-BoP, 599 bhp) is itself unverified, so the 0.93 factor is not supported by any GT3 document. (d) Peak-power rpm conflict (Wikipedia 441 kW @ 6250 rpm vs ultimatecarpage 447 kW @ 7250 rpm): ultimatecarpage is specific to the 296 GT3 so the curve is kept and the conflict disclosed; the curve is NOT tuned. (e) Sensitivity: the top-gear power-limited root sits at about 7650 rpm, above the 7250 rpm peak, so top speed depends on the ESTIMATED curve shape above 7250 rpm. |
| omega_idle | 418.879 | ESTIMATE | - | - | 4000 rpm * 2*pi/60 = 418.879 rad/s. Launch/clutch-slip rpm of a turbo GT3 car: no public number found; 4000 rpm sits at the start of the torque plateau (T=595 N m after BoP) so the model launches with usable torque. Must be < omega_max (837.758) and within the table (first node 314.16): OK. No source; sensitivity untested; no GT3 value exists in what was found. |
| omega_max | 837.758 | SOURCED | https://en.wikipedia.org/wiki/Ferrari_F163_engine | "8,000 RPM (F163 CE & CG)" | Max engine speed of the 296 GT3 engine (F163 CE) from the Wikipedia engine table, page opened with WebFetch 2026-10-06. 8000 rpm * 2*pi/60 = 837.758 rad/s. Secondary source (Wikipedia, no primary Ferrari citation seen); quantity = maximum engine speed, which is taken as the fuel-cut/limiter. Actual race limiter setting under BoP may be lower; not found. <= table end (890.12): OK. |
| gears | [3.154, 2.294, 1.850, 1.522, 1.273, 1.097] | SOURCED | https://19january2021snapshot.epa.gov/sites/static/files/2017-03/documents/911_gt3_r_specs.pdf | "1st gear 13/41 3.154 / 2nd gear 17/39 2.294 / 3rd gear 20/37 1.850 / 4th gear 23/35 1.522 / 5th gear 22/28 1.273 / 6th gear 31/34 1.097" (Porsche 911 GT3 R specification PDF, pdftotext, whitespace collapsed) | Quantity: gearbox-only ratios (1st..6th) of the Porsche 6-speed sequential dog gearbox, 911 GT3 R (the 4.0 L, 353 kW / 480 PS NA car in that PDF; document does not state the model generation, template dated 2010). MIXING WARNING: the values are from a Porsche, while torque_curve is from a Ferrari. Ferrari 296 GT3 ratios are not public (page says only 'XTrac 6 speed Sequential'). The Porsche PDF's own drop gear 1.280 and CW&P 2.889 are NOT used here (see i_f). Ratio set is used as a representative spread (step 3.154/2.294 = 1.375 down to 1.273/1.097 = 1.160). Strictly decreasing, N = 6 >= 5. |
| i_f | 3.17 | ESTIMATE | https://www.xtrac.com/product/p529p-r-transverse-gt-gearbox/ | "Straight cut gear ground final drive 14:50, 14:48, 15:47, 16:45, 16:42, 17:41, and 18:39 are available as standard" (Xtrac P529 page) | Quantity: single combined final-drive ratio after the gearbox. ESTIMATE: back-solved from the fuel-cut/top-speed target, not from a source: i_f = omega_max*R_w/(g6*v_cut) with v_cut ~ 82 m/s (295 km/h) = 837.758*0.341/(1.097*82) ~ 3.17, giving 6th-gear cut-off 295.7 km/h and power-limited top speed 282.4 km/h (V2-G4 item 6 needs the root below cut-off). The Xtrac standard list (P529, a GT3-class transverse box; that the Ferrari uses a P529 is NOT established) gives 14:50 = 3.571 down to 18:39 = 2.167; 3.17 is NOT in that list, the closest entry is 15:47 = 3.133. The Porsche PDF's own overall fixed ratio (1.280*2.889 = 3.698) would give a 6th-gear cut-off of only about 253 km/h with R_w = 0.341 and 8000 rpm, so it was not used. A gearing choice anchored on the 280-290 km/h top-speed band (the same band CdA was calibrated to; CdA and i_f are jointly calibrated, see CdA row), not on lap time. No duplicate counting: g_k excludes i_f. |
| R_w | 0.341 | DERIVED-from-ESTIMATE | https://gspeed.com/products/michelin-pilot-sport-gt-slick-31-71-s9m | "353mm measured section width and 27.8 inch overall diameter" (Michelin Pilot Sport Cup GT slick 31/71-18 product page; rear-size reference "30/68 - 18 / 31/71 - 18" from the ultimatecarpage 296 GT3 page) | Quantity: effective rolling radius of the REAR (driven) tyre. Rear tyre size 31/71-18 (ultimatecarpage 296 GT3: front 30/68-18, rear 31/71-18). Overall unloaded diameter 27.8 in = 706.1 mm -> unloaded radius 0.3531 m. Effective rolling radius = 0.965 * unloaded radius (the 0.965 factor = deflection under GT3 axle load plus downforce is an ESTIMATE; typical radial rolling-radius ratio 0.95-0.98, no citation) = 0.3406, rounded 0.341. This is a Michelin slick of that size, not necessarily the 296 GT3's actual homologated tyre (GT3 uses Pirelli or Michelin by series); size equality is the only link. It is an effective rolling radius, not outer diameter or static loaded radius. |
| eta | 0.90 | ESTIMATE | - | - | Kept from v1 (v1 params/SOURCES.md row P_max: 0.90 drivetrain efficiency ESTIMATE for a sequential dog box + diff) per SDD_v2 5.3, so v2 and v1 power scales agree. |
| t_shift | 0.050 | ESTIMATE | http://www.geartronics.co.uk/news10.htm | "shift times in the order of 40-50ms" (Geartronics news, March 2010, Elite IL200 sequential gearbox with paddleshift in the Clubmans Series) | Quantity: gear-selection duration of a sequential dog gearbox with paddle shift and ignition cut, from a Clubmans car, NOT a GT3. No GT3 shift-time figure found (search summaries gave '50-60 ms or less' for clutchless shifts and 'up to 100 ms for the whole process incl. blip' but their pages were 404/403 and are not relied on). 0.050 s = integer multiple of 1 ms and >= 40 ms (V2-G4), at the upper end of the 40-50 ms figure to allow for GT3 torque ramp-back. Interpreted as the torque-interruption time. |
| gear0 | 2 | DESIGN | - | - | At v0 = 20 m/s: omega_e(gear 2) = g2*i_f*v0/R_w = 426.5 rad/s (4,073 rpm), inside [omega_idle 418.9, omega_max 837.8) and not fuel-cut (gear 1 would be 5,600 rpm, also legal). Chosen as the gear whose rpm is close to the torque plateau without requiring an immediate upshift; not tuned on lap time. |
| F_pre | 300.0 | ESTIMATE | - | - | SDD_v2 4.2.6/5.3: the self-defined LSD has no public physical counterpart. Reasoning: a small preload so the diff has visible lock even at zero drive force (lambda = 300 N means a 2*lambda = 600 N left-right force difference at the wheels = about 200 N m of axle torque difference at R_w = 0.341 m; plausible order for a GT3 clutch-pack preload; no source). > 0 required. Not tuned for lap time. No source; sensitivity untested. Kept at 300 N by disposition. |
| k_pwr | 0.155 | DERIVED-from-ESTIMATE | https://19january2021snapshot.epa.gov/sites/static/files/2017-03/documents/911_gt3_r_specs.pdf | "Mechanical locking value 37% drive/52% overrun" (Porsche 911 GT3 R specification PDF) | Derived so that the TOTAL lock including F_pre equals the Porsche 911 GT3 R 'locking value 37 % drive' (read as torque difference / input torque; definition not verified), avoiding double counting of the preload which the 37 % already contains. Model total lock = 2*lambda/F_r = 2*(k_pwr*F_r + F_pre)/F_r (tanh saturated, lambda < F_r/2). Representative drive force F_r = 10 kN (about 0.7 g of whole-car weight as drive force, a typical corner-exit point; a judgement, ESTIMATE). Solve 2*(k_pwr*10000 + 300)/10000 = 0.37 -> k_pwr*10000 + 300 = 1850 -> k_pwr = 0.155 (arithmetic checked). Consequence: total lock is 0.37 at 10 kN, 0.61 at 2 kN and 0.34 at 20 kN. Inputs F_pre (ESTIMATE), 10 kN point (ESTIMATE) and the 37 % definition make this DERIVED-from-ESTIMATE; value is from a Porsche, not the representative car. The previous value 0.185 gave total lock 0.43 at 10 kN and 0.67 at 2 kN (double counting) and was withdrawn. > 0 required. Not tuned for lap time. |
| v_eps | 0.5 | ESTIMATE | - | - | SDD_v2 5.3 guidance: same order as r*t_r (r ~ 0.3 rad/s * 1.71 m = 0.51 m/s) -> 0.5 m/s. > 0 required. No physical source. |
| flat | off | DESIGN | - | - | SDD v3 4.2(3): z=0, phi=0, dyn_body=off, width_source=tumftm; must reproduce ruler_v2 bit for bit (V3-D2). |
| force_3d | off | DESIGN | - | - | Test flag (SDD v3 3.4a item 6): run the full 3D code path with mu=phi=kappa_n=0 (V3-D1). |
| gravity | on | DESIGN | - | - | Gravity components and cos(mu)cos(phi) in N_s; switch for V3-D3. |
| normal_curv | on | DESIGN | - | - | v^2 kappa_n term in N_s; switch for V3-D3. |
| bank | on | DESIGN | - | - | Banking phi; switch for V3-D3. |
| dyn_body | on | DESIGN | - | - | User decision D4 (2026-10-20): body roll dynamics in the main version; implemented in P4, ignored before. |
| gravity_roll | on | DESIGN | - | - | h_phi N_s phi_b term of SDD v3 3.5 (P4); off for V3-D5a. |
| roll_gradient_deg_per_g | 1.2 | ESTIMATE | - | - | Textbook order of magnitude [Milliken RCVD], range 0.8-1.8; NOT GT3-specific; not to be calibrated on lap times (SDD v3 3.6). |
| roll_damping_ratio | 0.7 | ESTIMATE | - | - | Common race-car suspension order of magnitude [RCVD], range 0.5-1.0; not GT3-specific. |
| roll_gyration_radius_m | 0.5913 | ESTIMATE | - | - | I_xs = m r^2 = 500 kg m^2 for m = 1430 (UNVERIFIED), range r 0.40-0.65 m. |
| aero_pitch_sens | 0.0 | DESIGN | - | - | Interface placeholder, off (SDD v3 3.7). |
| width_source | tumftm | DESIGN | - | - | tumftm | override (P3); default = v2 widths. |
| elev_variant | own | DESIGN | - | - | own = the track's own elevation.npz profile; common = only the GLO-30 smoothed grade mu_common (D3 auxiliary report: all 4 test tracks on equal footing). |

## Notes on what each source measures (pitfall check, SDD_v2 5.3)

- Road vs race: every new number comes from race cars (Ferrari 296 GT3 race car for tracks, power, torque, rev limit; Porsche 911 GT3 R race car for gearbox ratios and locking value; Michelin slick for tyre size). No road-car number (296 GTB, 992 GT3 RS) is used. The Wikipedia F163 table lists road variants (8,500 / 9,000 rpm); only the F163 CE (GT3) row was used.
- Mixed cars (flagged, not hidden): torque_curve (Ferrari) + gears and k_pwr (Porsche 911 GT3 R) + R_w (Michelin slick size) + t_shift (Clubmans car) + i_f (Xtrac GT3-class final-drive range). The representative car is a composite by design (SDD_v2 section 5 intro); mixing is listed here and in the reasoning of each row.
- Crank vs wheel: torque_curve is crank torque; eta (0.90) converts to wheel force in F_eng; P_max (v1) is wheel power.
- BoP before vs after: 447 kW / 710 N m are pre-BoP homologation figures; the 0.93 factor is the Ferrari "P7" step from the FIA BoP table (assumes uniform scaling; absolute post-BoP kW is not published). The BoP table "power gain after 205 kph" (-3.1 % for the Ferrari) is ignored, as in v1.
- Dry vs running weight: not touched in v2 (m inherited from v1: car + 85 kg driver + 40 kg fuel).
- Conflicts seen (kept, not tuned; see torque_curve row): peak-power rpm of the 296 GT3 engine, 7,250 rpm (ultimatecarpage) vs 6,250 rpm / 441 kW (Wikipedia F163 article); kept 7,250 for v1 consistency.

## Planned v1-value concerns (for human decision; values NOT changed, SDD_v2 13.4 D9)

- m, Iz, h, lr: v1 already marks them as weak (see v1 Audit). No new evidence found in this pass that contradicts them; none changed.
- Track 1.726 / 1.710 m and v1 width 2.05 m are mutually consistent (track + tyre width 0.31 m = about 2.04 m).
- Possible v1 inconsistency: v1 ClA/CdA ratio gives L/D = 2.33 while the sim-tool example gives 3.73 (already in v1 audit). Not touched.

## P0 算術檢查

```
== 1. V2-G4 preconditions (T.1.12, default params) ==
[PASS] G4.1a   k_mu < 0: -0.15  (< 0)
[PASS] G4.1b   t_f != t_r: 1.726 vs 1.71  (differ)
[PASS] G4.1b2  t_f,t_r > 0 (lat_transfer on): lat_transfer=on  (> 0)
[PASS] G4.1c   0.2 < rho_f < 0.8: 0.55  ((0.2, 0.8))
[PASS] G4.1d   h_phi = h - h_ra > 0: h_ra=0.07800 h_phi=0.34200  (> 0)
[PASS] G4.1e   h_rf,h_rr >= 0 and h_rf != h_rr: 0.05, 0.1  (>= 0, differ)
[PASS] G4.2a   N >= 5: 6  (>= 5)
[PASS] G4.2b   gears strictly decreasing, > 0: [3.154, 2.294, 1.85, 1.522, 1.273, 1.097]  (g1>...>gN>0)
[PASS] G4.2c   t_shift*1000 integer and >= 40: 50  (int, >= 40)
[PASS] G4.2d   omega_idle < omega_max <= table end: 418.879 < 837.758 <= 890.12  (strict, <=)
[PASS] G4.2d2  torque nodes strictly increasing, cover [omega_idle, omega_max]: [314.16, 890.12]  (tab0 <= idle)
[PASS] G4.2e   F_pre>0, k_pwr>0, v_eps>0: 300.0, 0.155, 0.5  (> 0)
[PASS] G4.2f   Fb_max >= mu0_f*m*g: 35000.0 vs 21035.3  (>=)
[PASS] G4.3    top-gear power-limited top speed >= 210 km/h: 282.42 km/h at 7640 rpm  (>= 210.00 km/h)
[PASS] G4.6    top speed root < fuel-cut speed of top gear: 282.42 < 295.74 km/h  (<)
[PASS] G4.4    UP_FRAC: max d(omega) per 20 ms step (gear 1) < (1-0.97)*omega_max: 5.7410 rad/s  (< 25.1327)
[PASS] G4.5a   min axle load over a_x in [-14,+10], vx in {0,80} (a_y does not change axle load): 3903.9 N  (> 0)
[PASS] G4.5b   inner-wheel lift exists within |a_y|<=3g AND non-lift samples exist: lift onset front a_y=1.807 g, rear a_y=2.281 g (a_x=0, vx=0)  (onset < 3 g, a_y=0 not lifted)
== 2. Perturbation ranges stay physical (4.6.3) ==
[PASS] P2.a    0 < rho_f +- 0.08 < 1: [0.470, 0.630]  ((0, 1))
[PASS] P2.a2   rho_f +- 0.08 stays in (0.2, 0.8) (5.3 table, O7): [0.470, 0.630]  ((0.2, 0.8))
[PASS] P2.b    0 <= b_aero +- 0.05 <= 1: [0.370, 0.470]  ([0, 1])
== 3. Gear ratios and drivetrain ==
[PASS] G.1     total ratio = g_k*i_f computed once; gears are gearbox-only (g1<6) and i_f is a final drive (1.5..6): g1=3.154, i_f=3.17, total=[9.998, 7.272, 5.865, 4.825, 4.035, 3.477]  (no double / missing count (heuristic))
[PASS] G.2     fuel-cut speed omega_max*R_w/(g_k*i_f) increasing in k: [102.9, 141.4, 175.4, 213.2, 254.9, 295.7]  (increasing (km/h))
[INFO] G.3     top speed vs v1 SOURCES plausibility (280-290 km/h typical; human check): 282.4 km/h  (informational)
== 4. Reference loads and power ==
[PASS] A.4a    Fz0 = m*g/2 (v1 rounding to integer allowed, |diff| <= 0.5 N): Fz0=7012.0 m*g/2=7011.7547 diff=+0.2453  (<= 0.5 N)
[PASS] A.4b    max_w eta*T_e(w)*w / P_max within +-3% (advisory target, 5.2): 374.17 kW at 7250 rpm, ratio=1.0113  (|ratio-1| <= 0.03)
[PASS] A.4c    gear-1 F_eng at launch (omega_idle) > Fd_max: 15706.2 N vs 14000.0 N  (>)
[INFO] A.4d    gear-1 F_eng at omega_max (rev limit), for reference: 12761.4 N  (-)
== 5. Start state ==
[PASS] S.5a    gear0 integer in [1, N]: 2  ([1, 6])
[PASS] S.5b    omega_e(v0, gear0) in [omega_idle, omega_max): 426.51 rad/s (4073 rpm)  ([418.879, 837.758))
[PASS] S.5c    launch: first control step can raise Fx from 0 by Fx_dot_max*dt (<= Fd_max) and F_eng(v0,gear0) > 0, v0 >= 5: d(Fx)/step=3000 N, ramp to Fd_max in 5 steps, F_eng=11554 N, v0=20.0  (legal start)
== X. Extra (not listed in 5.4A): A-class inheritance, 5.2 ==
[PASS] X.1     A/B-class values bit-identical to v1 params/gt3.yaml (mu0 -> mu0_f, mu0_r): all equal  (equal)
PARAMS-ARITH OK
```

## v2 Audit (核對結果)

Transcribed by the research agent from the commander's red-team dispositions. A key marked 'OK (no finding)' means the dispositions reported no objection; it is not an additional independent check.

| key | red-team verdict | evidence | disposition |
|---|---|---|---|
| t_f | OK (quote merged) | Numbers 1,726 / 1,710 verbatim on the ultimatecarpage page; quote string merges the front and rear table rows. | Keep SOURCED; merge noted in row. |
| t_r | OK (quote merged) | Same as t_f. | Keep; noted. |
| h_rf | UNSUPPORTED | No source; sensitivity untested; road-car example (front 95.8 mm / rear 170.9 mm) is not GT3. | Keep value, ESTIMATE; wording added. |
| h_rr | UNSUPPORTED | Same as h_rf. | Keep value, ESTIMATE; wording added. |
| roll_dist_f | UNSUPPORTED / MISLABELED | HP Academy quote supports no number; formula text t_f*(...)/h gave 0.863 and was dimensionally wrong; correct T.1.3 front share = 0.498. | ESTIMATE, formula fixed, HPA quote kept as conceptual context only; value kept. |
| lat_transfer | OK (no finding) | DESIGN default; quoted string avoids YAML boolean. | None. |
| engine_model | OK (no finding) | DESIGN default. | None. |
| torque_curve | UNSUPPORTED (0.93 factor) | P-step 1 % definition is from LMGT3 regs with garbled text; BoP table is the single-event 2025 FIA GT World Cup (Macau) version; P0 = 447 kW unverified; peak-power rpm conflict (441 kW @6250 vs 447 kW @7250); top-gear root at ~7650 rpm above the 7250 peak. | Values kept, all caveats written into the row; curve NOT tuned. |
| omega_idle | UNSUPPORTED | No source; sensitivity untested. | Keep value, ESTIMATE; wording added. |
| omega_max | OK (no finding) | Wikipedia F163 CE row '8,000 RPM'; secondary source, disclosed. | None. |
| gears | OK (no finding) | Porsche PDF values read raw with pdftotext; cross-car mixing disclosed. | None. |
| i_f | QUOTE NOT FOUND / MISLABELED | Original quote was a paraphrase; verbatim Xtrac text is '...14:50, 14:48, 15:47, 16:45, 16:42, 17:41, and 18:39 are available as standard'; 3.17 is not in the list (closest 15:47 = 3.133); value is back-solved from the top-speed target. | Quote replaced verbatim; status DERIVED-from-ESTIMATE -> ESTIMATE; value kept. |
| R_w | OK (no finding) | gspeed '353mm measured section width and 27.8 inch overall diameter'; 0.965 factor is an ESTIMATE, already labelled DERIVED-from-ESTIMATE. | None. |
| eta | OK (no finding) | Inherited v1 assumption. | None. |
| t_shift | OK (no finding) | Clubmans-car source disclosed; status ESTIMATE. | None. |
| gear0 | OK (no finding) | DESIGN; 4073 rpm at v0. | None. |
| F_pre | UNSUPPORTED | No source; sensitivity untested. | Keep 300 N, ESTIMATE; wording added. |
| k_pwr | MISLABELED (double counting) | Porsche 37 % lock (delta-T/T_in) already includes preload; with k_pwr = 0.185 total lock 2*lambda/F_r = 0.43 at F_r = 10 kN and 0.67 at 2 kN. | Re-derived: 2*(k_pwr*10000 + 300)/10000 = 0.37 -> k_pwr = 0.155; status DERIVED-from-ESTIMATE; yaml updated. |
| v_eps | OK (no finding) | SDD guidance, ESTIMATE. | None. |
| mu0_f | OK (no finding) | INHERITED-V1-RECONFIRMED = v1 mu0 = 1.50. | None. |
| mu0_r | OK (no finding) | Same as mu0_f. | None. |
| v1-inherited keys (29) | OK | Red-team spot check: 29 v1-inherited keys bit-identical to v1 params/gt3.yaml; width, Fz0, CdA, Fd_max, P_max, F_roll, rho, g, v0 additionally checked OK. | None. CdA and P_max rows gained the independence / -3.1 % caveats (dispositions 3 and 7). |

## v1 Audit (carried over from v1 params/SOURCES.md, unchanged; applies to the INHERITED-V1 rows)

## Audit (核對結果)

Adversarial audit, 2026-10-01. Only documentation was changed; no numeric value in gt3.yaml or disturbance.yaml was touched.

| key | auditor verdict | resolution |
|---|---|---|
| CdA | WRONG derivation text (1.19 claimed; at 285 km/h CdA = 1.163; model top speed with 1.20 is 282.1 km/h; also above ARD typical SCx 0.6-0.9) | Text fixed; value kept 1.20; status ESTIMATE (effective CdA absorbing gearing/rev limit/drivetrain loss/BoP) |
| ClA | Mislabelled SOURCED (weak); it is a sim-tool doc example | Relabelled ESTIMATE; L/D inconsistency noted (example 3.73 vs model 2.33) |
| b_aero | Mislabelled SOURCED (weak) | Relabelled ESTIMATE (ARD example, range 0.35-0.45) |
| m | Status overstated as DERIVED | DERIVED-from-ESTIMATE inputs (mean BoP min 1303.3 + 85 kg driver + 40 kg fuel ESTIMATE) |
| P_max | Status overstated; BoP table power-gain-after-205-kph ignored; P-step quote from LMGT3 regs; 0.93*447=416 match coincidental | DERIVED-from-ESTIMATE inputs (0.90 efficiency ESTIMATE); caveats documented; value kept |
| Iz | Rests on UNVERIFIED reference (MDPI 403, snippet only, not GT3, 2023) | ESTIMATE; plausible range 1900-2300 kg m^2; implied k^2 = 1.38 < lf*lr = 1.73; value kept |
| h | Same UNVERIFIED reference | ESTIMATE; plausible 0.35-0.55 m; value kept |
| lr (lf) | Front fraction 0.44 unsupported; Huracan 42/58 is without driver | Marked judgement call; value kept |
| MF (B, C, E) | Wrong BC*mu numbers | Fixed: BC = 17.5 / 18.9; BC*mu0 = 26.25 / 28.35 /rad; peaks at 7.95 / 7.36 deg verified |
| Handling balance | Claim of mild understeer at the limit is wrong | Removed. Linear K_us = 5.6e-5 (understeer in linear range) but REAR saturates first at all speeds (capacity ratio ~0.814 vs lr/lf 0.786): limit oversteer, a_y ~2% below sum-of-axles. Cause: single mu0, k_mu < 0, no lateral load transfer (SDD non-goal). Model-structure limitation, flagged for human review at G1, not tuned |
| Fb_max | Decel quoted ~2.3 g (32.9 kN) wrong | Corrected: 2.63 g incl. drag at 80 m/s, tyre force 31.9 kN; value kept |
| Fd_max | "Binds at launch only" wrong | Corrected: binds up to P_max/Fd_max = 26.4 m/s (95 km/h); launch 1.0 g; power-limited above |
| Lap-time sanity | Crude QSS estimate 126-143 s by line vs reference 120.5 s (+8% bound 130.1 s): borderline slow | No parameter changed (SDD 11: lap time is not a tuning target); to be checked with the real simulator and reported at G1 |
| width | OK (Ferrari "2,050 mm") | None |
| Fz0 | OK (7011.75) | None |
| rho, g | OK | None |
| F_roll | OK (210.4 N) | None |
| beta_brake | OK (ideal ~0.62 at 60 m/s) | None |
| delta_max, delta_dot_max | OK | None |
| Fx_dot_max | OK | None |
| k_mu | Sign correct | None |
| disturbance.yaml | Matches SDD 4.6 exactly | None |
