# Runs the functions of auto-gplx-windows.ps1 against stand-ins, on any system that has PowerShell 7 (the real thing runs on Windows).
# Prints PASS or FAIL for each check and exits 1 when one failed.
param([string]$Public)

$ErrorActionPreference = "Stop"
$failed = 0

function Check([string]$Name, [bool]$Condition) {
    if ($Condition) { Write-Output "PASS $Name" } else { Write-Output "FAIL $Name"; $script:failed = $script:failed + 1 }
}

$temp = Join-Path ([IO.Path]::GetTempPath()) ([Guid]::NewGuid().ToString())
New-Item -ItemType Directory -Path $temp | Out-Null
$env:AUTO_GPLX_HOME = Join-Path $temp "home"
$script = Join-Path $Public "extensions/@default/auto-gplx-windows.ps1"

$errors = $null
$tokens = $null
[void][System.Management.Automation.Language.Parser]::ParseFile($script, [ref]$tokens, [ref]$errors)
Check "the script parses" ($errors.Count -eq 0)

. $script -Source (Join-Path $Public "extensions/@default/auto-gplx") -NoOpen
Check "dot-sourcing installs nothing" (-not (Test-Path $HomeDir))
Check "every file it installs is published" (@($Files | Where-Object { -not (Test-Path (Join-Path $Public "extensions/@default/auto-gplx/$_")) }).Count -eq 0)

New-Item -ItemType Directory -Force -Path $HomeDir | Out-Null
Set-Content -Path $LogFile -Value "start"

Get-Source
Check "Get-Source copies every file" (@($Files | Where-Object { -not (Test-Path (Join-Path $AppDir $_)) }).Count -eq 0)

$Source = Join-Path $temp "empty"
New-Item -ItemType Directory -Path $Source | Out-Null
$message = ""
try { Get-Source } catch { $message = "$_" }
Check "a folder that lacks a file names it" ($message -like "Could not copy*")

function New-FakePython([string]$Name, [string]$Answer) {
    $path = Join-Path $temp $Name
    Set-Content -Path $path -Value "#!/bin/sh`necho $Answer"
    chmod +x $path
    return $path
}
$new = New-FakePython "py312" "312"
$old = New-FakePython "py39" "309"
Check "a Python 3.12 is accepted" (Test-Python $new @())
Check "a Python 3.9 is refused" (-not (Test-Python $old @()))
Check "a program that is not there is refused" (-not (Test-Python (Join-Path $temp "nothing") @()))

$env:AUTO_GPLX_PYTHON = $new
$found = Find-Python
Check "the named Python is the one used" ($found.Exe -eq $new)
$env:AUTO_GPLX_PYTHON = $old
$message = ""
try { [void](Find-Python) } catch { $message = "$_" }
Check "a named Python that is too old is told so" ($message -like "*not a Python 3.10 or newer*")
Remove-Item Env:AUTO_GPLX_PYTHON

$code = Invoke-Logged "sh" @("-c", "echo written-to-stderr 1>&2; exit 3")
Check "the exit code of a program is given back" ($code -eq 3)
Check "what a program wrote, even to stderr, is in the log and does not stop the install" ((Get-Content $LogFile -Raw) -match "written-to-stderr")
$code = Invoke-Logged (Join-Path $temp "nothing") @()
Check "a program that cannot be run is a failure, not a crash" ($code -ne 0)

$NoWinget = $true
Check "winget is not used with -NoWinget" (-not (Install-WithWinget "x" "x"))

$message = ""
try { Stop-Install "boom" } catch { $message = "$_" }
Check "Stop-Install stops with its message" ($message -eq "boom")

if ([System.Environment]::OSVersion.Platform -ne "Win32NT") {
    $message = ""
    try { Install-AutoGplx } catch { $message = "$_" }
    Check "it refuses to run anywhere but Windows" ($message -like "*only runs on Windows*")
}

Remove-Item -Recurse -Force $temp
if ($failed -gt 0) { exit 1 }
