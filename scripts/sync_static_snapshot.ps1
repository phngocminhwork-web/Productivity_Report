param(
    [string]$DataRoot = "C:\Users\LEAN20\Documents\EM_Data\Server_Data",
    [switch]$Push
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $RepoRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = "python"
}

Push-Location $RepoRoot
try {
    & $Python "scripts/sync_static_snapshot.py" --data-root $DataRoot
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }

    if ($Push) {
        $changed = git status --porcelain productivity_web/data/snapshots bao_cao_ca.csv
        if ($changed) {
            git add productivity_web/data/snapshots bao_cao_ca.csv
            git commit -m "chore(snapshot): sync latest factory data before shutdown"
            git push
        } else {
            Write-Host "No snapshot changes to push."
        }
    }
} finally {
    Pop-Location
}
