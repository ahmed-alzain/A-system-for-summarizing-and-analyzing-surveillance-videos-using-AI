$ErrorActionPreference = "Stop"

$repoRoot = Split-Path -Parent $PSScriptRoot
$pythonExe = Join-Path $repoRoot "venv311\Scripts\python.exe"
$pythonwExe = Join-Path $repoRoot "venv311\Scripts\pythonw.exe"
$uvicornExe = Join-Path $repoRoot "venv311\Scripts\uvicorn.exe"
$gpuKey = "HKCU:\Software\Microsoft\DirectX\UserGpuPreferences"

if (-not (Test-Path $gpuKey)) {
    New-Item -Path $gpuKey -Force | Out-Null
}

function Set-HighPerformanceGpuPreference {
    param(
        [Parameter(Mandatory = $true)]
        [string]$ExecutablePath
    )

    if (Test-Path $ExecutablePath) {
        New-ItemProperty -Path $gpuKey -Name $ExecutablePath -Value "GpuPreference=2;" -PropertyType String -Force | Out-Null
        Write-Host "Set high-performance GPU preference for: $ExecutablePath"
    }
    else {
        Write-Host "Skipped missing executable: $ExecutablePath"
    }
}

Set-HighPerformanceGpuPreference -ExecutablePath $pythonExe
Set-HighPerformanceGpuPreference -ExecutablePath $pythonwExe
Set-HighPerformanceGpuPreference -ExecutablePath $uvicornExe

Write-Host ""
Write-Host "Restart Python / Uvicorn after this change."
Write-Host "In Task Manager, the Python process should now prefer the RTX 2050."
