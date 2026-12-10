# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Ordinary recovery routing fixtures: no Docker/SDK/guest command executes.
#Requires -Version 7.0
param([string]$RepoRoot=(Resolve-Path "$PSScriptRoot/../../..").Path)
$ErrorActionPreference='Stop'
. "$RepoRoot/scripts/build/qt4-android/api4-sdk-logs.ps1"
$temporaryBase=[IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$fixture=Join-Path $temporaryBase ('api4-log-host-'+[guid]::NewGuid().ToString('N'))
$ownedFixture=(New-Item -ItemType Directory -Path $fixture).FullName
$script:Api4LogCalls=[Collections.Generic.List[object]]::new()
$script:Api4LogExportFails=$false
function Assert-Api4LogFixture([bool]$Value,[string]$Message) { if (!$Value) { throw $Message } }
function Invoke-DonutCommand([string]$Tool,[string[]]$Arguments) {
    $script:Api4LogCalls.Add(@($Tool)+$Arguments)
    if ($script:Api4LogExportFails) { throw 'ordinary cache exporter unavailable' }
    $output=$Arguments[[Array]::IndexOf($Arguments,'--output')+1]
    Assert-Api4LogFixture ($output.StartsWith('type=local,dest=')) 'Recovery did not select a local report export'
    $destination=$output.Substring('type=local,dest='.Length)
    New-Item -ItemType Directory -Path $destination | Out-Null
    'ordinary recorded native output' | Set-Content -LiteralPath (Join-Path $destination 'native.log')
}
try {
    $repo=Join-Path $fixture 'repo'
    New-Item -ItemType Directory -Path "$repo/docker/qt4/android" -Force | Out-Null
    Copy-Item -LiteralPath "$RepoRoot/docker/qt4/android/Dockerfile" -Destination "$repo/docker/qt4/android/Dockerfile"
    $attemptId=[guid]::NewGuid().ToString('N')
    $attempt=(New-Item -ItemType Directory -Path (Join-Path $fixture $attemptId)).FullName
    $flags=@('--no-cache','--builder','ordinary-fixture-builder','--build-arg','UNRELATED_NATIVE_OPTION=1')
    Save-Api4SdkFailureLogs -Attempt $attempt -AttemptId $attemptId -BuildFlags $flags -Repo $repo -BuildError 'ordinary build exit17'
    Assert-Api4LogFixture ($script:Api4LogCalls.Count -eq 1) 'Recovery replayed more than the cache reader'
    $command=$script:Api4LogCalls[0]
    Assert-Api4LogFixture ($command -contains 'api4-sdk-failure-reports') 'Recovery selected a native stage'
    Assert-Api4LogFixture (!($command -contains 'api4-sdk') -and !($command -contains '--no-cache') -and !($command -contains '--secret')) 'Recovery replayed SDK flags or secrets'
    Assert-Api4LogFixture (($command[[Array]::IndexOf($command,'--builder')+1]) -eq 'ordinary-fixture-builder') 'Recovery changed the selected cache owner'
    $metadata=Get-Content -LiteralPath "$attempt/sdk-log-attempt.json" -Raw | ConvertFrom-Json
    Assert-Api4LogFixture ($metadata.attempt_id -eq $attemptId -and !$metadata.guest_qualification) 'Recovery changed its attempt/scope'
    Assert-Api4LogFixture ((Get-Content -LiteralPath "$attempt/build-error.txt" -Raw) -match 'ordinary build exit17') 'Original build error was lost'
    Assert-Api4LogFixture (Test-Path -LiteralPath "$attempt/sdk-failure-logs/native.log") 'Available log was not preserved'
    $script:Api4LogExportFails=$true
    $secondId=[guid]::NewGuid().ToString('N')
    $second=(New-Item -ItemType Directory -Path (Join-Path $fixture $secondId)).FullName
    Save-Api4SdkFailureLogs -Attempt $second -AttemptId $secondId -BuildFlags @() -Repo $repo -BuildError 'second original build exit23'
    Assert-Api4LogFixture ((Get-Content -LiteralPath "$second/build-error.txt" -Raw) -match 'original build exit23') 'Recovery failure replaced original build diagnostics'
    Assert-Api4LogFixture ((Get-Content -LiteralPath "$second/log-export-error.txt" -Raw) -match 'ordinary cache exporter unavailable') 'Recovery failure diagnostics were lost'
    Write-Output 'API4 ordinary log recovery routing: PASS; no SDK/guest/rejection suite executed'
} finally {
    $resolved=(Resolve-Path -LiteralPath $fixture).Path
    if ($resolved -cne $ownedFixture -or !$resolved.StartsWith($temporaryBase,[StringComparison]::OrdinalIgnoreCase)) {
        throw 'Owned temporary fixture path changed; preserve it for inspection'
    }
    Remove-Item -LiteralPath $resolved -Recurse -Force
}
