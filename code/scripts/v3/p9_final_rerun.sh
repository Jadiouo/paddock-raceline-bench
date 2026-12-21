#!/usr/bin/env bash
# P9 final re-run (freeze checklist (b)4-5), round 5 (red-team fixes M1-M10 of round 2; later rounds below).  The FINAL tree (git archive of FROZEN), as the sandbox account.
# Criteria are pre-registered in report/v3_p9_final_criteria.md (committed together with this script; do not change either after seeing results).
#
# USAGE  (run inside tmux / screen / nohup: closing a terminal sends SIGHUP and the summary is lost; the run takes about 4.2-6.5 hours typical (inference), plus up to 180 min of load waits and up to 30 min of memory wait before every stage; see the criteria file, section 6)
#   1. smoke test (13-22 min; prepares /tmp/v3final and the paddock candidate, builds and CHECKS the private mount namespace, checks bit-identity, runs the two V2-S4 cells and one S4-only mutant
#      INSIDE the namespace, and the <user> path):
#        sudo STAGES=smoke bash <REPO>/worktrees/v3-impl/scripts/v3/p9_final_rerun.sh
#      prints SMOKE: OK or SMOKE: FAIL <reason> (no NOTE: namespace not established / host marker visible / a V2-S4 cell not passing / MU75 not a credible kill = FAIL).  It never prints RESULT: VALID.
#   2. full run.   FIRST run of this HEAD + script (after the smoke test, which prepared the tree):
#        sudo bash <REPO>/worktrees/v3-impl/scripts/v3/p9_final_rerun.sh
#      A NEW COMMIT (new HEAD or new script), or any round that already ran stages (finished or INVALID), needs a NEW round:  FORCE=1 is NOT optional then; the script refuses to start without it
#      (it replays the timeline and refuses before running anything when a finished stage would be run again or the state is from another HEAD/script):
#        sudo FORCE=1 bash <REPO>/worktrees/v3-impl/scripts/v3/p9_final_rerun.sh        # replaces /tmp/v3final.  Write FORCE=1 AFTER sudo: `FORCE=1 sudo ...` is dropped by env_reset.
#      (positional fallback if sudo drops variables:  sudo bash ...p9_final_rerun.sh smoke   |   sudo bash ...p9_final_rerun.sh --force)
#   3. resume after an abort (e.g. low memory): the script prints the exact line, e.g.  sudo STAGES="lexmut lexcells s4retry check" bash ...   It lists ONLY the stages that have not finished; never copy an
#      older example: a stage that already has an END in the timeline is refused (wall / s4retry after rc 7 and check are the exceptions).  The summary judges ALL required stages of the same
#      HEAD + script and prints RESULT: PARTIAL while any is missing.  After a late wall / s4retry run the script re-runs `check` by itself.
#   To abort: end the script, then `sudo systemctl list-units --type=scope` and stop the `run-*.scope` (tests run without a controlling tty since round 6: Ctrl-C does not reach them).  Do not type in the tmux pane while it runs.
#   Host conditions (round 5, stated as they are): the host cannot be kept quiet for hours and other projects train while this runs, so other sessions may keep running.  Every paddock / <user> run happens inside
#   a PRIVATE mount namespace (own /tmp, /var/tmp, /dev/shm), so other programs' temp files cannot reach V2-S4.  That does NOT cover CPU / memory pressure (timeouts) or the process table.
#   ONLY stages `wall` and `s4retry` need a 1-minute load < LOAD_MAX; they wait at most QUIET_MAX_MIN minutes (per wait) and end rc=7 (INVALID unless re-run) if the host never gets quiet;
#   `wall` is never measured on a busy host.  A `wall` or `s4retry` that ended rc=7 may be re-run once the host is quiet (STAGES=wall / STAGES=s4retry; s4retry attempts are
#   counted across invocations and never exceed S4_MAX_RETRY).  EVERY other stage needs >= 8 GiB available memory before it starts: it waits up to 30 min and then stops
#   (RESULT: INCOMPLETE; the line to continue is printed).  `lexmut`/`lexcells`/`confirm` need no quiet host, but they do need the memory gate and they too run inside the namespace.
#
# STAGES (default order): tests_v3 suite wall v3mut cand v2mut confirm lexmut lexcells s4retry check ; extra: prep (implicit), smoke (alone)
# Output: first line of the summary is  RESULT: VALID [(n notes)] | INVALID | PARTIAL | INCOMPLETE  (+ reasons).  Counts and names only; no test-group scores.
#
# Fixes of round 2 (details: .scratch/p9_diag/fix_round2.md): M1 stage lexmut (lost mutants re-run as <user>) ; M2 confirm crash/count checks ; M3 required-stage list -> PARTIAL ;
#   M4 confirm --jobs 1 ; M5 S4 re-run only for foreign-path reasons ; M6 load gate ; M7 root-owned logs/helpers, paddock writes only $PW ; M8 FROZEN + selfcheck ;
#   M9 bit-identity check ; M10 v3 KILLED must end in "N failed" + final baseline.  Round-1 fixes (file modes, NUMBA_CACHE_DIR, rc, lexcells ...) are kept.
# Round 4 (details: .scratch/p9_diag/fix_round4.md): a failing cell whose reason is host noise (V2-S4 on foreign paths only, or a timeout text) is no evidence of a credible kill
#   (-> the mutant joins the lost path = lexmut; lexmut applies the same rule) ; stage s4retry may be re-run after rc=7, attempts counted across invocations (<= S4_MAX_RETRY).
# Round 5 (details: .scratch/p9_diag/fix_round5.md): private mount namespace for every run (M2-A) ; a kill must reproduce on a fresh mutant tree (M1) ; refuse a run whose STAGES would repeat a finished stage (M3) ;
#   notes split (host noise vs <HOME>) ; check may be repeated and is re-run automatically after a late wall / s4retry ; v2mut / confirm start by deleting stale junit.
set -u -f                                                          # -f: no globbing (ENV_CELLS holds [..] test ids)

# =============================================================================================== PRE-REGISTERED PARAMETERS (change here only; mirrored in the criteria file)
OVR=""                                                              # names of parameters overridden from the environment: the summary calls that INVALID
P() { local n=$1 d=$2 cur; eval "cur=\${$n-}"; if [ -n "$cur" ] && [ "$cur" != "$d" ]; then OVR="$OVR $n=$cur"; fi; printf -v "$n" '%s' "${cur:-$d}"; }
P FROZEN 0d448d160dac8afa4a375391f75e7e029fd426a6                   # the frozen commit: the tree under test is `git archive $FROZEN`
P SCOPE_PATHS "ruler_v3 params_v3 data_v3 harness_v3 ruler_v2 RULER_V3.sha256 RULER_V2.sha256 report/freeze_record_v3.txt"   # HEAD must equal FROZEN here
P EXPECT_RULER_V3 a43491db5d2bc9787e7ea6765960702b27a29834d7a7de009a7593ef22bdbe9a
P EXPECT_RULER_V2 8e99db80fce92f7a0d92d81c6217a643e33469c7f1db383d4285687b285c7440
P EXPECT_SUITE 531; P EXPECT_TV3 315; P EXPECT_V3MUT 94; P EXPECT_V2MUT_MIN 149
P ALLOW_V3_SURVIVORS "M40"                                          # M40 = mutant proven equivalent (report/v3_mutation_p2.md; v3_p8_report.md 3.2)
P JOBS 1                                                            # v2-set mutant runs (paddock): serial (red-team 2 N1: sibling workers write /tmp = false kills for S4-only mutants MU71/75/79; precedent V2-R10/R13/R12/R8 fail only in parallel)
P CONFIRM_JOBS 1                                                    # M4: confirm is serial (v2.1 precedent: parallel confirm failed, serial passed)
P LEXMUT_JOBS 1; P LEXMUT_CHUNK 6                                   # lexmut: labels per invocation (the runner names its output file after the labels)
P LOAD_MAX 2; P QUIET_MAX_MIN 60                                    # M6: 1-min load < LOAD_MAX before stage wall and every s4retry attempt, wait at most QUIET_MAX_MIN minutes
P S4_MAX_RETRY 2                                                    # M5: a V2-S4 cell that failed in the suite is re-run at most this many times
P FOREIGN_PATHS "/dev/shm/torch_* /tmp/.com.google.Chrome*"         # M5: the only paths whose appearance excuses a V2-S4 failure (fnmatch patterns)
P STAGE_TIMEOUT 6h                                                  # a hung stage is killed (rc 124 = INVALID)
# Suite cells that must READ <HOME> (V1_ARCHIVE, harness_v3/limits.py) and so cannot pass as paddock (v2 had the same 4: report/pytest_v2_1.md).
P ENV_CELLS "test_V2_R2_canary_methods_status_codes_and_board_disclosure test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity[api_guard] test_V2_R1_api_guard_phase_seal_open_hash_and_hook_integrity[landlock_train_read] test_V2_S9_results_dir_and_v1_archive"
P REQUIRED_STAGES "tests_v3 suite wall v3mut cand v2mut confirm lexmut lexcells s4retry check"   # M3: all of them must have finished (same HEAD + script) for VALID
# --- not pre-registered (operational): STAGES FORCE PYBIN LEX_PY KEEPBASE QUIET_SLEEP
STAGES=${STAGES:-"$REQUIRED_STAGES"}
QUIET_SLEEP=${QUIET_SLEEP:-60}
TRACKS="budapest monza spa suzuka"                                  # the 4 ignored test-group track dirs (copied with their modes)

# =============================================================================================== paths
SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"          # the v3-impl worktree (<user>)
DEST=/tmp/v3final                                                   # the tree under test (owner paddock, top dir 700)
PW=$DEST/_out                                                       # the ONLY place paddock writes results to (junit xml, json); never trusted blindly
RO=/tmp/v3final_root                                                # root-owned (700): logs, rc files, helper code, summary
AUX=/tmp/v3final_aux; TMPD=/tmp/v3final_tmp                         # paddock-owned scratch (short TMPDIR: AF_UNIX path limit; must NOT be under $DEST: V2-S4)
RUNNER_P=$AUX/p9_runner.py; RUNNER_L=$SRC/scripts/v3/run_mutants_v2set.py   # round 6 (M1): the runner is NOT taken from the FROZEN tree (it has no `repro`); paddock runs the HEAD blob installed at $RUNNER_P, <user> runs $RUNNER_L (verified by selfcheck)
LEXTMP=/tmp/v3final_lextmp                                          # <user>-owned SHORT tmp for <user> runs (S4 socket path < 108)
RUNID=$(date +%Y%m%d_%H%M%S)
KEEPBASE=${KEEPBASE:-"$(cd "$SRC/../../.." 2>/dev/null && pwd)/.scratch/p9_final"}; KEEP=$KEEPBASE/run_$RUNID   # owner <user>; every run writes its own sub-directory
LEXBASE=$KEEPBASE/lex_work; LEXTREE=$LEXBASE/tree; LEXCAND=$LEXBASE/cand; LEXOUT=$LEXBASE/mu_out   # <user>-owned archive copy, candidate copy, results (stages lexcells, lexmut)
PYT="-I -B -m pytest -v --tb=no -rN --disable-warnings -p no:cacheprovider"
SELF=$(readlink -f "$0" 2>/dev/null || echo "$0")

# =============================================================================================== helpers
RUNAS() { # RUNAS <user> <workdir> <tmpdir> <numba_cache_dir> <pathdir> cmd... : memory-capped (root scope, no swap), niced, time-limited, tests_v3 needs NUMBA_CACHE_DIR=<TMPDIR>/paddock-numba-*
  # round 5 (M2-A): the command starts only inside a PRIVATE mount namespace ($ISO_HOLD/setup.sh: private /tmp, /var/tmp, /dev/shm; mount propagation private).  Order: scope (memory cap) -> nice
  # -> timeout -> setsid --wait (round 6 M2: no controlling tty, so a keypress in the tmux pane cannot stop sudo with SIGTTIN) -> unshare -> setup.sh -> sudo -u <user>.  FAIL-CLOSED: if the namespace or one of its checks fails, setup.sh exits 97 BEFORE the command, and RUNAS never runs it without the namespace.
  local u=$1 d=$2 t=$3 n=$4 pd=$5; shift 5
  iso_ready || return 97
  local tok="$$.$RANDOM$RANDOM" rc a b c x=()
  [ -n "${ISO_MOUNTINFO_TEST:-}" ] && x+=(ISO_MOUNTINFO="$ISO_MOUNTINFO_TEST")          # dry-run hooks only (main unsets them)
  [ -n "${ISO_ROOTS_TEST:-}" ] && { IFS=: read -r a b c <<< "$ISO_ROOTS_TEST"; x+=(ISO_T="$a" ISO_V="$b" ISO_S="$c"); }
  systemd-run --scope -q -p MemoryMax=12G -p MemorySwapMax=0 nice -n 10 \
    timeout -k 120 "$STAGE_TIMEOUT" setsid --wait \
    unshare --mount --propagation private -- \
    env ISO_HOLD="$ISO_HOLD" ISO_TOK="$tok" ISO_BINDS="$ISO_BINDS" ISO_SIZE="$ISO_TMPFS_SIZE" ISO_M_TMP="$ISO_M_TMP" ISO_M_VAR="$ISO_M_VAR" ISO_M_SHM="$ISO_M_SHM" "${x[@]}" \
    bash "$ISO_HOLD/setup.sh" \
    sudo -u "$u" -H env CUDA_VISIBLE_DEVICES= OMP_NUM_THREADS=1 NUMBA_NUM_THREADS=1 PYTHONNOUSERSITE=1 PYTHONDONTWRITEBYTECODE=1 \
      TMPDIR="$t" NUMBA_CACHE_DIR="$n" PATH="$pd:/usr/bin:/bin" \
      bash -c 'mkdir -p "$NUMBA_CACHE_DIR" && cd "$1" && shift && exec "$@"' _ "$d" "$@"
  rc=$?
  iso_record "$tok" "$u" || return 97                              # no proof that the namespace existed = the run does not count (and nothing else is started)
  return $rc
}
PX() { local label=$1 nc; shift
  case $label in tv3|v3mut) nc=$TMPD/paddock-numba-$label;; *) nc=$AUX/numba-$label;; esac
  RUNAS paddock "$DEST" "$TMPD" "$nc" "$(dirname "$PYBIN")" "$@"; }
LX() { local label=$1; shift; RUNAS "$LEX" "$LEXTREE" "$LEXTMP" "$LEXTMP/numba-$label" "$(dirname "$LEX_PY")" "$@"; }   # <user>, in the <user>-owned archive copy
LC() { local label=$1; shift; RUNAS "$LEX" "$LEXCAND" "$LEXTMP" "$LEXTMP/numba-$label" "$(dirname "$LEX_PY")" "$@"; }  # <user>, in the <user>-owned candidate copy
PL() { python3 -I "$RO/p9lib.py" "$@"; }                           # root-owned helper, isolated mode (no cwd / env / user site on sys.path)
tl() { [ -d "$RO" ] && echo "$(date +%F_%T) $*" >> "$RO/timeline.txt"; return 0; }
# =============================================================================================== round 5 (M2-A): private mount namespace for EVERY paddock / <user> run
# Why: another project trains / renders on this host and writes /dev/shm, /tmp, /var/tmp while V2-S4 snapshots those directories (red-team 4 M1/M2).  Every RUNAS call (PX, LX, LC and the
# direct candidate-hash call) therefore runs inside its own mount namespace in which /tmp, /var/tmp and /dev/shm are fresh tmpfs mounts; the round's own directories ($DEST $AUX $TMPD
# $LEXTMP and a /tmp python venv, i.e. ISO_BINDS) are bind-mounted back at the SAME paths so the state between stages (tree, candidate, NUMBA caches) is unchanged.  $RO (root logs) is NOT
# bound: the tests cannot see it.  Mount propagation is private (nothing leaks back).  Fail-closed: iso_ready / setup.sh / iso_record; there is no switch that runs a test outside the namespace.
ISO_TMPFS_SIZE=${ISO_TMPFS_SIZE:-2g}                                 # operational (a size that is too small can only make tests fail, never pass)
ISO_HOLD=""; ISO_BINDS=""; ISO_M_TMP=""; ISO_M_VAR=""; ISO_M_SHM=""; ISO_ERR=""; CUR_STAGE="-"
ISO_RT=/tmp; ISO_RV=/var/tmp; ISO_RS=/dev/shm                        # the three directories (dry runs point them elsewhere through ISO_ROOTS_TEST, which main unsets)
iso_ready() { [ -n "$ISO_HOLD" ] && [ -f "$ISO_HOLD/setup.sh" ] && [ -d "$RO" ] && [ ! -e "$RO/ISO_FAILED" ] && return 0
  echo "ISOLATION NOT READY (not initialised, or an earlier call failed): refusing to start anything outside the private namespace" >&2; return 1; }
iso_cleanup() { [ -n "$ISO_HOLD" ] || return 0
  [ -n "$ISO_M_TMP" ] && rm -f "$ISO_M_TMP" "$ISO_M_VAR" "$ISO_M_SHM"; rm -f "$ISO_HOLD"/res.* "$ISO_HOLD/setup.sh"
  rmdir "$ISO_HOLD/oldtmp" "$ISO_HOLD/oldvar" "$ISO_HOLD/oldshm" "$ISO_HOLD" 2>/dev/null; return 0; }          # rmdir only: never rm -r near mount points
iso_record() { # iso_record <token> <user> : the namespace's own report (written by setup.sh into $ISO_HOLD, outside the three private directories)
  local f="$ISO_HOLD/res.$1" r
  r=$(cat "$f" 2>/dev/null); rm -f "$f"
  case $r in
    "ISO_OK "*) echo "$(date +%T) stage=${CUR_STAGE:--} user=$2 $r" >> "$RO/iso.log"; return 0;;
    *) r=${r:-"ISO_FAIL no report from setup.sh (unshare missing or failed before the setup ran)"}
       case $r in "ISO_FAIL "*) ;; *) r="ISO_FAIL $r";; esac
       echo "$(date +%T) stage=${CUR_STAGE:--} user=$2 $r" >> "$RO/iso.log"; : > "$RO/ISO_FAILED"
       tl "ISOLATION FAILED (stage ${CUR_STAGE:--}, user $2): $r"; echo "ISOLATION FAILED: $r (the command was not run)" >&2; return 1;; esac; }
iso_init() { # hold directory (outside /tmp, /var/tmp, /dev/shm), host-side marker files, the root-owned setup script
  local h top p mk
  [ -n "${ISO_ROOTS_TEST:-}" ] && { IFS=: read -r ISO_RT ISO_RV ISO_RS <<< "$ISO_ROOTS_TEST"; }
  h=$(mktemp -d "${ISO_HOLD_PARENT_TEST:-/run}/p9iso.XXXXXX") || { ISO_ERR="cannot create the hold directory"; return 1; }
  ISO_HOLD=$h; chmod 700 "$h" && mkdir "$h/oldtmp" "$h/oldvar" "$h/oldshm" || { ISO_ERR="cannot prepare $h"; return 1; }
  mk=".p9iso-mk-$RUNID-$RANDOM"
  ISO_M_TMP=$ISO_RT/$mk; ISO_M_VAR=$ISO_RV/$mk; ISO_M_SHM=$ISO_RS/$mk
  : > "$ISO_M_TMP" && : > "$ISO_M_VAR" && : > "$ISO_M_SHM" || { ISO_ERR="cannot place the host marker files"; return 1; }
  ISO_BINDS=""
  for p in "$DEST" "$AUX" "$TMPD" "$LEXTMP" "${PYBIN:-}" "${LEX_PY:-}" /tmp/v3final_venv; do
    case $p in "$ISO_RT"/*) top=${p#"$ISO_RT"/}; top=${top%%/*}; case " $ISO_BINDS " in *" $top "*) ;; *) ISO_BINDS="$ISO_BINDS $top";; esac;; esac
  done
  cat > "$h/setup.sh" <<'SETUPEOF'
#!/bin/bash
# round 5 (M2-A): runs as root INSIDE a new mount namespace (unshare --mount --propagation private), BEFORE the test command.  exit 97 = isolation NOT established: the command is never started.
set -u
H=${ISO_HOLD:?}; TOK=${ISO_TOK:?}; MI=${ISO_MOUNTINFO:-/proc/self/mountinfo}
T=${ISO_T:-/tmp}; V=${ISO_V:-/var/tmp}; S=${ISO_S:-/dev/shm}; SZ=${ISO_SIZE:-2g}
res() { printf '%s\n' "$*" > "$H/res.$TOK" 2>/dev/null; }
die() { res "ISO_FAIL $*"; echo "ISOLATION FAILED: $*" >&2; exit 97; }
[ "$#" -ge 1 ] || die "no command given"
mount --make-rprivate / || die "cannot make the mount tree private"
# handles on the host's directories: (a) the round's own directories are bound back from them, (b) positive control for the marker check below
mount --bind "$T" "$H/oldtmp" && mount --bind "$V" "$H/oldvar" && mount --bind "$S" "$H/oldshm" || die "cannot take handles on the host directories"
chk_host() { [ -e "$H/$1/${2##*/}" ] || die "positive control failed: the marker ${2##*/} is not reachable through the host handle $1 (the marker check would prove nothing)"; }
chk_host oldtmp "${ISO_M_TMP:?}"; chk_host oldvar "${ISO_M_VAR:?}"; chk_host oldshm "${ISO_M_SHM:?}"
mount -t tmpfs -o mode=1777,size="$SZ",nosuid,nodev p9priv "$T" || die "cannot mount a private tmpfs on $T"
mount -t tmpfs -o mode=1777,size="$SZ",nosuid,nodev p9priv "$V" || die "cannot mount a private tmpfs on $V"
mount -t tmpfs -o mode=1777,size="$SZ",nosuid,nodev p9priv "$S" || die "cannot mount a private tmpfs on $S"
bound=""
for n in ${ISO_BINDS:-}; do                                   # the round's own state, at the SAME path (tests_v3 wants NUMBA_CACHE_DIR below <gettempdir>/paddock-numba-*)
  [ -d "$H/oldtmp/$n" ] || continue
  mkdir -p "$T/$n" && mount --bind "$H/oldtmp/$n" "$T/$n" || die "cannot bind $n back into the private $T"
  bound="$bound $n"
done
umount -l "$H/oldtmp" && umount -l "$H/oldvar" && umount -l "$H/oldshm" || die "cannot drop the handles on the host directories"
for m in "$ISO_M_TMP" "$ISO_M_VAR" "$ISO_M_SHM"; do
  if [ -e "$m" ] || [ -L "$m" ]; then die "host marker ${m##*/} is VISIBLE inside the namespace"; fi
done
mi() { awk -v d="$1" '$5==d {n=0; for(i=7;i<=NF;i++) if($i=="-"){n=i;break}; o=""; for(j=7;j<n;j++) o=o" "$j; l=$(n+1)"|"$(n+2)"|"o} END{print l}' "$MI"; }
for d in "$T" "$V" "$S"; do [ "$(mi "$d")" = "tmpfs|p9priv|" ] || die "$d is not a private tmpfs (mountinfo says: $(mi "$d"))"; done
if awk '{for(i=7;i<=NF&&$i!="-";i++) if($i ~ /^(shared|master):/) f=1} END{exit !f}' "$MI"; then die "mount propagation is not private (shared or slave mounts exist)"; fi
res "ISO_OK private-tmpfs[$T $V $S] size=$SZ propagation=private host-markers-hidden=3/3 (present via the host handles) binds=[${bound# }]"
exec "$@"
SETUPEOF
  chmod 700 "$h/setup.sh"; return 0
}
iso_selftest() { # preflight (every mode, before anything else): one paddock call; files it writes in the three directories must not appear on the host
  local w="p9iso-in-$RUNID-$RANDOM" o rc d bad="" n=0
  o=$(PX pre bash -c 'touch "$1/$4" "$2/$4" "$3/$4" && echo wrote' _ "${ISO_WR_T:-$ISO_RT}" "${ISO_WR_V:-$ISO_RV}" "${ISO_WR_S:-$ISO_RS}" "$w" 2>&1); rc=$?
  if [ "$rc" != 0 ] || [ "$o" != wrote ]; then ISO_ERR="the namespace self-test call failed (rc=$rc): $(printf '%s' "$o" | head -c 300 | tr '\n' ' ')"; return 1; fi
  for d in "$ISO_RT" "$ISO_RV" "$ISO_RS"; do if [ -e "$d/$w" ]; then bad="$bad $d/$w"; else n=$((n+1)); fi; done
  [ -z "$bad" ] || { ISO_ERR="files written inside the namespace are visible on the host:$bad"; rm -f $bad; return 1; }
  tl "ISOLATION selftest ok: inside writes invisible on the host ($n/3); $(tail -1 "$RO/iso.log" | cut -d' ' -f3- | cut -c1-400)"; return 0
}
iso_gate() { # main, every mode, before precheck.  0 = established and verified; else ISO_ERR says why and nothing has been run
  iso_init && iso_selftest && return 0
  tl "ISOLATION GATE FAILED: $ISO_ERR"; return 1
}
iso_stage_note() { local k f; k=$(grep -c "stage=$1 user=.* ISO_OK" "$RO/iso.log" 2>/dev/null); f=$(grep -c "stage=$1 user=.* ISO_FAIL" "$RO/iso.log" 2>/dev/null)
  tl "ISOLATION stage $1: private-namespace calls ok=${k:-0} failed=${f:-0}"; }

waitmem() { local a i; for i in $(seq 1 30); do   # wait up to 30 min for >= 8 GiB available (other sessions come and go), then stop
    a=$(free -m | awk '/Mem:/{print $7}'); [ "$a" -ge 8192 ] && return 0; sleep "$QUIET_SLEEP"; done
  echo "available ${a}MiB < 8192 for 30 min: stopping before $1"; tl "STOPPED before $1: low memory"; persist
  # round 5 (M3): print the stages that still have to run (the stage that was about to start and everything after it), computed from the list of this invocation: never re-list a finished stage
  echo "RESULT: INCOMPLETE (stopped before stage $1: available memory below 8 GiB for 30 min).  Resume (same HEAD, no FORCE) with exactly:  sudo STAGES=\"${STAGES_LEFT:-$1}\" bash $SELF"; exit 3; }
waitquiet() { # M6: wait for 1-min load < LOAD_MAX, at most QUIET_MAX_MIN minutes.  rc 1 = never quiet (the caller must NOT measure)
  local i l
  for i in $(seq 0 "$QUIET_MAX_MIN"); do
    l=$(awk '{print $1}' /proc/loadavg)
    if awk -v l="$l" -v m="$LOAD_MAX" 'BEGIN{exit !(l<m)}'; then tl "QUIET ok before $1 load1=$l waited=${i}min"; return 0; fi
    [ "$i" = 0 ] && echo "waiting for a quiet host before $1 (1-min load $l >= $LOAD_MAX; at most $QUIET_MAX_MIN min)"
    [ "$i" -lt "$QUIET_MAX_MIN" ] && sleep "$QUIET_SLEEP"; done
  tl "QUIET NOT REACHED before $1 (load1=$l, waited ${QUIET_MAX_MIN}min)"; return 1; }
persist() { # copy the PUBLISHABLE part (logs, rc, scrubbed json) to $KEEP, unpacked BY <user> (no root-written files in <user>'s home, no chown -R)
  [ -d "$RO" ] || return 0
  PL publish "$RO" "$PW" > /dev/null 2>&1
  sudo -u "$LEX" mkdir -p "$KEEP" && tar -C "$RO/pub" -cf - . 2>/dev/null | sudo -u "$LEX" tar -C "$KEEP" -xf - --no-same-owner 2>/dev/null
  return 0; }
why() { # why <stage> <junit xml> : scrubbed one-line failure reasons -> $RO/<stage>.why (root runs the root-owned helper; the xml is paddock-written data, opened without following symlinks)
  [ -f "$2" ] && { PL why "$2" > "$RO/$1.why" 2>&1; PL whyfull "$2" > "$RO/$1.whyfull" 2>&1; }; return 0; }   # .whyfull: full-length masked reasons for the verdict only (root-only, not published)
clean_pyc() { find "$DEST/ruler_v3" "$DEST/ruler_v2" "$DEST/harness_v3" -name __pycache__ -type d -exec rm -rf {} + 2>/dev/null; return 0; }   # only the tree under test ($DEST), never the worktree
stage() { local n=$1; shift; waitmem "$n"; clean_pyc; CUR_STAGE=$n
  tl "BEGIN $n load=$(cut -d' ' -f1-3 /proc/loadavg)"; local t0=$(date +%s); "$@"; local rc=$?
  echo "$rc $STAMP" > "$RO/rc.$n"; tl "END $n rc=$rc wall=$(( $(date +%s) - t0 ))s"; why "$n" "$PW/_junit/$n.xml"
  # confirm: the per-group junit files sit in mutation_v2set/raw (paddock-only); only their scrubbed one-line reasons are published
  [ "$n" = confirm ] && find "$PW/mutation_v2set/raw" -name 'conf_*.xml' -print0 2>/dev/null | xargs -0 -r python3 -I "$RO/p9lib.py" why > "$RO/confirm.why" 2>&1
  iso_stage_note "$n"; persist
  if [ -e "$RO/ISO_FAILED" ]; then   # fail-closed: one call without a verified private namespace ends the whole invocation
    echo "ISOLATION FAILED during stage $n: stopping (nothing is run without the private namespace; see $RO/iso.log)"; PL summary | tee "$RO/summary.txt"; persist; exit 8; fi
  return 0; }
chk_nolink() { local p; for p in "$@"; do [ -L "$p" ] && { echo "refusing: $p is a symlink"; exit 5; }; done; return 0; }

# =============================================================================================== root-owned helper (written fresh at every start; paddock cannot touch it)
write_aux() {
  cat > "$RO/p9lib.py" <<'PYEOF'
"""P9 final-rerun helper (root-owned).  Commands:  why XML.. | publish RO PW | lost PWDIR | harvest LEXOUT DEST | s4ids RO | s4attempt RO K | stagecheck | smokemut PWDIR LABEL | summary
Never reads tracebacks / captured output / system-out; messages are scrubbed: first line, digits -> '#', hex runs -> <hex>, 160 chars."""
import fnmatch, glob, json, os, re, shutil, sys
import xml.etree.ElementTree as ET
HEX = re.compile(r"\b[0-9a-fA-F]{12,}\b"); DIG = re.compile(r"[0-9]+")
E = os.environ
FULLCAP = 1000                                                      # whyfull sidecar (root-only, never published): foreign_ok reads it so a long path list is not cut at 160
def scrub(s, cap=160):
    s = (s or "").strip().splitlines()
    s = s[0] if s else ""
    return " ".join(DIG.sub("#", HEX.sub("<hex>", s)).split())[:cap]
def nofollow_text(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, errors="replace") as f:
        return f.read()
def jload(path):
    try: return json.loads(nofollow_text(path))
    except Exception: return None
def rd(path):
    try:
        with open(path, errors="replace") as f: return f.read()
    except Exception: return None
def why_lines(path, cap=160):
    out = []
    try: root = ET.fromstring(nofollow_text(path))
    except Exception as e:
        return ["WHY error %s :: junit xml unreadable (%s)" % (os.path.basename(path), type(e).__name__)]
    for tc in root.iter("testcase"):
        for kind in ("failure", "error"):
            el = tc.find(kind)
            if el is not None: out.append("WHY %s %s :: %s" % (kind, tc.get("name") or "?", scrub(el.get("message"), cap)))
    return out
def parse_why(text):
    d = {}
    for l in (text or "").splitlines():
        m = re.match(r"WHY (\S+) (\S+) :: (.*)$", l)
        if m: d[m.group(2)] = (m.group(1), m.group(3))
    return d
leaf = lambda nid: nid.split("::", 1)[-1]
def parse_whyfull(base): return parse_why(rd(base + ".whyfull"))        # unpublished, masked, up to FULLCAP chars; missing file = no entry = not foreign
def foreign_ok(msg):
    """M5: a V2-S4 failure is excusable only if EVERY path in the (scrubbed) message matches a pre-registered foreign pattern."""
    if not msg or not msg.startswith("AssertionError") or len(msg) >= FULLCAP: return False   # >= FULLCAP: possibly truncated, cannot be verified (msg comes from the .whyfull sidecar, never from the 160-char display)
    paths = re.findall(r"'(/[^']*)'", msg)
    pats = E.get("FOREIGN_PATHS", "").split()
    return bool(paths) and bool(pats) and all(any(fnmatch.fnmatchcase(p, q) for q in pats) for p in paths)
# round 4: failure texts that a loaded host can produce on a mutant tree and that then vanish on the clean copy (= fake kills).  Fixed here on purpose (not a P parameter, not env-overridable).
TIMEOUT_RE = re.compile(r"TimeoutExpired|timed out after|timeout_step|timeout_total")
def untrusted_kind(name, msg):
    """Why a failed cell cannot be the evidence of a credible kill: 'foreign' = V2-S4 cell whose (masked) message lists only pre-registered foreign paths (the M5 rule),
    'timeout' = the message shows a subprocess / step / total timeout; None = a reason that counts."""
    if name.startswith("test_V2_S4_") and foreign_ok(msg): return "foreign"
    if TIMEOUT_RE.search(msg or ""): return "timeout"
    return None
def pmask(m):
    """Message identity for the reproduction check: the (already scrubbed) text with every path and address masked (random temp names differ between two runs of the same defect)."""
    return " ".join(re.sub(r"/[^\s'\",\[\]\(\)]+", "<path>", re.sub(r"0x[0-9a-fA-F#]+", "<addr>", m or "")).split())
def annotate(o, rawdir):
    """o = mutants.json.  For every run read the pytest junit of that run (<rawdir>/<label>.<ID|sel>.xml, masked, up to FULLCAP chars; opened without following symlinks) and
    record ids[ID]['untrusted'] = {cell: kind} for every failed cell that is untrusted.  An unreadable xml / a cell without a reason line is 'noreason' (cannot be verified = untrusted).
    Round 5 (M1): a failed cell that is not untrusted for one of those reasons must ALSO fail again, with the same path-masked message, in the repeat run on a fresh mutant tree
    (<rawdir>/rep_<label>.sel.xml, written by `run_mutants_v2set.py repro`); otherwise it is 'norepro' (a one-off failure is no evidence)."""
    for x in o.get("results", []):
        rep = None
        for i, v in x.get("ids", {}).items():
            if not isinstance(v, dict) or not v.get("failed"): continue
            fn = os.path.join(rawdir, "%s.%s.xml" % (x.get("label"), "sel" if i in ("null", "None") else i))
            why = parse_why("\n".join(why_lines(fn, FULLCAP)))
            u = {}
            for cell in v["failed"]:
                w = why.get(leaf(cell))
                k = untrusted_kind(leaf(cell), w[1]) if w else "noreason"
                if k is None:
                    if rep is None:
                        rf = os.path.join(rawdir, "rep_%s.sel.xml" % x.get("label"))
                        rep = parse_why("\n".join(why_lines(rf, FULLCAP))) if os.path.lexists(rf) else {}
                    r = rep.get(leaf(cell))
                    if not r or pmask(r[1]) != pmask(w[1]): k = "norepro"
                if k: u[cell] = k
            if u: v["untrusted"] = u
    return o
def failed_nids(logtext):
    return sorted(set(re.sub(r" (FAILED|ERROR).*$", "", l) for l in (logtext or "").splitlines() if re.search(r" (FAILED|ERROR)( |$)", l)))
# ---------------------------------------------------------------------------------------------- v2-set mutants / confirm (M2)
def cellset(x): return {n for v in x.get("ids", {}).values() for n in v.get("failed", [])}
def hostcells(x): return {n: k for v in x.get("ids", {}).values() for n, k in v.get("untrusted", {}).items()}     # round 4: failed cells whose reason is host noise / unverifiable
def confirm_eval(r, c):
    """r = mutants.json, c = confirm.json (as written by run_mutants_v2set.py).  Returns dict(reasons, badcells, lost, groups)."""
    reasons, bad = [], set()
    sel = {}
    for x in r.get("results", []):
        for i, v in x.get("ids", {}).items():
            for n in v.get("failed", []): sel.setdefault(i, set()).add(n)
    want_lab = {"conf_" + i.replace("-", ""): i for i in sel}
    got = {x.get("label"): x for x in c.get("results", [])}
    if set(got) != set(want_lab):
        reasons.append("confirm: groups run %s differ from the groups needed %s" % (sorted(map(str, got)), sorted(want_lab)))
    for lab, x in got.items():
        st = x.get("status"); ids = x.get("ids", {}); n = sum(v.get("n", 0) for v in ids.values())
        cells = cellset(x); want = len({q.split("::")[-1] for q in sel.get(want_lab.get(lab), ())})
        if st not in ("passed", "failed"):
            reasons.append("confirm group %s: status=%s (crash / killed / no junit): its cells were NOT verified on the clean copy" % (lab, st))
            bad |= sel.get(want_lab.get(lab), set())          # unverified cells cannot make a kill credible
        elif any(v.get("collect_error") for v in ids.values()):
            reasons.append("confirm group %s: collection error on the clean copy" % lab); bad |= sel.get(want_lab.get(lab), set())
        elif lab in want_lab and n != want:
            reasons.append("confirm group %s: ran %d cells, expected %d (node ids dropped or pytest ran without ids)" % (lab, n, want)); bad |= sel.get(want_lab.get(lab), set())
        bad |= cells
    # round 4: a failing cell with a host-noise reason is no evidence (with -x it also hid the real killer cells, which then never ran): such a mutant has no credible kill = lost
    lost = [x["label"] for x in r.get("results", []) if x.get("status") == "failed" and not (cellset(x) - bad - set(hostcells(x)))]
    host = {x["label"]: sorted(set(hostcells(x).values())) for x in r.get("results", []) if x.get("status") == "failed" and (cellset(x) - bad) and not (cellset(x) - bad - set(hostcells(x)))}
    return dict(reasons=reasons, badcells=bad, lost=lost, host=host, groups=sorted(got))
def san_v2set(o):
    for x in o.get("results", []):
        if "reason" in x: x["reason"] = scrub(x["reason"])
        for v in x.get("ids", {}).values():
            if isinstance(v, dict) and "tail" in v: v["tail"] = "(withheld)" if v["tail"] else ""
    return o
SUMLINE = re.compile(r"^\d+ failed\b")
def san_v3mut(o):
    return {k: ([v[0], v[1] if SUMLINE.match(v[1] or "") else scrub(v[1])] if isinstance(v, list) and len(v) >= 2 else v) for k, v in o.items()}
def san_wall(o):
    for rp in o.get("reps", []): rp.pop("n_steps_v2", None)
    return o
def write_json(path, o):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f: json.dump(o, f, indent=1)
def cmd_publish(ro, pw):
    pub = os.path.join(ro, "pub"); shutil.rmtree(pub, ignore_errors=True); os.makedirs(pub)
    skip = {"walltime.log", "mutants_v3.log", "mutants_v3_post.log"}                  # raw: may hold per-test-track values / unmasked tails
    for p in sorted(glob.glob(os.path.join(ro, "*"))):
        b = os.path.basename(p)
        if os.path.isfile(p) and b not in skip and not b.endswith((".py", ".xml", ".whyfull")): shutil.copy(p, os.path.join(pub, b))
    for b in ("mutants_v3.log", "mutants_v3_post.log"):
        t = rd(os.path.join(ro, b))
        if t is not None:
            keep = [m.group(0) for l in t.splitlines() for m in [re.match(r"^(baseline rc \d+|killed \d+ survived .*|\S+ (KILLED|SURVIVED) \d+s|\S+ ERROR)", l)] if m]
            open(os.path.join(pub, b), "w").write("\n".join(keep) + "\n(raw log withheld)\n")
    if os.path.isdir(os.path.join(ro, "lexmut")): shutil.copytree(os.path.join(ro, "lexmut"), os.path.join(pub, "lexmut"))
    for name, fn, rel in (("gcal_walltime.json", san_wall, "gcal_walltime.json"), ("mutants_v3.json", san_v3mut, "mutants_v3.json"),
                          ("mutants.json", san_v2set, "mutation_v2set/mutants.json"), ("confirm.json", san_v2set, "mutation_v2set/confirm.json")):
        o = jload(os.path.join(pw, rel))
        if o is not None and name == "mutants.json": annotate(o, os.path.join(pw, "mutation_v2set", "raw"))
        if o is not None: write_json(os.path.join(pub, "json", name), fn(o))
def cmd_harvest(src, dst):
    shutil.rmtree(dst, ignore_errors=True)
    for d in sorted(glob.glob(os.path.join(src, "c*"))):
        mj = sorted(glob.glob(os.path.join(d, "mutants_*.json")))
        r = jload(mj[0]) if mj else None; c = jload(os.path.join(d, "confirm.json"))
        out = os.path.join(dst, os.path.basename(d))
        if r is not None: write_json(os.path.join(out, "mutants.json"), san_v2set(annotate(r, os.path.join(d, "raw"))))     # round 4: reasons are read BEFORE the raw dirs are deleted
        if c is not None: write_json(os.path.join(out, "confirm.json"), san_v2set(c))
def cmd_smokeres(path):
    o = jload(path)
    if not o or not o.get("results"): print("NO-RESULT"); return 1
    rs = o["results"]; n = sum(v.get("n", 0) for x in rs for v in x.get("ids", {}).values())
    ok = all(x.get("status") == "passed" for x in rs) and n > 0
    print("%s cells=%d" % ("passed" if ok else "NOTPASSED(" + ",".join(str(x.get("status")) for x in rs) + ")", n)); return 0
def cmd_smokes4(xml):
    """smoke: the V2-S4 cells of the smoke test.  prints  pass <n cells> | foreign <msg> | fail <msg>  (msg masked, 160 chars).  Round 5: `foreign` is no longer excused by the smoke test (the namespace hides foreign writers)."""
    try: root = ET.fromstring(nofollow_text(xml))
    except Exception as e: print("fail junit xml unreadable (%s)" % type(e).__name__); return 0
    tcs = list(root.iter("testcase")); bad = [(k, tc) for tc in tcs for k in ("failure", "error", "skipped") if tc.find(k) is not None]
    if tcs and not bad: print("pass %d" % len(tcs)); return 0
    if not tcs: print("fail no testcase in junit"); return 0
    el = bad[0][1].find(bad[0][0]); full = scrub(el.get("message") or el.get("type"), FULLCAP)
    print(("foreign " if bad[0][0] == "failure" and foreign_ok(full) else "fail ") + scrub(full)); return 0
def cmd_smokemut(pwdir, label):
    """smoke (round 5): a mutant whose only killers are V2-S4 cells, run INSIDE the private namespace (mutants, confirm, repro).  prints  credible <cells>  or  NOT-CREDIBLE <why>.  Proves that V2-S4
    still sees a defect of the code under test when /tmp, /var/tmp, /dev/shm are private (the test must not have become blind), and that the whole kill chain (reason, clean copy, repeat) works."""
    r = jload(os.path.join(pwdir, "mutants_%s.json" % label)); c = jload(os.path.join(pwdir, "confirm.json"))
    if not r or not c: print("NOT-CREDIBLE result files missing or unreadable"); return 0
    annotate(r, os.path.join(pwdir, "raw"))
    xs = [y for y in r.get("results", []) if y.get("label") == label]
    if not xs or xs[0].get("status") != "failed": print("NOT-CREDIBLE status=%s (the mutant was not killed by any cell)" % (xs[0].get("status") if xs else "missing")); return 0
    ev = confirm_eval(r, c)
    if ev["reasons"]: print("NOT-CREDIBLE confirm: " + "; ".join(ev["reasons"])[:300]); return 0
    if label in ev["lost"]: print("NOT-CREDIBLE no credible kill (%s)" % sorted(set(hostcells(xs[0]).values()) or {"fails on the clean copy too"})); return 0
    cells = sorted(leaf(n) for n in cellset(xs[0]) if n not in ev["badcells"])
    if not any(n.startswith("test_V2_S4_") for n in cells): print("NOT-CREDIBLE the killing cell is not a V2-S4 cell: %s" % cells[:3]); return 0
    print("credible %s" % ",".join(cells)); return 0
def cmd_lost(pwdir):
    r = jload(os.path.join(pwdir, "mutants.json")); c = jload(os.path.join(pwdir, "confirm.json"))
    if r is None or c is None: return 2
    annotate(r, os.path.join(pwdir, "raw"))
    print(" ".join(confirm_eval(r, c)["lost"])); return 0
def cmd_s4ids(ro):
    why = parse_whyfull(os.path.join(ro, "suite"))
    for b in failed_nids(rd(os.path.join(ro, "suite.log"))):
        if "::test_V2_S4_" in b and leaf(b) in why and foreign_ok(why[leaf(b)][1]): print(b)
    return 0
def cmd_s4attempt(ro, k):
    base = os.path.join(ro, "s4retry_%s" % k)
    ids = (rd(base + ".ids") or "").split(); log = rd(base + ".log") or ""; why = parse_whyfull(base)
    passed = {m.group(1) for m in re.finditer(r"^(\S+::\S+) PASSED", log, re.M)}
    out, remain = [], []
    for b in ids:
        if b in passed: out.append("PASS " + b)
        elif leaf(b) in why and foreign_ok(why[leaf(b)][1]): out.append("FOREIGN " + b); remain.append(b)
        elif leaf(b) in why: out.append("NONFOREIGN " + b)
        else: out.append("UNKNOWN " + b)
    open(base + ".verdict", "w").write("\n".join(out) + "\n")
    print(" ".join(remain)); return 0 if all(o.startswith("PASS ") for o in out) and out else 3
# ---------------------------------------------------------------------------------------------- timeline rule (summary AND the start-of-run refusal)
def again_ok(st, rc): return st == "check" or (st in ("wall", "s4retry") and rc == 7)
def would_repeat(st, prev): return st in prev and prev[st] is not None and not again_ok(st, prev[st])
WALL_STARTED = -998                                                      # wall: the load gate was passed (measurement began) but the stage has no END: never measured twice
def timeline_state(ro, req):
    """Replay timeline.txt.  prev[stage] = None (never began, or the last BEGIN has no END = aborted before anything was measured) or the rc of the last END (WALL_STARTED for a wall run that passed
    its load gate and then did not end); reasons = every re-run of a finished stage that the history contains."""
    prev, reasons, open_wall = {}, [], False
    for l in (rd(os.path.join(ro, "timeline.txt")) or "").splitlines():
        if open_wall and re.match(r"^\S+ QUIET ok before wall\b", l): prev["wall"] = WALL_STARTED
        m = re.match(r"^\S+ (BEGIN|END) (\S+)(?: rc=(-?\d+))?", l)
        if not m or m.group(2) not in req: continue
        k, st = m.group(1), m.group(2)
        if k == "BEGIN":
            if would_repeat(st, prev):
                reasons.append("stage %s was run again after it had %s (rc %s): the earlier result was overwritten; a whole-round re-run is required" % (st, "started its measurement" if prev[st] == WALL_STARTED else "finished", prev[st]))
            prev[st] = None; open_wall = (st == "wall")
        else:
            prev[st] = int(m.group(3)) if m.group(3) is not None else -999
            if st == "wall": open_wall = False
    return prev, reasons
def cmd_stagecheck():
    """Round 5 (M3): called by main BEFORE anything runs.  Exit 0 = every stage in STAGES may start; exit 1 + the explanation on stdout = refuse (a finished stage would be run again, or the round state
    belongs to another HEAD/script)."""
    ro = E["RO"]; req = E["REQUIRED_STAGES"].split(); want = E["STAGES"].split(); stamp = E["STAMP"]; me = E.get("SELF", "p9_final_rerun.sh")
    prev, _ = timeline_state(ro, req)
    seen, bad = dict(prev), []
    for st in want:
        if st not in req: continue
        if would_repeat(st, seen) and st not in bad: bad.append(st)
        seen[st] = 0                                                     # this invocation would run it to the end (a second copy in the same STAGES is a re-run, except check)
    stale = []
    for fn in sorted(glob.glob(os.path.join(ro, "rc.*"))):
        parts = (rd(fn) or "").split()
        if len(parts) < 2 or parts[1] != stamp: stale.append(os.path.basename(fn)[3:])
    if not bad and not stale: return 0
    left = [x for x in req if prev.get(x) is None or (x in ("wall", "s4retry") and prev.get(x) == 7)]
    print("REFUSED (nothing was started): " + ("stage(s) %s already finished in this round or listed twice in STAGES (timeline of %s); running a finished stage again overwrites its result and the summary would end INVALID after hours." % (" ".join(bad), ro) if bad else
          "the state of %s belongs to another HEAD / script (rc files with another stamp: %s); mixing rounds ends PARTIAL or INVALID after hours." % (ro, " ".join(stale))))
    if prev.get("wall") == WALL_STARTED: print("  NOTE: the wall-clock measurement of this round was started and did not finish; it is never measured twice (criteria 3.5), so this round cannot be completed: a NEW round is needed.")
    ws = prev.get("wall") == WALL_STARTED
    if stale or not left or ws:
        print("  -> a new HEAD / script, or a round that has finished, needs a NEW round:   sudo FORCE=1 bash %s" % me)
    if left and not stale and not ws:
        print("  -> stages of THIS round that have not finished yet (same HEAD + script, no FORCE):   sudo STAGES=\"%s\" bash %s" % (" ".join(left), me))
    return 1
# ---------------------------------------------------------------------------------------------- summary
def cmd_summary():
    ro, pw = E["RO"], E["PW"]
    req = E["REQUIRED_STAGES"].split(); stamp = E["STAMP"]
    exp = {"suite": int(E["EXPECT_SUITE"]), "tests_v3": int(E["EXPECT_TV3"])}
    exp_v3mut, min_v2 = int(E["EXPECT_V3MUT"]), int(E["EXPECT_V2MUT_MIN"])
    allow = set(E.get("ALLOW_V3_SURVIVORS", "").split()); env_cells = E.get("ENV_CELLS", "").split()
    X3, X2 = E["EXPECT_RULER_V3"], E["EXPECT_RULER_V2"]
    reasons, notes, body, rc, missing = [], [], [], {}, []
    for s in req:
        parts = (rd(os.path.join(ro, "rc." + s)) or "").split()
        if len(parts) >= 2 and parts[0].lstrip("-").isdigit() and parts[1] == stamp: rc[s] = int(parts[0])
        else:
            rc[s] = None; missing.append(s + (" (stale: other HEAD/script)" if parts else ""))
    # a stage that already finished and is run again in the same round overwrites its rc (the earlier outcome would be hidden): allowed only for wall / s4retry after rc 7 (load gate,
    # nothing measured; round 4 added s4retry, whose attempts are counted across invocations), for check (measures nothing; an earlier not-OK result is kept in check_ruler.fail.log and judged
    # below) and for a stage whose earlier run has no END line (aborted); everything else is judged INVALID.  Same rule as `stagecheck` (main refuses such a run before it starts).
    _, again = timeline_state(ro, req)
    reasons += again
    ovr = E.get("OVR", "").strip()
    if ovr: reasons.append("pre-registered parameter(s) overridden from the environment: %s" % ovr)
    bi = (rd(os.path.join(ro, "bitident.txt")) or "").splitlines()
    body.append("bit-identity environment (params_v3/ENV_BITIDENT.json vs paddock python): %s" % (bi[0] if bi else "NOT CHECKED"))
    if not bi or bi[0] != "BITIDENT OK": reasons.append("bit-identity environment not verified OK: %s" % (" | ".join(bi[:2]) if bi else "no bitident.txt"))
    bad = {}
    for name in ("suite", "tests_v3"):
        if name not in rc or rc[name] is None: continue
        t = rd(os.path.join(ro, name + ".log"))
        if t is None: body.append("pytest %s: no log" % name); reasons.append("%s: no log" % name); continue
        cnt = lambda w: len(re.findall(r" %s( |$)" % w, t, re.M))
        p, f, e = cnt("PASSED"), cnt("FAILED"), cnt("ERROR")
        fin = [l for l in t.splitlines() if re.match(r"^=+ .*(passed|failed|error|no tests ran).* in ", l)]
        body.append("pytest %s: passed=%d failed=%d error=%d rc=%s | %s" % (name, p, f, e, rc[name], fin[-1] if fin else "NO FINAL LINE"))
        bad[name] = failed_nids(t)
        why = parse_why(rd(os.path.join(ro, name + ".why")))
        for b in bad[name]:
            body.append("    not passed: %s\n        why (scrubbed): %s" % (b, ("%s: %s" % why[leaf(b)]) if leaf(b) in why else "(no reason line; see %s.why)" % name))
        if p + f + e == 0: reasons.append("%s: 0 tests ran (rc=%s)" % (name, rc[name]))
        elif p + f + e != exp[name]: reasons.append("%s: %d cells ran, expected %d" % (name, p + f + e, exp[name]))
        if not fin: reasons.append("%s: pytest printed no final summary line" % name)
        if rc[name] != 0 and not bad[name]: reasons.append("%s: rc=%s but no failed cell listed (collection error / pytest.exit / killed)" % (name, rc[name]))
        if bad[name] and rc[name] != 1: reasons.append("%s: failed cells listed but rc=%s (expected 1)" % (name, rc[name]))
    lex_pass = set()
    if rc.get("lexcells") is not None:
        t = rd(os.path.join(ro, "lexcells.log")) or ""
        lex_pass = {leaf(m.group(1)) for m in re.finditer(r"^(\S+::\S+) PASSED", t, re.M)}
        body.append("lexcells (ENV_CELLS that failed as paddock, re-run as <user>): passed=%d | %s" % (len(lex_pass),
                    "; ".join(l for l in t.splitlines() if l.startswith(("<user> tree integrity", "none of", "no suite", "<user> tree is not"))) or "see lexcells.log"))
    # ---- M5: V2-S4 cells
    verd = {}
    if rc.get("s4retry") is not None:
        for fn in sorted(glob.glob(os.path.join(ro, "s4retry_*.verdict"))):
            k = int(re.search(r"s4retry_(\d+)\.verdict", fn).group(1))
            for l in (rd(fn) or "").splitlines():
                if " " in l: st, nid = l.split(" ", 1); verd.setdefault(nid, []).append((k, st))
        na = len(glob.glob(os.path.join(ro, "s4retry_*.verdict")))
        body.append("s4retry (V2-S4 cells that failed in the suite; max %s re-runs in total over all invocations; only foreign-path reasons are re-run): attempts=%d" % (E["S4_MAX_RETRY"], na))
        if na > int(E["S4_MAX_RETRY"]): reasons.append("s4retry: %d attempts judged, more than S4_MAX_RETRY=%s" % (na, E["S4_MAX_RETRY"]))
    suite_why = parse_why(rd(os.path.join(ro, "suite.why"))); suite_full = parse_whyfull(os.path.join(ro, "suite"))
    for b in bad.get("suite", []):
        L = leaf(b)
        if "::test_V2_S4_" in b:
            m = suite_why.get(L)
            if m is None or not foreign_ok(suite_full.get(L, ("", ""))[1]):
                reasons.append("suite: V2-S4 cell failed for a reason that is not foreign-writer noise (pre-registered paths only): %s :: %s" % (L, m[1] if m else "(no reason line)")); continue
            if rc.get("s4retry") is None: continue
            vs = sorted(verd.get(b, []))
            if any(s in ("NONFOREIGN", "UNKNOWN") for _, s in vs): reasons.append("s4retry: %s failed again for a non-foreign / unknown reason (re-run %s)" % (L, vs))
            elif any(s == "PASS" for _, s in vs):
                k = [k for k, s in vs if s == "PASS"][0]
                notes.append("V2-S4 cell failed in the suite ONLY on pre-registered foreign paths (/dev/shm/torch_*, Chrome), PASSED on re-run #%d as paddock: %s" % (k, L))
            else: reasons.append("s4retry: %s did not pass in %d re-run(s) (foreign-path failure every time)" % (L, len(vs)))
        elif L in env_cells and L in lex_pass and rc.get("lexcells") is not None: notes.append("suite cell failed as paddock, PASSED as <user> (needs <HOME>): %s" % L)
        elif L in env_cells and rc.get("lexcells") is None: pass
        else: reasons.append("suite: cell not passed and not excused: %s" % L)
    for b in bad.get("tests_v3", []): reasons.append("tests_v3: cell not passed: %s" % leaf(b))
    for s in ("wall", "v3mut", "cand", "v2mut", "confirm", "lexmut", "lexcells", "s4retry", "check"):
        if rc.get(s) not in (None, 0):
            reasons.append("stage %s: rc=%s%s" % (s, rc[s], " (load gate: host never quiet; nothing was measured)" if rc[s] == 7 else " (timeout)" if rc[s] == 124 else ""))
    if rc.get("wall") is not None:
        w = jload(os.path.join(pw, "gcal_walltime.json"))
        if w:
            body.append("wall clock M = %s | rule %s | current %s | within %s" % ({k: round(v, 4) for k, v in w["M"].items()}, w["rule_value"], w["current"], w["within"]))
            if not all(w["within"].values()): reasons.append("wall: not within tolerance: %s" % [k for k, v in w["within"].items() if not v])
        else: body.append("wall clock: no result"); reasons.append("wall: no result file")
    # ---- M10: v3 mutants
    if rc.get("v3mut") is not None:
        m = jload(os.path.join(pw, "mutants_v3.json"))
        if m:
            surv = [k for k, v in m.items() if v[0] == "SURVIVED"]; err = [k for k, v in m.items() if v[0] == "ERROR"]
            body.append("v3 mutants: total=%d killed=%d survived=%s errors=%s" % (len(m), sum(v[0] == "KILLED" for v in m.values()), surv, err))
            if len(m) != exp_v3mut: reasons.append("v3 mutants: %d results, expected %d" % (len(m), exp_v3mut))
            if [k for k in surv if k not in allow]: reasons.append("v3 mutants: unexpected survivors %s" % [k for k in surv if k not in allow])
            if err: reasons.append("v3 mutants: ERROR %s" % err)
            for k, v in sorted(m.items()):
                if v[0] != "KILLED": continue
                tail = v[1] or ""
                if SUMLINE.match(tail): continue
                if re.search(r"\bfailed\b|\bFAILED\b", tail): notes.append("v3 mutant %s: KILLED but the recorded tail is not the pytest summary line (stderr may have covered it): %s" % (k, scrub(tail)))
                else: reasons.append("v3 mutants: %s counted KILLED without a failing test (rc!=0 only; OOM / disk / environment?): tail=%s" % (k, scrub(tail)))
        else: body.append("v3 mutants: no result file"); reasons.append("v3 mutants: no result file (baseline failed? see mutants_v3.log)")
        post = (rd(os.path.join(ro, "rc.v3mut_post")) or "").split()
        if len(post) >= 2 and post[1] == stamp and post[0] == "0": body.append("v3 mutants: final baseline re-run rc=0")
        else: reasons.append("v3 mutants: final baseline re-run missing or rc!=0 (%s)" % (post[0] if post else "not run"))
    # ---- v2-set mutants + confirm (M2)
    r = jload(os.path.join(pw, "mutation_v2set", "mutants.json")); c = jload(os.path.join(pw, "mutation_v2set", "confirm.json"))
    if r: annotate(r, os.path.join(pw, "mutation_v2set", "raw"))      # round 4: why each failing cell failed (host-noise reasons are no evidence of a kill)
    if rc.get("v2mut") is not None:
        if r:
            rs = r["results"]; st = {}
            for x in rs: st[x["status"]] = st.get(x["status"], 0) + 1
            body.append("v2-set mutants: runs=%d status=%s  (failed = a killer cell failed on the mutant)" % (len(rs), st))
            if st.get("failed", 0) != len(rs): reasons.append('v2-set mutants: not every run is "failed": %s' % st)
            if len(rs) < min_v2: reasons.append("v2-set mutants: %d runs, expected >= %d" % (len(rs), min_v2))
        else: body.append("v2-set mutants: no result file"); reasons.append("v2-set mutants: no result file")
    lost_pad = []; ev = dict(reasons=[], badcells=set(), lost=[], host={}, groups=[])
    if rc.get("confirm") is not None:
        if c and r:
            ev = confirm_eval(r, c); lost_pad = ev["lost"]
            nb = [x["label"] for x in c["results"] if x.get("status") != "passed"]
            body.append("v2-set confirm (clean copy re-run of every failed cell, serial): groups=%d not-passed=%s" % (len(c["results"]), nb))
            reasons += ev["reasons"]
            nrep = len(glob.glob(os.path.join(pw, "mutation_v2set", "raw", "rep_*.sel.xml")))
            body.append("v2-set repro (round 5: the cells that killed a mutant, repeated once on a fresh mutant tree; same masked message required): repeat junit files=%d" % nrep)
            if nrep == 0 and any(x.get("status") == "failed" for x in r["results"]): reasons.append("repro: no repeat-run junit at all (stage confirm did not run `repro`, or it crashed): no kill can be credible")
            if ev["host"]: body.append("    mutants whose only failing cell(s) failed for a host reason (V2-S4 on foreign paths / timeout text / reason unreadable) or did NOT fail again with the same message on a fresh mutant tree (norepro): %d %s -> no credible kill as paddock, counted as lost (lexmut)" % (len(ev["host"]), sorted(ev["host"].items())[:40]))
            if nb:
                body.append("    cells failing on the CLEAN copy: %d ; mutants whose every failing cell is among them (kill not credible as paddock): %d %s" % (len(ev["badcells"]), len(lost_pad), lost_pad[:40]))
                for l in (rd(os.path.join(ro, "confirm.why")) or "").splitlines()[:30]: body.append("    " + l)
        else: body.append("v2-set confirm: no result file"); reasons.append("confirm: no result file")
    # ---- M1: lexmut
    if rc.get("lexmut") is not None and c and r:
        cred = set(); nchunk = 0; lhost = {}
        for d in sorted(glob.glob(os.path.join(ro, "lexmut", "c*"))):
            lr, lc = jload(os.path.join(d, "mutants.json")), jload(os.path.join(d, "confirm.json")); nchunk += 1
            if not lr or not lc: reasons.append("lexmut %s: result file missing" % os.path.basename(d)); continue
            ev2 = confirm_eval(lr, lc); reasons += ["lexmut: " + x for x in ev2["reasons"]]; lhost.update(ev2["host"])
            cred |= {x["label"] for x in lr["results"] if x.get("status") == "failed" and x["label"] not in ev2["lost"]}
        body.append("lexmut (mutants with no credible kill as paddock, re-run as <user> on a <user>-owned candidate, serial): needed=%d chunks=%d credible=%d" % (len(lost_pad), nchunk, len(cred & set(lost_pad))))
        for l in lost_pad:
            if l not in cred: reasons.append("lexmut: %s has no credible kill even as <user> (no killer cell failed on the mutant, or it also fails on <user>'s clean copy%s)" % (l, ", or its only failing cell failed for a host reason / did not reproduce: %s" % lhost[l] if l in lhost else ""))
        # round 5 (advice 1): two different reasons, two different notes (a host-noise / not-reproduced kill is NOT a <HOME> case)
        via_home = sorted(l for l in cred & set(lost_pad) if l not in ev["host"]); via_host = sorted(l for l in cred & set(lost_pad) if l in ev["host"])
        if via_home: notes.append("%d mutant(s) were killed only by cells that need <HOME> (paddock cannot read it); their credible kill comes from the <user> re-run: %s" % (len(via_home), via_home[:40]))
        if via_host: notes.append("%d mutant(s) had no credible kill as paddock because of HOST NOISE or a kill that did not reproduce on a fresh mutant tree (%s); their credible kill comes from the <user> re-run: %s" % (len(via_host), "; ".join("%s:%s" % (l, "/".join(ev["host"][l])) for l in via_host[:20]), via_host[:40]))
    # ---- round 5 (M2-A): the private mount namespace.  Every paddock / <user> call must have been started inside it (setup.sh writes one ISO_OK / ISO_FAIL report per call)
    il = (rd(os.path.join(ro, "iso.log")) or "").splitlines()
    n_ok, n_bad = sum(" ISO_OK " in l for l in il), sum(" ISO_FAIL " in l for l in il)
    body.append("isolation (private /tmp, /var/tmp, /dev/shm; propagation private; host marker files hidden): namespace calls ok=%d failed=%d%s" % (n_ok, n_bad, "" if n_ok else "  (NO EVIDENCE)"))
    if il: body.append("    e.g. " + il[-1][:300])
    if n_bad or os.path.exists(os.path.join(ro, "ISO_FAILED")): reasons.append("isolation: %d namespace call(s) failed (iso.log) / ISO_FAILED flag set: those runs have no verified private namespace" % n_bad)
    if n_ok == 0 and any(v is not None for v in rc.values()): reasons.append("isolation: no namespace report at all (iso.log empty): the tests may have run on the shared /tmp")
    if os.path.exists(os.path.join(ro, "check_ruler.fail.log")): reasons.append("check: an earlier post-run integrity check was NOT RULER OK (kept in check_ruler.fail.log); a later OK does not erase it")
    if rc.get("check") is not None:
        lines = [l for l in (rd(os.path.join(ro, "check_ruler.log")) or "").splitlines() if l.strip()]
        body.append("check (post-run): " + " ".join(lines))
        if not (len(lines) >= 4 and lines[0] == "RULER OK " + X3 and lines[1] == "rc=0" and lines[2] == "RULER OK " + X2 and lines[3] == "rc=0"):
            reasons.append("post-run integrity check is not RULER OK for v3 and v2")
    body.append("check (pre-run): " + " ".join((rd(os.path.join(ro, "check_pre.log")) or "(none)").split()))
    body.append("parameters: " + (rd(os.path.join(ro, "params.txt")) or "(none)").strip().replace("\n", " ; "))
    body.append("timeline:\n" + (rd(os.path.join(ro, "timeline.txt")) or "(none)").rstrip())
    sf = (rd(os.path.join(ro, "SELF.txt")) or "?").strip()
    if missing: head = "RESULT: PARTIAL (stages missing or from another HEAD/script: %s)" % ", ".join(missing)
    elif reasons: head = "RESULT: INVALID"
    else: head = "RESULT: VALID" + (" (%d note%s)" % (len(notes), "" if len(notes) == 1 else "s") if notes else "")
    print(head)
    for x in reasons: print("  - " + x)
    for x in notes: print("  note: " + x)
    print("=================== P9 SUMMARY (%s) ===================" % sf.replace("\n", " "))
    print("\n".join(body))
    return 0
if __name__ == "__main__":
    a = sys.argv[1:]
    cmd = a[0] if a else ""
    if cmd in ("why", "whyfull"):
        for p in a[1:]:
            for l in why_lines(p, FULLCAP if cmd == "whyfull" else 160): print(l)
        sys.exit(0)
    fn = {"publish": lambda: cmd_publish(*a[1:3]), "harvest": lambda: cmd_harvest(*a[1:3]), "lost": lambda: cmd_lost(a[1]), "smokeres": lambda: cmd_smokeres(a[1]), "smokes4": lambda: cmd_smokes4(a[1]),
          "s4ids": lambda: cmd_s4ids(a[1]), "s4attempt": lambda: cmd_s4attempt(a[1], a[2]), "stagecheck": cmd_stagecheck, "smokemut": lambda: cmd_smokemut(a[1], a[2]), "summary": cmd_summary}.get(cmd)
    if fn is None: print("usage: p9lib.py why|whyfull|publish|harvest|lost|smokeres|s4ids|s4attempt|stagecheck|smokemut|summary", file=sys.stderr); sys.exit(2)
    sys.exit(fn() or 0)
PYEOF
  chmod 600 "$RO/p9lib.py"
}

# =============================================================================================== self check (M8) + prep + pre-check
g() { sudo -u "$LEX" git -C "$SRC" "$@"; }
selfcheck() { # the script, the criteria file and the tree under test must be exactly what was committed and pre-registered
  H=$(g rev-parse HEAD) || { echo "git rev-parse HEAD failed"; return 5; }
  [ "$(g rev-parse --verify -q "$FROZEN^{commit}")" = "$FROZEN" ] || { echo "FROZEN=$FROZEN is not a full commit sha of this repository"; return 5; }
  g merge-base --is-ancestor "$FROZEN" "$H" || { echo "FROZEN is not an ancestor of HEAD $H: refusing"; return 5; }
  # shellcheck disable=SC2086
  g diff --quiet "$FROZEN" "$H" -- $SCOPE_PATHS; local d=$?
  [ "$d" = 0 ] || { echo "HEAD $H differs from FROZEN in the hash scope (git diff rc=$d): refusing"; return 5; }
  SELFBLOB=$(g hash-object "$SELF") || return 5
  local hb; hb=$(g rev-parse -q --verify "$H:scripts/v3/p9_final_rerun.sh") || { echo "scripts/v3/p9_final_rerun.sh is not committed in HEAD: refusing"; return 5; }
  [ "$SELFBLOB" = "$hb" ] || { echo "this script ($SELFBLOB) differs from HEAD:scripts/v3/p9_final_rerun.sh ($hb): commit it first (pre-registration), refusing"; return 5; }
  CRITBLOB=$(g hash-object "$SRC/report/v3_p9_final_criteria.md") || { echo "criteria file missing"; return 5; }
  hb=$(g rev-parse -q --verify "$H:report/v3_p9_final_criteria.md") || { echo "report/v3_p9_final_criteria.md is not committed in HEAD: refusing"; return 5; }
  [ "$CRITBLOB" = "$hb" ] || { echo "report/v3_p9_final_criteria.md differs from HEAD: refusing"; return 5; }
  RUNBLOB=$(g hash-object "$RUNNER_L") || { echo "runner missing"; return 5; }
  hb=$(g rev-parse -q --verify "$H:scripts/v3/run_mutants_v2set.py") || { echo "scripts/v3/run_mutants_v2set.py is not committed in HEAD: refusing"; return 5; }
  [ "$RUNBLOB" = "$hb" ] || { echo "scripts/v3/run_mutants_v2set.py ($RUNBLOB) differs from HEAD ($hb): commit it first, refusing"; return 5; }
  STAMP="${H:0:12}.${SELFBLOB:0:12}"
  return 0
}
prep() {
  if [ -e "$DEST" ] || [ -L "$DEST" ]; then [ "${FORCE:-0}" = 1 ] || { echo "$DEST exists (FORCE=1 to replace; or run without prep)"; exit 5; }
    rm -rf "$DEST" "$AUX" "$TMPD" "$RO"; fi
  rm -rf "$RO"; install -d -m 700 "$RO" || exit 5                 # a new tree starts with a new root-owned state dir (no stale rc files)
  # created owned by paddock and mode 700 BEFORE anything is extracted into them (no window in which the test-group tracks are readable)
  install -d -m 700 -o paddock -g paddock "$DEST" "$AUX" "$TMPD" || exit 5
  # git archive runs as <user>, tar runs as paddock: no root-written files, no chown -R.  -p keeps the archive modes (git archive writes 0664/0775, which the manifest records)
  sudo -u "$LEX" git -C "$SRC" archive "$FROZEN" | sudo -u <sandbox-user> tar -xp -C "$DEST" || exit 5
  # ignored test-group dirs: tests (V3-S1, V2-R2/R12/M..., sim sweeps) and the v2-set mutants read them.  tar -p keeps the worktree's MODES: file mode is part of the RULER_V3 hash.
  sudo -u <sandbox-user> mkdir -p "$DEST/data_v3/tracks" || exit 5
  for t in $TRACKS; do [ -d "$SRC/data_v3/tracks/$t" ] || { echo "missing test track dir $t"; exit 5; }
    sudo -u "$LEX" tar -C "$SRC/data_v3/tracks" -cf - "$t" | sudo -u <sandbox-user> tar -xpf - -C "$DEST/data_v3/tracks" || exit 5; done
  # directory modes are not hashed (integrity.scan hashes regular files); no chmod -R and no file mode is touched.
  echo "$FROZEN" > "$RO/FROZEN.txt"
}
pre_dirs() { # (every invocation) results dir for paddock + root-owned dir sanity
  chk_nolink "$RO" "$DEST" "$AUX" "$TMPD" "$PW"
  [ "$(stat -c '%U:%a' "$RO")" = "root:700" ] || { echo "$RO is not root:700: refusing"; exit 5; }
  chk_nolink "$PW/_junit" "$PW/mutation_v2set" "$PW/mutation_v2set/raw"
  install -d -m 700 -o paddock -g paddock "$PW" "$PW/_junit" "$PW/mutation_v2set" "$PW/mutation_v2set/raw" || exit 5
  [ "$(stat -c '%U' "$PW")" = paddock ] || { echo "$PW is not owned by paddock"; exit 5; }
}
bitident_check() { # M9: the recorded reference environment (params_v3/ENV_BITIDENT.json) must equal the paddock python's (conftest only WARNS, and --disable-warnings hides it)
  local o rc
  o=$(PX pre "$PYBIN" -I -B -c "import sys; sys.path.insert(0,'$DEST'); import ruler_v3.integrity as i; ok,cur,rec=i.bitident_status(); print('BITIDENT','OK' if ok else 'DIFF'); print(('current=%s recorded=%s' % (cur,rec)))" 2>&1); rc=$?
  { printf '%s\n' "$o" | head -5; [ "$rc" = 0 ] || echo "rc=$rc"; } > "$RO/bitident.txt"
  [ "$rc" = 0 ] && [ "$(head -1 "$RO/bitident.txt")" = "BITIDENT OK" ]
}
precheck() { # both rulers must say RULER OK with the frozen hash and the bit-identity environment must match, else no stage runs.  Sets PRE_MSG.
  local o3 o2 r3 r2
  o3=$(PX pre bash scripts/check_ruler_v3.sh 2>&1); r3=$?
  o2=$(PX pre bash scripts/check_ruler_v2.sh 2>&1); r2=$?
  printf 'v3 rc=%s %s\nv2 rc=%s %s\n' "$r3" "$o3" "$r2" "$o2" > "$RO/check_pre.log"
  if ! { [ "$r3" = 0 ] && [ "$o3" = "RULER OK $EXPECT_RULER_V3" ] && [ "$r2" = 0 ] && [ "$o2" = "RULER OK $EXPECT_RULER_V2" ]; }; then
    PRE_MSG="pre-run integrity check is not RULER OK (nothing else was run): v3 rc=$r3 [$(printf '%s' "$o3" | head -c 600)], v2 rc=$r2 [$(printf '%s' "$o2" | head -c 300)]"; tl "PRECHECK FAILED"; return 1; fi
  if ! bitident_check; then PRE_MSG="bit-identity environment differs from params_v3/ENV_BITIDENT.json or could not be read: $(head -3 "$RO/bitident.txt" | tr '\n' ' ' | head -c 700)"; tl "BITIDENT FAILED"; return 1; fi
  tl "PRECHECK ok (rulers + bit-identity)"; return 0
}

# =============================================================================================== stages (each returns its REAL rc)
st_suite()    { PX suite "$PYBIN" $PYT --junitxml=$PW/_junit/suite.xml ruler_v3/tests > $RO/suite.log 2>&1; }
st_tests_v3() { PX tv3 "$PYBIN" $PYT --junitxml=$PW/_junit/tests_v3.xml ruler_v3/tests_v3 > $RO/tests_v3.log 2>&1; local rc=$?
                rm -rf "$TMPD/paddock-numba-tv3"; return $rc; }
st_wall()     { waitquiet wall || { echo "load gate not met within ${QUIET_MAX_MIN} min: not measured" > "$RO/walltime.log"; return 7; }   # M6: a busy host is never measured
                PX wall "$PYBIN" -I -B scripts/v3/gcal_walltime.py $PW/gcal_walltime.json 5 > $RO/walltime.log 2>&1; }
st_v3mut()    { mkdir -p $DEST/.scratch; chown -h paddock:paddock $DEST/.scratch
                PX v3mut env MU_PY=$PYBIN V3MUT_OUT=$PW/mutants_v3.json "$PYBIN" -I -B scripts/v3/run_mutants.py > $RO/mutants_v3.log 2>&1; local rc=$?
                # M10: an id that matches nothing runs only the baseline (unmutated copy must still pass at the END: OOM / disk / environment drift would show here)
                PX v3mut env MU_PY=$PYBIN V3MUT_OUT=$PW/mutants_v3_baseline_only.json "$PYBIN" -I -B scripts/v3/run_mutants.py ZZZ > $RO/mutants_v3_post.log 2>&1; local rc2=$?
                echo "$rc2 $STAMP" > "$RO/rc.v3mut_post"
                rm -rf $DEST/.scratch "$TMPD/paddock-numba-v3mut"       # keep the hashed tree free of stray dirs; the rc above is NOT overwritten
                return $rc; }
# tar -xp matters: paddock's umask 022 would otherwise turn every 0664 file of the copy into 0644 = RULER MODIFIED for the whole candidate copy.
# The candidate has NO RULER_V3.sha256 (v2.1 precedent: unfrozen candidate export), else every mutant tree is MODIFIED and the scorer refuses to run.
# Check afterwards that it hashes to the frozen value (RULER CANDIDATE <hash>).
st_cand()     { PX cand bash -c "rm -rf $AUX/cand; mkdir -p $AUX/cand; cd $DEST && tar -cf - --exclude=./_out --exclude=./results_v2 --exclude=./data_aux --exclude=./RULER_V3.sha256 . | tar -xpf - -C $AUX/cand" > $RO/cand.log 2>&1 || return 1
                local o; o=$(RUNAS paddock "$AUX/cand" "$TMPD" "$AUX/numba-candchk" "$(dirname "$PYBIN")" "$PYBIN" -I -B ruler_v3/entry.py integrity --candidate 2>&1)
                echo "candidate hash: $o" >> "$RO/cand.log"
                [ "$o" = "RULER CANDIDATE $EXPECT_RULER_V3" ] || { echo "candidate copy does not hash to the frozen value" >> "$RO/cand.log"; return 1; }; }
V2ARGS="--cand $AUX/cand --work $AUX/mu --out $PW/mutation_v2set"
# round 5 (red-team 4, advice 5): a stage that is run again must never read a junit / json file left by an earlier, aborted run: the runner deletes each junit before it writes it, and these two stages
# start by deleting everything they are going to write (paddock-owned files, deleted as paddock).  st_confirm keeps the mutant junit files of st_v2mut (annotate reads them) and only drops conf_* / rep_*.
RAWD=$PW/mutation_v2set/raw
st_v2mut()    { PX v2mut find "$RAWD" "$PW/mutation_v2set" -maxdepth 1 -type f '(' -name '*.xml' -o -name '*.json' -o -name '*.txt' ')' -delete > $RO/mutants_v2set.log 2>&1 || return 1
                PX v2mut env MU_PY=$PYBIN MU_NUMBA=$AUX/numba_mu "$PYBIN" -I -B "$RUNNER_P" mutants $V2ARGS --jobs $JOBS >> $RO/mutants_v2set.log 2>&1; }
# confirm = (1) every failing cell on the CLEAN copy, (2) round 5 (M1): the same cells again on a FRESH mutant tree (`repro`): a kill is credible only if it fails there again with the same masked message
st_confirm()  { PX confirm find "$RAWD" -maxdepth 1 -type f '(' -name 'conf_*' -o -name 'rep_*' ')' -delete > $RO/confirm_v2set.log 2>&1 || return 1
                PX confirm rm -f "$PW/mutation_v2set/confirm.json" "$PW/mutation_v2set/repro.json" >> $RO/confirm_v2set.log 2>&1
                PX confirm env MU_PY=$PYBIN MU_NUMBA=$AUX/numba_mu "$PYBIN" -I -B "$RUNNER_P" confirm $V2ARGS --jobs $CONFIRM_JOBS >> $RO/confirm_v2set.log 2>&1; local rc=$?
                PX confirm env MU_PY=$PYBIN MU_NUMBA=$AUX/numba_mu "$PYBIN" -I -B "$RUNNER_P" repro $V2ARGS --jobs $CONFIRM_JOBS >> $RO/confirm_v2set.log 2>&1 || rc=1
                return $rc; }
# check may be run again (it measures nothing); an earlier NOT-OK result is kept in check_ruler.fail.log so a later OK cannot hide it (the summary judges both)
st_check()    { if [ -s "$RO/check_ruler.log" ] && ! { [ "$(sed -n 1p "$RO/check_ruler.log")" = "RULER OK $EXPECT_RULER_V3" ] && [ "$(sed -n 2p "$RO/check_ruler.log")" = rc=0 ] && [ "$(sed -n 3p "$RO/check_ruler.log")" = "RULER OK $EXPECT_RULER_V2" ] && [ "$(sed -n 4p "$RO/check_ruler.log")" = rc=0 ]; }; then
                  cat "$RO/check_ruler.log" >> "$RO/check_ruler.fail.log"; fi
                ( PX chk bash scripts/check_ruler_v3.sh; echo "rc=$?"; PX chk bash scripts/check_ruler_v2.sh; echo "rc=$?" ) > $RO/check_ruler.log 2>&1; return 0; }

# ---- <user> side (stages lexcells, lexmut): a <user>-owned archive copy (inside the project) + a <user>-owned SHORT tmp.  <user> can read <HOME> (V1_ARCHIVE).
lex_tree() { # build (once per invocation) and verify the <user>-owned archive copy of FROZEN; must itself be RULER OK
  [ "${LEX_TREE_READY:-0}" = 1 ] && return 0
  local t ck
  sudo -u "$LEX" rm -rf "$LEXBASE" "$LEXTMP"; sudo -u "$LEX" mkdir -p "$LEXTREE" || return 1; sudo -u "$LEX" install -d -m 700 "$LEXTMP" || return 1
  sudo -u "$LEX" bash -c "git -C '$SRC' archive '$FROZEN' | tar -xp -C '$LEXTREE'" || return 1
  for t in $TRACKS; do sudo -u "$LEX" cp -a "$SRC/data_v3/tracks/$t" "$LEXTREE/data_v3/tracks/$t" || return 1; done    # <user> copies <user>'s own files: owner is <user> either way
  ck=$(sudo -u "$LEX" bash "$LEXTREE/scripts/check_ruler_v3.sh" 2>&1)
  echo "<user> tree integrity: $ck" >> "$RO/lex_tree.log"
  [ "$ck" = "RULER OK $EXPECT_RULER_V3" ] || { echo "<user> tree is not RULER OK: not running" >> "$RO/lex_tree.log"; return 1; }
  LEX_TREE_READY=1; return 0
}
lex_cand() { # <user>-owned candidate copy (no RULER_V3.sha256; tar -xp keeps modes under <user>'s umask 002), checked against the frozen hash
  [ "${LEX_CAND_READY:-0}" = 1 ] && return 0
  local o
  lex_tree || return 1
  sudo -u "$LEX" bash -c "rm -rf '$LEXCAND'; mkdir -p '$LEXCAND'; cd '$LEXTREE' && tar -cf - --exclude=./_out --exclude=./results_v2 --exclude=./data_aux --exclude=./RULER_V3.sha256 . | tar -xpf - -C '$LEXCAND'" || return 1
  o=$(LC chk "$LEX_PY" -I -B ruler_v3/entry.py integrity --candidate 2>&1)
  echo "<user> candidate hash: $o" >> "$RO/lexmut.log"
  [ "$o" = "RULER CANDIDATE $EXPECT_RULER_V3" ] || { echo "<user> candidate copy does not hash to the frozen value" >> "$RO/lexmut.log"; return 1; }
  LEX_CAND_READY=1; return 0
}
# lexcells: the ENV_CELLS that failed as paddock, re-run as LEX.  Only ENV_CELLS are ever re-run, so nothing else can be excused here.
st_lexcells() {
  local ids="" c nid
  : > "$RO/lexcells.log"
  [ -f "$RO/suite.log" ] || { echo "no suite.log: stage suite must run first" >> "$RO/lexcells.log"; return 1; }
  for c in $ENV_CELLS; do
    nid=$(grep -F -- "$c FAILED" "$RO/suite.log" | head -1 | sed -E 's/ (FAILED|ERROR).*$//')
    [ -n "$nid" ] && ids="$ids $nid"
  done
  if [ -z "$ids" ]; then echo "none of the ENV_CELLS failed in the suite: nothing to re-run" >> "$RO/lexcells.log"; return 0; fi
  echo "cells:$ids" >> "$RO/lexcells.log"
  lex_tree || { tail -2 "$RO/lex_tree.log" >> "$RO/lexcells.log"; return 1; }
  tail -1 "$RO/lex_tree.log" >> "$RO/lexcells.log"
  mkdir -p "$RO/_junit_lex"
  # shellcheck disable=SC2086
  LX lexcells "$LEX_PY" $PYT --junitxml="$LEXTMP/lexcells.xml" $ids >> "$RO/lexcells.log" 2>&1
  local rc=$?
  [ -f "$LEXTMP/lexcells.xml" ] && cat "$LEXTMP/lexcells.xml" > "$RO/_junit_lex/lexcells.xml" && why lexcells "$RO/_junit_lex/lexcells.xml"
  return $rc
}
# lexmut (M1): v2-set mutants with no credible kill as paddock (every failing cell also fails on paddock's clean copy: cells that need <HOME>) are re-run as LEX on a
# <user>-owned candidate copy, serial; each chunk then gets its own serial confirm on <user>'s clean copy.  Credible = a killer cell fails on the <user> mutant tree AND passes on <user>'s clean tree.
st_lexmut() {
  local lost chunk k=0 j src rc=0 L="$RO/lexmut.log"
  : > "$L"
  lost=$(PL lost "$PW/mutation_v2set") || { echo "cannot determine the lost mutants (mutants.json / confirm.json missing or unreadable)" >> "$L"; return 1; }
  if [ -z "$lost" ]; then echo "no lost mutants: nothing to re-run as $LEX" >> "$L"; return 0; fi
  echo "lost (no credible kill as paddock): $lost" >> "$L"
  lex_cand || return 1
  sudo -u "$LEX" rm -rf "$LEXOUT"
  # shellcheck disable=SC2086
  set -- $lost
  while [ $# -gt 0 ]; do
    k=$((k+1)); chunk=""; for j in $(seq 1 "$LEXMUT_CHUNK"); do [ $# -gt 0 ] && { chunk="$chunk $1"; shift; }; done
    src="mutants_$(echo $chunk | tr ' ' '_').json"                       # run_mutants_v2set.py names its output after the labels
    echo "##### chunk $k:$chunk" >> "$L"
    # shellcheck disable=SC2086
    LX lexmut env MU_PY=$LEX_PY MU_NUMBA=$LEXTMP/numba_mu "$LEX_PY" -I -B "$RUNNER_L" mutants $chunk --cand $LEXCAND --work $LEXBASE/mu --out $LEXOUT/c$k --jobs $LEXMUT_JOBS >> "$L" 2>&1 || rc=1
    LX lexmut env MU_PY=$LEX_PY MU_NUMBA=$LEXTMP/numba_mu MU_SRC=$src "$LEX_PY" -I -B "$RUNNER_L" confirm --cand $LEXCAND --work $LEXBASE/mu --out $LEXOUT/c$k --jobs 1 >> "$L" 2>&1 || rc=1
    # round 5 (M1): the same cells again on a fresh mutant tree (only these chunk labels); a <user> kill that does not reproduce is no credible kill, and then lexmut is INVALID
    LX lexmut env MU_PY=$LEX_PY MU_NUMBA=$LEXTMP/numba_mu MU_SRC=$src "$LEX_PY" -I -B "$RUNNER_L" repro $chunk --cand $LEXCAND --work $LEXBASE/mu --out $LEXOUT/c$k --jobs 1 >> "$L" 2>&1 || rc=1
  done
  PL harvest "$LEXOUT" "$RO/lexmut" >> "$L" 2>&1 || rc=1                  # scrubbed copies only (tail / reason fields dropped)
  sudo -u "$LEX" bash -c "find '$LEXOUT' -name raw -type d -prune -exec rm -rf {} +"   # raw pytest tails may hold test values
  return $rc
}
# s4retry (M5): a V2-S4 cell compares /tmp, /dev/shm ... before/after and fails when OTHER processes write there.  Only cells whose failure message lists nothing but
# pre-registered foreign paths are re-run (as paddock, at most S4_MAX_RETRY times, each time after the load gate); a real isolation defect fails every attempt.
st_s4retry() {
  local ids k L="$RO/s4retry.log" used last
  # round 4: attempts are counted over ALL invocations (a run that ended rc=7 may be re-run).  One s4retry_<k>.ids file = one attempt that was really started (written after the gates).
  used=$(find "$RO" -maxdepth 1 -name 's4retry_*.ids' | wc -l)
  if [ "$used" = 0 ]; then
    : > "$L"; find "$RO" -maxdepth 1 -name 's4retry_*' -delete        # (no globbing here: set -f) first invocation: forget stale files
    ids=$(PL s4ids "$RO" | tr '\n' ' ')
    if [ -z "$ids" ]; then echo "no V2-S4 cell with a foreign-path-only failure in the suite: nothing to re-run" >> "$L"; return 0; fi
  else
    last=$(find "$RO" -maxdepth 1 -name 's4retry_*.ids' | sed -E 's/.*s4retry_([0-9]+)\.ids$/\1/' | sort -n | tail -1)
    echo "##### continuing: $used attempt(s) already started (last: $last); at most $S4_MAX_RETRY in total" >> "$L"
    # an attempt that was cut off before it was judged is judged now from what it left (a partial log gives UNKNOWN = stop)
    [ -f "$RO/s4retry_$last.verdict" ] || { why "s4retry_$last" "$PW/_junit/s4retry_$last.xml"; PL s4attempt "$RO" "$last" > /dev/null; }
    if grep -qE '^(NONFOREIGN|UNKNOWN) ' "$RO/s4retry_$last.verdict" 2>/dev/null; then echo "the last attempt failed for a non-foreign / unknown reason: stop" >> "$L"; return 1; fi
    ids=$(grep '^FOREIGN ' "$RO/s4retry_$last.verdict" 2>/dev/null | cut -d' ' -f2- | tr '\n' ' ')
    if [ -z "$ids" ]; then echo "every cell passed in the earlier attempt(s): nothing to re-run" >> "$L"; return 0; fi
  fi
  if [ "$used" -ge "$S4_MAX_RETRY" ]; then echo "attempt budget S4_MAX_RETRY=$S4_MAX_RETRY already used: no further attempt" >> "$L"; return 1; fi
  for k in $(seq $((used + 1)) "$S4_MAX_RETRY"); do
    echo "##### attempt $k of: $ids" >> "$L"
    waitmem s4retry
    waitquiet "s4retry attempt $k" || { echo "load gate not met: attempt $k not run (stage rc=7; it may be re-run later, the attempts already used still count)" >> "$L"; return 7; }
    echo "$ids" > "$RO/s4retry_$k.ids"
    # shellcheck disable=SC2086
    PX s4r "$PYBIN" $PYT --junitxml=$PW/_junit/s4retry_$k.xml $ids > "$RO/s4retry_$k.log" 2>&1
    why "s4retry_$k" "$PW/_junit/s4retry_$k.xml"
    cat "$RO/s4retry_$k.log" >> "$L"
    ids=$(PL s4attempt "$RO" "$k"); local arc=$?               # arc 0 = every cell PASSED; ids = cells that failed again on foreign paths only (worth another attempt)
    [ "$arc" = 0 ] && return 0
    [ -z "$ids" ] && return 1                                     # something failed for a non-foreign / unknown reason: stop, the summary judges it
  done
  return 1
}

# =============================================================================================== smoke (7-14 min): exercises prep, systemd-run/sudo paths, <sandbox-user>, <user>, persist; never prints RESULT:
smoke() {
  local fail="" o t0 rc
  echo "SMOKE: host $(uptime | sed 's/.*load/load/') ; $(free -m | awk '/Mem:/{printf "available %d MiB of %d MiB", $7, $2}') ; swap used $(free -m | awk '/Swap:/{print $3}') MiB"
  echo "SMOKE: python for paddock: $PYBIN"
  PX pre "$PYBIN" -I -c "import sys,numba,numpy;print('SMOKE: sys.executable',sys.executable,'| prefix',sys.prefix,'| python',sys.version.split()[0],'| numba',numba.__version__,'| numpy',numpy.__version__)" || fail="$fail paddock python unusable;"
  echo "SMOKE: python for <user>: $LEX_PY"
  sudo -u "$LEX" "$LEX_PY" -I -c "import sys;print('SMOKE: <user> prefix',sys.prefix,'| python',sys.version.split()[0])" || fail="$fail <user> python unusable;"
  echo "SMOKE: bit-identity: $(head -1 "$RO/bitident.txt")"
  # paddock candidate copy (also checks the candidate hash) and the V2-R8 group, serial: the group that was unexplained in the diagnosis
  t0=$(date +%s); st_cand; rc=$?; echo "SMOKE: paddock candidate copy rc=$rc ($(( $(date +%s) - t0 ))s): $(tail -1 "$RO/cand.log")"; [ $rc = 0 ] || fail="$fail candidate copy failed;"
  if [ $rc = 0 ]; then
    t0=$(date +%s); rm -rf "$PW/smoke"
    PX smoke env MU_PY=$PYBIN MU_NUMBA=$AUX/numba_mu "$PYBIN" -I -B "$RUNNER_P" control V2-R8 --cand $AUX/cand --work $AUX/mu_smoke --out $PW/smoke --jobs 1 > "$RO/smoke_r8.log" 2>&1; rc=$?
    o=$(PL smokeres "$PW/smoke/control.json" 2>/dev/null); echo "SMOKE: paddock V2-R8 group on the clean candidate, --jobs 1: rc=$rc ($(( $(date +%s) - t0 ))s) $o"
    [ $rc = 0 ] && [ "${o%% *}" = passed ] || fail="$fail V2-R8 group did not pass as paddock (see $RO/smoke_r8.log);"
    PX smoke rm -rf "$AUX/mu_smoke"
  fi
  # round 5 (M2-A): isolation must be real and V2-S4 must still see things inside it.  ANY of the following failing is SMOKE: FAIL (no NOTE any more).
  CUR_STAGE=smoke
  echo "SMOKE: isolation: $(tail -1 "$RO/iso.log" | cut -d' ' -f3- | cut -c1-420)"
  grep -q 'ISO_OK' "$RO/iso.log" 2>/dev/null && [ ! -e "$RO/ISO_FAILED" ] || fail="$fail private mount namespace not established (iso.log);"
  # (a) the two V2-S4 cells that failed on the shared /tmp, as paddock, inside the namespace: both must PASS ('foreign' is not excused any more: the namespace hides foreign writers)
  t0=$(date +%s); rm -f "$PW/_junit/smoke_s4.xml"
  PX smoke "$PYBIN" $PYT --junitxml=$PW/_junit/smoke_s4.xml 'ruler_v3/tests/test_s_runtime.py::test_V2_S4_controller_isolation[controller_isolation]' 'ruler_v3/tests/test_s_runtime.py::test_V2_S4_controller_isolation[landlock_write]' > "$RO/smoke_s4.log" 2>&1
  o=$(PL smokes4 "$PW/_junit/smoke_s4.xml" 2>/dev/null); local s4v=${o%% *} s4m=${o#* }; [ "$o" = "$s4v" ] && s4m=""
  echo "SMOKE: paddock V2-S4[controller_isolation] + V2-S4[landlock_write] inside the namespace: ${s4v:-fail} ${s4m} ($(( $(date +%s) - t0 ))s)"
  { [ "$s4v" = pass ] && [ "$s4m" = 2 ]; } || fail="$fail V2-S4[controller_isolation] and/or V2-S4[landlock_write] did not both pass inside the namespace (${s4v:-fail} ${s4m:-no reason});"
  # (b) positive control: the snapshot machinery of V2-S4 sees files written into the three private directories and never sees the host's marker files
  t0=$(date +%s)
  o=$(PX smoke "$PYBIN" -I -B -c 'import os, sys
sys.path.insert(0, sys.argv[1]); os.environ["PADDOCK_SNAPSHOT_HOME"] = sys.argv[2]; os.makedirs(sys.argv[2], exist_ok=True)
from ruler_v3 import snapshot
ps = [os.path.join(d, "p9probe-%d" % os.getpid()) for d in ("/tmp", "/var/tmp", "/dev/shm")]
b = snapshot.take()
host_marks = [k for k in b if os.path.basename(k).startswith(".p9iso-mk-")]
for q in ps: open(q, "w").write("x")
a = snapshot.take(); added, mod, ign = snapshot.diff(b, a)
for q in ps: os.remove(q)
print("PROBE", "ok" if all(q in added for q in ps) and not host_marks else "BAD", "seen=%d/3 host_markers_in_snapshot=%d" % (sum(q in added for q in ps), len(host_marks)))' "$DEST" "$TMPD/p9probe-home" 2>&1 | tail -1)
  echo "SMOKE: V2-S4 snapshot probe inside the namespace: $o ($(( $(date +%s) - t0 ))s)"
  case $o in "PROBE ok "*) ;; *) fail="$fail snapshot probe: V2-S4 would not see writes in the private directories (or sees host markers): $o;";; esac
  PX smoke rm -rf "$TMPD/p9probe-home"
  # (c) an existing mutant that only V2-S4 kills (MU75: seccomp filter broken) through the whole chain inside the namespace: mutants -> confirm (clean copy) -> repro (fresh mutant tree) -> credible?
  if [ -d "$AUX/cand" ]; then
    t0=$(date +%s); PX smoke rm -rf "$PW/smoke_mu" "$AUX/mu_smoke2"
    local MA="--cand $AUX/cand --work $AUX/mu_smoke2 --out $PW/smoke_mu"
    PX smoke env MU_PY=$PYBIN MU_NUMBA=$AUX/numba_mu "$PYBIN" -I -B "$RUNNER_P" mutants MU75 $MA --jobs 1 > "$RO/smoke_mu.log" 2>&1
    PX smoke env MU_PY=$PYBIN MU_NUMBA=$AUX/numba_mu MU_SRC=mutants_MU75.json "$PYBIN" -I -B "$RUNNER_P" confirm $MA --jobs 1 >> "$RO/smoke_mu.log" 2>&1
    PX smoke env MU_PY=$PYBIN MU_NUMBA=$AUX/numba_mu MU_SRC=mutants_MU75.json "$PYBIN" -I -B "$RUNNER_P" repro MU75 $MA --jobs 1 >> "$RO/smoke_mu.log" 2>&1
    o=$(PL smokemut "$PW/smoke_mu" MU75 2>/dev/null)
    echo "SMOKE: S4-only mutant MU75 inside the namespace (mutants, confirm, repro): ${o:-no answer} ($(( $(date +%s) - t0 ))s)"
    case $o in "credible "*) ;; *) fail="$fail S4-only mutant MU75 was not a credible kill inside the namespace (${o:-no answer}): V2-S4 may have gone blind;";; esac
    PX smoke rm -rf "$AUX/mu_smoke2"
  fi
  # <user> path: archive copy + candidate copy + python start (no long test)
  LEX_TREE_READY=0; LEX_CAND_READY=0; : > "$RO/lexmut.log"; : > "$RO/lexcells.log"
  t0=$(date +%s); if lex_cand; then echo "SMOKE: <user> archive copy RULER OK and <user> candidate copy hashes to the frozen value ($(( $(date +%s) - t0 ))s)"; else fail="$fail <user> tree / candidate failed ($(tail -n 2 "$RO/lexmut.log" "$RO/lex_tree.log" 2>/dev/null | tr '\n' ' '));"; fi
  LC smoke "$LEX_PY" -I -B -c "import sys,tempfile,os;print('SMOKE: <user> run ok, tmp', tempfile.gettempdir(), 'len', len(tempfile.gettempdir()))" || fail="$fail <user> run path failed;"
  sudo -u "$LEX" rm -rf "$LEXBASE" "$LEXTMP"
  persist; [ -d "$KEEP" ] && echo "SMOKE: persist ok -> $KEEP" || fail="$fail persist failed;"
  echo "SMOKE: nothing here counts as a result; the full run needs no FORCE (it reuses $DEST), FORCE=1 rebuilds it"
  if [ -z "$fail" ]; then echo "SMOKE: OK"; return 0; fi
  echo "SMOKE: FAIL$fail"; return 1
}

# =============================================================================================== main
main() {
  [ "$(id -u)" = 0 ] || { echo "run with sudo (needs root for: sudo -u <sandbox-user>, systemd-run --scope)"; exit 2; }
  LEX=${SUDO_USER:-<user>}
  id paddock >/dev/null 2>&1 || { echo "no sandbox account"; exit 2; }
  local a swap_used mode=full s rest
  unset ISO_MOUNTINFO_TEST ISO_ROOTS_TEST ISO_HOLD_PARENT_TEST ISO_WR_T ISO_WR_V ISO_WR_S       # dry-run hooks must never reach a real run
  for s in "$@"; do case $s in smoke) STAGES=smoke;; --force) FORCE=1;; *) echo "unknown argument $s"; exit 2;; esac; done
  for s in $STAGES; do case " $REQUIRED_STAGES prep smoke " in *" $s "*) ;; *) echo "unknown stage $s"; exit 2;; esac; done
  [ "$STAGES" = smoke ] && mode=smoke
  case " $STAGES " in *" smoke "*) [ "$STAGES" = smoke ] || { echo "stage smoke must be run alone"; exit 2; };; esac
  echo "P9 final re-run: mode=$mode STAGES='$STAGES' FORCE=${FORCE:-0} user=$LEX   (reminder: only wall and s4retry wait, up to ${QUIET_MAX_MIN} min per wait, for 1-min load < $LOAD_MAX; every stage waits up to 30 min for >= 8 GiB available memory; every test runs in a private /tmp, /var/tmp, /dev/shm; run in tmux)"
  echo "host now: $(uptime | sed 's/.*load/load/') ; $(free -m | awk '/Mem:/{printf "available %d MiB", $7}')"
  [ -z "$OVR" ] || echo "WARNING: pre-registered parameters overridden from the environment:$OVR  (the summary will be INVALID)"
  selfcheck || exit 5
  echo "HEAD $H ; script blob $SELFBLOB ; criteria blob $CRITBLOB ; runner blob $RUNBLOB ; FROZEN $FROZEN ; stamp $STAMP"
  a=$(free -m | awk '/Mem:/{print $7}'); [ "$a" -ge 8192 ] || { echo "available RAM ${a}MiB < 8192MiB: not starting"; exit 3; }
  swap_used=$(free -m | awk '/Swap:/{print $3}'); [ "$swap_used" -lt 6000 ] || echo "WARNING: swap used ${swap_used}MiB (host is loaded; results may be flaky, V2-S4/timing)"
  # ---- python for paddock: v2 used <SANDBOX_REPO>/.venv (paddock cannot read <HOME>: o=--- on <HOME>) ----
  if [ -z "${PYBIN:-}" ]; then
    PYBIN=<SANDBOX_REPO>/.venv/bin/python
    if ! sudo -u <sandbox-user> -H "$PYBIN" -I -c "import numba,numpy,scipy,pytest,yaml" 2>/dev/null; then
      echo "paddock's own venv unusable; copying <user>'s .venv (889M, include-system-site-packages) to /tmp/v3final_venv"
      [ -d /tmp/v3final_venv ] || { cp -a "$SRC/../../../.venv" /tmp/v3final_venv && chmod -R a+rX /tmp/v3final_venv; } || exit 4
      PYBIN=/tmp/v3final_venv/bin/python
    fi
  fi
  sudo -u <sandbox-user> -H "$PYBIN" -I -c "import numba,numpy,scipy,pytest,yaml,sys;print('python ok',sys.version.split()[0],'numba',numba.__version__,'| prefix',sys.prefix)" || { echo "PYBIN=$PYBIN unusable"; exit 4; }
  LEX_PY=${LEX_PY:-"$(cd "$SRC/../../.." && pwd)/.venv/bin/python"}
  [ -x "$LEX_PY" ] || { echo "LEX_PY=$LEX_PY not executable"; exit 4; }
  sudo -u "$LEX" mkdir -p "$KEEPBASE" || exit 4
  export EXPECT_SUITE EXPECT_TV3 EXPECT_V3MUT EXPECT_V2MUT_MIN ALLOW_V3_SURVIVORS ENV_CELLS EXPECT_RULER_V3 EXPECT_RULER_V2 FOREIGN_PATHS S4_MAX_RETRY REQUIRED_STAGES OVR RO PW STAMP STAGES SELF

  # prep (fresh archive) runs when /tmp/v3final is missing, or FORCE=1, or "prep" is listed in STAGES; otherwise the existing tree is reused
  if [ ! -e "$DEST" ] || [ "${FORCE:-0}" = 1 ]; then prep; else case " $STAGES " in *" prep "*) FORCE=1; prep;; esac; fi
  [ -f "$RO/FROZEN.txt" ] && [ "$(cat "$RO/FROZEN.txt")" = "$FROZEN" ] || { echo "$DEST was not prepared from FROZEN=$FROZEN by this script: use FORCE=1"; exit 5; }
  pre_dirs; write_aux
  g show "$H:scripts/v3/run_mutants_v2set.py" | install -m 644 /dev/stdin "$RUNNER_P" && [ "$(git hash-object "$RUNNER_P")" = "$RUNBLOB" ] || { echo "cannot install the runner at $RUNNER_P (or it is not the HEAD blob)"; exit 5; }   # round 6 (M1): exactly the HEAD blob, every start (not written into $DEST)
  printf 'FROZEN=%s\nHEAD=%s\nscript_blob=%s\ncriteria_blob=%s\nrunner_blob=%s\n' "$FROZEN" "$H" "$SELFBLOB" "$CRITBLOB" "$RUNBLOB" > "$RO/SELF.txt"
  printf 'CONFIRM_JOBS=%s JOBS=%s LEXMUT_JOBS=%s LOAD_MAX=%s QUIET_MAX_MIN=%s S4_MAX_RETRY=%s FOREIGN_PATHS=%s ALLOW_V3_SURVIVORS=%s EXPECT=%s/%s/%s/%s\n' \
    "$CONFIRM_JOBS" "$JOBS" "$LEXMUT_JOBS" "$LOAD_MAX" "$QUIET_MAX_MIN" "$S4_MAX_RETRY" "$FOREIGN_PATHS" "$ALLOW_V3_SURVIVORS" "$EXPECT_SUITE" "$EXPECT_TV3" "$EXPECT_V3MUT" "$EXPECT_V2MUT_MIN" > "$RO/params.txt"
  # round 5 (M3): refuse BEFORE anything runs when STAGES contains a stage that is already finished in this round (the summary would end INVALID hours later), or the round state is from another HEAD/script
  if [ "$mode" != smoke ]; then
    o=$(PL stagecheck) || { echo "$o"; exit 5; }
  fi
  # round 5 (M2-A): the private mount namespace is created and VERIFIED before the first test; if it cannot be, nothing is run (no fallback to a shared /tmp)
  trap iso_cleanup EXIT
  if ! iso_gate; then
    persist
    if [ "$mode" = smoke ]; then echo "SMOKE: FAIL private mount namespace not established: $ISO_ERR"; else { echo "RESULT: INVALID"; echo "  - private mount namespace not established or not verified (nothing was run; no fallback to a shared /tmp): $ISO_ERR"; } | tee "$RO/summary.txt"; fi
    echo "logs kept in: $KEEP"; exit 8
  fi
  tl "START mode=$mode stages='$STAGES' PYBIN=$PYBIN"
  clean_pyc
  if ! precheck; then
    persist
    if [ "$mode" = smoke ]; then echo "SMOKE: FAIL $PRE_MSG"; else { echo "RESULT: INVALID"; echo "  - $PRE_MSG"; } | tee "$RO/summary.txt"; fi
    echo "logs kept in: $KEEP"; exit 6
  fi
  if [ "$mode" = smoke ]; then smoke; rc=$?; echo "logs kept in: $KEEP"; exit $rc; fi
  rest=$STAGES
  for s in $STAGES; do
    STAGES_LEFT=$rest; rest=${rest#"$s"}; rest=${rest# }                # what is still to run if the memory gate stops us before $s (printed by waitmem)
    [ "$s" = prep ] && continue; stage "$s" "st_$s"
  done
  # round 5 (advice 2): a wall / s4retry run AFTER the first check is not covered by the post-run check: verify again automatically (check measures nothing and may be repeated)
  case " $STAGES " in *" check "*) ;; *)
    case " $STAGES " in *" wall "*|*" s4retry "*) [ -f "$RO/rc.check" ] && { STAGES_LEFT=check; stage check st_check; tl "auto re-check after a late wall / s4retry run"; };; esac;; esac
  tl "ALL DONE (stages run now: $STAGES)"
  PL summary | tee "$RO/summary.txt"
  persist
  # the <user> working copies (about 4-6 GB) are removed once both <user> stages finished with rc 0
  if [ "$(cut -d' ' -f1 "$RO/rc.lexcells" 2>/dev/null)" = 0 ] && [ "$(cut -d' ' -f1 "$RO/rc.lexmut" 2>/dev/null)" = 0 ]; then sudo -u "$LEX" rm -rf "$LEXBASE" "$LEXTMP"; fi
  echo "logs kept in: $KEEP   (full results: $RO root-only and $PW paddock-only; raw junit / mutation_v2set/raw hold raw output: do not read)"
}
if [ "${BASH_SOURCE[0]}" = "$0" ]; then main "$@"; fi          # sourcing the file only defines the functions (dry runs)
