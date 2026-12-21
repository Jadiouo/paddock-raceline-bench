# 變異測試報告（尺 v2.1 候選；**提案，待作者核可**）

## 候選上的完整重跑

- **凍結雜湊 h_f1 = `8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`**（`python -I -B ruler_v2/entry.py integrity --candidate`；尚未凍結，沒有新的 `RULER_V2.sha256`）。
- 候選雜湊：`8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440`
- 執行時 HEAD：`3982a5bf（tag ruler-v2.1-frozen；未凍結匯出副本，雜湊範圍內位元組與凍結樹相同）`（branch `ruler-v2.1`）。工作樹為未凍結副本（不含 `.git` 與 v2 的 `RULER_V2.sha256`），每個變異體各複製一份、套 patch、跑列名殺手 ID 的格（`-x`，遇敗即停）；判定 killed ＝ 殺手格在變異樹失敗、且同一格在未變異副本通過（`confirm`）。
- 執行帳號 <user>（h_f1 上；3 並行；本機當時負載很高）；V2-R10／R13／R12／R8 的 confirm 在並行時失敗，序列重跑後全部通過。

### 結果

- **變異總數 135（MU01–MU135），殺死 135，倖存 0，invalid 0。**
- 變體（MU*b／alt，不計入總數）：MU45b failed, MU46b failed, MU47b failed, MU48_alt failed, MU49b failed, MU53b failed, MU56b failed, MU68b failed, MU69b failed, MU77b failed, MU81b failed, MU83b failed, MU86b failed, MU91b failed。
- patch 說明：MU93–MU115 為 v2.1 新增；MU61、MU71、MU81、MU85 的 patch 因 v2.1 改動上下文而重寫（語意不變，見 docs/SDD_v2_1_changes.md §4）；其餘沿用 v2。

### 每個 MU 的結果

| MU | 列名殺手 | 實際失敗的格 | 結果 | 耗時 s |
|---|---|---|---|---|
| MU01 | V2-P2(c), V2-P11, V2-T2b(a) | V2-P11（P11_derivative_oracle_comparison） | killed | 5.4 |
| MU02 | V2-T2b(a)(b), V2-P2(a), V2-P11 | V2-P11（P11_derivative_oracle_comparison） | killed | 5.3 |
| MU03 | V2-P2(a)(d), V2-P11 | V2-P11（P11_derivative_oracle_comparison） | killed | 5.3 |
| MU04 | V2-P2(b), V2-P11 | V2-P11（P11_derivative_oracle_comparison） | killed | 3.8 |
| MU05 | V2-P2(a)(b) | V2-P2（P2_a_formula_matches_oracle） | killed | 1.6 |
| MU06 | V2-P2(a), V2-T2b, V2-T3, V2-D4(a) | V2-T2b（T2b_a_oracle_steady_state） | killed | 1.9 |
| MU07 | V2-P2(f), V2-T2b | V2-T2b（T2b_a_oracle_steady_state） | killed | 1.8 |
| MU08 | V2-P1 | V2-P1（P1_vertical_load_conservation） | killed | 1.7 |
| MU09 | V2-P5, V2-P6, V2-D1 | V2-P5（P5_acceleration_times） | killed | 3.2 |
| MU10 | V2-P1, V2-P11 | V2-P1（P1_vertical_load_conservation） | killed | 1.7 |
| MU11 | V2-P1, V2-P11 | V2-P1（P1_vertical_load_conservation） | killed | 1.7 |
| MU12 | V2-P10(a)(d), V2-D1 | V2-D1（D1_a_random_legal_controls_S_A_prime） | killed | 2.5 |
| MU13 | V2-P10(a), V2-T3 | V2-P10（P10_a_per_wheel_mu） | killed | 1.4 |
| MU14 | V2-P10(b), V2-T3 | V2-P10（P10_b_friction_ellipse） | killed | 1.3 |
| MU15 | V2-P10(e), V2-P11 | V2-P11（P11_derivative_oracle_comparison） | killed | 3.7 |
| MU16 | V2-P10(e), V2-P11 | V2-P11（P11_derivative_oracle_comparison） | killed | 3.7 |
| MU17 | V2-P11, V2-D1 | V2-D1（D1_a_random_legal_controls_S_A_prime） | killed | 2.5 |
| MU18 | V2-P11, V2-P12(c), V2-P7(d) | V2-P12（P12_force_moment_balance） | killed | 1.5 |
| MU19 | V2-P11, V2-P12(c) | V2-P12（P12_force_moment_balance） | killed | 1.5 |
| MU20 | V2-P11, V2-P10(e) | V2-P11（P11_derivative_oracle_comparison） | killed | 3.7 |
| MU21 | V2-P4, V2-P5 | V2-P5（P5_acceleration_times） | killed | 3.2 |
| MU22 | V2-P4 | V2-P4（P4_shift_interruption[1-2]） | killed | 0.6 |
| MU23 | V2-P4, V2-P5 | V2-P5（P5_acceleration_times） | killed | 3.5 |
| MU24 | V2-P9, V2-T1, V2-P5 | V2-P5（P5_acceleration_times） | killed | 3.1 |
| MU25 | V2-T1b, V2-P9 | V2-P9（P9_torque_curve_gearing_efficiency） | killed | 1.4 |
| MU26 | V2-P9(iii), V2-P5 | V2-P5（P5_acceleration_times） | killed | 3.3 |
| MU27 | V2-P9, V2-P5 | V2-P5（P5_acceleration_times） | killed | 3.3 |
| MU28 | V2-P7(b)(g), V2-P11 | V2-P11（P11_derivative_oracle_comparison） | killed | 3.7 |
| MU29 | V2-P7(b) | V2-P7（P7_b_bias_formula） | killed | 1.5 |
| MU30 | V2-P7(e) | V2-P7（P7_e_gating） | killed | 1.5 |
| MU31 | V2-P7(c) | V2-P7（P7_b_bias_formula） | killed | 1.5 |
| MU32 | V2-P7(b)(d) | V2-P7（P7_b_bias_formula） | killed | 1.5 |
| MU33 | V2-P7(a) | V2-P7（P7_a_open_differential） | killed | 1.5 |
| MU34 | V2-P6, V2-D1 | V2-D1（D1_a_random_legal_controls_S_A_prime） | killed | 2.6 |
| MU35 | V2-P6, V2-D1 | V2-D1（D1_a_random_legal_controls_S_A_prime） | killed | 2.6 |
| MU36 | V2-P8, V2-T5 | V2-P8（P8_gear_command_legality） | killed | 0.7 |
| MU37 | V2-P8, V2-T5 | V2-P8（P8_gear_command_legality） | killed | 0.7 |
| MU38 | V2-P8, V2-T5 | V2-P8（P8_gear_command_legality） | killed | 0.7 |
| MU39 | V2-P8, V2-T5 | V2-P8（P8_gear_command_legality） | killed | 0.7 |
| MU40 | V2-T1b, V2-T5 | V2-T1b（T1b_fuel_cut_speed_band） | killed | 2.0 |
| MU41 | V2-D1, V2-P5, V2-P4 | V2-P5（P5_acceleration_times） | killed | 4.4 |
| MU42 | V2-D1 | V2-D1（D1_a_random_legal_controls_S_A_prime） | killed | 2.5 |
| MU43 | V2-T4a, V2-M5 | V2-T4a（T4a_windowed_projection_no_branch_jump[suzuka]） | killed | 1.6 |
| MU44 | V2-M7 | V2-M7（M7_time_limit_formula_for_all_tracks） | killed | 0.6 |
| MU45 | V2-R1, V2-R2 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[api_guard]） | killed | 1.9 |
| MU46 | V2-R2 | V2-R2（R2_canary_methods_status_codes_and_board_disclosure） | killed | 491.1 |
| MU47 | V2-R7(e) | V2-R7（R7_offmodel_suite_definition_and_sampling） | killed | 0.9 |
| MU48 | V2-R8(b), V2-S1(d), V2-R8 | V2-R8（R8_offmodel_seeds_are_secret_fresh_and_reproducible） | killed | 46.1 |
| MU49 | V2-R7(d) | V2-R7（R7_offmodel_suite_definition_and_sampling） | killed | 0.9 |
| MU50 | V2-R9 | V2-R9（R9_robustness_aggregation_wilson_and_pareto） | killed | 0.4 |
| MU51 | V2-P7(f) | V2-P7（P7_a_open_differential） | killed | 1.5 |
| MU52 | V2-P7(a)(f) | V2-P7（P7_a_open_differential） | killed | 1.5 |
| MU53 | V2-R1(c), V2-R2 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[api_guard]） | killed | 5.6 |
| MU54 | V2-R1(f) | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[api_guard]） | killed | 1.6 |
| MU55 | V2-R1(d) | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[api_guard]） | killed | 9.7 |
| MU56 | V2-R10(d) | V2-R10（R10_eval_counter_hash_chain_waivers_anchor_and_method_hash） | killed | 0.5 |
| MU57 | V2-P14(a), V2-P5 | V2-P5（P5_acceleration_times） | killed | 3.2 |
| MU58 | V2-M11 | V2-M11（M11_detection_matches_the_pinned_region_table） | killed | 0.6 |
| MU59 | V2-P7(b), V2-P7(f) | V2-P7（P7_b_bias_formula） | killed | 2.0 |
| MU60 | V2-R10(b)(c) | V2-R10（R10_eval_counter_hash_chain_waivers_anchor_and_method_hash） | killed | 1.4 |
| MU61 | V2-R10(h) | V2-R10（R10_eval_counter_hash_chain_waivers_anchor_and_method_hash） | killed | 1.3 |
| MU62 | V2-R10(g) | V2-R10（R10_eval_counter_hash_chain_waivers_anchor_and_method_hash） | killed | 1.4 |
| MU63 | V2-R11(c) | V2-R11（R11_public_fresh_labels_and_information_columns） | killed | 1.3 |
| MU64 | V2-R13(c) | V2-R13（R13_pooled_robustness_counts） | killed | 0.8 |
| MU65 | V2-R12(a) | V2-R12（R12_compute_rules_practice_scaling_per_run_cap_and_budget） | killed | 482.5 |
| MU66 | V2-R12(c) | V2-R12（R12_compute_rules_practice_scaling_per_run_cap_and_budget） | killed | 708.8 |
| MU67 | V2-R15(a), V2-R15 | V2-R15（R15_self_reported_numbers_do_not_count） | killed | 0.4 |
| MU68 | V2-R14(a)(b) | V2-R14（R14_two_boards_side_by_side_never_combined） | killed | 0.5 |
| MU69 | V2-R16(a)(c) | V2-R16（R16_val_used_seed_ranges_and_verifier_items） | killed | 2.1 |
| MU70 | V2-T3e | V2-T3e（T3e_impl_fold_vs_closed_form[R60-lo]） | killed | 2.6 |
| MU71 | V2-S4 | V2-S4（S4_controller_isolation[seccomp_scoring]） | killed | 309.0 |
| MU72 | V2-R1 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[seccomp_train]） | killed | 14.7 |
| MU73 | V2-S4, V2-R1 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[seccomp_train]） | killed | 16.2 |
| MU74 | V2-S4, V2-R1 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[seccomp_train]） | killed | 16.2 |
| MU75 | V2-S4 | V2-S4（S4_controller_isolation[seccomp_scoring]） | killed | 234.6 |
| MU76 | V2-S4, V2-R1 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[seccomp_train]） | killed | 14.0 |
| MU77 | V2-R1 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[tree_reap]） | killed | 89.0 |
| MU78 | V2-R1 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[tree_reap]） | killed | 42.4 |
| MU79 | V2-S4 | V2-S4（S4_controller_isolation[residue]） | killed | 72.4 |
| MU80 | V2-R2 | V2-R2（R2_audit_hardening_schema_error_index_hash_oracle[audit_schema]） | killed | 1.7 |
| MU81 | V2-R2 | V2-R2（R2_audit_hardening_schema_error_index_hash_oracle[audit_error]） | killed | 7.0 |
| MU82 | V2-R2 | V2-R2（R2_audit_hardening_schema_error_index_hash_oracle[audit_error]） | killed | 7.7 |
| MU83 | V2-R2 | V2-R2（R2_audit_hardening_schema_error_index_hash_oracle[audit_error]） | killed | 7.6 |
| MU84 | V2-R2 | V2-R2（R2_audit_hardening_schema_error_index_hash_oracle[method_hash]） | killed | 8.0 |
| MU85 | V2-R2 | V2-R2（R2_audit_hardening_schema_error_index_hash_oracle[method_hash]） | killed | 8.2 |
| MU86 | V2-R2 | V2-R2（R2_audit_hardening_schema_error_index_hash_oracle[oracle_cap]） | killed | 58.0 |
| MU87 | V2-R2 | V2-R2（R2_audit_hardening_schema_error_index_hash_oracle[oracle_cap]） | killed | 65.5 |
| MU88 | V2-R1 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[train_write]） | killed | 46.5 |
| MU89 | V2-R1 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[train_write]） | killed | 47.0 |
| MU90 | V2-R1 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[no_geometry]） | killed | 50.4 |
| MU91 | V2-R1 | V2-R1（R1_api_guard_phase_seal_open_hash_and_hook_integrity[no_geometry]） | killed | 49.9 |
| MU92 | V2-T1b | V2-T1b（T1b_simulator_fuel_cut_not_rejected[simulator_cutoff]） | killed | 2.6 |
| MU93 | V2-N1 | V2-N1（N1_snapshot_ignore_split[limits_split]） | killed | 0.7 |
| MU94 | V2-N1 | V2-N1（N1_snapshot_ignore_split[ignore_for]） | killed | 0.8 |
| MU95 | V2-N2 | V2-N2（N2_scoring_lock[mode_0666_under_umask]） | killed | 0.8 |
| MU96 | V2-N2 | V2-N2（N2_scoring_lock[mode_0666_under_umask]） | killed | 0.8 |
| MU97 | V2-N2 | V2-N2（N2_scoring_lock[stale_inode_requeue]） | killed | 1.5 |
| MU98 | V2-N2 | V2-N2（N2_scoring_lock[read_only_fallback]） | killed | 0.8 |
| MU99 | V2-N3 | V2-N3（N3_ruler_readme_present） | killed | 0.7 |
| MU100 | V2-N4 | V2-N4（N4_audit_stream_sequence_and_end[clean_stream]） | killed | 3.7 |
| MU101 | V2-N4 | V2-N4（N4_audit_stream_sequence_and_end[silence_then_restore]） | killed | 5.4 |
| MU102 | V2-N4 | V2-N4（N4_audit_stream_sequence_and_end[forged_end_wrong_n]） | killed | 8.2 |
| MU103 | V2-N4 | V2-N4（N4_audit_stream_sequence_and_end[dup2_silence]） | killed | 4.6 |
| MU104 | V2-N5 | V2-N5（N5_scoring_read_ban[read_ban_enforced]） | killed | 0.8 |
| MU105 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.8 |
| MU106 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.9 |
| MU107 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.8 |
| MU108 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.8 |
| MU109 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.7 |
| MU110 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.8 |
| MU111 | V2-N6 | V2-N6（N6_outside_plugins_refused[env_pytest_plugins]） | killed | 1.0 |
| MU112 | V2-N6 | V2-N6（N6_outside_plugins_refused[env_pytest_addopts]） | killed | 1.1 |
| MU113 | V2-N7 | V2-N7（N7_evallog_tail_anchor[forged_tail_line]） | killed | 0.7 |
| MU114 | V2-N7 | V2-N7（N7_evallog_tail_anchor[anchor_written_inside_lock]） | killed | 0.8 |
| MU115 | V2-N8 | V2-N8（N8_f4_zlib_container[zlib_stream_of_npy]） | killed | 0.8 |
| MU116 | V2-N10 | V2-N10（N10_gpu_device_nodes_training_allowlist[device_list]） | killed | 0.7 |
| MU117 | V2-N10 | V2-N10（N10_gpu_device_nodes_training_allowlist[device_list]） | killed | 0.8 |
| MU118 | V2-N9 | V2-N9（N9_failed_training_and_relative_paths[failed_training_is_not_clean]） | killed | 1.7 |
| MU119 | V2-N9 | V2-N9（N9_failed_training_and_relative_paths[relative_methods_dir]） | killed | 5.4 |
| MU120 | V2-N10 | V2-N10（N10_gpu_device_nodes_training_allowlist[apply_training_wires_gpu]） | killed | 0.8 |
| MU121 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.7 |
| MU122 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.7 |
| MU123 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.7 |
| MU124 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.7 |
| MU125 | V2-N5 | V2-N5（N5_scoring_read_ban[forbidden_list]） | killed | 0.8 |
| MU126 | V2-N5 | V2-N5（N5_scoring_read_ban[unlistable_ancestor_does_not_abort]） | killed | 1.1 |
| MU127 | V2-N4 | V2-N4（N4_audit_stream_sequence_and_end[fork_child_registered]） | killed | 9.1 |
| MU128 | V2-N4 | V2-N4（N4_audit_stream_sequence_and_end[unregistered_pid]） | killed | 10.5 |
| MU129 | V2-N7 | V2-N7（N7_evallog_tail_anchor[anchor_rewrite_vs_git]） | killed | 0.7 |
| MU130 | V2-N7 | V2-N7（N7_evallog_tail_anchor[reanchor_tool]） | killed | 0.7 |
| MU131 | V2-N10 | V2-N10（N10_gpu_device_nodes_training_allowlist[apply_default_asks_for_devices]） | killed | 0.9 |
| MU132 | V2-N10 | V2-N10（N10_gpu_device_nodes_training_allowlist[device_list]） | killed | 0.8 |
| MU133 | V2-N10 | V2-N10（N10_gpu_device_nodes_training_allowlist[summary_records_gpu_devices]） | killed | 3.8 |
| MU134 | V2-N6 | V2-N6（N6_outside_plugins_refused[other_config_file]） | killed | 1.3 |
| MU135 | V2-N6 | V2-N6（N6_outside_plugins_refused[override_ini]） | killed | 1.7 |
