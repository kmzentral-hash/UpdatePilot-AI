$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

Import-Module Microsoft.WinGet.Client -ErrorAction Stop

$packages = @(Get-WinGetPackage | Where-Object {
    $_.IsUpdateAvailable -eq $true
})

$items = @(
    foreach ($package in $packages) {
        [PSCustomObject]@{
            package_id = [string]$package.Id
            name = [string]$package.Name
            installed_version = [string]$package.InstalledVersion
            source = [string]$package.Source
            available_versions = @(
                $package.AvailableVersions |
                    ForEach-Object { [string]$_ }
            )
            update_available = $true
        }
    }
)

[PSCustomObject]@{
    updates = $items
    count = $items.Count
    provider = "Microsoft.WinGet.Client"
} | ConvertTo-Json -Depth 6 -Compress
