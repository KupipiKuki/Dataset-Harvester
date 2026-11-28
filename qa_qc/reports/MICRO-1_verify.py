"""QAQC MICRO-1 scoped verification (verifier-written; no source edits).

Owner-mandated license allowlist narrowing on top of the R-8/R-9 machinery:
  (a) DEFAULT_LICENSE_ALLOWLIST exact contents + order
  (b) categories.yaml parity, order-exact
  (c) matching matrix (blocked NC/ND, allowed CC-BY/CC-BY-SA, unchanged rows, case-insensitivity)
  (d) cc-by-sa-* cannot admit NC combinations
  (e) default-config end-to-end: NC -> LICENSE_BLOCKED (0 LLM / 0 loader); CC-BY-SA -> HARVESTED
  (f) adaption strength: parametrized case counts of the two adapted tests
  (g) r9's synthetic "cc-by*" validator input untouched
Run: python qa_qc/reports/MICRO-1_verify.py
"""
import re
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

REPO = str(Path(__file__).resolve().parents[2])
sys.path.insert(0, REPO)

import gemma_dataset_harvester as gh  # noqa: E402
import yaml as real_yaml  # noqa: E402

FAILS = []
NOTES = []


def check(name, cond, detail=""):
    print(f"[{'PASS' if cond else 'FAIL'}] {name}" + (f": {detail}" if detail else ""))
    if not cond:
        FAILS.append(f"{name}: {detail}")
    return cond


def note(msg):
    NOTES.append(msg)
    print(f"[NOTE] {msg}")


QA_MAP = {
    "accept": True,
    "reason": "r",
    "header_col": "prompt",
    "target_col": "solution",
    "test_col": None,
    "is_raw_code_file": False,
}
CODE = 'def add(a: int, b: int) -> int:\n    """Add."""\n    return a + b'
EXPECTED = [
    "mit",
    "apache-2.0",
    "bsd-*",
    "cc-by",
    "cc-by-3.0",
    "cc-by-4.0",
    "cc-by-sa",
    "cc-by-sa-*",
    "cc0-*",
    "public-domain",
    "unlicense",
    "other",
]


@dataclass
class Card:
    license: Any = None


@dataclass
class DS:
    id: str
    sha: Optional[str] = "s1"
    last_modified: str = "2026-01-01"
    gated: bool = False
    card_data: Any = None


class API:
    def __init__(self, items):
        self.items = items

    def list_datasets(self, search=None, sort=None, limit=None, expand=None):
        return self.items if sort == "downloads" else []


def main():
    tmp = Path(tempfile.mkdtemp(prefix="micro1_", dir=str(tempfile.gettempdir())))
    print(f"scratch: {tmp}\n")

    # (a) constant contents + order
    check(
        "(a) DEFAULT_LICENSE_ALLOWLIST is exactly the 12 claimed entries, order-exact",
        list(gh.DEFAULT_LICENSE_ALLOWLIST) == EXPECTED and len(EXPECTED) == 12,
        f"actual={list(gh.DEFAULT_LICENSE_ALLOWLIST)}",
    )

    # (b) yaml parity
    yaml_cfg = real_yaml.safe_load((Path(REPO) / "categories.yaml").read_text(encoding="utf-8"))
    yaml_list = yaml_cfg["harvester"]["license_allowlist"]
    check(
        "(b) categories.yaml allowlist equals the module constant, order-exact",
        yaml_list == list(gh.DEFAULT_LICENSE_ALLOWLIST),
        f"yaml={yaml_list}",
    )

    # (c) matching matrix
    default = list(gh.DEFAULT_LICENSE_ALLOWLIST)
    matrix = {
        # NC / ND must be blocked
        "cc-by-nc-4.0": False,
        "cc-by-nc-sa-4.0": False,
        "cc-by-nd-4.0": False,
        "CC-BY-NC-4.0": False,
        "cc-by-nc": False,
        # attribution + share-alike allowed
        "cc-by": True,
        "cc-by-3.0": True,
        "cc-by-4.0": True,
        "CC-BY-4.0": True,
        "cc-by-sa": True,
        "cc-by-sa-4.0": True,
        "cc-by-sa-3.0": True,
        # deliberately strict (unlisted versions)
        "cc-by-2.0": False,
        "cc-by-1.0": False,
        # unchanged rows
        "mit": True,
        "MIT": True,
        "apache-2.0": True,
        "bsd-2-clause": True,
        "bsd-3-clause": True,
        "cc0-1.0": True,
        "public-domain": True,
        "unlicense": True,
        "other": True,
        # still blocked
        "gpl-3.0": False,
        "agpl-3.0": False,
        # multi-license all-parts
        "cc-by-4.0 | mit": True,
        "cc-by-4.0 | cc-by-nc-4.0": False,
        "cc-by-sa-4.0 | cc-by-nc-sa-4.0": False,
    }
    bad = {v: (exp, gh._license_allowed(v, default)) for v, exp in matrix.items()
           if gh._license_allowed(v, default) is not exp}
    check("(c) 28-case matching matrix (NC/ND blocked, CC-BY/SA allowed, unchanged rows, case)",
          not bad, f"bad={bad}")

    # (d) share-alike wildcard cannot admit NC combinations
    ncs = ["cc-by-nc-sa-4.0", "cc-by-nc-sa-3.0", "cc-by-nc-sa", "cc-by-nc-nd-4.0"]
    admitted = [v for v in ncs if gh._license_allowed(v, ["cc-by-sa-*"])]
    check("(d) 'cc-by-sa-*' admits no NC combination", not admitted, f"admitted={admitted}")
    check("(d) 'cc-by-sa-*' still admits versioned share-alike (unversioned 'cc-by-sa' is the literal pattern)",
          all(gh._license_allowed(v, ["cc-by-sa-*"]) for v in ("cc-by-sa-4.0", "cc-by-sa-3.0"))
          and gh._license_allowed("cc-by-sa", ["cc-by-sa"]))

    # (e) default-config end-to-end
    def run_one(license_value: str):
        cfg = {
            "top_k": 5,
            "max_samples_per_dataset": 50,
            "eval_holdout_ratio": 0.25,
            "output_dir": str(tmp / f"out-{license_value.replace('.', '_')}"),
            "local_llm": {"model": "m", "base_url": "http://x", "api_key": "k"},
        }  # NO license keys -> module defaults
        spies = {"llm": 0, "loader": 0}
        orig = gh.ask_gemma_schema_map
        gh.ask_gemma_schema_map = lambda **kw: (spies.__setitem__("llm", spies["llm"] + 1) or dict(QA_MAP))
        try:
            db = gh.HarvesterStateDB(str(tmp / f"s-{license_value.replace('.', '_')}.db"))
            try:
                ds = DS(f"org/{license_value}", "s1", "2026-01-01", card_data=Card(license_value))

                def loader(ds_id, split="train", streaming=True):
                    spies["loader"] += 1
                    return iter([{"prompt": "p", "solution": CODE}])

                res = gh.harvest_category(
                    "python", {"search_query": "q", "modality": "text"}, cfg, API([ds]), db,
                    dataset_loader=loader,
                )
                row = db.dataset_row(f"org/{license_value}", "python")
            finally:
                db.close()
        finally:
            gh.ask_gemma_schema_map = orig
        return res, spies, row

    res_nc, spies_nc, row_nc = run_one("cc-by-nc-4.0")
    check(
        "(e) default config blocks an NC dataset pre-LLM/pre-stream",
        row_nc["status"] == "LICENSE_BLOCKED" and spies_nc == {"llm": 0, "loader": 0}
        and row_nc["license"] == "cc-by-nc-4.0" and res_nc["license_blocked"] == 1,
        f"row={row_nc['status']} spies={spies_nc} counters={{'license_blocked': {res_nc['license_blocked']}}}",
    )
    res_sa, spies_sa, row_sa = run_one("cc-by-sa-4.0")
    check(
        "(e) default config lets a CC-BY-SA dataset proceed to HARVESTED",
        row_sa["status"] == "HARVESTED" and spies_sa == {"llm": 1, "loader": 1}
        and row_sa["license"] == "cc-by-sa-4.0" and res_sa["datasets_harvested"] == 1,
        f"row={row_sa['status']} spies={spies_sa}",
    )
    res_by, spies_by, row_by = run_one("cc-by-4.0")
    check(
        "(e) default config lets plain CC-BY-4.0 proceed",
        row_by["status"] == "HARVESTED" and spies_by["llm"] == 1,
        f"row={row_by['status']}",
    )

    # (f) adaptation strength: parametrize case counts
    test_src = (Path(REPO) / "tests" / "test_remediation_r8.py").read_text(encoding="utf-8")

    def param_count(func_name: str) -> int:
        start = test_src.index(f"def {func_name}(")
        block = test_src[:start]
        marker = block.rindex("@pytest.mark.parametrize(")
        segment = test_src[marker:start]
        return len(re.findall(r'^\s{8}\("[^"]*",\s*(?:True|False)\)', segment, re.M))

    comp = param_count("test_default_allowlist_composition")
    match = param_count("test_license_matching_wildcards_and_case")
    check(
        "(f) adapted parametrized cases: composition 23, matching 17 (grew, not weakened)",
        comp == 23 and match == 17,
        f"composition={comp} matching={match}",
    )
    check(
        "(f) the mandated direction is pinned (cc-by-nc-4.0 -> False); no 'cc-by*' allowlist input remains",
        '("cc-by-nc-4.0", False)' in test_src and '"cc-by*"' not in test_src
        and '["mit", "apache-2.0", "bsd-*", "cc-by*"]' not in test_src,
        f"nc_false={'(\"cc-by-nc-4.0\", False)' in test_src}",
    )
    stale = [f"{i+1}: {ln.strip()}" for i, ln in enumerate(test_src.splitlines()) if "cc-by*" in ln]
    if stale:
        note(f"(f) stale comment relying on the removed blanket pattern (assertion still valid): {stale}")
    check(
        "(f) new default-config e2e test present",
        "def test_default_config_blocks_nc_licensed_dataset_pre_llm(" in test_src,
    )

    # (g) r9 synthetic input untouched
    r9_src = (Path(REPO) / "tests" / "test_remediation_r9.py").read_text(encoding="utf-8")
    check(
        "(g) r9's synthetic cc-by* validator input is still present and unchanged",
        'cc-by*' in r9_src,
        "cc-by* found in test_remediation_r9.py",
    )

    # machinery untouched: _license_allowed/coercion behave as before on an explicit list
    check(
        "(g) machinery semantics unchanged for explicit lists (fnmatch, case, all-parts)",
        gh._license_allowed("MIT", ["mit"])
        and not gh._license_allowed("gpl-3.0", ["mit"])
        and gh._license_allowed("a | b", ["a", "b"])
        and not gh._license_allowed("a | c", ["a", "b"])
        and gh._license_allowlist_from_config(None) == list(gh.DEFAULT_LICENSE_ALLOWLIST),
    )

    print()
    if NOTES:
        print(f"{len(NOTES)} note(s) recorded for the auditor.")
    print(f"FAILURES: {len(FAILS)}")
    for f in FAILS:
        print(f"  - {f}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())