#!/usr/bin/env python3
r"""QAQC R14-FLAKE-1 iter1 — scratch-worktree mutation probe (evidence script).

Operates ONLY on a scratch `git worktree` copy at 907422f under
C:\Users\jmc53\AppData\Local\Temp\opencode\ (never on the main working tree).

Modes (applied to <worktree>/tests/test_remediation_r14.py, which must already
hold the NEW coder test file):
  instrument — insert a print of the observed llm_max_in_flight values after
               the two legs, so one -s run shows the real maxima.
  mutate     — C1 non-vacuity mutation: force the "parallel" leg's gh.run to
               --workers 1 while KEEPING its w4 tag (decoupled via a tag
               parameter), and DELETE the two pre-existing thread-count
               assertions, so ONLY the new in-flight assertions remain.
               Expected: FAIL at `assert parallel_stats["llm_max_in_flight"] > 1`
               -> `assert 1 > 1`.
  mutate_keepthreads — same forced-serial but KEEP the thread-count asserts
               (shows the pre-existing asserts also fire: `assert 1 > 1`).
  restore    — re-copy the pristine NEW test file from the main tree.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

MAIN = Path(r"O:\Data\Programming\Github\Dataset Harvester")
WT = Path(r"C:\Users\jmc53\AppData\Local\Temp\opencode\dh_qaqc_r14_907422f")
TEST_REL = Path("tests/test_remediation_r14.py")

SIG = "    def timed_run(workers: int) -> Tuple[float, Dict[str, Any]]:"
TAG = '        cfg_path = _sim_config(tmp_path, f"w{workers}")'
PARLEG = "    parallel_wall, parallel_stats = timed_run(4)"
THREAD_S = '    assert len(serial_stats["llm_thread_names"]) == 1'
THREAD_P = '    assert len(parallel_stats["llm_thread_names"]) > 1'
INFLIGHT_P = '    assert parallel_stats["llm_max_in_flight"] > 1'


def apply(mode: str) -> None:
    dst = WT / TEST_REL
    src = MAIN / TEST_REL
    if mode == "restore":
        shutil.copyfile(src, dst)
        print("restored pristine NEW test file into worktree")
        return
    text = dst.read_text(encoding="utf-8")
    if mode == "instrument":
        assert PARLEG in text
        text = text.replace(
            PARLEG,
            PARLEG + '\n    print(f"QAQC in-flight max: serial='
            '{serial_stats["llm_max_in_flight"]} parallel='
            '{parallel_stats["llm_max_in_flight"]}")',
            1,
        )
    elif mode in ("mutate", "mutate_keepthreads"):
        assert SIG in text and TAG in text and PARLEG in text
        text = text.replace(
            SIG,
            "    def timed_run(workers: int, tag: str = \"\") -> Tuple[float, Dict[str, Any]]:",
            1,
        )
        text = text.replace(
            TAG,
            '        cfg_path = _sim_config(tmp_path, tag or f"w{workers}")',
            1,
        )
        text = text.replace(
            PARLEG,
            '    parallel_wall, parallel_stats = timed_run(1, tag="w4")  # MUTATION: forced serial, tag kept',
            1,
        )
        if mode == "mutate":
            assert THREAD_S in text and THREAD_P in text
            text = text.replace(THREAD_S + "\n", "", 1)
            text = text.replace(THREAD_P + "\n", "", 1)
            print("mutation: thread-count asserts REMOVED; only in-flight asserts remain")
        else:
            print("mutation: thread-count asserts KEPT")
    else:
        raise SystemExit(f"unknown mode {mode}")
    dst.write_text(text, encoding="utf-8", newline="\n")
    print(f"mode={mode} applied to {dst}")


if __name__ == "__main__":
    apply(sys.argv[1] if len(sys.argv) > 1 else "instrument")
