[CmdletBinding()]
param(
    [switch]$AllowPartial
)

# This file is intended to be dot-sourced:
#   . .\dependence\activate.ps1

$managedRoot = Join-Path $PSScriptRoot ".installed"
$qtRoot = Join-Path $managedRoot "qt\6.11.1\mingw_64"
$mingwRoot = Join-Path $managedRoot "qt\Tools\mingw1310_64"
$cmakeRoot = Join-Path $managedRoot "qt\Tools\CMake_64"
$ninjaRoot = Join-Path $managedRoot "qt\Tools\Ninja"
$vtkRoot = Join-Path $managedRoot "vtk\9.3.1\mingw_64"
$mujocoRoot = Join-Path $managedRoot "mujoco\3.10.0"

$requiredProbes = [ordered]@{
    Qt     = Join-Path $qtRoot "bin\qmake.exe"
    MinGW  = Join-Path $mingwRoot "bin\g++.exe"
    CMake  = Join-Path $cmakeRoot "bin\cmake.exe"
    Ninja  = Join-Path $ninjaRoot "ninja.exe"
    VTK    = Join-Path $vtkRoot "bin\libvtkCommonCore-9.3.dll"
}
$missing = @($requiredProbes.GetEnumerator() | Where-Object {
    -not (Test-Path -LiteralPath $_.Value -PathType Leaf)
} | ForEach-Object { $_.Key })

if ($missing.Count -gt 0 -and -not $AllowPartial) {
    throw "Managed dependencies are incomplete ($($missing -join ', ')). Run .\dependence\bootstrap.ps1 -Action Install first."
}
if ($missing.Count -gt 0) {
    Write-Warning "Activating a partial dependency set. Missing: $($missing -join ', ')"
}

if (Test-Path -LiteralPath $requiredProbes.Qt -PathType Leaf) {
    $env:NEWVISI_QT_ROOT = $qtRoot
} else {
    Remove-Item Env:NEWVISI_QT_ROOT -ErrorAction SilentlyContinue
}
if (Test-Path -LiteralPath $requiredProbes.VTK -PathType Leaf) {
    $env:NEWVISI_VTK_ROOT_RELEASE = $vtkRoot
    $env:NEWVISI_VTK_ROOT_DEBUG = $vtkRoot
} else {
    Remove-Item Env:NEWVISI_VTK_ROOT_RELEASE -ErrorAction SilentlyContinue
    Remove-Item Env:NEWVISI_VTK_ROOT_DEBUG -ErrorAction SilentlyContinue
}

$mujocoLibrary = Join-Path $mujocoRoot "bin\mujoco.dll"
if (Test-Path -LiteralPath $mujocoLibrary -PathType Leaf) {
    $env:NEWVISI_MUJOCO_LIBRARY = $mujocoLibrary
    $vcRuntime = Join-Path $env:SystemRoot "System32\VCRUNTIME140.dll"
    if (-not (Test-Path -LiteralPath $vcRuntime -PathType Leaf)) {
        Write-Warning "MuJoCo is present, but the Microsoft VC++ 2015-2022 x64 runtime was not detected."
    }
} else {
    Remove-Item Env:NEWVISI_MUJOCO_LIBRARY -ErrorAction SilentlyContinue
    Write-Warning "MuJoCo 3.10.0 is not installed; simulation will retain its explicit offline/not-integrated behavior."
}

$prepend = @(
    (Join-Path $qtRoot "bin"),
    (Join-Path $mingwRoot "bin"),
    (Join-Path $cmakeRoot "bin"),
    $ninjaRoot,
    (Join-Path $vtkRoot "bin"),
    (Join-Path $mujocoRoot "bin")
) | Where-Object { Test-Path -LiteralPath $_ -PathType Container }

$existing = @($env:PATH -split [IO.Path]::PathSeparator | Where-Object { $_ })
$combined = New-Object System.Collections.Generic.List[string]
foreach ($entry in @($prepend) + $existing) {
    if (-not ($combined | Where-Object { $_.Equals($entry, [StringComparison]::OrdinalIgnoreCase) })) {
        $combined.Add($entry)
    }
}
$env:PATH = $combined -join [IO.Path]::PathSeparator

Write-Host "newVisi managed dependency environment activated." -ForegroundColor Green
if (Test-Path -LiteralPath $requiredProbes.Qt -PathType Leaf) {
    Write-Host "qmake: $(Join-Path $qtRoot 'bin\qmake.exe')"
}
if (Test-Path -LiteralPath $requiredProbes.VTK -PathType Leaf) {
    Write-Host "VTK:   $vtkRoot"
}
