# vibe_coder.ps1 — bounded-write Mistral Vibe CLI coder adapter (contract: skill `mistral-cli`, recipe 2)
#
# Dispatches a bounded coding task to a Vibe-hosted model (default GLM 5.3;
# GLM 5.3 / GLM 5.3 Flash are Mistral-CLI-only -- never an OpenCode provider),
# requires a CLEAN checkout, verifies the receipt (exit 0, outcome finished,
# active_model matches), and FAILS CLOSED unless every changed path matches the
# allowlist and at least one path changed.
#
# Usage:
#   powershell -NoProfile -File qa_qc\vibe_coder.ps1 `
#     -Repo "C:\Git\Corpus Architect" -PromptFile "$env:TEMP\opencode\vibe\coder-1.md" `
#     -AllowPath 'corpus_architect/**','tests/**','schemas/**','pyproject.toml' `
#     -EvidenceDir "$env:TEMP\opencode\vibe\coder-1" -Model zai-glm-5-3
#
# Exits 0 only when the bounded write is usable; otherwise writes the receipt and exits 1.

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Repo,
    [Parameter(Mandatory = $true)][string]$PromptFile,
    [Parameter(Mandatory = $true)][string[]]$AllowPath,
    [Parameter(Mandatory = $true)][string]$EvidenceDir,
    [string]$Model = 'zai-glm-5-3',
    [int]$TimeLimit = 1800,
    [int]$MaxTurns = 40
)

$ErrorActionPreference = 'Continue'

# Native `powershell -File` joins a comma-separated -AllowPath array into ONE
# token (Count=1, "a,b,c"), so no wildcard matches. Normalise by splitting each
# element on commas; both `-AllowPath 'a','b'` and `-AllowPath 'a,b'` then work.
$AllowPath = @(
    $AllowPath | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ }
)

function Get-Porcelain([string]$r) {
    @(& git -C $r status --porcelain -uall 2>&1) | Where-Object { $_ -and ($_ -notmatch '^warning:') }
}
function Get-Path([string]$line) {
    (($line.Substring(3) -split ' -> ')[-1].Trim('"')) -replace '\\', '/'
}
function Test-Allow([string]$p, [string[]]$globs) {
    foreach ($g in $globs) {
        $rx = [regex]::Escape(($g -replace '\\', '/')).Replace('\*\*', '.*').Replace('\*', '[^/]*').Replace('\?', '[^/]')
        if ($p -match "^$rx$") { return $true }
    }
    return $false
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

$before = Get-Porcelain $Repo
if ($before.Count -gt 0) {
    Write-Error "Clean checkout required; found $($before.Count) changed/untracked path(s): $($before -join '; ')"
    exit 1
}

$argv = @('--workdir', $Repo, '--model', $Model, '--output', 'json', '--output-dir', $EvidenceDir,
          '--max-turns', "$MaxTurns", '--time-limit', "$TimeLimit", '--prompt-file', $PromptFile,
          '--enabled-tools', 'read_file', '--enabled-tools', 'grep',
          '--enabled-tools', 'edit', '--enabled-tools', 'write_file',
          '--enabled-tools', 'powershell', '--enabled-tools', 'bash')

$stdoutPath = Join-Path $EvidenceDir 'stdout.txt'
$stderrPath = Join-Path $EvidenceDir 'stderr.txt'
$started = Get-Date
& vibe @argv 1> $stdoutPath 2> $stderrPath
$code = $LASTEXITCODE
$elapsed = [Math]::Round(((Get-Date) - $started).TotalSeconds, 1)

$after = Get-Porcelain $Repo
$headAfter = (& git -C $Repo rev-parse HEAD 2>&1 | Out-String).Trim()
$afterStatus = (& git -C $Repo status --porcelain -uall 2>&1 | Out-String)
[IO.File]::WriteAllText((Join-Path $EvidenceDir 'post_status.txt'), "HEAD: $headAfter`n$afterStatus", [Text.UTF8Encoding]::new($false))
$changed = @($after | ForEach-Object { Get-Path $_ } | Where-Object { $_ } | Sort-Object -Unique)
$outside = @($changed | Where-Object { -not (Test-Allow $_ $AllowPath) })

$exportPath = Join-Path $EvidenceDir 'export.json'
$export = $null
if (Test-Path $exportPath) { $export = Get-Content $exportPath -Raw -Encoding UTF8 | ConvertFrom-Json }

$summary = [ordered]@{
    mode            = 'bounded-write'
    prompt_file     = $PromptFile
    prompt_sha256   = $promptHash
    head_before     = $headBefore
    head_after      = $headAfter
    pre_status_file = (Join-Path $EvidenceDir 'pre_status.txt')
    post_status_file = (Join-Path $EvidenceDir 'post_status.txt')
    requested_model = $Model
    observed_model  = if ($export) { $export.config.active_model } else { $null }
    outcome         = if ($export) { $export.outcome } else { $null }
    stop_reason     = if ($export) { $export.stop_reason } else { $null }
    cost_usd        = if ($export) { $export.cost_usd } else { $null }
    usage           = if ($export) { $export.usage } else { $null }
    session_id      = if ($export) { $export.session_id } else { $null }
    exit_code       = $code
    elapsed_s       = $elapsed
    changed_paths   = $changed
    outside_allowlist = $outside
    evidence        = $EvidenceDir
}
$summary | ConvertTo-Json -Depth 8 | Set-Content (Join-Path $EvidenceDir 'gate.json') -Encoding UTF8
$summary | ConvertTo-Json -Depth 8

$ok = ($code -eq 0) -and $export -and ($export.outcome -eq 'finished') -and
      ($export.config.active_model -eq $Model) -and ($changed.Count -gt 0) -and ($outside.Count -eq 0)
if (-not $ok) {
    Write-Error "Vibe coder run NOT usable: exit=$code outcome=$($summary.outcome) model=$($summary.observed_model) changed=$($changed.Count) outside=$($outside -join ', '). Evidence: $EvidenceDir"
    exit 1
}
exit 0
