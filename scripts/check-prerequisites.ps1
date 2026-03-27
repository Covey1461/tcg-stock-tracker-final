# TCG Stock Tracker - Prerequisites Check Script (Windows PowerShell)
# This script checks for and optionally installs all required dependencies.
# Usage: .\scripts\check-prerequisites.ps1 [-Install]

param(
    [switch]$Install
)

$ErrorActionPreference = "Stop"

$passed = 0
$failed = 0
$warnings = 0

function Print-Status {
    param([string]$Status, [string]$Name, [string]$Detail)
    switch ($Status) {
        "ok"   { Write-Host "  ✔ $Name — $Detail" -ForegroundColor Green; $script:passed++ }
        "fail" { Write-Host "  ✘ $Name — $Detail" -ForegroundColor Red; $script:failed++ }
        "warn" { Write-Host "  ⚠ $Name — $Detail" -ForegroundColor Yellow; $script:warnings++ }
    }
}

function Test-Command {
    param([string]$Command)
    try { Get-Command $Command -ErrorAction Stop | Out-Null; return $true }
    catch { return $false }
}

Write-Host ""
Write-Host "═══════════════════════════════════════════════════"
Write-Host "  TCG Stock Tracker — Prerequisites Check"
Write-Host "═══════════════════════════════════════════════════"
Write-Host ""
Write-Host "  Detected OS: Windows"
Write-Host ""

# ─── 1. Package Manager (winget) ────────────────────
Write-Host "── Package Manager ──"
$hasWinget = Test-Command "winget"
if ($hasWinget) {
    try {
        $wingetVer = (winget --version 2>&1) | Out-String
        Print-Status "ok" "winget" $wingetVer.Trim()
    } catch {
        Print-Status "ok" "winget" "available"
    }
} else {
    Print-Status "warn" "winget" "not found. winget ships with Windows 10/11. Install App Installer from the Microsoft Store."
    Write-Host "    Direct download: https://aka.ms/getwinget" -ForegroundColor Yellow
}
Write-Host ""

# ─── 2. Docker & Docker Compose ─────────────────────
Write-Host "── Docker ──"
if (Test-Command "docker") {
    $dockerVer = (docker --version 2>&1) | Out-String
    Print-Status "ok" "Docker" $dockerVer.Trim()
} else {
    if ($Install -and $hasWinget) {
        Write-Host "  Installing Docker Desktop via winget..."
        winget install Docker.DockerDesktop --accept-source-agreements --accept-package-agreements
        Print-Status "warn" "Docker" "installed — please restart your terminal and launch Docker Desktop"
    } elseif ($Install) {
        Print-Status "fail" "Docker" "not found. Download from https://docs.docker.com/desktop/install/windows-install/"
    } else {
        $msg = "not found."
        if ($hasWinget) { $msg += " Install via: winget install Docker.DockerDesktop" }
        else { $msg += " Download from https://docs.docker.com/desktop/install/windows-install/" }
        Print-Status "fail" "Docker" $msg
    }
}

if (Test-Command "docker") {
    try {
        $composeVer = (docker compose version 2>&1) | Out-String
        Print-Status "ok" "Docker Compose" $composeVer.Trim()
    } catch {
        Print-Status "fail" "Docker Compose" "not found. Included with Docker Desktop — try restarting Docker."
    }

    # Check if Docker daemon is running
    try {
        docker info 2>&1 | Out-Null
        Print-Status "ok" "Docker Daemon" "running"
    } catch {
        Print-Status "warn" "Docker Daemon" "not running — please start Docker Desktop"
    }
}
Write-Host ""

# ─── 3. Node.js & npm ───────────────────────────────
Write-Host "── Node.js & npm ──"
if (Test-Command "node") {
    $nodeVer = (node --version 2>&1) | Out-String
    $nodeVerTrimmed = $nodeVer.Trim()
    $nodeMajor = [int]($nodeVerTrimmed -replace '^v(\d+)\..*', '$1')
    if ($nodeMajor -ge 18) {
        Print-Status "ok" "Node.js" "$nodeVerTrimmed (>= 18 ✓)"
    } else {
        Print-Status "fail" "Node.js" "$nodeVerTrimmed (requires >= 18)"
    }
} else {
    if ($Install -and $hasWinget) {
        Write-Host "  Installing Node.js LTS via winget..."
        winget install OpenJS.NodeJS.LTS --accept-source-agreements --accept-package-agreements
        Print-Status "warn" "Node.js" "installed — please restart your terminal"
    } elseif ($Install) {
        Print-Status "fail" "Node.js" "not found. Download from https://nodejs.org/"
    } else {
        $msg = "not found."
        if ($hasWinget) { $msg += " Install via: winget install OpenJS.NodeJS.LTS" }
        else { $msg += " Download from https://nodejs.org/" }
        Print-Status "fail" "Node.js" $msg
    }
}

if (Test-Command "npm") {
    $npmVer = (npm --version 2>&1) | Out-String
    Print-Status "ok" "npm" "v$($npmVer.Trim())"
} else {
    Print-Status "fail" "npm" "not found (should come with Node.js)"
}
Write-Host ""

# ─── 4. Python ───────────────────────────────────────
Write-Host "── Python ──"
$pythonCmd = $null
foreach ($cmd in @("python", "python3")) {
    if (Test-Command $cmd) { $pythonCmd = $cmd; break }
}

if ($pythonCmd) {
    $pyVer = (& $pythonCmd --version 2>&1) | Out-String
    $pyVerTrimmed = $pyVer.Trim()
    if ($pyVerTrimmed -match 'Python (\d+)\.(\d+)') {
        $pyMajor = [int]$Matches[1]
        $pyMinor = [int]$Matches[2]
        if ($pyMajor -ge 3 -and $pyMinor -ge 11) {
            Print-Status "ok" "Python" "$pyVerTrimmed (>= 3.11 ✓)"
        } else {
            Print-Status "fail" "Python" "$pyVerTrimmed (requires >= 3.11)"
        }
    } else {
        Print-Status "warn" "Python" "found but could not parse version: $pyVerTrimmed"
    }
} else {
    if ($Install -and $hasWinget) {
        Write-Host "  Installing Python 3.12 via winget..."
        winget install Python.Python.3.12 --accept-source-agreements --accept-package-agreements
        Print-Status "warn" "Python" "installed — please restart your terminal"
    } elseif ($Install) {
        Print-Status "fail" "Python" "not found. Download from https://www.python.org/downloads/"
    } else {
        $msg = "not found."
        if ($hasWinget) { $msg += " Install via: winget install Python.Python.3.12" }
        else { $msg += " Download from https://www.python.org/downloads/" }
        Print-Status "fail" "Python" $msg
    }
}
Write-Host ""

# ─── 5. Git ──────────────────────────────────────────
Write-Host "── Git ──"
if (Test-Command "git") {
    $gitVer = (git --version 2>&1) | Out-String
    Print-Status "ok" "Git" $gitVer.Trim()
} else {
    if ($Install -and $hasWinget) {
        Write-Host "  Installing Git via winget..."
        winget install Git.Git --accept-source-agreements --accept-package-agreements
        Print-Status "warn" "Git" "installed — please restart your terminal"
    } elseif ($Install) {
        Print-Status "fail" "Git" "not found. Download from https://git-scm.com/download/win"
    } else {
        $msg = "not found."
        if ($hasWinget) { $msg += " Install via: winget install Git.Git" }
        else { $msg += " Download from https://git-scm.com/download/win" }
        Print-Status "fail" "Git" $msg
    }
}

# Check if we're in a git repo
if (Test-Command "git") {
    try {
        git rev-parse --is-inside-work-tree 2>&1 | Out-Null
        if ($LASTEXITCODE -eq 0) {
            Print-Status "ok" "Git Repo" "initialized"
        } else {
            throw "not a repo"
        }
    } catch {
        if ($Install) {
            git init
            Print-Status "ok" "Git Repo" "initialized (just created)"
        } else {
            Print-Status "warn" "Git Repo" "not initialized — run 'git init'"
        }
    }
}
Write-Host ""

# ─── Summary ─────────────────────────────────────────
Write-Host "═══════════════════════════════════════════════════"
Write-Host "  Results: $passed passed, $failed failed, $warnings warnings"
Write-Host "═══════════════════════════════════════════════════"
Write-Host ""

if ($failed -gt 0) {
    Write-Host "  Run with -Install flag to auto-install missing tools:"
    Write-Host "    .\scripts\check-prerequisites.ps1 -Install"
    Write-Host ""
    exit 1
}

exit 0
