param(
    [string]$DataRoot = "C:\Users\LEAN20\Documents\EM_Data\Server_Data",
    [string]$UploadUrl = "https://factory-api.phngocminh-work.workers.dev"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Script = Join-Path $RepoRoot "scripts\sync_static_snapshot.ps1"
$Command = "`$env:FACTORY_API_URL='$UploadUrl'; & '$Script' -DataRoot '$DataRoot' -Upload"
$Action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"$Command`""
$Triggers = @(
    New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday, Saturday -At "12:00"
    New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday, Tuesday, Wednesday, Thursday, Friday, Saturday -At "16:20"
)
$Principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName "FactorySnapshotKV-ProductivityReport" -Action $Action -Trigger $Triggers -Principal $Principal -Description "Upload factory snapshots to Cloudflare KV" -Force | Out-Null
Write-Host "Registered Scheduled Task 'FactorySnapshotKV-ProductivityReport' (Mon-Sat at 12:00 and 16:20)."
