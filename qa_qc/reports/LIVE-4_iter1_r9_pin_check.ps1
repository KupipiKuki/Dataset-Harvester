# QAQC evidence (LIVE-4 iter 1): is the tests/test_remediation_r9.py edit a
# WEAKENING or an ADDITIVE pin adaptation?
#
# Method: build a scratch copy of the repo OUTSIDE the working tree
# (module + the r9 test + conftest), then run the r9 manifest-key-list test
# twice:
#   leg 1  module AS LANDED (quarantine_semantics emitted)  -> expect PASS
#   leg 2  module with the DOC-2 emission REMOVED           -> expect FAIL
# Leg 2 proves the updated expected-list is a LIVE pin: if the DOC-2 note
# were removed from the manifest, the r9 test still fails. Nothing in the
# repo working tree is touched.
$ErrorActionPreference = "Stop"
$repo = "O:\Data\Programming\Github\Dataset Harvester"
$scratch = "$env:TEMP\opencode\live4_r9_scratch"

if (Test-Path $scratch) { Remove-Item -Recurse -Force $scratch }
New-Item -ItemType Directory -Path "$scratch\tests" -Force | Out-Null
Copy-Item "$repo\gemma_dataset_harvester.py" "$scratch\gemma_dataset_harvester.py" -Force
Copy-Item "$repo\tests\test_remediation_r9.py" "$scratch\tests\test_remediation_r9.py" -Force
Copy-Item "$repo\tests\conftest.py" "$scratch\tests\conftest.py" -Force

Write-Output "=== LEG 1: module AS LANDED (quarantine_semantics emitted) ==="
Push-Location $scratch
python -m pytest tests/test_remediation_r9.py::test_run_category_failure_isolated_and_manifest_incremental -v 2>&1 | Select-Object -Last 6
Write-Output "LEG1_EXIT=$LASTEXITCODE"
Pop-Location

Write-Output ""
Write-Output "=== LEG 2: DOC-2 emission REMOVED from the scratch module ==="
$mod = Get-Content "$scratch\gemma_dataset_harvester.py" -Raw
$needle = '                "quarantine_semantics": _QUARANTINE_SEMANTICS_NOTE,' + "`n"
$count = ([regex]::Matches($mod, [regex]::Escape($needle))).Count
Write-Output "occurrences of the harvest-writer emission line: $count"
$mod2 = $mod.Replace($needle, "")
$mod2 = $mod2.Replace('        "quarantine_semantics": _QUARANTINE_SEMANTICS_NOTE,' + "`n", "")
Set-Content "$scratch\gemma_dataset_harvester.py" -Value $mod2 -NoNewline -Encoding utf8
$left = (Select-String -Path "$scratch\gemma_dataset_harvester.py" -Pattern "quarantine_semantics" -SimpleMatch).Count
Write-Output "remaining 'quarantine_semantics' mentions in the scratch module: $left"

Push-Location $scratch
python -m pytest tests/test_remediation_r9.py::test_run_category_failure_isolated_and_manifest_incremental -v 2>&1 | Select-Object -Last 25
Write-Output "LEG2_EXIT=$LASTEXITCODE"
Pop-Location

Remove-Item -Recurse -Force $scratch
Write-Output ""
Write-Output "scratch removed; repo working tree untouched:"
Push-Location $repo
git status --porcelain=v1 --untracked-files=all
Pop-Location
