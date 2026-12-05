param(
    [Parameter(Mandatory=$true)]
    [string]$PackageId,

    [Parameter(Mandatory=$true)]
    [string]$Source,

    [Parameter(Mandatory=$true)]
    [string]$TargetVersion
)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

Import-Module Microsoft.WinGet.Client -ErrorAction Stop

$packages = @(Get-WinGetPackage | Where-Object {
    $_.Id -ceq $PackageId -and
    $_.Source -ceq $Source
})

if ($packages.Count -ne 1) {
    throw "Package identity missing or ambiguous."
}

$package = $packages[0]

$versions = @(
    $package.AvailableVersions |
    ForEach-Object { [string]$_ }
)

$comparison = "Unknown"

if ($package.IsUpdateAvailable -and
    $versions -ccontains $TargetVersion) {

    $comparison = [string]$package.CompareToVersion(
        $TargetVersion
    )
}

[PSCustomObject]@{
    package_id = [string]$package.Id
    source = [string]$package.Source
    installed_version = [string]$package.InstalledVersion
    target_version = $TargetVersion
    comparison = $comparison
    update_available = [bool]$package.IsUpdateAvailable
    target_available = [bool]($versions -ccontains $TargetVersion)
} | ConvertTo-Json -Compress
