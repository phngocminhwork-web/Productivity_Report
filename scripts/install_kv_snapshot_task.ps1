param(
    [string]$DataRoot = "C:\Users\LEAN20\Documents\EM_Data\Server_Data",
    [string]$UploadUrl = "https://factory-api.phngocminh-work.workers.dev"
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$Script = Join-Path $RepoRoot "scripts\sync_static_snapshot.ps1"
$Command = "`$env:FACTORY_API_URL='$UploadUrl'; & '$Script' -DataRoot '$DataRoot' -Upload"
$Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command `"$Command`""
$Start = (Get-Date).AddMinutes(1).ToString("yyyy-MM-ddTHH:mm:ss")
$User = "$env:USERDOMAIN\$env:USERNAME"
$Escape = { param($s) [System.Security.SecurityElement]::Escape($s) }

# Lặp 5 phút không giới hạn: Repetition không có <Duration> = chạy mãi (New-ScheduledTaskTrigger không làm được).
$Xml = @"
<?xml version="1.0" encoding="UTF-16"?>
<Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">
  <RegistrationInfo>
    <Description>Upload factory snapshots to Cloudflare KV</Description>
  </RegistrationInfo>
  <Triggers>
    <TimeTrigger>
      <StartBoundary>$Start</StartBoundary>
      <Repetition>
        <Interval>PT5M</Interval>
        <StopAtDurationEnd>false</StopAtDurationEnd>
      </Repetition>
      <Enabled>true</Enabled>
    </TimeTrigger>
  </Triggers>
  <Principals>
    <Principal id="Author">
      <UserId>$(& $Escape $User)</UserId>
      <LogonType>InteractiveToken</LogonType>
      <RunLevel>LeastPrivilege</RunLevel>
    </Principal>
  </Principals>
  <Settings>
    <MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy>
    <DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries>
    <StopIfGoingOnBatteries>false</StopIfGoingOnBatteries>
    <StartWhenAvailable>true</StartWhenAvailable>
    <ExecutionTimeLimit>PT10M</ExecutionTimeLimit>
    <Enabled>true</Enabled>
  </Settings>
  <Actions Context="Author">
    <Exec>
      <Command>powershell.exe</Command>
      <Arguments>$(& $Escape $Arguments)</Arguments>
    </Exec>
  </Actions>
</Task>
"@

Register-ScheduledTask -TaskName "FactorySnapshotKV-ProductivityReport" -Xml $Xml -Force | Out-Null
Write-Host "Registered Scheduled Task 'FactorySnapshotKV-ProductivityReport' (repeats every 5 minutes)."
