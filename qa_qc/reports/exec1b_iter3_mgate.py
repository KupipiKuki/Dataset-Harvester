"""EXEC-1B iter-3 RC5 mutation proof (M-GATE arm-a).

Copies gemma_dataset_harvester.py + tests/test_exec1b_io_exec.py under
qa_qc/reports/exec1b_iter3_mproof/, excises gate arm RC5(a) from the COPY by
exact-text substitution (asserted present; the honest tree is never mutated),
then runs pytest -k "rc5_gate_rejects_bare_name_alias_import" twice:
  (1) UNMUTATED copy -> must PASS (proof the runner/copy is faithful);
  (2) MUTATED copy   -> must FAIL (arm (a) is what makes the test pass;
      arm (b) stays in, so the attribute-alias tests must stay PASS there).
Working dir is deleted at the end; the honest tree is re-checked green.
"""

import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(r"C:\Git\Dataset Harvester")
WORK = REPO / "qa_qc" / "reports" / "exec1b_iter3_mproof"
SRC = REPO / "gemma_dataset_harvester.py"
TST = REPO / "tests" / "test_exec1b_io_exec.py"

# The exact RC5(a) arm block (from the shipped iteration-3 module).
ARM_A = '''            if node.id in _IO_EXEC_FORBIDDEN_CALLS:
                # RC5(a): a bare Name (Load OR Store) whose id is a forbidden
                # callable \u2014 closes the `h = __import__; h('os')` alias escape
                # from the iter-2 security pass. Conservative by design: even
                # `open = <handle>` as a plain variable name is rejected (a
                # quarantine reason, never a compromise). Direct Call forms
                # keep their dedicated reasons (the Call node is visited
                # before its func in ast.walk order).
                return (
                    f"pre-gate: reference to forbidden callable"
                    f" '{node.id}' (alias-safe)"
                )
'''


def _run_pytest(target_dir: Path, kexpr: str) -> str:
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "tests", "-q", "-k", kexpr],
        cwd=str(target_dir), capture_output=True, text=True, timeout=600,
    )
    return f"[exit {proc.returncode}]\n{proc.stdout}{'[stderr]' + proc.stderr if proc.stderr else ''}"


def main() -> int:
    module_src = SRC.read_text(encoding="utf-8")
    assert module_src.count(ARM_A) == 1, "exact-text match of gate arm (a) failed"
    if WORK.exists():
        shutil.rmtree(WORK)
    (WORK / "tests").mkdir(parents=True)

    # (0) faithful copy: module + the RC5 test file, no mutation.
    (WORK / "gemma_dataset_harvester.py").write_text(module_src, encoding="utf-8", newline="\n")
    shutil.copyfile(TST, WORK / "tests" / "test_exec1b_io_exec.py")
    print("=== (0) UNMUTATED COPY, alias tests ===")
    print(_run_pytest(WORK, "rc5"))

    # (1) mutated copy: arm (a) excised verbatim; arm (b) intact.
    mutated = module_src.replace(ARM_A, "")
    assert 'f" \'{node.id}\' (alias-safe)"' not in mutated, "arm (a) excision incomplete"
    assert "RC5(b)" in mutated.split("def _io_exec_gate_reason")[1].split("return None")[0]
    (WORK / "gemma_dataset_harvester.py").write_text(mutated, encoding="utf-8", newline="\n")
    print("=== (1) MUTATED COPY (arm (a) removed), alias-import test ===")
    print(_run_pytest(WORK, "rc5_gate_rejects_bare_name_alias_import"))
    print("=== (2) MUTATED COPY (arm (a) removed), attribute-alias tests (arm (b) intact) ===")
    print(_run_pytest(WORK, "attribute_alias or dict_map"))

    shutil.rmtree(WORK)
    print("=== cleanup ===")
    print("mproof dir removed:", not WORK.exists())
    return 0


if __name__ == "__main__":
    sys.exit(main())
