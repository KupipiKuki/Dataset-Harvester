# QAQC evidence (LIVE-4 iter 1), leg 2 with the FULL assertion diff:
# remove the DOC-2 emission from a scratch copy of the module and show the
# complete pytest diff for the r9 manifest key-list pin.
$ErrorActionPreference = "Stop"
$repo = "O:\Data\Programming\Github\Dataset Harvester"
$scratch = "$env:TEMP\opencode\live4_r9_scratch2"
if (Test-Path $scratch) { Remove-Item -Recurse -Force $scratch }
New-Item -ItemType Directory -Path "$scratch\tests" -Force | Out-Null
Copy-Item "$repo\gemma_dataset_harvester.py" "$scratch\gemma_dataset_harvester.py" -Force
Copy-Item "$repo\tests\test_remediation_r9.py" "$scratch\tests\test_remediation_r9.py" -Force
Copy-Item "$repo\tests\conftest.py" "$scratch\tests\conftest.py" -Force

# remove BOTH emission lines (harvest writer + revise writer)
$lines = Get-Content "$scratch\gemma_dataset_harvester.py"
$kept = $lines | Where-Object { $_ -notmatch '"quarantine_semantics":\s*_QUARANTINE_SEMANTICS_NOTE,' }
Write-Output ("emission lines removed: " + ($lines.Count - $kept.Count))
Set-Content "$scratch\gemma_dataset_harvester.py" -Value $kept -Encoding utf8
Write-Output ("remaining 'quarantine_semantics' mentions: " +
    (Select-String -Path "$scratch\gemma_dataset_harvester.py" -Pattern "quarantine_semantics" -SimpleMatch).Count)

Push-Location $scratch
python -m pytest "tests/test_remediation_r9.py::test_run_category_failure_isolated_and_manifest_incremental" -vv --tb=long 2>&1 |
    Select-String -Pattern "AssertionError|assert list|Full diff|^\s*[-+]\s*'|E  " | ForEach-Object { $_.Line }
Write-Output "LEG2_EXIT=$LASTEXITCODE"
Pop-Location
Remove-Item -Recurse -Force $scratch
Write-Output "scratch removed."
