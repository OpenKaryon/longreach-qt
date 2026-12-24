# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
function Get-AndroidDockerBuildFlags {
    param([switch]$NoCache,[string]$DockerBuildFlagsJson='[]')
    $flags=ConvertFrom-Json -InputObject $DockerBuildFlagsJson -NoEnumerate
    if ($flags -isnot [array] -or @($flags | Where-Object { $_ -isnot [string] }).Count) {
        throw 'DockerBuildFlagsJson must be an array of strings'
    }
    if ($env:LONGREACH_FRESH_RUN) {
        if ($env:LONGREACH_FRESH_RUN -cnotmatch '^[a-f0-9]{32}$') { throw 'Invalid fresh run namespace' }
        "--build-arg=BUILDKIT_CACHE_MOUNT_NS=$env:LONGREACH_FRESH_RUN"
    }
    if ($NoCache) { '--no-cache' }
    $flags
}


function New-AndroidBuildJobsFile {
    param([ValidateRange(1,256)][int]$Jobs=2)
    $path=[IO.Path]::GetTempFileName()
    [IO.File]::WriteAllText($path,[string]$Jobs,[Text.Encoding]::ASCII)
    return $path
}

function Get-AndroidExampleLimits {
    if ($env:LONGREACH_FRESH_RUN -and $env:LONGREACH_BUILDS_COORDINATED -eq '1' -and $env:LONGREACH_JOB_CPUS) {
        [ValidateRange(1,32)][int]$cores = $env:LONGREACH_JOB_CPUS
        [ValidateRange(1,128)][int]$gib = $env:LONGREACH_JOB_MEMORY_GB
        return @{ Cpu = "$cores"; Memory = "$($gib)g" }
    }
    return @{ Cpu = '2'; Memory = '3g' }
}
