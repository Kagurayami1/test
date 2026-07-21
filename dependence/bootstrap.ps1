[CmdletBinding()]
param(
    [ValidateSet("Status", "Install", "Validate")]
    [string]$Action = "Status",

    [string[]]$Dependency = @("all"),

    [string]$ManifestPath,

    [string]$InstallRoot,

    [string]$CacheRoot,

    [ValidateRange(1, 256)]
    [int]$Jobs = [Math]::Max(1, [Environment]::ProcessorCount),

    [switch]$Force,

    [switch]$Offline,

    [switch]$RequireComplete
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$scriptDirectory = $PSScriptRoot
if ([string]::IsNullOrWhiteSpace($scriptDirectory)) {
    $scriptDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path
}
if ([string]::IsNullOrWhiteSpace($ManifestPath)) {
    $ManifestPath = Join-Path $scriptDirectory "dependencies.xml"
}
if ([string]::IsNullOrWhiteSpace($InstallRoot)) {
    $InstallRoot = Join-Path $scriptDirectory ".installed"
}
if ([string]::IsNullOrWhiteSpace($CacheRoot)) {
    $CacheRoot = Join-Path $scriptDirectory ".cache"
}

$script:RepoRoot = [IO.Path]::GetFullPath((Join-Path $scriptDirectory ".."))
$script:InstallRoot = [IO.Path]::GetFullPath($InstallRoot)
$script:CacheRoot = [IO.Path]::GetFullPath($CacheRoot)
$script:InstallState = @{}

function Get-XmlAttribute {
    param(
        [Parameter(Mandatory = $true)]$Node,
        [Parameter(Mandatory = $true)][string]$Name
    )

    if ($Node -is [System.Xml.XmlElement] -and $Node.HasAttribute($Name)) {
        return $Node.GetAttribute($Name)
    }
    return ""
}

function Resolve-SafeChildPath {
    param(
        [Parameter(Mandatory = $true)][string]$Root,
        [Parameter(Mandatory = $true)][string]$RelativePath
    )

    if ([IO.Path]::IsPathRooted($RelativePath)) {
        throw "Manifest path must be relative: $RelativePath"
    }

    $rootFull = [IO.Path]::GetFullPath($Root).TrimEnd('\', '/')
    $candidate = [IO.Path]::GetFullPath((Join-Path $rootFull $RelativePath))
    $prefix = $rootFull + [IO.Path]::DirectorySeparatorChar
    if (-not $candidate.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Manifest path escapes its root: $RelativePath"
    }
    return $candidate
}

function Get-DependencyNodes {
    return @($script:Manifest.SelectNodes("/dependencies/dependency"))
}

function Get-DependencyNode {
    param([Parameter(Mandatory = $true)][string]$Id)

    $node = Get-DependencyNodes | Where-Object { [string]$_.id -eq $Id } | Select-Object -First 1
    if ($null -eq $node) {
        throw "Unknown dependency id: $Id"
    }
    return $node
}

function Get-DependencyRoot {
    param([Parameter(Mandatory = $true)]$Node)

    return Resolve-SafeChildPath -Root $script:InstallRoot -RelativePath ([string]$Node.destination)
}

function Get-MissingProbes {
    param(
        [Parameter(Mandatory = $true)]$Node,
        [Parameter(Mandatory = $true)][string]$Root
    )

    $missing = @()
    foreach ($probe in @($Node.probe)) {
        $probePath = Resolve-SafeChildPath -Root $Root -RelativePath ([string]$probe.path)
        if (-not (Test-Path -LiteralPath $probePath -PathType Leaf)) {
            $missing += [string]$probe.path
        }
    }
    return $missing
}

function Test-DependencyInstalled {
    param([Parameter(Mandatory = $true)]$Node)

    $root = Get-DependencyRoot -Node $Node
    return @(Get-MissingProbes -Node $Node -Root $root).Count -eq 0
}

function Test-Manifest {
    if (-not (Test-Path -LiteralPath $ManifestPath -PathType Leaf)) {
        throw "Dependency manifest not found: $ManifestPath"
    }

    $schemaPath = Join-Path $scriptDirectory "dependencies.xsd"
    if (-not (Test-Path -LiteralPath $schemaPath -PathType Leaf)) {
        throw "Dependency manifest schema not found: $schemaPath"
    }
    $readerSettings = New-Object System.Xml.XmlReaderSettings
    $readerSettings.DtdProcessing = [System.Xml.DtdProcessing]::Prohibit
    $readerSettings.XmlResolver = $null
    [void]$readerSettings.Schemas.Add($null, $schemaPath)
    $readerSettings.ValidationType = [System.Xml.ValidationType]::Schema
    $reader = [System.Xml.XmlReader]::Create($ManifestPath, $readerSettings)
    $loaded = New-Object System.Xml.XmlDocument
    $loaded.XmlResolver = $null
    try {
        $loaded.Load($reader)
    } finally {
        $reader.Dispose()
    }
    if ([string]$loaded.dependencies.schemaVersion -ne "1") {
        throw "Unsupported dependency manifest schema version."
    }
    $script:Manifest = $loaded

    $seen = @{}
    $nodes = @(Get-DependencyNodes)
    if ($nodes.Count -eq 0) {
        throw "Dependency manifest contains no dependencies."
    }

    foreach ($node in $nodes) {
        $id = [string]$node.id
        $kind = [string]$node.kind
        $destination = [string]$node.destination
        if ([string]::IsNullOrWhiteSpace($id) -or $id -notmatch '^[a-z][a-z0-9-]*$') {
            throw "Invalid dependency id: $id"
        }
        if ($seen.ContainsKey($id)) {
            throw "Duplicate dependency id: $id"
        }
        $seen[$id] = $true
        if ($kind -notin @("archive", "cmake")) {
            throw "Unsupported dependency kind '$kind' for $id."
        }
        if ([string]::IsNullOrWhiteSpace([string]$node.version)) {
            throw "Dependency $id has no pinned version."
        }
        if ([string]::IsNullOrWhiteSpace($destination)) {
            throw "Dependency $id has no destination."
        }
        [void](Resolve-SafeChildPath -Root $script:InstallRoot -RelativePath $destination)

        $probes = @($node.probe)
        if ($probes.Count -eq 0) {
            throw "Dependency $id has no install probe."
        }
        foreach ($probe in $probes) {
            [void](Resolve-SafeChildPath -Root (Get-DependencyRoot -Node $node) `
                -RelativePath ([string]$probe.path))
        }

        $sources = @($node.source)
        if ($sources.Count -eq 0) {
            throw "Dependency $id has no source archive."
        }
        foreach ($source in $sources) {
            $url = [string]$source.url
            $algorithm = ([string]$source.hashAlgorithm).ToUpperInvariant()
            if ($url -notmatch '^https://') {
                throw "Dependency $id must use an HTTPS source URL."
            }
            if ([string]::IsNullOrWhiteSpace([string]$source.fileName)) {
                throw "Dependency $id source has no fileName."
            }
            if ($algorithm -notin @("SHA1", "SHA256", "SHA512")) {
                throw "Dependency $id has unsupported hash algorithm '$algorithm'."
            }
            $inlineHash = Get-XmlAttribute -Node $source -Name "hash"
            $hashUrl = Get-XmlAttribute -Node $source -Name "hashUrl"
            if ([string]::IsNullOrWhiteSpace($inlineHash) -and
                [string]::IsNullOrWhiteSpace($hashUrl)) {
                throw "Dependency $id source has no pinned hash or hash URL."
            }
            if (-not [string]::IsNullOrWhiteSpace($hashUrl) -and
                $hashUrl -notmatch '^https://') {
                throw "Dependency $id hash URL must use HTTPS."
            }
            if (-not [string]::IsNullOrWhiteSpace($inlineHash)) {
                $hashLength = switch ($algorithm) {
                    "SHA1" { 40 }
                    "SHA256" { 64 }
                    "SHA512" { 128 }
                }
                if ($inlineHash -notmatch "(?i)^[0-9a-f]{$hashLength}$") {
                    throw "Dependency $id has an invalid $algorithm digest."
                }
            }
        }

        if ($kind -eq "cmake" -and $null -eq $node.cmake) {
            throw "CMake dependency $id has no build recipe."
        }
    }

    foreach ($node in $nodes) {
        $id = [string]$node.id
        foreach ($requiredId in (((Get-XmlAttribute -Node $node -Name "requires") -split '\s+') |
            Where-Object { $_ })) {
            if (-not $seen.ContainsKey($requiredId)) {
                throw "Dependency $id requires unknown dependency $requiredId."
            }
        }
    }

    return $nodes
}

function Write-DependencyStatus {
    $rows = foreach ($node in Get-DependencyNodes) {
        $root = Get-DependencyRoot -Node $node
        $missing = @(Get-MissingProbes -Node $node -Root $root)
        [PSCustomObject]@{
            Id       = [string]$node.id
            Version  = [string]$node.version
            Required = if ([string]$node.required -eq "true") { "yes" } else { "optional" }
            State    = if ($missing.Count -eq 0) { "ready" } else { "missing" }
            Root     = $root
        }
    }

    $rows | Format-Table -AutoSize | Out-Host
    $missingRequired = @($rows | Where-Object { $_.Required -eq "yes" -and $_.State -ne "ready" })
    if ($missingRequired.Count -gt 0) {
        Write-Host "Required dependency gaps: $($missingRequired.Id -join ', ')" -ForegroundColor Yellow
        if ($RequireComplete) {
            throw "Required dependencies are incomplete."
        }
    } else {
        Write-Host "All required managed dependencies are ready." -ForegroundColor Green
    }
}

function Receive-File {
    param(
        [Parameter(Mandatory = $true)][string]$Url,
        [Parameter(Mandatory = $true)][string]$Destination,
        [Parameter(Mandatory = $true)][string]$Label
    )

    if ($Offline) {
        throw "Offline mode forbids downloading $Label. Pre-populate the cache first."
    }

    $parent = Split-Path -Parent $Destination
    [void](New-Item -ItemType Directory -Force -Path $parent)
    $partial = $Destination + ".part"
    if (Test-Path -LiteralPath $partial) {
        Remove-Item -LiteralPath $partial -Force
    }

    $oldProgress = $ProgressPreference
    $ProgressPreference = "SilentlyContinue"
    try {
        for ($attempt = 1; $attempt -le 3; ++$attempt) {
            try {
                Write-Host "Downloading $Label (attempt $attempt/3)..."
                Invoke-WebRequest -Uri $Url -OutFile $partial -UseBasicParsing
                Move-Item -LiteralPath $partial -Destination $Destination -Force
                return
            } catch {
                if (Test-Path -LiteralPath $partial) {
                    Remove-Item -LiteralPath $partial -Force
                }
                if ($attempt -eq 3) { throw }
                Start-Sleep -Seconds $attempt
            }
        }
    } finally {
        $ProgressPreference = $oldProgress
    }
}

function Get-ExpectedHash {
    param([Parameter(Mandatory = $true)]$Source)

    $inlineHash = (Get-XmlAttribute -Node $Source -Name "hash").Trim()
    if (-not [string]::IsNullOrWhiteSpace($inlineHash)) {
        return $inlineHash.ToLowerInvariant()
    }

    $algorithm = ([string]$Source.hashAlgorithm).ToLowerInvariant()
    $hashCache = Resolve-SafeChildPath -Root $script:CacheRoot `
        -RelativePath ("hashes/{0}.{1}" -f [string]$Source.fileName, $algorithm)
    if (-not (Test-Path -LiteralPath $hashCache -PathType Leaf)) {
        Receive-File -Url (Get-XmlAttribute -Node $Source -Name "hashUrl") -Destination $hashCache `
            -Label ("{0} hash" -f [string]$Source.fileName)
    }

    $content = Get-Content -LiteralPath $hashCache -Raw -Encoding UTF8
    $length = switch (([string]$Source.hashAlgorithm).ToUpperInvariant()) {
        "SHA1" { 40 }
        "SHA256" { 64 }
        "SHA512" { 128 }
        default { throw "Unsupported hash algorithm." }
    }
    $match = [regex]::Match($content, "(?i)\b[0-9a-f]{$length}\b")
    if (-not $match.Success) {
        throw "Hash response for $([string]$Source.fileName) did not contain a valid digest."
    }
    return $match.Value.ToLowerInvariant()
}

function Get-VerifiedArchive {
    param([Parameter(Mandatory = $true)]$Source)

    $fileName = [string]$Source.fileName
    $archive = Resolve-SafeChildPath -Root $script:CacheRoot -RelativePath ("downloads/$fileName")
    $expected = Get-ExpectedHash -Source $Source
    $algorithm = ([string]$Source.hashAlgorithm).ToUpperInvariant()

    if (Test-Path -LiteralPath $archive -PathType Leaf) {
        $actual = (Get-FileHash -LiteralPath $archive -Algorithm $algorithm).Hash.ToLowerInvariant()
        if ($actual -ne $expected) {
            Write-Warning "Discarding corrupt cached archive: $archive"
            Remove-Item -LiteralPath $archive -Force
        }
    }
    if (-not (Test-Path -LiteralPath $archive -PathType Leaf)) {
        Receive-File -Url ([string]$Source.url) -Destination $archive -Label $fileName
    }

    $actual = (Get-FileHash -LiteralPath $archive -Algorithm $algorithm).Hash.ToLowerInvariant()
    if ($actual -ne $expected) {
        Remove-Item -LiteralPath $archive -Force
        throw "Hash verification failed for $fileName. Expected $expected, got $actual."
    }
    Write-Host "Verified $fileName ($algorithm)." -ForegroundColor Green
    return $archive
}

function Assert-ArchiveEntriesSafe {
    param([Parameter(Mandatory = $true)][string]$Archive)

    $entries = @(& tar.exe -tf $Archive 2>&1)
    if ($LASTEXITCODE -ne 0) {
        throw "Unable to list archive $Archive. Ensure Windows bsdtar or 7-Zip support is available."
    }
    foreach ($entryLine in $entries) {
        $entry = ([string]$entryLine).Trim().Replace('\', '/')
        if ([string]::IsNullOrWhiteSpace($entry)) { continue }
        if ($entry.StartsWith('/') -or $entry -match '^[a-zA-Z]:' -or
            (($entry -split '/') -contains '..')) {
            throw "Archive contains an unsafe path: $entry"
        }
    }
}

function Expand-VerifiedArchive {
    param(
        [Parameter(Mandatory = $true)][string]$Archive,
        [Parameter(Mandatory = $true)][string]$Destination
    )

    [void](New-Item -ItemType Directory -Force -Path $Destination)
    Assert-ArchiveEntriesSafe -Archive $Archive
    & tar.exe -xf $Archive -C $Destination
    if ($LASTEXITCODE -ne 0) {
        throw "Archive extraction failed: $Archive"
    }
}

function Remove-ArchiveRootComponents {
    param(
        [Parameter(Mandatory = $true)][string]$Directory,
        [Parameter(Mandatory = $true)][int]$Count
    )

    for ($level = 0; $level -lt $Count; ++$level) {
        $items = @(Get-ChildItem -LiteralPath $Directory -Force)
        $directories = @($items | Where-Object { $_.PSIsContainer })
        $files = @($items | Where-Object { -not $_.PSIsContainer })
        if ($directories.Count -ne 1 -or $files.Count -ne 0) {
            throw "Cannot strip archive component $($level + 1): expected exactly one root directory."
        }
        $rootDirectory = $directories[0]
        foreach ($item in @(Get-ChildItem -LiteralPath $rootDirectory.FullName -Force)) {
            Move-Item -LiteralPath $item.FullName -Destination $Directory
        }
        Remove-Item -LiteralPath $rootDirectory.FullName -Force
    }
}

function Remove-GeneratedDirectory {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$AllowedRoot
    )

    $resolved = [IO.Path]::GetFullPath($Path)
    $allowed = [IO.Path]::GetFullPath($AllowedRoot).TrimEnd('\', '/')
    $prefix = $allowed + [IO.Path]::DirectorySeparatorChar
    if (-not $resolved.StartsWith($prefix, [StringComparison]::OrdinalIgnoreCase)) {
        throw "Refusing to remove path outside the generated root: $resolved"
    }
    if (Test-Path -LiteralPath $resolved) {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}

function Install-ArchiveDependency {
    param([Parameter(Mandatory = $true)]$Node)

    $id = [string]$Node.id
    $destination = Get-DependencyRoot -Node $Node
    $stagingRoot = Resolve-SafeChildPath -Root $script:CacheRoot `
        -RelativePath ("staging/{0}-{1}" -f $id, [guid]::NewGuid().ToString("N"))

    try {
        foreach ($source in @($Node.source)) {
            $archive = Get-VerifiedArchive -Source $source
            Expand-VerifiedArchive -Archive $archive -Destination $stagingRoot
        }
        $strip = 0
        if (-not [string]::IsNullOrWhiteSpace([string]$Node.stripComponents)) {
            $strip = [int]$Node.stripComponents
        }
        Remove-ArchiveRootComponents -Directory $stagingRoot -Count $strip

        $missing = @(Get-MissingProbes -Node $Node -Root $stagingRoot)
        if ($missing.Count -gt 0) {
            throw "Expanded $id archive is incomplete. Missing: $($missing -join ', ')"
        }

        if (Test-Path -LiteralPath $destination) {
            if (-not $Force) {
                throw "Incomplete destination already exists: $destination. Inspect it or retry with -Force."
            }
            Remove-GeneratedDirectory -Path $destination -AllowedRoot $script:InstallRoot
        }
        [void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $destination))
        Move-Item -LiteralPath $stagingRoot -Destination $destination
        Write-Host "Installed $id $([string]$Node.version) -> $destination" -ForegroundColor Green
    } finally {
        if (Test-Path -LiteralPath $stagingRoot) {
            Remove-GeneratedDirectory -Path $stagingRoot -AllowedRoot $script:CacheRoot
        }
    }
}

function Expand-TemplateValue {
    param([Parameter(Mandatory = $true)][string]$Value)

    $expanded = $Value
    $expanded = $expanded.Replace("{RepoRoot}", $script:RepoRoot)
    $expanded = $expanded.Replace("{InstallRoot}", $script:InstallRoot)
    foreach ($dependencyNode in Get-DependencyNodes) {
        $expanded = $expanded.Replace("{$([string]$dependencyNode.id)}",
            (Get-DependencyRoot -Node $dependencyNode))
    }
    if ($expanded -match '\{[a-zA-Z0-9-]+\}') {
        throw "Unresolved manifest template in value: $Value"
    }
    return $expanded.Replace('\', '/')
}

function Invoke-NativeCommand {
    param(
        [Parameter(Mandatory = $true)][string]$FilePath,
        [Parameter(Mandatory = $true)][string[]]$Arguments,
        [Parameter(Mandatory = $true)][string]$Label
    )

    Write-Host "$Label"
    & $FilePath @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "$Label failed with exit code $LASTEXITCODE."
    }
}

function Ensure-CMakeSource {
    param([Parameter(Mandatory = $true)]$Node)

    $id = [string]$Node.id
    $version = [string]$Node.version
    $sourceRoot = Resolve-SafeChildPath -Root $script:CacheRoot `
        -RelativePath ("sources/{0}-{1}" -f $id, $version)
    if (Test-Path -LiteralPath (Join-Path $sourceRoot "CMakeLists.txt") -PathType Leaf) {
        return $sourceRoot
    }
    if (Test-Path -LiteralPath $sourceRoot) {
        if (-not $Force) {
            throw "Incomplete source cache exists: $sourceRoot. Retry with -Force."
        }
        Remove-GeneratedDirectory -Path $sourceRoot -AllowedRoot $script:CacheRoot
    }

    $stagingRoot = Resolve-SafeChildPath -Root $script:CacheRoot `
        -RelativePath ("staging/{0}-source-{1}" -f $id, [guid]::NewGuid().ToString("N"))
    try {
        foreach ($source in @($Node.source)) {
            $archive = Get-VerifiedArchive -Source $source
            Expand-VerifiedArchive -Archive $archive -Destination $stagingRoot
        }
        Remove-ArchiveRootComponents -Directory $stagingRoot -Count ([int]$Node.stripComponents)
        if (-not (Test-Path -LiteralPath (Join-Path $stagingRoot "CMakeLists.txt") -PathType Leaf)) {
            throw "CMake source archive for $id has no CMakeLists.txt after extraction."
        }
        [void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $sourceRoot))
        Move-Item -LiteralPath $stagingRoot -Destination $sourceRoot
        return $sourceRoot
    } finally {
        if (Test-Path -LiteralPath $stagingRoot) {
            Remove-GeneratedDirectory -Path $stagingRoot -AllowedRoot $script:CacheRoot
        }
    }
}

function Install-CMakeDependency {
    param([Parameter(Mandatory = $true)]$Node)

    $id = [string]$Node.id
    $destination = Get-DependencyRoot -Node $Node
    $sourceRoot = Ensure-CMakeSource -Node $Node
    $buildRoot = Resolve-SafeChildPath -Root $script:CacheRoot `
        -RelativePath ("build/{0}" -f [string]$Node.cmake.buildDirectory)

    if ($Force) {
        if (Test-Path -LiteralPath $buildRoot) {
            Remove-GeneratedDirectory -Path $buildRoot -AllowedRoot $script:CacheRoot
        }
        if (Test-Path -LiteralPath $destination) {
            Remove-GeneratedDirectory -Path $destination -AllowedRoot $script:InstallRoot
        }
    }
    [void](New-Item -ItemType Directory -Force -Path $buildRoot)
    [void](New-Item -ItemType Directory -Force -Path $destination)

    $cmakeRoot = Get-DependencyRoot -Node (Get-DependencyNode -Id "cmake")
    $cmakeExe = Join-Path $cmakeRoot "bin/cmake.exe"
    $configure = @("-S", $sourceRoot, "-B", $buildRoot,
        "-G", [string]$Node.cmake.generator,
        "-DCMAKE_INSTALL_PREFIX=$($destination.Replace('\', '/'))")
    foreach ($option in @($Node.cmake.option)) {
        $configure += "-D$([string]$option.name)=$(Expand-TemplateValue -Value ([string]$option.value))"
    }

    $oldPath = $env:PATH
    $pathParts = @()
    foreach ($requiredId in @("qt", "mingw", "cmake", "ninja")) {
        $requiredRoot = Get-DependencyRoot -Node (Get-DependencyNode -Id $requiredId)
        if ($requiredId -in @("qt", "mingw", "cmake")) {
            $pathParts += (Join-Path $requiredRoot "bin")
        } else {
            $pathParts += $requiredRoot
        }
    }
    $env:PATH = ($pathParts + @($oldPath)) -join [IO.Path]::PathSeparator
    try {
        Invoke-NativeCommand -FilePath $cmakeExe -Arguments $configure `
            -Label "Configuring $id $([string]$Node.version)"
        Invoke-NativeCommand -FilePath $cmakeExe `
            -Arguments @("--build", $buildRoot, "--target", "install", "--parallel", [string]$Jobs) `
            -Label "Building and installing $id $([string]$Node.version)"
    } finally {
        $env:PATH = $oldPath
    }

    $missing = @(Get-MissingProbes -Node $Node -Root $destination)
    if ($missing.Count -gt 0) {
        throw "CMake install for $id is incomplete. Missing: $($missing -join ', ')"
    }
    Write-Host "Installed $id $([string]$Node.version) -> $destination" -ForegroundColor Green
}

function Install-DependencyNode {
    param([Parameter(Mandatory = $true)]$Node)

    $id = [string]$Node.id
    if ($script:InstallState[$id] -eq "complete") { return }
    if ($script:InstallState[$id] -eq "visiting") {
        throw "Dependency cycle detected at $id."
    }
    $script:InstallState[$id] = "visiting"

    foreach ($requiredId in (((Get-XmlAttribute -Node $Node -Name "requires") -split '\s+') |
        Where-Object { $_ })) {
        Install-DependencyNode -Node (Get-DependencyNode -Id $requiredId)
    }

    if ((Test-DependencyInstalled -Node $Node) -and -not $Force) {
        Write-Host "Already ready: $id $([string]$Node.version)"
        $script:InstallState[$id] = "complete"
        return
    }

    switch ([string]$Node.kind) {
        "archive" { Install-ArchiveDependency -Node $Node }
        "cmake" { Install-CMakeDependency -Node $Node }
        default { throw "Unsupported dependency kind for $id." }
    }
    $script:InstallState[$id] = "complete"
}

function Enter-BootstrapLock {
    $lockPath = Resolve-SafeChildPath -Root $script:CacheRoot -RelativePath "bootstrap.lock"
    [void](New-Item -ItemType Directory -Force -Path (Split-Path -Parent $lockPath))
    try {
        return [IO.File]::Open($lockPath, [IO.FileMode]::OpenOrCreate,
            [IO.FileAccess]::ReadWrite, [IO.FileShare]::None)
    } catch {
        throw "Another dependency bootstrap process is using $lockPath"
    }
}

[void](Test-Manifest)

switch ($Action) {
    "Validate" {
        Write-Host "Dependency manifest is valid: $ManifestPath" -ForegroundColor Green
    }
    "Status" {
        Write-DependencyStatus
    }
    "Install" {
        [void](New-Item -ItemType Directory -Force -Path $script:InstallRoot)
        [void](New-Item -ItemType Directory -Force -Path $script:CacheRoot)
        $lockStream = Enter-BootstrapLock
        try {
            $selected = @($Dependency | ForEach-Object { $_.Trim().ToLowerInvariant() } |
                Where-Object { $_ })
            if ($selected -contains "all") {
                $selected = @(Get-DependencyNodes | ForEach-Object { [string]$_.id })
            }
            if ($selected.Count -eq 0) {
                throw "Select at least one dependency id or 'all'."
            }
            foreach ($id in $selected) {
                Install-DependencyNode -Node (Get-DependencyNode -Id $id)
            }

            Write-DependencyStatus
            Write-Host "Dot-source dependence/activate.ps1 before running qmake or the app." -ForegroundColor Cyan
        } finally {
            $lockStream.Dispose()
        }
    }
}
