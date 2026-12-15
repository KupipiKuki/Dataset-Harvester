# vibe_audit.ps1 — read-only Mistral Vibe CLI review adapter (contract: skill `mistral-cli`, recipe 1)
#
# Dispatches a READ-ONLY review to a Vibe-hosted model (default Mistral Large 4),
# verifies the receipt (exit 0, outcome finished, active_model matches), and proves
# the checkout was not modified (pre/post git status + binary diff hash).
#
# Usage:
#   powershell -NoProfile -File qa_qc\vibe_audit.ps1 `
#     -Repo "C:\Git\Corpus Architect" -PromptFile "$env:TEMP\opencode\vibe\audit-1.md" `
#     -EvidenceDir "$env:TEMP\opencode\vibe\audit-1" -Model mistral-large-4-0
#
# Exits 0 only when the review is usable; otherwise writes the receipt and exits 1.

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Repo,
    [Parameter(Mandatory = $true)][string]$PromptFile,
    [Parameter(Mandatory = $true)][string]$EvidenceDir,
    [string]$Model = 'mistral-large-4-0',
    [int]$TimeLimit = 900,
    [int]$MaxTurns = 30,
    [switch]$AllowGrep,
    [switch]$AllowBash
)

$ErrorActionPreference = 'Continue'

function Get-StateHash([string]$r) {
    $status = (& git -C $r status --porcelain -uall 2>&1 | Out-String)
    $diff = (& git -C $r diff --binary HEAD -- 2>&1 | Out-String)
    $head = (& git -C $r rev-parse HEAD 2>&1 | Out-String)
    $sha = [System.Security.Cryptography.SHA256]::Create()
    $bytes = [Text.Encoding]::UTF8.GetBytes($head + "`n" + $status + "`n" + $diff)
    return [BitConverter]::ToString($sha.ComputeHash($bytes)).Replace('-', '')
}

$Repo = (Resolve-Path $Repo).Path
if (-not (Test-Path $PromptFile)) { throw "Prompt file not found: $PromptFile" }
if (-not (Test-Path $EvidenceDir)) { New-Item -ItemType Directory -Force $EvidenceDir | Out-Null }
$PromptFile = (Resolve-Path $PromptFile).Path
$EvidenceDir = (Resolve-Path $EvidenceDir).Path
# Evidence per the `mistral-cli` skill contract: keep the prompt (or its hash) and
# the pre/post git state beside export.json/stdout/stderr/gate.json.
$promptHash = (Get-FileHash -Algorithm SHA256 -Path $PromptFile).Hash.ToLower()
Copy-Item -Path $PromptFile -Destination (Join-Path $EvidenceDir 'prompt.md') -Force
$headBefore = (& git -C $Repo rev-parse HEAD 2>&1 | Out-String).Trim()
$beforeStatus = (& git -C $Repo status --porcelain -uall 2>&1 | Out-String)
[IO.File]::WriteAllText((Join-Path $EvidenceDir 'pre_status.txt'), "HEAD: $headBefore`n$beforeStatus", [Text.UTF8Encoding]::new($false))
$before = Get-StateHash $Repo

$tools = @('--enabled-tools', 'read_file')
if ($AllowGrep) { $tools += @('--enabled-tools', 'grep') }
if ($AllowBash) { $tools += @('--enabled-tools', 'bash') }

$argv = @('--workdir', $Repo, '--model', $Model, '--output', 'json', '--output-dir', $EvidenceDir,
          '--max-turns', "$MaxTurns", '--time-limit', "$TimeLimit", '--prompt-file', $PromptFile) + $tools

$stdoutPath = Join-Path $EvidenceDir 'stdout.txt'
$stderrPath = Join-Path $EvidenceDir 'stderr.txt'
$started = Get-Date
& vibe @argv 1> $stdoutPath 2> $stderrPath
$code = $LASTEXITCODE
$elapsed = [Math]::Round(((Get-Date) - $started).TotalSeconds, 1)
$headAfter = (& git -C $Repo rev-parse HEAD 2>&1 | Out-String).Trim()
$afterStatus = (& git -C $Repo status --porcelain -uall 2>&1 | Out-String)
[IO.File]::WriteAllText((Join-Path $EvidenceDir 'post_status.txt'), "HEAD: $headAfter`n$afterStatus", [Text.UTF8Encoding]::new($false))
$after = Get-StateHash $Repo

$exportPath = Join-Path $EvidenceDir 'export.json'
$export = $null
if (Test-Path $exportPath) { $export = Get-Content $exportPath -Raw -Encoding UTF8 | ConvertFrom-Json }

$summary = [ordered]@{
    mode           = 'read-only'
    prompt_file     = $PromptFile
    prompt_sha256   = $promptHash
    head_before     = $headBefore
    head_after      = $headAfter
    pre_status_file = (Join-Path $EvidenceDir 'pre_status.txt')
    post_status_file = (Join-Path $EvidenceDir 'post_status.txt')
    requested_model = $Model
    observed_model = if ($export) { $export.config.active_model } else { $null }
    outcome        = if ($export) { $export.outcome } else { $null }
    stop_reason    = if ($export) { $export.stop_reason } else { $null }
    cost_usd       = if ($export) { $export.cost_usd } else { $null }
    usage          = if ($export) { $export.usage } else { $null }
    session_id     = if ($export) { $export.session_id } else { $null }
    exit_code      = $code
    elapsed_s      = $elapsed
    tree_unchanged = ($before -eq $after)
    evidence       = $EvidenceDir
}
$summary | ConvertTo-Json -Depth 8 | Set-Content (Join-Path $EvidenceDir 'gate.json') -Encoding UTF8
$summary | ConvertTo-Json -Depth 8

$ok = ($code -eq 0) -and $export -and ($export.outcome -eq 'finished') -and
      ($export.config.active_model -eq $Model) -and ($before -eq $after)
if (-not $ok) {
    Write-Error "Vibe review NOT usable: exit=$code outcome=$($summary.outcome) model=$($summary.observed_model) tree_unchanged=$($summary.tree_unchanged). Evidence: $EvidenceDir"
    exit 1
}
exit 0
