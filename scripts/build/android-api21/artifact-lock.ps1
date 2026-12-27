# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
function Enter-AndroidArtifactLock([string]$Root) {
    $path=[IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath((New-Item -ItemType Directory -Force -Path $Root).FullName))
    if ($global:LongreachArtifactLocks -isnot [Collections.Generic.Dictionary[string,IO.FileStream]]) {
        $comparer=if ($IsWindows) { [StringComparer]::OrdinalIgnoreCase } else { [StringComparer]::Ordinal }
        $locks=[Collections.Generic.Dictionary[string,IO.FileStream]]::new($comparer)
        if ($global:LongreachArtifactLocks) {
            foreach ($key in $global:LongreachArtifactLocks.Keys) { $locks[$key]=$global:LongreachArtifactLocks[$key] }
        }
        $global:LongreachArtifactLocks=$locks
    }
    if ($global:LongreachArtifactLocks.ContainsKey($path) -and $global:LongreachArtifactLocks[$path].CanRead) { return $null }
    try {
        $stream=[IO.File]::Open((Join-Path $path '.longreach-artifacts.lock'),[IO.FileMode]::OpenOrCreate,[IO.FileAccess]::ReadWrite,[IO.FileShare]::None)
    } catch [IO.IOException] { throw "Another Longreach operation owns artifact directory: $path" }
    $global:LongreachArtifactLocks[$path]=$stream
    return $stream
}

function Get-AndroidArtifactLockStream([string]$Root) {
    $path=[IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath($Root))
    if (!$global:LongreachArtifactLocks -or !$global:LongreachArtifactLocks.ContainsKey($path) -or
            !$global:LongreachArtifactLocks[$path].CanRead) { throw 'Current PowerShell process does not own this artifact lease' }
    return $global:LongreachArtifactLocks[$path]
}

function Clear-AndroidResultAggregates([string]$Root, [switch]$PreserveExisting) {
    $reports = @('final-results.json','final-results-table.md','apk-native-abi-check.json',
                 'apk-architecture-final.json','screenshots.json')
    if ($PreserveExisting) {
        # The alternate target must start with an unpackaged example generation.
        foreach ($name in $reports + @('apk-manifest.json','apk-packages.json','apk/packages.json')) {
            if (Test-Path -LiteralPath (Join-Path $Root $name)) {
                throw "Existing Android package or result ($name). Use a separate example copy for -TargetSdk24."
            }
        }
        foreach ($dir in $Root, (Join-Path $Root 'apk'), (Join-Path $Root 'apk/extended')) {
            if ((Test-Path -LiteralPath $dir -PathType Container) -and
                    (Get-ChildItem -LiteralPath $dir -File -Force -Filter '*.apk' -ErrorAction Stop)) {
                throw "Existing Android package or result in $dir. Use a separate example copy for -TargetSdk24."
            }
        }
        return
    }
    foreach ($name in $reports) {
        [IO.File]::Delete((Join-Path $Root $name))
    }
}

function Get-AndroidVerifiedHash([string]$Path,[string]$ExpectedSha256) {
    $actual=(Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($ExpectedSha256 -notmatch '^[0-9a-f]{64}$' -or $actual -cne $ExpectedSha256) {
        throw "Artifact bytes differ from the recorded SHA256: $Path"
    }
    return $actual
}
