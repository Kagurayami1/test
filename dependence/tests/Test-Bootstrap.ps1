[CmdletBinding()]
param()

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$dependenceRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot ".."))
$bootstrap = Join-Path $dependenceRoot "bootstrap.ps1"
$tempBase = [IO.Path]::GetFullPath([IO.Path]::GetTempPath()).TrimEnd('\', '/')
$testRoot = Join-Path $tempBase ("newvisi-bootstrap-test-" + [guid]::NewGuid().ToString("N"))
$passed = 0

function Assert-True {
    param(
        [Parameter(Mandatory = $true)][bool]$Condition,
        [Parameter(Mandatory = $true)][string]$Message
    )
    if (-not $Condition) { throw $Message }
}

try {
    & $bootstrap -Action Validate | Out-Host
    $passed += 1

    $packageRoot = Join-Path $testRoot "package"
    $payloadRoot = Join-Path $packageRoot "payload"
    [void](New-Item -ItemType Directory -Force -Path $payloadRoot)
    Set-Content -LiteralPath (Join-Path $payloadRoot "tool.txt") -Value "fixture" -Encoding UTF8
    $archive = Join-Path $testRoot "fixture.zip"
    Compress-Archive -LiteralPath $packageRoot -DestinationPath $archive
    $hash = (Get-FileHash -LiteralPath $archive -Algorithm SHA256).Hash.ToLowerInvariant()

    $manifest = Join-Path $testRoot "fixture.xml"
    $manifestContent = @"
<?xml version="1.0" encoding="utf-8"?>
<dependencies schemaVersion="1">
  <dependency id="fixture" version="1.0.0" kind="archive" required="true"
              destination="fixture/1.0.0" stripComponents="1">
    <description>Offline bootstrap fixture.</description>
    <probe path="payload/tool.txt" />
    <source fileName="fixture.zip" url="https://invalid.example/fixture.zip"
            hashAlgorithm="SHA256" hash="$hash" />
  </dependency>
</dependencies>
"@
    Set-Content -LiteralPath $manifest -Value $manifestContent -Encoding UTF8

    $installRoot = Join-Path $testRoot "installed"
    $cacheRoot = Join-Path $testRoot "cache"
    $downloadRoot = Join-Path $cacheRoot "downloads"
    [void](New-Item -ItemType Directory -Force -Path $downloadRoot)
    Copy-Item -LiteralPath $archive -Destination (Join-Path $downloadRoot "fixture.zip")

    & $bootstrap -Action Install -Dependency fixture -ManifestPath $manifest `
        -InstallRoot $installRoot -CacheRoot $cacheRoot -Offline | Out-Host
    $probe = Join-Path $installRoot "fixture\1.0.0\payload\tool.txt"
    Assert-True -Condition (Test-Path -LiteralPath $probe -PathType Leaf) `
        -Message "Offline cached install did not create its probe."
    $passed += 1

    $timestamp = (Get-Item -LiteralPath $probe).LastWriteTimeUtc
    & $bootstrap -Action Install -Dependency fixture -ManifestPath $manifest `
        -InstallRoot $installRoot -CacheRoot $cacheRoot -Offline | Out-Host
    Assert-True -Condition ((Get-Item -LiteralPath $probe).LastWriteTimeUtc -eq $timestamp) `
        -Message "Idempotent install unexpectedly rewrote its probe."
    $passed += 1

    $corruptInstallRoot = Join-Path $testRoot "corrupt-installed"
    $corruptCacheRoot = Join-Path $testRoot "corrupt-cache"
    $corruptDownloadRoot = Join-Path $corruptCacheRoot "downloads"
    [void](New-Item -ItemType Directory -Force -Path $corruptDownloadRoot)
    $corruptArchive = Join-Path $corruptDownloadRoot "fixture.zip"
    Copy-Item -LiteralPath $archive -Destination $corruptArchive
    Add-Content -LiteralPath $corruptArchive -Value "corrupt"
    $corruptRejected = $false
    try {
        & $bootstrap -Action Install -Dependency fixture -ManifestPath $manifest `
            -InstallRoot $corruptInstallRoot -CacheRoot $corruptCacheRoot -Offline | Out-Null
    } catch {
        $corruptRejected = $true
    }
    Assert-True -Condition $corruptRejected -Message "Corrupt cached archive was not rejected."
    Assert-True -Condition (-not (Test-Path -LiteralPath `
        (Join-Path $corruptInstallRoot "fixture\1.0.0\payload\tool.txt"))) `
        -Message "Corrupt archive left an installed probe."
    $passed += 1

    $xxeManifest = Join-Path $testRoot "xxe.xml"
    $xxeContent = @"
<?xml version="1.0"?>
<!DOCTYPE dependencies [<!ENTITY xxe SYSTEM "file:///C:/Windows/win.ini">]>
<dependencies schemaVersion="1">&xxe;</dependencies>
"@
    Set-Content -LiteralPath $xxeManifest -Value $xxeContent -Encoding UTF8
    $xxeRejected = $false
    try {
        & $bootstrap -Action Validate -ManifestPath $xxeManifest `
            -InstallRoot $installRoot -CacheRoot $cacheRoot | Out-Null
    } catch {
        $xxeRejected = $true
    }
    Assert-True -Condition $xxeRejected -Message "DTD/XXE manifest was not rejected."
    $passed += 1

    Write-Host "$passed bootstrap tests passed." -ForegroundColor Green
} finally {
    $resolvedTestRoot = [IO.Path]::GetFullPath($testRoot)
    $tempPrefix = $tempBase + [IO.Path]::DirectorySeparatorChar
    if ($resolvedTestRoot.StartsWith($tempPrefix, [StringComparison]::OrdinalIgnoreCase) -and
        (Test-Path -LiteralPath $resolvedTestRoot)) {
        Remove-Item -LiteralPath $resolvedTestRoot -Recurse -Force
    }
}
