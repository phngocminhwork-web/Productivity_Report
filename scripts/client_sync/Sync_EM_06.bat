@echo off
setlocal EnableExtensions DisableDelayedExpansion
chcp 65001 >nul

:: ============================================================================
:: Cau hinh mac dinh (co the sua truc tiep tai day hoac nhap khi double-click)
:: ============================================================================
set "SOURCE=C:\TroCutCAD\AWCPrograms\MachineInfo.db"
set "DESTINATION=\\192.168.43.90\Server_Data\EM_06_Component.db"
set "FILTER=*"
set "RECURSE=0"
set "TASK_NAME=ClientFileSync_EM_06"

set "APP_DIR=%LOCALAPPDATA%\ClientFileSync"
set "CONFIG_FILE=%APP_DIR%\config.cmd"
set "LOG_DIR=%APP_DIR%"

if exist "%CONFIG_FILE%" call "%CONFIG_FILE%"
if defined SYNC_SOURCE set "SOURCE=%SYNC_SOURCE%"
if defined SYNC_DESTINATION set "DESTINATION=%SYNC_DESTINATION%"
if defined SYNC_FILTER set "FILTER=%SYNC_FILTER%"
if defined SYNC_RECURSE set "RECURSE=%SYNC_RECURSE%"
if defined SYNC_LOG_DIR set "LOG_DIR=%SYNC_LOG_DIR%"

set "LOG_FILE=%LOG_DIR%\sync.log"

if /I "%~1"=="--run" (
    call :DoSync
    exit /b %ERRORLEVEL%
)
if /I "%~1"=="--auto" (
    call :InstallTask
    call :DoSync
    exit /b %ERRORLEVEL%
)
if /I "%~1"=="--uninstall" (
    call :UninstallTask
    exit /b %ERRORLEVEL%
)
if /I "%~1"=="--status" (
    call :ShowStatus
    exit /b %ERRORLEVEL%
)
if /I "%~1"=="--test" (
    call :RunSelfTest
    exit /b %ERRORLEVEL%
)

:: Double-click (khong co tham so): an cmd ngay lap tuc, xin quyen Admin 1 lan de cai Task Highest & sync ngam
net session >nul 2>&1
if errorlevel 1 (
    powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command "Start-Process -FilePath 'cmd.exe' -ArgumentList '/c \"\"%~f0\" --auto\"' -Verb RunAs -WindowStyle Hidden"
) else (
    start "" conhost.exe --headless cmd.exe /c ""%~f0" --auto"
)
exit /b 0

:: ============================================================================
:: Thuc hien dong bo
:: ============================================================================
:DoSync
if not exist "%LOG_DIR%" mkdir "%LOG_DIR%" >nul 2>&1
call :TrimLog

if not defined SOURCE (
    call :WriteLog "ERROR: SOURCE is empty."
    exit /b 1
)
if not defined DESTINATION (
    call :WriteLog "ERROR: DESTINATION is empty."
    exit /b 1
)
if not exist "%SOURCE%" (
    call :WriteLog "ERROR: Source not found: %SOURCE%"
    echo [LOI] Khong tim thay nguon: %SOURCE%
    exit /b 1
)

if exist "%SOURCE%\*" (
    call :SyncDir
    if not errorlevel 1 exit /b 0
)

goto :SafeCopy

:SyncDir
if not exist "%DESTINATION%" mkdir "%DESTINATION%" >nul 2>&1
set "ROBO_OPTS=/IS /IT /R:2 /W:2 /NP /NDL /NJH /NJS"
if "%RECURSE%"=="1" set "ROBO_OPTS=/E /IS /IT /R:2 /W:2 /NP /NDL /NJH /NJS"
robocopy "%SOURCE%" "%DESTINATION%" "%FILTER%" %ROBO_OPTS% >nul
set "RC=%ERRORLEVEL%"
if %RC% GEQ 8 (
    call :WriteLog "WARN robocopy rc=%RC%, falling back to FileShare.ReadWrite copy"
    exit /b 1
)
if %RC% EQU 0 (
    call :WriteLog "OK no changes: %SOURCE% to %DESTINATION% [%FILTER%]"
    echo [OK] Khong co thay doi moi.
    exit /b 0
)
call :WriteLog "OK synced rc=%RC%: %SOURCE% to %DESTINATION% [%FILTER%]"
echo [OK] Da dong bo thay doi - robocopy rc=%RC%.
exit /b 0

:SafeCopy
powershell -NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference='Stop';" ^
    "$src=$env:SOURCE; $dst=$env:DESTINATION; $flt=$env:FILTER; $rec=($env:RECURSE -eq '1');" ^
    "function Copy-SafeFile([string]$s, [string]$d) {" ^
    "  $parent = Split-Path -Parent $d;" ^
    "  if ($parent -and -not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }" ^
    "  $tmp = $d + '.tmp_' + [Guid]::NewGuid().ToString('N');" ^
    "  try {" ^
    "    $in = [System.IO.File]::Open($s, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, [System.IO.FileShare]::ReadWrite);" ^
    "    try {" ^
    "      $out = [System.IO.File]::Create($tmp);" ^
    "      try { $in.CopyTo($out) } finally { $out.Dispose() }" ^
    "    } finally { $in.Dispose() }" ^
    "    Move-Item -LiteralPath $tmp -Destination $d -Force;" ^
    "  } finally {" ^
    "    if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue }" ^
    "  }" ^
    "  return $true" ^
    "}" ^
    "$copied = 0;" ^
    "if (Test-Path -LiteralPath $src -PathType Leaf) {" ^
    "  $target = if ((Test-Path -LiteralPath $dst -PathType Container) -or $dst.EndsWith('\')) { Join-Path $dst (Split-Path -Leaf $src) } else { $dst };" ^
    "  if (Copy-SafeFile $src $target) { $copied++ }" ^
    "} else {" ^
    "  $files = Get-ChildItem -LiteralPath $src -Filter $flt -File -Recurse:$rec;" ^
    "  foreach ($f in $files) {" ^
    "    $rel = $f.FullName.Substring($src.TrimEnd('\').Length).TrimStart('\');" ^
    "    $target = Join-Path $dst $rel;" ^
    "    if (Copy-SafeFile $f.FullName $target) { $copied++ }" ^
    "  }" ^
    "}" ^
    "Write-Output $copied" > "%TEMP%\cfs_count.tmp" 2> "%TEMP%\cfs_err.tmp"

if errorlevel 1 (
    set /p ERR_MSG=<"%TEMP%\cfs_err.tmp"
    call :WriteLog "ERROR: %ERR_MSG%"
    echo [LOI] %ERR_MSG%
    del /q "%TEMP%\cfs_count.tmp" "%TEMP%\cfs_err.tmp" >nul 2>&1
    exit /b 1
)

set /p COPIED_CNT=<"%TEMP%\cfs_count.tmp"
del /q "%TEMP%\cfs_count.tmp" "%TEMP%\cfs_err.tmp" >nul 2>&1
call :WriteLog "OK (safe-copy=%COPIED_CNT%): %SOURCE% to %DESTINATION%"
echo [OK] Da kiem tra / copy %COPIED_CNT% file.
exit /b 0

:: ============================================================================
:: Cai dat / Go bo Task Scheduler (chay an hoan toan moi 1 phut)
:: ============================================================================
:InstallTask
powershell -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference='Stop';" ^
    "$bat = '%~f0';" ^
    "$action = New-ScheduledTaskAction -Execute 'conhost.exe' -Argument ('--headless cmd.exe /c \"\"' + $bat + '\" --run\"');" ^
    "$t1 = New-ScheduledTaskTrigger -Once -At (Get-Date).AddSeconds(5) -RepetitionInterval (New-TimeSpan -Minutes 1);" ^
    "$t2 = New-ScheduledTaskTrigger -AtLogOn -User ([System.Security.Principal.WindowsIdentity]::GetCurrent().Name);" ^
    "$t2.Repetition = $t1.Repetition;" ^
    "$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable;" ^
    "Register-ScheduledTask -TaskName $env:TASK_NAME -Action $action -Trigger @($t1, $t2) -Settings $settings -RunLevel Highest -Force | Out-Null;"

if errorlevel 1 (
    echo [LOI] Khong the cai dat Task Scheduler.
    exit /b 1
)
echo [OK] Da cai dat Task '%TASK_NAME%' chay an moi 1 phut.
call :WriteLog "TASK INSTALLED: %TASK_NAME%"
exit /b 0

:UninstallTask
schtasks /Delete /TN "%TASK_NAME%" /F >nul 2>&1
if errorlevel 1 (
    echo [THONG BAO] Task '%TASK_NAME%' khong ton tai hoac da duoc go bo.
) else (
    echo [OK] Da go bo Task '%TASK_NAME%'.
    call :WriteLog "TASK UNINSTALLED: %TASK_NAME%"
)
exit /b 0

:ShowStatus
echo.
echo --- Trang thai Task Scheduler ---
schtasks /Query /TN "%TASK_NAME%" /FO LIST /V 2>nul | findstr /I "TaskName Status Next Last Result"
if errorlevel 1 echo (Chua cai dat Task '%TASK_NAME%')
echo.
echo --- 20 dong log gan nhat (%LOG_FILE%) ---
if exist "%LOG_FILE%" (
    powershell -NoProfile -Command "Get-Content -LiteralPath $env:LOG_FILE -Tail 20"
) else (
    echo (Chua co log)
)
exit /b 0

:WriteLog
for /f "delims=" %%T in ('powershell -NoProfile -WindowStyle Hidden -Command "Get-Date -Format 'yyyy-MM-dd HH:mm:ss'"') do set "NOW=%%T"
>> "%LOG_FILE%" echo [%NOW%] %~1
exit /b 0

:TrimLog
if not exist "%LOG_FILE%" exit /b 0
for %%A in ("%LOG_FILE%") do if %%~zA GTR 1048576 (
    powershell -NoProfile -WindowStyle Hidden -Command "$c = Get-Content -LiteralPath $env:LOG_FILE -Tail 500; Set-Content -LiteralPath $env:LOG_FILE -Value $c"
)
exit /b 0

:: ============================================================================
:: Tu kiem thu (--test)
:: ============================================================================
:RunSelfTest
set "BAT_SELF=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
    "$ErrorActionPreference='Stop';" ^
    "$BatPath=$env:BAT_SELF;" ^
    "$TempRoot=Join-Path ([System.IO.Path]::GetTempPath()) ('ClientFileSyncTest_' + [Guid]::NewGuid().ToString('N'));" ^
    "$SrcDir=Join-Path $TempRoot 'src'; $DstDir=Join-Path $TempRoot 'dst'; $LogDir=Join-Path $TempRoot 'log';" ^
    "New-Item -ItemType Directory -Path $SrcDir,$DstDir,$LogDir -Force | Out-Null;" ^
    "function Run-Bat([string]$s,[string]$d,[string]$f='*'){" ^
    "  $env:SYNC_SOURCE=$s; $env:SYNC_DESTINATION=$d; $env:SYNC_FILTER=$f; $env:SYNC_RECURSE='0'; $env:SYNC_LOG_DIR=$LogDir;" ^
    "  try { $o = & cmd.exe /c ('\"' + $BatPath + '\" --run') 2>&1; if($LASTEXITCODE -ne 0){ throw ('Bat failed: ' + ($o -join ' ')) } }" ^
    "  finally { Remove-Item Env:SYNC_SOURCE,Env:SYNC_DESTINATION,Env:SYNC_FILTER,Env:SYNC_RECURSE,Env:SYNC_LOG_DIR -ErrorAction SilentlyContinue }" ^
    "}" ^
    "try {" ^
    "  Set-Content (Join-Path $SrcDir 'EM_02.db') 'v1' -NoNewline;" ^
    "  Set-Content (Join-Path $SrcDir 'ignore.txt') 'skip' -NoNewline;" ^
    "  Run-Bat $SrcDir $DstDir '*.db*';" ^
    "  if(-not (Test-Path (Join-Path $DstDir 'EM_02.db'))){ throw 'Test 1 failed' };" ^
    "  if(Test-Path (Join-Path $DstDir 'ignore.txt')){ throw 'Test 1 failed: ignore.txt' };" ^
    "  Write-Host '[PASS] Test 1: Folder sync with filter';" ^
    "  $ls=Join-Path $SrcDir 'locked.db'; $ld=Join-Path $DstDir 'locked_copy.db';" ^
    "  Set-Content $ls 'locked-data' -NoNewline;" ^
    "  $fs=[System.IO.File]::Open($ls,[System.IO.FileMode]::Open,[System.IO.FileAccess]::ReadWrite,[System.IO.FileShare]::ReadWrite);" ^
    "  try {" ^
    "    Run-Bat $ls $ld; if((Get-Content $ld -Raw) -ne 'locked-data'){ throw 'Test 4 failed' };" ^
    "    $t0=(Get-Item $ld).LastWriteTimeUtc; Start-Sleep -Milliseconds 100; Run-Bat $ls $ld;" ^
    "    if((Get-Item $ld).LastWriteTimeUtc -le $t0){ throw 'Test 2 failed: unconditional copy did not update timestamp' };" ^
    "  } finally { $fs.Dispose() };" ^
    "  Write-Host '[PASS] Test 2 & 4: Unconditional copy + FileShare.ReadWrite lock';" ^
    "  if(-not (Test-Path (Join-Path $LogDir 'sync.log'))){ throw 'Test 5 failed' };" ^
    "  Write-Host '[PASS] Test 5: Log file created';" ^
    "  Write-Host 'ALL TESTS PASSED.';" ^
    "} finally { Remove-Item -LiteralPath $TempRoot -Recurse -Force -ErrorAction SilentlyContinue }"
exit /b %ERRORLEVEL%
