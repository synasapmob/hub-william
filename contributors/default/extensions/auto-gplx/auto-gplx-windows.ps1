# AUTO GPLX for Windows - installs the app for this user and adds it to the Start menu.
#
#   & ([scriptblock]::Create((irm https://hub-william.site/extensions/@default/auto-gplx-windows.ps1))) -Url https://hub-william.site
#
# From the folder of the .zip of the app (Windows does not run a script by double click, so):
#
#   powershell -ExecutionPolicy Bypass -File .\install.ps1
#
# Parameters: -Url ORIGIN   where the source is downloaded from (default: https://hub-william.site)
#             -Source DIR   install the files of this folder, download nothing
#             -NoWinget     do not install Python or the Visual C++ runtime with winget (what is missing is only told)
#             -NoOpen       do not open the app once it is installed
# Settings:   AUTO_GPLX_HOME    where the app and its Python live (default: %LOCALAPPDATA%\Auto GPLX)
#             AUTO_GPLX_PYTHON  the Python that makes the venv (default: the one it finds, or winget installs)
#
# Needs Windows 10 or newer and Python 3.10 or newer (winget installs it when it is missing). It installs for this user. Only the
# Visual C++ runtime, when Windows lacks it, is installed for the whole machine, and Windows asks you to allow that. An app that
# runs as administrator takes no keys or clicks from a program that does not.

param(
    [string]$Url = "https://hub-william.site",
    [string]$Source = "",
    [switch]$NoWinget,
    [switch]$NoOpen
)

$ErrorActionPreference = "Stop"

$AppName = "Auto GPLX"
$Files = @("qt_app.py", "windows_system.py", "engine.py", "key_sequence.py", "question_bank.py", "questions.json", "click_timing.py", "click_sound.py", "app_state.py", "requirements-windows.txt")
$MinPython = 310
$Url = $Url.TrimEnd("/")

$LocalData = $env:LOCALAPPDATA
if (-not $LocalData) { $LocalData = Join-Path $HOME "AppData\Local" }
$HomeDir = $env:AUTO_GPLX_HOME
if (-not $HomeDir) { $HomeDir = Join-Path $LocalData $AppName }
$AppDir = Join-Path $HomeDir "app"
$VenvDir = Join-Path $HomeDir "venv"
$LogFile = Join-Path $HomeDir "install.log"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$VenvPythonW = Join-Path $VenvDir "Scripts\pythonw.exe"
$CommandFile = Join-Path $HomeDir "auto-gplx.cmd"

function Write-Step([string]$Text) {
    Write-Host "==> $Text"
}

# An error that stops the install and shows its message. (`throw`, not `exit`: the person's window stays open.)
function Stop-Install([string]$Text) {
    throw $Text
}

# Runs a program with its output in the log, and returns its exit code. A native program that writes to stderr must not stop the
# install, which is what $ErrorActionPreference = "Stop" would make it do, so that is let go of for the moment.
function Invoke-Logged([string]$Exe, [string[]]$Arguments) {
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    $code = 1
    try {
        & $Exe @Arguments 2>&1 | ForEach-Object { "$_" } | Add-Content -Path $LogFile
        $code = $LASTEXITCODE
    } catch {
        Add-Content -Path $LogFile -Value ("failed to run " + $Exe + ": " + $_)
    } finally {
        $ErrorActionPreference = $previous
    }
    return $code
}

function Test-Python([string]$Exe, [string[]]$Prefix) {
    try {
        $answer = & $Exe @Prefix -c "import sys; print(sys.version_info[0] * 100 + sys.version_info[1])" 2>$null
        if ($LASTEXITCODE -eq 0 -and $answer -and ([int]"$answer" -ge $MinPython)) { return $true }
    } catch {
    }
    return $false
}

# The Python to make the venv with: the one that is named, or the launcher, or one that is on the PATH or in the place the installer of
# python.org uses for a user. (python.exe of WindowsApps only opens the store when there is no Python, and fails this test.)
function Find-Python {
    if ($env:AUTO_GPLX_PYTHON) {
        if (Test-Python $env:AUTO_GPLX_PYTHON @()) { return @{ Exe = $env:AUTO_GPLX_PYTHON; Prefix = @() } }
        Stop-Install ("AUTO_GPLX_PYTHON (" + $env:AUTO_GPLX_PYTHON + ") is not a Python 3.10 or newer.")
    }
    $options = @(
        @{ Exe = "py"; Prefix = @("-3") },
        @{ Exe = "python"; Prefix = @() },
        @{ Exe = "python3"; Prefix = @() }
    )
    $installed = Get-ChildItem -Path (Join-Path $LocalData "Programs\Python\Python3*\python.exe") -ErrorAction SilentlyContinue | Sort-Object FullName -Descending
    foreach ($file in $installed) {
        $options += @{ Exe = $file.FullName; Prefix = @() }
    }
    foreach ($option in $options) {
        if (Test-Python $option.Exe $option.Prefix) { return $option }
    }
    return $null
}

function Install-WithWinget([string]$Id, [string]$What) {
    if ($NoWinget -or -not (Get-Command winget -ErrorAction SilentlyContinue)) { return $false }
    Write-Step "Installing $What with winget (this may take a few minutes)"
    $code = Invoke-Logged "winget" @("install", "-e", "--id", $Id, "--silent", "--accept-package-agreements", "--accept-source-agreements")
    return ($code -eq 0)
}

# Qt opens only when the Visual C++ runtime is there, which a new Windows may not have.
function Test-Qt {
    $env:QT_QPA_PLATFORM = "offscreen"
    $code = Invoke-Logged $VenvPython @("-c", "import sys; sys.path.insert(0, r'$AppDir'); import windows_system; from PySide6.QtWidgets import QApplication; QApplication([])")
    Remove-Item Env:QT_QPA_PLATFORM -ErrorAction SilentlyContinue
    return ($code -eq 0)
}

function Get-Source {
    New-Item -ItemType Directory -Force -Path $AppDir | Out-Null
    Get-ChildItem -Path $AppDir -File -ErrorAction SilentlyContinue | Remove-Item -Force
    foreach ($file in $Files) {
        $target = Join-Path $AppDir $file
        if ($Source) {
            $from = Join-Path $Source $file
            if (-not (Test-Path $from)) { Stop-Install "Could not copy $from" }
            Copy-Item -Path $from -Destination $target -Force
        } else {
            try {
                Invoke-WebRequest -UseBasicParsing -Uri "$Url/extensions/@default/auto-gplx/$file" -OutFile $target
            } catch {
                Stop-Install "Could not download $Url/extensions/@default/auto-gplx/$file"
            }
        }
    }
}

function Install-AutoGplx {
    if ([System.Environment]::OSVersion.Platform -ne "Win32NT") { Stop-Install "$AppName for Windows only runs on Windows." }
    try { [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12 } catch { }

    New-Item -ItemType Directory -Force -Path $HomeDir | Out-Null
    Set-Content -Path $LogFile -Value ("installer: " + (Get-Date))
    Add-Content -Path $LogFile -Value ("windows: " + [System.Environment]::OSVersion.VersionString + "; machine: " + $env:PROCESSOR_ARCHITECTURE)

    # The folder of this script, when it is a file with its files beside it (the .zip), and not a download that is run.
    if (-not $Source -and $PSScriptRoot) {
        $beside = Join-Path $PSScriptRoot "files"
        if (Test-Path $beside) { $script:Source = $beside }
    }

    $python = Find-Python
    if (-not $python) {
        [void](Install-WithWinget "Python.Python.3.12" "Python 3.12")
        $python = Find-Python
    }
    if (-not $python) {
        Stop-Install "Python 3.10 or newer is not installed, and could not be. Install it from python.org (tick 'Add python.exe to PATH'), then run this again."
    }

    Write-Step "Getting the source"
    Get-Source

    Write-Step "Setting up Python (the first time takes a few minutes)"
    if (-not (Test-Path $VenvPython)) {
        $code = Invoke-Logged $python.Exe (@($python.Prefix) + @("-m", "venv", $VenvDir))
        if ($code -ne 0) { Stop-Install "Could not make the Python environment. The full log is in $LogFile" }
    }
    [void](Invoke-Logged $VenvPython @("-m", "pip", "install", "--quiet", "--upgrade", "pip"))
    $code = Invoke-Logged $VenvPython @("-m", "pip", "install", "--quiet", "-r", (Join-Path $AppDir "requirements-windows.txt"))
    if ($code -ne 0) {
        Get-Content $LogFile -Tail 8 | ForEach-Object { Write-Host $_ }
        Stop-Install "Could not download the Python packages (PySide6 is about 100 MB, from pypi.org). Check that this machine has internet, then run this again. The full log is in $LogFile"
    }

    Write-Step "Checking that the window can open"
    if (-not (Test-Qt)) {
        $id = "Microsoft.VCRedist.2015+.x64"
        if ($env:PROCESSOR_ARCHITECTURE -eq "ARM64") { $id = "Microsoft.VCRedist.2015+.arm64" }
        [void](Install-WithWinget $id "the Visual C++ runtime")
        if (-not (Test-Qt)) {
            Get-Content $LogFile -Tail 8 | ForEach-Object { Write-Host $_ }
            Stop-Install "The app's libraries do not load. The Visual C++ runtime is probably missing: install it from https://aka.ms/vs/17/release/vc_redist.x64.exe (or vc_redist.arm64.exe), then run this again. The full log is in $LogFile"
        }
    }

    Write-Step "Adding the command and the Start menu entry"
    $appScript = Join-Path $AppDir "qt_app.py"
    Set-Content -Path $CommandFile -Encoding ASCII -Value ("@echo off`r`n" + '"' + $VenvPython + '" "' + $appScript + '" %*')
    $shortcut = ""
    try {
        $shortcut = Join-Path ([Environment]::GetFolderPath("Programs")) ($AppName + ".lnk")
        $link = (New-Object -ComObject WScript.Shell).CreateShortcut($shortcut)
        $link.TargetPath = $VenvPythonW
        $link.Arguments = '"' + $appScript + '"'
        $link.WorkingDirectory = $AppDir
        $link.Description = "Presses keys and clicks for you"
        $link.Save()
    } catch {
        Write-Host "  (The Start menu entry could not be made: $_)"
        $shortcut = ""
    }

    Write-Host ""
    Write-Host "Installed. Open $AppName from the Start menu, or run: $CommandFile"

    Write-Host ""
    Write-Host "What this machine lets the app do ($CommandFile --check):"
    $previous = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        & $VenvPython $appScript "--check" 2>&1 | ForEach-Object { Write-Host ("  " + $_) }
    } finally {
        $ErrorActionPreference = $previous
    }
    Write-Host "  An app that runs as administrator takes no keys or clicks from this one unless this one runs as administrator too."

    Write-Host ""
    $removal = "To remove it: Remove-Item -Recurse -Force `"$HomeDir`""
    if ($shortcut) { $removal = $removal + "; Remove-Item `"$shortcut`"" }
    Write-Host $removal

    if (-not $NoOpen) {
        Start-Process -FilePath $VenvPythonW -ArgumentList @('"' + $appScript + '"') | Out-Null
    }
}

# When this file is dot-sourced (to test its functions) nothing is installed.
if ($MyInvocation.InvocationName -ne ".") {
    Install-AutoGplx
}
