# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Failure recovery selects only the cache reader; native build flags stay out.
function Get-Api4LogRecoveryBuilderFlags([string[]]$BuildFlags) {
    $result=@()
    for ($i=0; $i -lt $BuildFlags.Count; $i++) {
        if ($BuildFlags[$i] -eq '--builder' -and $i+1 -lt $BuildFlags.Count) {
            $result+=@($BuildFlags[$i],$BuildFlags[++$i])
        } elseif ($BuildFlags[$i].StartsWith('--builder=') -or $buildFlags[$i] -cmatch '^--build-arg=BUILDKIT_CACHE_MOUNT_NS=[a-f0-9]{32}$') { $result+=$BuildFlags[$i] }
    }
    return $result
}

function Save-Api4SdkFailureLogs([string]$Attempt,[string]$AttemptId,[string[]]$BuildFlags,
                                 [string]$Repo,[object]$BuildError) {
    try {
        [IO.File]::WriteAllText((Join-Path $Attempt 'build-error.txt'),($BuildError|Out-String),[Text.UTF8Encoding]::new($false))
        $metadata=[ordered]@{schema_version=1;qt_major=4;api=4;abi='armeabi';attempt_id=$AttemptId;
            cache_id='longreach-qt4-api4-sdk-logs';cache_subdirectory=$AttemptId;guest_qualification=$false;
            recovery_scope='Independent cache reader only; compiler/native stages are not predecessors';
            dockerfile_sha256=(Get-FileHash "$Repo/docker/qt4/android/Dockerfile").Hash.ToLowerInvariant()}
        [IO.File]::WriteAllText((Join-Path $Attempt 'sdk-log-attempt.json'),($metadata|ConvertTo-Json -Depth 6)+"`n",[Text.UTF8Encoding]::new($false))
        try {
            $builderFlags=@(Get-Api4LogRecoveryBuilderFlags $BuildFlags)
            $destination=Join-Path $Attempt 'sdk-failure-logs'
            Invoke-DonutCommand docker (@('build')+$builderFlags+@('--platform','linux/amd64','--progress','plain',
                '--pull=false','--file',"$Repo/docker/qt4/android/Dockerfile",
                '--build-arg',"QT_BUILD_LOG_ID=$AttemptId",'--target','api4-sdk-failure-reports',
                '--output',"type=local,dest=$destination",$Repo))
            if (!(Test-Path -LiteralPath "$destination/native.log" -PathType Leaf)) {
                throw 'No native log was exported; the build may have failed before the logged SDK stage'
            }
            Write-Warning "API4 SDK build failed; available complete phase transcripts are in $destination"
        } catch {
            [IO.File]::WriteAllText((Join-Path $Attempt 'log-export-error.txt'),($_|Out-String),[Text.UTF8Encoding]::new($false))
            Write-Warning "API4 log recovery was unavailable; the original build error and recovery diagnostics are preserved in $Attempt"
        }
    } catch {
        Write-Warning "Could not save API4 failure diagnostics: $($_.Exception.Message); retaining the original SDK build error"
    }
}
