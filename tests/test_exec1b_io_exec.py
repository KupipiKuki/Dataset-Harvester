"""Regression tests for EXEC-1B (opt-in I/O-harness execution verifier, stage B).

Handoff: handoffs/EXEC-1B_coder_handoff.md (criteria B1-B12, verbatim). The
verifier is OPT-IN via the category `verifier: python_io_exec` spelling; the
defaults never execute anything. All fixtures here are CRAFTED — the suite
never executes real corpus code (the corpus only enters through the harness at
operator runtime, under the pilot-first rail).

Coverage map:
- B1  registration (spelling -> io_exec -> _freshness_io_exec), defaults
      UNCHANGED, validate_config accepts via the map, error message names the
      new spelling; the unconfigured run records NO executed_test_stats /
      manifest key (in-suite half of the byte-identity proof — the out-of-
      process half is the base-worktree harness in the coder report).
- B2  non-io_pairs payloads pass through (True, []) with ZERO subprocess
      spawn (spy-pinned, all four other classes).
- B3  constants pinned (EXEC-1B-BATCH: the record budget is the SOLE
      bound — the per-pair constant is GONE); the actual subprocess call
      shape: [sys.executable, -I, -B, driver.py, candidate.py,
      inputs.json] — ONE child per record — minimal scrubbed env
      (SYSTEMROOT-only on Windows, empty elsewhere), cwd = the isolated
      temp dir, DEVNULL stdin, record-budget timeout; real child proves
      -I interpreter flags; temp dirs removed after every record.
- B4  static pre-gate: every rejection family, "pre-gate: " reason prefix,
      zero execution (spy), and the would-write payload leaves NO file.
      Iteration-2 RC4 arms pinned here: .modules attribute rejection,
      attribute-form forbidden-call rejection, and a legitimate-program
      no-over-rejection control.
- B5  verdict semantics: all-match, mismatch (bounded reason naming the pair
      index + truncated expected/got), crash/non-zero exit, budget
      exhaustion (reason names pairs completed/total, zero spawn), the
      verbatim normalization expression on BOTH sides.
- B6  stats: sink lifecycle, explicit zeros, sparse schema_json key gated
      on strategy+attempted, manifest end position, rewritten each scan,
      direct callers never leak into recordings; INFORMATIONAL ONLY.
- B7  no new record fields; staging bytes invariant; surface sha; taxonomy
      frozen at 11; SCHEMA_VERSION stays 11.
- B8  HARVESTER_VERSION == "0.10.0-exec1c".
- BATCH (EXEC-1B-BATCH, owner decision 2026-12-14): one child per
      record runs all pairs through the fixed in-process driver; the
      JSONL protocol, per-pair fresh globals/builtins/stdio, exit
      semantics, argv/stdin per pair, expected-outputs-never-in-child,
      the frame/introspection gate arm, batch timeout semantics (partial
      stdout kept, timeouts counted) and the zero-budget pre-spawn
      guard are pinned in the EXEC-1B-BATCH section at the bottom.
- REFINE (EXEC-1B-REFINE) F5 allowlist expansion (time/operator/array,
  tkinter stays out) and F2 SyntaxWarning suppression on the static
  ast calls — both pinned at the bottom of this file.

No network access (HfApi/ask_gemma_schema_map/hf_load_dataset monkeypatched).
Writes only under tmp_path and the harness's own temp dirs; every real
subprocess is timeout-bounded; no orphan processes or temp dirs after the
suite (pinned here and re-checked in the coder battery).
"""

import ast
import json
import shutil
import subprocess as subprocess_mod
import sys
import warnings
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import gemma_dataset_harvester as gh
from gemma_dataset_harvester import HarvesterStateDB, harvest_category

# ---------------------------------------------------------------- fixtures
# Uppercase program — the architect-verified corpus shape (stdin via
# input(), stdout via print()).
CODE_UPPER = "s = input()\nprint(s.upper())\n"
CODE_LOWER = "s = input()\nprint(s.lower())\n"
CODE_SUM_N = "n = int(input())\ntotal = 0\nfor _ in range(n):\n    total += int(input())\nprint(total)\n"
CODE_CRASH = "s = input()\nraise RuntimeError('boom')\n"
CODE_BUSY = "while True:\n    pass\n"
CODE_SYNTAX_BAD = "def broken(:\n    pass\n"
CODE_FLAGS = (
    "import sys\n"
    "print('%d %d %d %d' % (sys.flags.no_user_site, sys.flags.ignore_environment,"
    " sys.flags.safe_path, sys.dont_write_bytecode))\n"
)
CODE_CAP = "s = input()\nprint(s.capitalize())\n"
CODE_LOOP_ARGV = "import sys\nprint('ok')\n"
CODE_WRITE_FILE_TMPL = "f = open({path!r}, 'w')\nf.write('pwned')\nf.close()\nprint('done')\n"
CODE_IMPORT_OS = "import os\nprint(os.getcwd())\n"
CODE_FROM_PATHLIB = "from pathlib import Path\nprint(Path('.'))\n"
CODE_EXEC_CALL = "s = input()\nexec('x = 1')\nprint(x)\n"
CODE_EVAL_CALL = "s = input()\nprint(eval('1 + 1'))\n"
CODE_GETATTR = "class T:\n    v = 1\ns = input()\nprint(getattr(T, 'v'))\n"
CODE_DUNDER = "s = input()\nprint((1).__class__)\n"
CODE_OS_NAME_REF = "print(os.listdir('.'))\n"  # os referenced without import
CODE_RELATIVE_IMPORT = "from . import something\nprint(something)\n"
# RC4 (iter-2) payloads: the two cheapest gate escapes, now closed.
CODE_SYS_MODULES = "import sys\nnt = sys.modules['nt']\nnt.abort()\n"
CODE_ATTR_EVAL = (
    "class Holder:\n"
    "    def eval(self, text):\n"
    "        return text.upper()\n"
    "h = Holder()\nprint(h.eval(input()))\n"
)
# Legitimate allowlisted program (attribute touches that must NOT trip the
# hardened arms): stdin, math, sys.version_info.
CODE_LEGIT_PROGRAM = (
    "import sys\nimport math\n"
    "n = int(input())\n"
    "print('%d %d %d' % (n, math.isqrt(n), sys.version_info.major))\n"
)


def pair(in_text: str, out_text: str) -> str:
    """One stringified io_pair element, exactly the corpus shape."""
    return repr({"input": in_text, "output": out_text})


# ---------------------------------------------------------------- fakes
@dataclass
class _Card:
    license: Any = None


@dataclass
class _DS:
    id: str
    sha: str
    last_modified: str
    gated: bool = False
    license: Any = None
    card_data: Any = None


class _EnrichedAPI:
    def __init__(self, items: List[_DS]):
        self.items = items

    def list_datasets(self, search: Any = None, sort: Any = None, limit: Any = None,
                      expand: Optional[List[str]] = None) -> List[_DS]:
        return list(self.items)


TEST_MAP = {
    "accept": True,
    "reason": "code column with tests column",
    "header_col": None,
    "target_col": "content",
    "test_col": "tests",
    "is_raw_code_file": False,
}


def _cfg(tmp_path: Path, tag: str, max_samples: int = 50) -> Dict[str, Any]:
    return {
        "top_k": 5,
        "max_samples_per_dataset": max_samples,
        "eval_holdout_ratio": 0.25,
        "output_dir": str(tmp_path / f"out-{tag}"),
        "state_db": str(tmp_path / f"state-{tag}.db"),
        "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "local"},
    }


def _db(tmp_path: Path, tag: str) -> HarvesterStateDB:
    return HarvesterStateDB(str(tmp_path / f"state-{tag}.db"))


def _patch_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(gh, "ask_gemma_schema_map", lambda **kwargs: dict(TEST_MAP))


def _payload(db: HarvesterStateDB, ds_id: str, category: str = "python") -> Dict[str, Any]:
    return json.loads(db.dataset_row(ds_id, category)["schema_json"])


def _record(code: str, payload: List[str]) -> Dict[str, Any]:
    return {"full_code": code, "unit_tests": payload}


def _proto(results: List[Dict[str, Any]]) -> bytes:
    """The child's JSONL protocol payload for a per-pair spec (the
    batched driver's real-stdout shape: one {"index", "returncode",
    "stdout", "stderr"} object per completed pair)."""
    return b"".join(
        (
            json.dumps(
                {
                    "index": index,
                    "returncode": item.get("returncode", 0),
                    "stdout": item.get("stdout", ""),
                    "stderr": item.get("stderr", ""),
                }
            )
            + "\n"
        ).encode("utf-8")
        for index, item in enumerate(results)
    )


class _RunSpy:
    """Stands in for subprocess.run: records every call, never spawns.

    EXEC-1B-BATCH shape: the child's stdout is the JSONL protocol, so
    the spy builds it from a per-pair spec (`results`); `raw_stdout`
    overrides the built protocol verbatim (malformed-line tests)."""

    def __init__(
        self,
        results: Optional[List[Dict[str, Any]]] = None,
        raw_stdout: Optional[bytes] = None,
        returncode: int = 0,
    ):
        self.calls: List[Dict[str, Any]] = []
        self.results = results
        self.raw_stdout = raw_stdout
        self.returncode = returncode

    def __call__(self, args, **kwargs):
        self.calls.append({"args": list(args), "kwargs": kwargs})
        payload = (
            self.raw_stdout
            if self.raw_stdout is not None
            else _proto(self.results if self.results is not None else [])
        )
        return subprocess_mod.CompletedProcess(
            args=args, returncode=self.returncode, stdout=payload, stderr=b""
        )


def _spy_subprocess(monkeypatch: pytest.MonkeyPatch, **kw: Any) -> _RunSpy:
    spy = _RunSpy(**kw)
    monkeypatch.setattr(gh.subprocess, "run", spy)
    return spy


def _spy_mkdtemp(monkeypatch: pytest.MonkeyPatch) -> List[str]:
    """Record every temp dir the harness creates. A gate-rejected record
    must create NONE (no dir, therefore no script file is ever written)."""
    created: List[str] = []
    real_mkdtemp = gh.tempfile.mkdtemp

    def _record_dir(*a: Any, **kw: Any) -> str:
        d = real_mkdtemp(*a, **kw)
        created.append(d)
        return d

    monkeypatch.setattr(gh.tempfile, "mkdtemp", _record_dir)
    return created


def _apply_io_exec() -> None:
    gh._apply_verifier_strategies(
        {"python": {"search_query": "q", "modality": "code", "verifier": "python_io_exec"}}
    )


# ============================================== B1: registration + config


def test_spelling_maps_through_the_seam():
    assert gh.VERIFIER_STRATEGIES["python_io_exec"] == "io_exec"
    assert gh.FRESHNESS_STRATEGY_REGISTRY["io_exec"] is gh._freshness_io_exec
    _apply_io_exec()
    assert gh.FRESHNESS_STRATEGIES["python"] == "io_exec"
    # Dispatch reaches the strategy: a non-io record under the wired
    # category returns the B2 passthrough verdict (the python_ast default
    # would have quarantined this code).
    stale = {"full_code": "import numpy as np\nx = np.bool\n", "unit_tests": []}
    assert gh.check_freshness(stale, "python") == (True, [])


def test_freshness_strategy_defaults_unchanged():
    """B1: no category opts into execution by default; the defaults table
    (and its import-time snapshot) are byte-identical to the base."""
    assert gh.FRESHNESS_STRATEGIES == {
        "python": "python_ast",
        "power_systems": "python_ast",
        "java": "java_external",
    }
    assert gh._FRESHNESS_STRATEGY_DEFAULTS == gh.FRESHNESS_STRATEGIES
    assert "io_exec" not in set(gh.FRESHNESS_STRATEGIES.values())


def test_verifier_less_run_restores_defaults():
    _apply_io_exec()
    assert gh.FRESHNESS_STRATEGIES["python"] == "io_exec"
    gh._apply_verifier_strategies({"python": {"search_query": "q", "modality": "code"}})
    assert gh.FRESHNESS_STRATEGIES["python"] == "python_ast"  # reset, not stale


def test_validate_config_accepts_the_new_spelling(tmp_path):
    """B1: acceptance comes from the map (no new config keys anywhere)."""
    cfg = {
        "harvester": {
            "top_k": 5, "max_samples_per_dataset": 10, "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp_path / "out"), "state_db": str(tmp_path / "s.db"),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
        },
        "categories": {
            "python": {"search_query": "q", "modality": "code", "verifier": "python_io_exec"}
        },
    }
    assert gh.validate_config(cfg) is cfg
    assert "python_io_exec" in gh._verifier_names()


def test_unknown_verifier_error_names_the_new_spelling(tmp_path):
    cfg = {
        "harvester": {
            "top_k": 5, "max_samples_per_dataset": 10, "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp_path / "out"), "state_db": str(tmp_path / "s.db"),
            "local_llm": {"model": "m", "base_url": "http://127.0.0.1:1/v1", "api_key": "k"},
        },
        "categories": {
            "python": {"search_query": "q", "modality": "code", "verifier": "io_exec"}
            # internal registry name is NOT an operator spelling (R-11 rule)
        },
    }
    with pytest.raises(gh.ConfigError, match=r"categories\.python\.verifier") as excinfo:
        gh.validate_config(cfg)
    assert "python_io_exec" in str(excinfo.value)


def test_b3_constants_are_pinned():
    """B3: constants named and documented; the tests below monkeypatch
    them small — production defaults must not drift silently."""
    assert gh.EXEC1B_RECORD_BUDGET_SECONDS == 10.0
    # EXEC-1B-BATCH: the per-pair timeout constant is GONE — the record
    # budget is the sole wall-clock bound.
    assert not hasattr(gh, "EXEC1B_PAIR_TIMEOUT_SECONDS")
    assert gh._IO_EXEC_IMPORT_ALLOWLIST == frozenset(
        {"math", "re", "string", "collections", "itertools", "functools", "heapq",
         "bisect", "decimal", "fractions", "typing", "random", "sys",
         # EXEC-1B-REFINE (F5): the three pilot-measured gaps; tkinter and
         # every other root stay OUT (see the allowlist comment).
         "time", "operator", "array"}
    )
    assert gh._IO_EXEC_FORBIDDEN_CALLS == frozenset(
        {"exec", "eval", "compile", "__import__", "open", "getattr", "setattr",
         "delattr", "vars", "globals", "locals", "breakpoint"}
    )
    assert gh._IO_EXEC_FORBIDDEN_MODULES == frozenset(
        {"os", "subprocess", "socket", "shutil", "pathlib", "ctypes", "importlib",
         "io", "builtins", "signal", "multiprocessing", "threading"}
    )
    # EXEC-1B-BATCH (B5): the co-residence hardening set — frame and
    # introspection attribute names, pinned exactly.
    assert gh._IO_EXEC_FORBIDDEN_ATTRS == frozenset(
        {"_getframe", "_current_frames", "settrace", "setprofile",
         "f_globals", "f_locals", "f_builtins", "f_back",
         "gi_frame", "cr_frame", "ag_frame", "tb_frame"}
    )
    assert gh.EXEC1B_STAT_KEYS == (
        "records_attempted", "records_passed", "records_failed", "pairs_total",
        "pairs_matched", "gate_rejections", "timeouts",
    )


# ================================================ B2: non-io passthrough


@pytest.mark.parametrize(
    "code,payload,cls",
    [
        ("x = 1", [], "absent"),
        (CODE_UPPER, ["{'input': 'a'}"], "spec"),  # dict missing output
        (CODE_UPPER, ["def test_x():\n    assert 1"], "executable_code"),
        (CODE_UPPER, ["not code (((", "{'input': 'a', 'output': 'b'}"], "other"),
    ],
)
def test_non_io_payloads_pass_through_without_execution(monkeypatch, code, payload, cls):
    """B2: the verifier judges only what it can execute — every non-io
    class returns (True, []) and NO subprocess is ever spawned."""
    assert gh.classify_test_payload(payload) == cls  # non-vacuity of the fixture
    spy = _spy_subprocess(monkeypatch)
    assert gh._freshness_io_exec(_record(code, payload)) == (True, [])
    assert spy.calls == []


# ======================================= B5/B3: real-execution behaviour


def test_happy_path_all_pairs_match():
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_UPPER, [pair("abc", "ABC"), pair("x y", "X Y")])
    )
    assert (ok, reasons) == (True, [])


def test_multi_line_input_and_missing_trailing_newline():
    """The harness appends the missing newline to the pair stdin (B3):
    the program reads n + n lines from ONE stdin string."""
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_SUM_N, [pair("2\n5\n7", "12")])  # no trailing \n here
    )
    assert (ok, reasons) == (True, [])


def test_mismatch_fails_with_bounded_reason():
    ok, reasons = gh._freshness_io_exec(_record(CODE_LOWER, [pair("abc", "ABC")]))
    assert ok is False
    assert len(reasons) == 1
    assert "pair 0" in reasons[0]
    assert "expected: ABC" in reasons[0] and "got: abc" in reasons[0]


def test_long_pair_text_truncated_in_reason():
    long_expected = "X" * 500
    ok, reasons = gh._freshness_io_exec(_record(CODE_LOWER, [pair("a", long_expected)]))
    assert ok is False
    assert "...[truncated]" in reasons[0]
    assert len(reasons[0]) < 300  # bounded (the module reason discipline)


def test_normalization_applies_to_both_sides():
    """B5 verbatim expression: per-line trailing whitespace is stripped on
    BOTH sides, so expected lines carrying trailing blanks (and a trailing
    blank line, one newline deep) still match the child's clean print."""
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_UPPER, [pair("abc", "ABC   "), pair("d", "D \n")])
    )
    assert (ok, reasons) == (True, [])


def test_noisy_blank_line_pair_fails_legitimately():
    """The verbatim normalization expression does NOT invent equality: a
    trailing BLANK line on the expected side is one extra "" element that
    the child's single-line print never reproduces — a NOISY dataset pair,
    a legitimate fail, never special-cased (owner posture)."""
    assert gh._io_exec_normalize_output("A\n\n") == "A\n"
    assert gh._io_exec_normalize_output("A\n") == "A"
    ok, reasons = gh._freshness_io_exec(_record(CODE_UPPER, [pair("a", "A\n ")]))
    assert ok is False and len(reasons) == 1 and "pair 0" in reasons[0]


def test_crash_nonzero_exit_fails():
    ok, reasons = gh._freshness_io_exec(_record(CODE_CRASH, [pair("a", "a")]))
    assert ok is False
    assert "pair 0" in reasons[0] and "exited" in reasons[0]


def test_timeout_with_tiny_budget_fails(monkeypatch):
    """B5/B9: monkeypatched tiny budget -> bounded timeout verdict; the
    real child is killed and reaped by subprocess.run at the record cap
    (no orphan — the next test pins the absence of leftover children)."""
    monkeypatch.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", 1.5)
    gh._io_exec_stats_begin()
    ok, reasons = gh._freshness_io_exec(_record(CODE_BUSY, [pair("a", "a")]))
    stats = gh._io_exec_stats_end()
    assert ok is False
    assert "timed out" in reasons[0] and "pair 0" in reasons[0]
    assert stats["timeouts"] == 1
    assert stats["records_attempted"] == 1 and stats["records_failed"] == 1


def _process_census_command() -> Optional[List[str]]:
    """Command listing running-process command lines (Windows: CIM via
    powershell; POSIX: ps). None when the host offers neither — the
    orphan pin then SKIPs with a stated reason (environmental, never an
    assertion weakening)."""
    if sys.platform.startswith("win") and shutil.which("powershell"):
        return [
            "powershell", "-NoProfile", "-Command",
            "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\""
            " | Select-Object -ExpandProperty CommandLine",
        ]
    if shutil.which("ps"):
        return ["ps", "-eo", "args"]
    return None


def test_timeout_leaves_no_orphan_child(monkeypatch):
    """B9 orphan pin: after a REAL timeout kill, no python process with
    the harness script in its command line survives the verdict
    (subprocess.run kills AND reaps the child on timeout)."""
    cmd = _process_census_command()
    if cmd is None:
        pytest.skip("no process-census tool (powershell/ps) on this host")
    monkeypatch.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", 1.0)
    ok, reasons = gh._freshness_io_exec(_record(CODE_BUSY, [pair("a", "a")]))
    assert ok is False and "timed out" in reasons[0]
    census = subprocess_mod.run(cmd, capture_output=True, text=True, timeout=60)
    assert "candidate.py" not in census.stdout


def test_budget_exhaustion_names_pairs_completed_and_never_spawns(monkeypatch):
    """B3: zero budget -> the pre-spawn guard fails the record with
    (False, [bounded reason naming completed/total]) with ZERO spawns
    and ZERO writes (no temp dir is ever created)."""
    monkeypatch.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", 0.0)
    spy = _spy_subprocess(monkeypatch)
    created = _spy_mkdtemp(monkeypatch)
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_UPPER, [pair("a", "A"), pair("b", "B"), pair("c", "C")])
    )
    assert ok is False
    assert spy.calls == []
    assert created == []
    assert "0/3" in reasons[0] and "budget" in reasons[0]


# ==================================================== B4: static pre-gate


@pytest.mark.parametrize(
    "code",
    [
        CODE_IMPORT_OS,               # import outside allowlist
        CODE_FROM_PATHLIB,            # from-import outside allowlist
        CODE_RELATIVE_IMPORT,         # relative import
        CODE_WRITE_FILE_TMPL.format(path="victim"),  # open() call
        CODE_EXEC_CALL,               # exec()
        CODE_EVAL_CALL,               # eval()
        CODE_GETATTR,                 # getattr()
        CODE_DUNDER,                  # dunder attribute access
        CODE_OS_NAME_REF,             # forbidden module Name (unimported)
        CODE_SYNTAX_BAD,              # unparseable
    ],
)
def test_gate_rejects_with_zero_execution(monkeypatch, code):
    spy = _spy_subprocess(monkeypatch)
    ok, reasons = gh._freshness_io_exec(_record(code, [pair("a", "a")]))
    assert ok is False
    assert reasons and reasons[0].startswith("pre-gate: ")
    assert spy.calls == []  # zero execution attempt (B4)


def test_gate_rejection_leaves_no_file_and_no_stats_pairs(tmp_path, monkeypatch):
    """B4 test-pinned: a would-write payload the gate rejects leaves NO
    file; the stats count it as an attempt + gate rejection with zero
    pairs (the payload was never even parsed for execution)."""
    victim = tmp_path / "exec1b_pwned.txt"
    spy = _spy_subprocess(monkeypatch)
    gh._io_exec_stats_begin()
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_WRITE_FILE_TMPL.format(path=str(victim)), [pair("a", "done")])
    )
    stats = gh._io_exec_stats_end()
    assert ok is False and reasons[0].startswith("pre-gate: ")
    assert not victim.exists()
    assert spy.calls == []
    assert stats["gate_rejections"] == 1
    assert stats["records_attempted"] == 1 and stats["records_failed"] == 1
    assert stats["pairs_total"] == 0


def test_allowed_imports_pass_the_gate(monkeypatch):
    """Positive control: the allowlist is real — sys/math programs run."""
    spy = _spy_subprocess(monkeypatch, results=[{"stdout": "ok\n"}])
    ok, reasons = gh._freshness_io_exec(_record(CODE_LOOP_ARGV, [pair("a", "ok")]))
    assert (ok, reasons) == (True, [])
    assert len(spy.calls) == 1


# ============================== RC4 (iteration 2): hardened pre-gate arms


def test_rc4_gate_rejects_sys_modules_reach(monkeypatch):
    """RC4(a): sys.modules['nt'] reaches loaded modules WITHOUT any
    forbidden Name-reference or dunder (the iter-1 flag-2 subscript escape)
    — the hardened pre-gate rejects the .modules attribute: pre-gate
    reason, ZERO spawns, no dir created, hence no file."""
    spy = _spy_subprocess(monkeypatch)
    created = _spy_mkdtemp(monkeypatch)
    ok, reasons = gh._freshness_io_exec(_record(CODE_SYS_MODULES, [pair("a", "a")]))
    assert ok is False
    assert reasons[0].startswith("pre-gate: ") and ".modules" in reasons[0]
    assert spy.calls == []
    assert created == []
    assert not list(Path(gh.__file__).parent.glob("gemma-exec1b-*"))
    # Non-vacuity: at iter-1 the gate passed this payload (arm absent).
    assert gh._io_exec_gate_reason(CODE_SYS_MODULES) is not None


def test_rc4_gate_rejects_attribute_form_forbidden_call(monkeypatch):
    """RC4(b): obj.eval(...) — a forbidden code-creation NAME used in
    attribute form on user data — is rejected too; zero spawns, no file.
    (Documented false-positive class: a legitimate user method named, say,
    `open` is rejected as well — acceptable v1 opt-in heuristic cost.)"""
    spy = _spy_subprocess(monkeypatch)
    created = _spy_mkdtemp(monkeypatch)
    ok, reasons = gh._freshness_io_exec(_record(CODE_ATTR_EVAL, [pair("a", "a")]))
    assert ok is False
    assert reasons[0].startswith("pre-gate: ") and ".eval()" in reasons[0]
    assert spy.calls == []
    assert created == []


def test_rc4_hardening_does_not_over_reject_legitimate_program(monkeypatch):
    """No happy-path over-rejection: a legitimate allowlisted program that
    reads stdin and touches math / sys attributes still clears the
    hardened gate and executes (one bounded spawn)."""
    assert gh._io_exec_gate_reason(CODE_LEGIT_PROGRAM) is None
    spy = _spy_subprocess(monkeypatch, results=[{"stdout": "9 3 3\n"}])
    ok, reasons = gh._freshness_io_exec(_record(CODE_LEGIT_PROGRAM, [pair("9", "9 3 3")]))
    assert (ok, reasons) == (True, [])
    assert len(spy.calls) == 1


# ======================================== B3: subprocess isolation probes


def test_subprocess_call_shape_env_and_cwd(monkeypatch):
    """The ACTUAL call the harness makes (B3/B9 spy probe, EXEC-1B-BATCH
    forced pin): ONE child per record with the driver argv
    [sys.executable, -I, -B, driver.py, candidate.py, inputs.json],
    minimal scrubbed env (SYSTEMROOT-only on Windows, empty elsewhere),
    isolated cwd = the temp dir, DEVNULL stdin (the pair inputs ride in
    inputs.json, not the pipe), capture_output, and the RECORD budget as
    the sole timeout (the per-pair constant is gone)."""
    spy = _spy_subprocess(monkeypatch, results=[{"stdout": "ABC\n"}])
    ok, reasons = gh._freshness_io_exec(_record(CODE_UPPER, [pair("abc", "ABC")]))
    assert (ok, reasons) == (True, [])
    assert len(spy.calls) == 1
    call = spy.calls[0]
    assert call["args"][:3] == [sys.executable, "-I", "-B"]
    driver = call["args"][3]
    candidate = call["args"][4]
    inputs = call["args"][5]
    assert driver.endswith("driver.py") and candidate.endswith("candidate.py")
    assert inputs.endswith("inputs.json")
    assert (
        Path(driver).parent == Path(candidate).parent == Path(inputs).parent
    )
    kw = call["kwargs"]
    # env: Windows SYSTEMROOT only; every other platform empty.
    if sys.platform.startswith("win"):
        assert set(kw["env"]) == {"SYSTEMROOT"}
        assert kw["env"]["SYSTEMROOT"]
    else:
        assert kw["env"] == {}
    assert kw["cwd"] == str(Path(driver).parent)
    assert kw["cwd"] != str(Path.cwd())
    assert str(Path(kw["cwd"]).name).startswith("gemma-exec1b-")
    assert kw["stdin"] is subprocess_mod.DEVNULL
    assert "input" not in kw  # pair inputs ride in inputs.json, not stdin
    assert kw["capture_output"] is True
    assert kw["timeout"] == gh.EXEC1B_RECORD_BUDGET_SECONDS


def test_real_child_observes_isolated_interpreter_flags():
    """B9 self-inspecting crafted program WITHIN the allowlist (sys): the
    real child sees -I semantics (no user-site, environment ignored,
    safe_path) AND -B (dont_write_bytecode) — the flags are not
    decoration."""
    ok, reasons = gh._freshness_io_exec(_record(CODE_FLAGS, [pair("x", "1 1 1 1")]))
    assert (ok, reasons) == (True, [])


def test_temp_dirs_are_removed_after_records(monkeypatch):
    """B3: the per-record temp dir (script included) is gone after the
    harness returns — real runs and gate-rejected runs alike."""
    created: List[str] = []
    real_mkdtemp = gh.tempfile.mkdtemp

    def _spy_mkdtemp(*a, **kw):
        d = real_mkdtemp(*a, **kw)
        created.append(d)
        return d

    monkeypatch.setattr(gh.tempfile, "mkdtemp", _spy_mkdtemp)
    _spy_subprocess(monkeypatch, results=[{"stdout": "ABC\n"}])
    gh._freshness_io_exec(_record(CODE_UPPER, [pair("abc", "ABC")]))  # executes (spy)
    gh._freshness_io_exec(_record(CODE_IMPORT_OS, [pair("a", "a")]))  # gate: no dir
    assert len(created) == 1
    assert not Path(created[0]).exists()
    # Nothing leaked into the repo either.
    assert not list(Path(gh.__file__).parent.glob("gemma-exec1b-*"))


# ===================================================== B6: stats + wiring


def test_sink_lifecycle_and_explicit_keys():
    """The sink collects ONLY while installed; every delta lands; the
    snapshot carries ALL seven keys; after end() stats are dropped."""
    gh._io_exec_stats_begin()
    gh._freshness_io_exec(_record(CODE_UPPER, [pair("a", "A")]))   # pass
    gh._freshness_io_exec(_record(CODE_LOWER, [pair("a", "A")]))   # fail
    gh._freshness_io_exec(_record(CODE_IMPORT_OS, [pair("a", "a")]))  # gate
    gh._freshness_io_exec(_record(CODE_UPPER, []))                 # non-io: uncounted
    stats = gh._io_exec_stats_end()
    assert list(stats) == list(gh.EXEC1B_STAT_KEYS)
    assert stats == {
        "records_attempted": 3,
        "records_passed": 1,
        "records_failed": 2,
        "pairs_total": 2,
        "pairs_matched": 1,
        "gate_rejections": 1,
        "timeouts": 0,
    }
    # Uninstalled: direct calls never collect, never resurrect a sink.
    gh._freshness_io_exec(_record(CODE_UPPER, [pair("b", "B")]))
    assert gh._io_exec_stats_end() is None


def _io_harvest(tmp_path, monkeypatch, tag, rows, ds_id="org/io"):
    gh._apply_verifier_strategies(
        {"python": {"search_query": "q", "modality": "code", "verifier": "python_io_exec"}}
    )
    db = _db(tmp_path, tag)
    _patch_llm(monkeypatch)
    harvest_category(
        "python", {"search_query": "q", "modality": "code", "verifier": "python_io_exec"},
        _cfg(tmp_path, tag),
        _EnrichedAPI([_DS(ds_id, "sha1", "2026-01-01")]), db,
        dataset_loader=lambda _ds, split="train", streaming=True: iter(list(rows)),
    )
    return db


def test_stats_recorded_end_to_end_with_quarantine_routing(tmp_path, monkeypatch):
    """B6/B1: one executed io pass, one mismatched io record (routes to
    quarantine through the UNCHANGED seam), one spec record (passthrough,
    unexecuted). The sparse key carries all seven counters with explicit
    zeros; the failing record's audit_failures name the io-exec reason."""
    rows = [
        {"content": CODE_UPPER, "tests": pair("abc", "ABC")},
        {"content": CODE_LOWER, "tests": pair("abc", "ABC")},
        {"content": "x = 1\n", "tests": json.dumps({"tolerance": 1e-6})},
    ]
    db = _io_harvest(tmp_path, monkeypatch, "e2e", rows)
    row = db.dataset_row("org/io", "python")
    assert row["status"] == "HARVESTED"
    assert row["records_saved"] == 2 and row["quarantined"] == 1
    payload = _payload(db, "org/io")
    assert payload["executed_test_stats"] == {
        "records_attempted": 2,
        "records_passed": 1,
        "records_failed": 1,
        "pairs_total": 2,
        "pairs_matched": 1,
        "gate_rejections": 0,
        "timeouts": 0,
    }
    # The census (EXEC-1A) still counts ALL normalized records.
    assert payload["test_payload_census"]["io_pairs"] == 2
    # The failing record is quarantined THROUGH THE UNCHANGED SEAM: its
    # audit_failures name the io-exec mismatch (the only routing).
    qdir = tmp_path / "out-e2e" / "python" / "staging" / "quarantine"
    qfiles = sorted(qdir.glob("*.jsonl"))
    assert qfiles, "quarantine staging file missing"
    qrecs = [
        json.loads(line)
        for p in qfiles
        for line in p.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(qrecs) == 1
    assert any(
        "io-exec: pair 0" in reason for reason in qrecs[0]["audit_failures"]
    )
    # A direct call after the scan never touches the recording.
    gh._freshness_io_exec(_record(CODE_UPPER, [pair("z", "Z")]))
    assert _payload(db, "org/io")["executed_test_stats"]["records_attempted"] == 2
    db.close()


def test_key_absent_when_strategy_off_or_nothing_attempted(tmp_path, monkeypatch):
    """B6 sparseness, both arms: (a) default strategy with io_pairs
    records -> NO key at all (also the B1 in-suite byte-identity half);
    (b) io_exec wired but zero io_pairs executed -> NO key."""
    rows = [{"content": CODE_UPPER, "tests": pair("abc", "ABC")}]
    db = _db(tmp_path, "off")
    _patch_llm(monkeypatch)
    harvest_category(
        "python", {"search_query": "q", "modality": "code"},
        _cfg(tmp_path, "off"),
        _EnrichedAPI([_DS("org/off", "sha1", "2026-01-01")]), db,
        dataset_loader=lambda _ds, split="train", streaming=True: iter(list(rows)),
    )
    payload = _payload(db, "org/off")
    assert "executed_test_stats" not in payload
    entries = gh._category_manifest_entries(db, "python")
    assert all("executed_test_stats" not in e for e in entries)
    # (a) proves the manifest entry key list is UNCHANGED when not opted in.
    assert list(entries[0]) == [
        "dataset_id", "category", "rank_source", "sha", "last_modified",
        "status", "records_saved", "quarantined", "duplicates_skipped",
        "rows_scanned", "license", "updated_at", "test_payload_census",
    ]
    db.close()

    db2 = _io_harvest(tmp_path, monkeypatch, "none", [{"content": "x = 1\n", "tests": []}])
    assert "executed_test_stats" not in _payload(db2, "org/io")
    db2.close()


def _io_run_config(tmp_path: Path) -> str:
    cfg = {
        "harvester": {
            "top_k": 20,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp_path / "out"),
            "state_db": str(tmp_path / "state.db"),
            "license_missing_policy": "allow",
            "license_allowlist": ["mit"],
            "local_llm": {"model": "gemma3:12b", "base_url": "http://127.0.0.1:1/v1", "api_key": "local"},
        },
        "categories": {
            "python": {"search_query": "python code", "modality": "code",
                       "verifier": "python_io_exec"}
        },
    }
    path = tmp_path / "categories.yaml"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return str(path)


def test_manifest_end_position_and_rewritten_each_scan(tmp_path, monkeypatch):
    """B6: the stats surface on the manifest entry at its FIXED END
    position (the census precedent), and a version-bump scan REWRITES
    them (last-scan semantics, not accumulated)."""
    items = [_DS("org/io", "sha1", "2026-01-01", card_data=_Card("mit"))]
    streams = {
        "org/io": [
            {"content": CODE_UPPER, "tests": pair("abc", "ABC")},
            {"content": CODE_LOWER, "tests": pair("abc", "ABC")},
        ]
    }
    monkeypatch.setattr(gh, "HfApi", lambda: _EnrichedAPI(items))
    monkeypatch.setattr(
        gh, "hf_load_dataset",
        lambda ds_id, split="train", streaming=True: iter(list(streams[ds_id])),
    )
    _patch_llm(monkeypatch)
    cfg_path = _io_run_config(tmp_path)
    assert gh.run(["--config", cfg_path]) == 0
    manifest = json.loads(
        (tmp_path / "out" / "harvest_manifest.json").read_text(encoding="utf-8")
    )
    entry = manifest["datasets"][0]
    assert list(entry)[-2:] == ["test_payload_census", "executed_test_stats"]
    assert entry["executed_test_stats"]["records_attempted"] == 2
    assert entry["executed_test_stats"]["pairs_matched"] == 1
    # summary visibility: the resolved strategy name rides the category
    # summary unchanged through the seam.
    assert manifest["categories"][0]["freshness_strategy"] == "io_exec"

    # Version bump: the new revision carries ONE io record with DIFFERENT
    # content (identical content would be presence-SKIPPED before the
    # freshness seam — legitimately zero executions). The stats describe
    # THIS scan only (1, never 3): rewritten-each-scan semantics.
    items[0] = _DS("org/io", "sha2", "2026-02-01", card_data=_Card("mit"))
    streams["org/io"] = [{"content": CODE_CAP, "tests": pair("d", "D")}]
    assert gh.run(["--config", cfg_path]) == 0
    manifest = json.loads(
        (tmp_path / "out" / "harvest_manifest.json").read_text(encoding="utf-8")
    )
    entry = manifest["datasets"][0]
    assert entry["executed_test_stats"] == {
        "records_attempted": 1,
        "records_passed": 1,
        "records_failed": 0,
        "pairs_total": 1,
        "pairs_matched": 1,
        "gate_rejections": 0,
        "timeouts": 0,
    }


# ============================================ B7/B8: invariance + version


def test_no_new_record_fields_and_surface_invariance(tmp_path, monkeypatch):
    """B7: the strategy verdict + stats change NOTHING about the export
    surface: the staged field set, staging bytes (no stats key inside),
    the surface sha, and the target-only dedup key are invariant; the
    taxonomy is frozen at 11 and SCHEMA_VERSION stays 11."""
    rows = [{"content": CODE_UPPER, "tests": pair("abc", "ABC")}]
    db = _io_harvest(tmp_path, monkeypatch, "surface", rows)
    staging = sorted((tmp_path / "out-surface" / "python" / "staging").glob("*.jsonl"))
    assert staging
    records = [
        json.loads(line)
        for p in staging
        for line in p.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    assert len(records) == 1
    rec = records[0]
    assert set(rec) == {
        "domain", "header", "full_code", "unit_tests",
        "source_dataset", "sha", "harvested_at",
    }
    assert "executed_test_stats" not in rec
    raw = b"".join(p.read_bytes() for p in staging)
    assert b"executed_test_stats" not in raw
    rebuilt = {k: rec[k] for k in rec}
    assert gh._record_surface_sha(rec) == gh._record_surface_sha(rebuilt)
    assert gh._record_content_sha(rec) == gh._content_sha256(rec["full_code"])
    assert len(gh._KNOWN_STATUS_CODES) == 11
    assert gh.SCHEMA_VERSION == 11
    db.close()


def test_version_constants_follow_the_bump(tmp_path):
    """B8: the code-state marker is the exec1b2 build (EXEC-1B-BATCH);
    SCHEMA_VERSION is unchanged (no table, no bump — schema_json is the
    extension surface)."""
    assert gh.HARVESTER_VERSION == "0.10.0-exec1c"
    assert gh.SCHEMA_VERSION == 11
    db = HarvesterStateDB(str(tmp_path / "pin.db"))
    try:
        assert db.conn.execute("PRAGMA user_version").fetchone()[0] == 11
        tables = {
            r[0] for r in db.conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "executed_test_stats" not in "".join(tables)
    finally:
        db.close()


def test_stats_never_route_anything(tmp_path, monkeypatch):
    """B6 honesty: the io_exec verdict only feeds the EXISTING decision
    tree — a fully passing scan lands on HARVESTED, a quarantine-only
    scan on the existing zero-yield status HARVESTED_EMPTY (count-capped
    re-eligible by the untouched R-5 matrix, NOT a 12th status and NOT a
    stats-driven re-eligibility rule: the same thing happens to any
    zero-corpus scan)."""
    pass_rows = [{"content": CODE_UPPER, "tests": pair("abc", "ABC")}]
    fail_rows = [{"content": CODE_LOWER, "tests": pair("abc", "ABC")}]
    outcomes = {}
    for tag, rows in (("pass", pass_rows), ("fail", fail_rows)):
        db = _io_harvest(tmp_path, monkeypatch, f"route-{tag}", rows, ds_id="org/route")
        row = db.dataset_row("org/route", "python")
        outcomes[tag] = {
            "status": row["status"],
            "same_version": db.needs_harvest("org/route", "python", "sha1", "2026-01-01"),
            "bumped": db.needs_harvest("org/route", "python", "sha2", "2026-02-01"),
        }
        db.close()
    assert outcomes["pass"]["status"] == "HARVESTED"
    assert outcomes["fail"]["status"] == "HARVESTED_EMPTY"
    assert "HARVESTED_EMPTY" in gh._KNOWN_STATUS_CODES
    # The re-eligibility figures are the UNCHANGED per-status matrix
    # (terminal vs count-capped), consulted exactly as in the EXEC-1A
    # census test; nothing stats-shaped feeds them.
    assert outcomes["pass"]["same_version"] is False
    assert outcomes["fail"]["same_version"] is True
    assert outcomes["pass"]["bumped"] is True and outcomes["fail"]["bumped"] is True


# ================= RC5 (iteration 3): alias-safe pre-gate arms (FAILURES-1)
# QAQC iter-2 FAILURES-1 (architect-verified): the forbidden-call rule was
# call-site based, so a bare-Name ALIAS of a forbidden builtin
# (`h = __import__`, `e = eval`, `x = exec`, `f = open`) passed the gate and
# reached the full capability inside the child — os/subprocess import,
# arbitrary eval/exec, and a REAL PID-attributed file write. RC5(a) now
# rejects ANY ast.Name whose id is a forbidden callable (Load or Store);
# RC5(b) rejects ANY ast.Attribute whose attr is one (called or not). The
# payloads below are the QAQC/architect vectors verbatim (crafted; the
# victim path is a tmp_path file that must never come into existence).


CODE_RC5_ALIAS_IMPORT = "h = __import__\nm = h('os')\nprint(m.sep)\n"
CODE_RC5_ALIAS_EVAL = "e = eval\nprint(e('2**10'))\n"
CODE_RC5_ALIAS_EXEC = "x = exec\nx('v = 41 + 1')\nprint(v)\n"
CODE_RC5_ALIAS_OPEN_TMPL = "f = open\nf({path!r}, 'w')\nf.write('PWNED')\nf.close()\nprint('done')\n"
# Attribute-side aliases (RC5(b)): the attribute reference itself — no Call
# anywhere near it — and QAQC's dict-map variant of the same vector.
CODE_RC5_ATTR_ALIAS = (
    "class Holder:\n"
    "    def eval(self, text):\n"
    "        return text.upper()\n"
    "h = Holder()\n"
    "e = h.eval\n"
    "print(e('x'))\n"
)
CODE_RC5_DICT_MAP_ALIAS = (
    "class Holder:\n"
    "    def eval(self, text):\n"
    "        return text\n"
    "h = Holder()\n"
    "m = {'eval': h.eval}\n"
    "print(m['eval']('y'))\n"
)


def _rc5_gate_verdict(monkeypatch, code):
    """Run one record through the real strategy with spawn/dir spies:
    returns (verdict, reasons, spawn calls, dirs created)."""
    spy = _spy_subprocess(monkeypatch)
    created = _spy_mkdtemp(monkeypatch)
    ok, reasons = gh._freshness_io_exec(_record(code, [pair("a", "a")]))
    return ok, reasons, spy.calls, created


def test_rc5_gate_rejects_bare_name_alias_import(monkeypatch):
    """RC5(a) on the decisive QAQC vector: h = __import__; h('os') — pre-gate
    reason naming the alias, ZERO spawns, ZERO mkdtemp, no dir leak."""
    ok, reasons, spawns, created = _rc5_gate_verdict(monkeypatch, CODE_RC5_ALIAS_IMPORT)
    assert ok is False
    assert reasons[0].startswith("pre-gate: ")
    assert "__import__" in reasons[0]
    assert spawns == []
    assert created == []
    assert not list(Path(gh.__file__).parent.glob("gemma-exec1b-*"))
    # Non-vacuity: at iter-2 the gate returned None here (the escape).
    assert gh._io_exec_gate_reason(CODE_RC5_ALIAS_IMPORT) is not None


def test_rc5_gate_rejects_bare_name_alias_eval(monkeypatch):
    """RC5(a): e = eval; e('2**10') — the architect probe payload."""
    ok, reasons, spawns, created = _rc5_gate_verdict(monkeypatch, CODE_RC5_ALIAS_EVAL)
    assert ok is False
    assert reasons[0].startswith("pre-gate: ") and "'eval'" in reasons[0]
    assert spawns == []
    assert created == []


def test_rc5_gate_rejects_bare_name_alias_exec(monkeypatch):
    """RC5(a): x = exec; x('v = 41 + 1') — the second architect vector."""
    ok, reasons, spawns, created = _rc5_gate_verdict(monkeypatch, CODE_RC5_ALIAS_EXEC)
    assert ok is False
    assert reasons[0].startswith("pre-gate: ") and "'exec'" in reasons[0]
    assert spawns == []
    assert created == []


def test_rc5_gate_rejects_bare_name_alias_open_victim_never_created(tmp_path, monkeypatch):
    """RC5(a) on the file-write vector: f = open; f(<victim>,'w') — the write
    QAQC attributed to the harness CHILD (PID 59656) is now impossible:
    pre-gate reason, zero spawns, zero mkdtemp, the victim file NOT created,
    and the stats count it as a gate rejection with zero pairs (same shape
    as the existing direct-open pin)."""
    victim = tmp_path / "exec1b_pwned_alias.txt"
    code = CODE_RC5_ALIAS_OPEN_TMPL.format(path=str(victim))
    spy = _spy_subprocess(monkeypatch)
    created = _spy_mkdtemp(monkeypatch)
    gh._io_exec_stats_begin()
    ok, reasons = gh._freshness_io_exec(_record(code, [pair("a", "done")]))
    stats = gh._io_exec_stats_end()
    assert ok is False
    assert reasons[0].startswith("pre-gate: ") and "'open'" in reasons[0]
    assert not victim.exists()
    assert spy.calls == []
    assert created == []
    assert stats["gate_rejections"] == 1
    assert stats["pairs_total"] == 0


@pytest.mark.parametrize(
    "name",
    sorted(gh._IO_EXEC_FORBIDDEN_CALLS - {"__import__", "eval", "exec", "open"}),
)
def test_rc5_bare_name_alias_matrix(name):
    """RC5(a) covers EVERY forbidden callable, not just the four proven
    vectors: `q = <name>` alone trips the gate (bare Name, never called)."""
    code = "q = " + name + "\nprint(q)\n"
    reason = gh._io_exec_gate_reason(code)
    assert reason is not None and reason.startswith("pre-gate: ")
    assert name in reason


def test_rc5_gate_rejects_attribute_alias_reference(monkeypatch):
    """RC5(b): e = h.eval — an attribute reference to a forbidden name with
    NO call on it (the RC4(b) alias bypass) is rejected as an attribute
    reference; zero spawns, zero dirs."""
    ok, reasons, spawns, created = _rc5_gate_verdict(monkeypatch, CODE_RC5_ATTR_ALIAS)
    assert ok is False
    assert reasons[0].startswith("pre-gate: ") and ".eval" in reasons[0]
    assert spawns == []
    assert created == []


def test_rc5_gate_rejects_dict_map_attribute_alias(monkeypatch):
    """RC5(b) on QAQC's dict-map variant: m = {'eval': h.eval} — the
    attribute reference is visible even though the dispatch is dynamic."""
    ok, reasons, spawns, created = _rc5_gate_verdict(monkeypatch, CODE_RC5_DICT_MAP_ALIAS)
    assert ok is False
    assert reasons[0].startswith("pre-gate: ") and ".eval" in reasons[0]
    assert spawns == []
    assert created == []


def test_rc5_store_context_alias_rejected():
    """RC5(a) is conservative by design (documented false-positive class):
    even a pure STORE `open = 1` — never called, a plain user variable — is
    rejected; a quarantine reason, never a compromise."""
    reason = gh._io_exec_gate_reason("open = 1\nprint(open)\n")
    assert reason is not None and reason.startswith("pre-gate: ") and "'open'" in reason


def test_rc5_alias_arms_do_not_over_reject(monkeypatch):
    """The no-over-rejection controls after RC5: the architect's legitimate
    `print(input().upper())`, the corpus-shape programs, and the RC4 legit
    control still gate None and execute (one bounded spawn); the existing
    test_rc4_hardening_does_not_over_reject_legitimate_program stays green.
    The documented expanded FP class is pinned too: a NON-CALL attribute
    reference `re.compile` (held in a variable) is now quarantined — the
    called form always was (RC4(b))."""
    assert gh._io_exec_gate_reason("print(input().upper())") is None
    assert gh._io_exec_gate_reason(CODE_UPPER) is None
    assert gh._io_exec_gate_reason(CODE_LEGIT_PROGRAM) is None
    assert gh._io_exec_gate_reason("import re\np = re.compile\nprint(p)\n").startswith(
        "pre-gate: reference to forbidden callable attribute '.compile'"
    )
    spy = _spy_subprocess(monkeypatch, results=[{"stdout": "ABC\n"}])
    ok, reasons = gh._freshness_io_exec(_record(CODE_UPPER, [pair("abc", "ABC")]))
    assert (ok, reasons) == (True, [])
    assert len(spy.calls) == 1


# ================== EXEC-1B-REFINE (R1/F5): allowlist expansion ==================
# The pilot (qa_qc/reports/EXEC-1B_PILOT_2026-12-12.md, M5) measured 5
# legitimate programs quarantined for import roots outside the allowlist:
# 3x time, 1x operator, 1x array. Exactly those three roots joined the set
# (tkinter — the fourth module seen — stays OUT: GUI capability is unneeded
# for scored stdin/stdout programs; the decision is documented in the
# allowlist comment and pinned by the exact-set equality above).

CODE_IMPORT_TIME = "import time\nprint('ok')\n"
CODE_IMPORT_OPERATOR = "import operator\nprint(operator.add(2, 3))\n"
CODE_IMPORT_ARRAY = "import array\nprint(sum(array.array('i', [1, 2])))\n"


@pytest.mark.parametrize("code", [CODE_IMPORT_TIME, CODE_IMPORT_OPERATOR, CODE_IMPORT_ARRAY])
def test_refine_allowlist_additions_pass_the_gate(code):
    """R1 (F5): a program importing each of the three additions clears the
    pre-gate (no reason) — at the base commit each returned
    'pre-gate: import of <root> is outside the allowlist'."""
    assert gh._io_exec_gate_reason(code) is None


def test_refine_operator_program_executes_through_real_harness():
    """R1: deterministic happy path through the REAL harness (no spy):
    operator.add(2, 3) -> pair input '' / output '5' passes."""
    ok, reasons = gh._freshness_io_exec(_record(CODE_IMPORT_OPERATOR, [pair("", "5")]))
    assert (ok, reasons) == (True, [])


def test_refine_array_program_executes_through_real_harness():
    """R1: sum(array.array('i', [1, 2])) -> '3' through the real harness."""
    ok, reasons = gh._freshness_io_exec(_record(CODE_IMPORT_ARRAY, [pair("", "3")]))
    assert (ok, reasons) == (True, [])


# ================= EXEC-1B-REFINE (R2/F2): SyntaxWarning suppression =================
# Invalid-escape payloads ("\*", "\s") made the STATIC ast.literal_eval /
# ast.parse calls leak `<unknown>:N SyntaxWarning` to the console (pilot F2;
# the child's stderr is captured, so this was analysis noise, not execution).
# The suppression wraps ONLY the named static calls (the four local
# catch_warnings sites: the classifier's literal_eval and parse, the gate's
# parse, and — since LEVER-GUARD-1 FLAG-1 — _io_exec_parse_pairs'
# literal_eval); AT THOSE SITES every verdict, classification and gate
# reason is byte-identical before/after — the warning never changed outcomes
# (literal_eval keeps the backslash and returns the same value; parse
# succeeds either way). Scope note: this claim is about the SUPPRESSION
# only — R1's (F5) import-allowlist expansion is a deliberate behavior
# change and alters 4 gate reasons (imports of time/operator/array move
# from refused to allowed, plus the compound bad-escape-import-time case);
# it has nothing to do with the suppression.

PAYLOAD_IO_BAD_ESCAPE = "{'input': 'a\\*', 'output': 'b\\s'}"
PAYLOAD_FN_BAD_ESCAPE = "def test_esc():\n    assert 'a\\*'\n"
CODE_BAD_ESCAPE_PRINT = 's = input()\nprint("a\\*b")\nprint("c\\sd")\n'
CODE_BAD_ESCAPE_REJECTED = 'import os\nprint(os.sep)\nprint("a\\*b")\n'


def _raw_ast_emits_syntax_warning(source: str, use_literal_eval: bool) -> None:
    """Non-vacuity: in THIS interpreter the raw static primitives really do
    warn on an invalid escape (the pilot's noise was measured, not
    theoretical) — so the suppression below pins live behavior."""
    with warnings.catch_warnings(record=True) as raw:
        warnings.simplefilter("always")
        try:
            if use_literal_eval:
                ast.literal_eval(source)
            else:
                ast.parse(source)
        except Exception:
            pass  # the parse outcome is irrelevant to the warning check
    assert any(issubclass(w.category, SyntaxWarning) for w in raw), source


def test_refine_gate_invalid_escape_leaks_no_syntax_warning():
    """R2: a payload with invalid escapes through the gate records ZERO
    SyntaxWarnings, and the reason text is unchanged in BOTH arms (pass
    and reject) — at the base commit each leaked <unknown>:N warnings."""
    _raw_ast_emits_syntax_warning(CODE_BAD_ESCAPE_PRINT, use_literal_eval=False)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        reason_pass = gh._io_exec_gate_reason(CODE_BAD_ESCAPE_PRINT)
        reason_reject = gh._io_exec_gate_reason(CODE_BAD_ESCAPE_REJECTED)
    assert reason_pass is None  # valid escapes-only noise; nothing forbidden
    assert reason_reject == "pre-gate: import of os is outside the allowlist"
    assert [w.category for w in caught if issubclass(w.category, SyntaxWarning)] == []


@pytest.mark.parametrize(
    "payload,expected,warns_via_literal_eval",
    [
        ([PAYLOAD_IO_BAD_ESCAPE], "io_pairs", True),         # literal_eval site
        ([PAYLOAD_FN_BAD_ESCAPE], "executable_code", False),  # parse + marker site
    ],
)
def test_refine_classifier_invalid_escape_leaks_no_syntax_warning(
    payload, expected, warns_via_literal_eval
):
    """R2: both classifier static sites (ast.literal_eval AND ast.parse)
    record ZERO SyntaxWarnings for invalid-escape payloads, and the
    classifications match the pre-suppression behavior exactly. (The
    def-source payload warns only via ast.parse — literal_eval on it
    raises SyntaxError before its compile reaches the string constant;
    the non-vacuity probe follows whichever primitive warns.)"""
    _raw_ast_emits_syntax_warning(payload[0], use_literal_eval=warns_via_literal_eval)
    _raw_ast_emits_syntax_warning(payload[0], use_literal_eval=False)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        verdict = gh.classify_test_payload(payload)
    assert verdict == expected  # byte-identical to the pre-suppression outcome
    assert [w.category for w in caught if issubclass(w.category, SyntaxWarning)] == []


# ===== LEVER-GUARD-1 (FLAG-1): the FOURTH static site — _io_exec_parse_pairs =====
# EXEC-1B-REFINE left _io_exec_parse_pairs' ast.literal_eval unwrapped (audit
# FLAG-1: the module header claim read as if every static site suppressed
# locally — QAQC iter-1 F1 found sites 5/6 unwrapped too, closed at
# iteration 2). The wrap below covers site 4; TOGETHER WITH the iter-2
# production-site wraps (slice_python_functions,
# _python_deprecation_reasons) it makes the header claim true for all
# SIX static sites — pinned by tests/test_static_ast_sites.py. These
# tests reach the site directly AND through
# _freshness_io_exec/_io_exec_run_record, pinning zero leaks AND an
# unchanged verdict/pairs value.


def test_guard_flag1_parse_pairs_leaks_no_syntax_warning():
    """FLAG-1 (direct): _io_exec_parse_pairs on an invalid-escape io_pairs
    element records ZERO SyntaxWarnings, and the returned pairs are exactly
    the unsuppressed values (literal_eval keeps the backslash either way —
    the suppression is console noise only)."""
    _raw_ast_emits_syntax_warning(PAYLOAD_IO_BAD_ESCAPE, use_literal_eval=True)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pairs = gh._io_exec_parse_pairs([PAYLOAD_IO_BAD_ESCAPE])
    assert pairs == [("a\\*", "b\\s")]
    assert [w.category for w in caught if issubclass(w.category, SyntaxWarning)] == []


def test_guard_flag1_run_record_leaks_no_syntax_warning():
    """FLAG-1 through the real harness: a record whose io_pairs element
    carries invalid escapes reaches the child through _freshness_io_exec ->
    _io_exec_run_record -> _io_exec_parse_pairs with ZERO SyntaxWarnings
    and a verdict unchanged by the suppression (CODE_UPPER emits 'A\\*',
    the pair expects 'b\\s' -> the bounded mismatch reason naming pair 0,
    exactly the unsuppressed outcome)."""
    _raw_ast_emits_syntax_warning(PAYLOAD_IO_BAD_ESCAPE, use_literal_eval=True)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        ok, reasons = gh._freshness_io_exec(_record(CODE_UPPER, [PAYLOAD_IO_BAD_ESCAPE]))
    assert ok is False and len(reasons) == 1 and "pair 0" in reasons[0]
    assert [w.category for w in caught if issubclass(w.category, SyntaxWarning)] == []


# ============ EXEC-1B-BATCH: the batched in-process driver (B1-B8) ============
# Owner decision 2026-12-14 (design record handoffs/EXEC-1B-BATCH_design.md):
# ONE child per record runs every pair of that record through the fixed
# in-process driver (candidate.py + driver.py + inputs.json in the
# per-record temp dir; JSONL protocol on the child's real stdout). The
# pins below cover the batched shape: spawn count + driver argv, per-
# pair isolation (fresh globals/builtins/stdio), exit semantics,
# argv/stdin per pair, expected-outputs-never-in-child, the frame-attr
# gate arm, batch timeout semantics (partial stdout kept) and the
# zero-budget pre-spawn guard.

CODE_MUTATE_BUILTINS = (
    "s = input()\n"
    "if s == 'poison':\n"
    "    __builtins__['print'] = lambda *a, **k: None\n"
    "else:\n"
    "    print('real print survived')\n"
)
CODE_STDIO_MUTATE = (
    "import sys\n"
    "s = input()\n"
    "if s == 'redirect':\n"
    "    sys.stdout = sys.stderr\n"
    "print('visible')\n"
)
CODE_EXIT_OK = "import sys\nsys.exit(0)\n"
CODE_EXIT_NONE = "import sys\nsys.exit()\n"
CODE_EXIT_ONE = "import sys\nprint('partial')\nsys.exit(1)\n"
CODE_ARGV_STDIN = (
    "import sys\n"
    "assert sys.argv == [__file__], sys.argv\n"
    "print(input().upper())\n"
)
CODE_BUSY_SECOND = (
    "s = input()\n"
    "if s == 'hang':\n"
    "    while True:\n"
    "        pass\n"
    "print('done')\n"
)


def test_batch_one_child_per_record_and_driver_argv(monkeypatch):
    """B1/B6(1): a 3-pair record spawns EXACTLY ONE child (the batched
    driver runs every pair in-process; the v1 harness spawned three),
    and the argv is the driver shape: [sys.executable, -I, -B,
    driver.py, candidate.py, inputs.json] from one temp dir."""
    results = [{"stdout": "A\n"}, {"stdout": "B\n"}, {"stdout": "C\n"}]
    spy = _spy_subprocess(monkeypatch, results=results)
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_UPPER, [pair("a", "A"), pair("b", "B"), pair("c", "C")])
    )
    assert (ok, reasons) == (True, [])
    assert len(spy.calls) == 1  # ONE child per record, not one per pair
    args = spy.calls[0]["args"]
    assert args[:3] == [sys.executable, "-I", "-B"]
    assert args[3].endswith("driver.py")
    assert args[4].endswith("candidate.py")
    assert args[5].endswith("inputs.json")
    assert Path(args[3]).parent == Path(args[4]).parent == Path(args[5]).parent


def test_batch_per_pair_builtins_isolation():
    """B2/B6(2): a pair that poisons a builtin through __builtins__ (the
    one route a fresh GLOBALS dict alone does not stop) cannot affect
    the next pair — every pair runs with a FRESH __builtins__ copy."""
    ok, reasons = gh._freshness_io_exec(
        _record(
            CODE_MUTATE_BUILTINS,
            [pair("poison", ""), pair("clean", "real print survived")],
        )
    )
    assert (ok, reasons) == (True, [])


def test_batch_per_pair_stdio_restore():
    """B2/B6(2): a pair that rebinds sys.stdout (to stderr here) cannot
    affect the next pair's capture — the driver restores stdio per pair
    and the protocol rides the REAL stdout."""
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_STDIO_MUTATE, [pair("redirect", ""), pair("keep", "visible")])
    )
    assert (ok, reasons) == (True, [])


def test_batch_sys_exit_zero_passes_and_one_fails():
    """B2/B6(3): sys.exit(0) and sys.exit() (None -> 0) complete their
    pair with code 0 (record FRESH); sys.exit(1) fails the record with
    the bounded exited reason naming pair 0 and the code."""
    ok, reasons = gh._freshness_io_exec(_record(CODE_EXIT_OK, [pair("a", "")]))
    assert (ok, reasons) == (True, [])
    ok, reasons = gh._freshness_io_exec(_record(CODE_EXIT_NONE, [pair("a", "")]))
    assert (ok, reasons) == (True, [])
    ok, reasons = gh._freshness_io_exec(_record(CODE_EXIT_ONE, [pair("a", "partial")]))
    assert ok is False and len(reasons) == 1
    assert "pair 0" in reasons[0] and "exited 1" in reasons[0]


def test_batch_argv_and_stdin_per_pair():
    """B2/B6(4): every pair sees sys.argv == [candidate_path] (asserted
    against __file__ inside the candidate) and reads its OWN stdin via
    input() — two pairs prove both are per-pair, not process-wide."""
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_ARGV_STDIN, [pair("abc", "ABC"), pair("x y", "X Y")])
    )
    assert (ok, reasons) == (True, [])


def test_batch_expected_outputs_never_enter_the_child(monkeypatch):
    """B1/B6(5): the pair INPUTS ride into the child (inputs.json) — the
    EXPECTED outputs stay in the parent: the secret expected string
    appears in NEITHER inputs.json, NOR the fixed driver source, NOR
    the spawn argv (read from disk at spawn time, before cleanup)."""
    secret = "TOPSECRET-EXPECTED-7f3a"
    seen: Dict[str, Any] = {}

    def _capture_run(args, **kwargs):
        seen["args"] = list(args)
        seen["inputs"] = Path(args[5]).read_text(encoding="utf-8")
        seen["driver"] = Path(args[3]).read_text(encoding="utf-8")
        return subprocess_mod.CompletedProcess(
            args=list(args),
            returncode=0,
            stdout=_proto([{"stdout": secret + "\n"}]),
            stderr=b"",
        )

    monkeypatch.setattr(gh.subprocess, "run", _capture_run)
    ok, reasons = gh._freshness_io_exec(_record(CODE_UPPER, [pair("abc", secret)]))
    assert (ok, reasons) == (True, [])
    data = json.loads(seen["inputs"])
    assert data == ["abc"]  # the pair INPUT only — no output key anywhere
    assert "output" not in seen["inputs"]
    assert secret not in seen["inputs"]
    assert secret not in seen["driver"]
    assert all(secret not in part for part in seen["args"])


@pytest.mark.parametrize(
    "code,attr",
    [
        ("import sys\nf = sys._getframe(0)\nprint(f)\n", "_getframe"),
        ("import sys\nprint(sys._current_frames())\n", "_current_frames"),
        ("import sys\nsys.settrace(None)\nprint('ok')\n", "settrace"),
        ("import sys\nsys.setprofile(None)\nprint('ok')\n", "setprofile"),
        ("v = obj.f_globals\nprint(v)\n", "f_globals"),
        ("v = obj.f_locals\nprint(v)\n", "f_locals"),
        ("v = obj.f_builtins\nprint(v)\n", "f_builtins"),
        ("v = obj.f_back\nprint(v)\n", "f_back"),
        ("v = gen.gi_frame\nprint(v)\n", "gi_frame"),
        ("v = coro.cr_frame\nprint(v)\n", "cr_frame"),
        ("v = ag.ag_frame\nprint(v)\n", "ag_frame"),
        ("v = tb.tb_frame\nprint(v)\n", "tb_frame"),
    ],
)
def test_batch_gate_rejects_frame_introspection_attributes(monkeypatch, code, attr):
    """B5/B6(6): every frame/introspection attribute name — over ANY
    receiver, called or not — is rejected by the pre-gate with ZERO
    execution and ZERO writes (the co-residence hardening; non-vacuity:
    the pre-BATCH gate returned None for every payload here)."""
    assert attr in gh._IO_EXEC_FORBIDDEN_ATTRS
    assert gh._io_exec_gate_reason(code) is not None
    spy = _spy_subprocess(monkeypatch)
    created = _spy_mkdtemp(monkeypatch)
    ok, reasons = gh._freshness_io_exec(_record(code, [pair("a", "a")]))
    assert ok is False
    assert reasons[0].startswith("pre-gate: ") and attr in reasons[0]
    assert spy.calls == []
    assert created == []


def test_batch_timeout_counts_one_and_names_first_missing_pair(monkeypatch):
    """B3/B6(7): a hanging batch is killed at the record cap: the stats
    count timeouts == 1 and the bounded reason names the budget, the
    first pair without a result, and completed/total."""
    monkeypatch.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", 1.5)
    gh._io_exec_stats_begin()
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_BUSY, [pair("a", "A"), pair("b", "B")])
    )
    stats = gh._io_exec_stats_end()
    assert ok is False and len(reasons) == 1
    assert "timed out" in reasons[0]
    assert "pair 0" in reasons[0] and "0/2" in reasons[0]
    assert stats["timeouts"] == 1
    assert stats["records_attempted"] == 1 and stats["records_failed"] == 1
    assert stats["pairs_total"] == 2 and stats["pairs_matched"] == 0


def test_batch_timeout_keeps_completed_pairs_partial_stdout(monkeypatch):
    """B3: the record-level timeout KEEPS the partial stdout — a pair
    that completed (and flushed its protocol line) before the cap still
    evaluates, and the FIRST pair without a result is the failure
    point (pair 1 here, after 1/2 completed)."""
    monkeypatch.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", 1.5)
    gh._io_exec_stats_begin()
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_BUSY_SECOND, [pair("a", "done"), pair("hang", "done")])
    )
    stats = gh._io_exec_stats_end()
    assert ok is False and len(reasons) == 1
    assert "timed out" in reasons[0]
    assert "1/2" in reasons[0] and "pair 1" in reasons[0]
    assert stats["timeouts"] == 1
    assert stats["pairs_matched"] == 1  # pair 0 evaluated from partial stdout


@pytest.mark.parametrize("budget", [0.0, -1.0])
def test_batch_zero_or_negative_budget_zero_spawns_zero_writes(monkeypatch, budget):
    """B3/B6(8): a non-positive budget fails the record through the
    pre-spawn guard — ZERO spawns, ZERO writes (no temp dir), bounded
    reason naming 0/N + budget."""
    monkeypatch.setattr(gh, "EXEC1B_RECORD_BUDGET_SECONDS", budget)
    spy = _spy_subprocess(monkeypatch)
    created = _spy_mkdtemp(monkeypatch)
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_UPPER, [pair("a", "A"), pair("b", "B")])
    )
    assert ok is False
    assert spy.calls == []
    assert created == []
    assert "0/2" in reasons[0] and "budget" in reasons[0]


def test_batch_protocol_malformed_lines_ignored(monkeypatch):
    """B4: malformed protocol lines and out-of-range indices are
    ignored; the affected pair counts as missing and the CHILD-EXIT
    reason (not a timeout) names the first missing pair."""
    raw = (
        b"this is not json\n"
        + (
            json.dumps(
                {"index": 99, "returncode": 0, "stdout": "X\n", "stderr": ""}
            )
            + "\n"
        ).encode("utf-8")
        + (
            json.dumps(
                {"index": 1, "returncode": 0, "stdout": "B\n", "stderr": ""}
            )
            + "\n"
        ).encode("utf-8")
        + b'{"index": 0, "returncode": '  # truncated JSON, no newline
    )
    spy = _spy_subprocess(monkeypatch, raw_stdout=raw)
    ok, reasons = gh._freshness_io_exec(
        _record(CODE_UPPER, [pair("a", "A"), pair("b", "B")])
    )
    assert len(spy.calls) == 1
    assert ok is False and len(reasons) == 1
    assert "child exited" in reasons[0]
    assert "pair 0" in reasons[0] and "0/2" in reasons[0]

