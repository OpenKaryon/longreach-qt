# SPDX-License-Identifier: GPL-3.0-or-later
#Requires -Version 7.0
param(
    [ValidateSet('sdk','examples','package','test')][string]$Mode='examples',
    [ValidateSet('armeabi-v7a','arm64-v8a','x86','x86_64')][string]$Abi='armeabi-v7a',
    [string]$AndroidSdk=$env:ANDROID_HOME,
    [string]$OutputDirectory,
    [switch]$TargetSdk24,
    [string]$SdkImage,
    [string]$HostDependenciesImage,
    [string]$BuildContextDirectory,
    [string]$Emulator,
    [switch]$SdkOnly,
    [string]$RunName='sdk-suite',
    [ValidateSet('on','mesa')][string]$Gpu='on',
    [string[]]$CaseNames,
    [switch]$DebugQtPlugins,
    [ValidateSet('default','software')][string]$QtQuickBackend='default',
    [ValidateRange(1,256)][int]$ParallelJobs=2,
    [switch]$NoCache,
    [string]$DockerBuildFlagsJson='[]'
)
$ErrorActionPreference='Stop'
if ($TargetSdk24 -and $Abi -notin @('x86_64','arm64-v8a')) {
    throw '-TargetSdk24 requires a 64-bit API21 profile.'
}
if ($TargetSdk24 -and ($Mode -ne 'package' -or $SdkOnly)) {
    throw '-TargetSdk24 applies only to -Mode package.'
}
$repo=(Resolve-Path "$PSScriptRoot/../..").Path
. "$repo/scripts/run/android/android-emulator-state.ps1"
function Invoke-AndroidBuildTool([string]$Program,[string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program exited with code $LASTEXITCODE." }
}
if ($SdkOnly) {
    if ($PSBoundParameters.ContainsKey('Mode') -and $Mode -ne 'sdk') { throw '-SdkOnly cannot be combined with a mode other than sdk.' }
    $Mode='sdk'
}
if ($BuildContextDirectory -and $Mode -ne 'sdk') { throw '-BuildContextDirectory requires -Mode sdk.' }
if ($Emulator -and ($Mode -ne 'test' -or $Abi -ne 'x86')) { throw '-Emulator requires -Mode test -Abi x86.' }
$api=if ($Abi -in @('armeabi-v7a','x86')) { '10' } else { '21' }
$platform=if ($api -eq '10') { "android-gingerbread-$Abi" } else { "android-lollipop-$Abi" }
$profile=if ($Abi -eq 'armeabi-v7a') { 'gingerbread' } elseif ($api -eq '10') { "gingerbread-$Abi" } else { "lollipop-$Abi" }
if (!$SdkImage) { $SdkImage="longreach-qt5-android-${profile}:llvm21" }
if (!$OutputDirectory) { $OutputDirectory="$repo/artifacts/qt5-android-$profile" }
if ($Mode -in @('sdk','examples')) { Assert-AndroidNoEmulatorRunning -Message 'Stop the Android emulator before compiling.' }
if (!$AndroidSdk) { throw 'Set ANDROID_HOME or pass -AndroidSdk.' }
$AndroidSdk=(Resolve-Path -LiteralPath $AndroidSdk).Path
. "$repo/scripts/build/android-api21/build-options.ps1"
. "$repo/scripts/build/android-api21/artifact-lock.ps1"
$jobsFile=$null
$logIdFile=$null
$artifactLock=Enter-AndroidArtifactLock $OutputDirectory
try {
switch ($Mode) {
    'sdk' {
        $buildFlags=@(Get-AndroidDockerBuildFlags -NoCache:$NoCache -DockerBuildFlagsJson $DockerBuildFlagsJson)
        $jobsFile=New-AndroidBuildJobsFile $ParallelJobs
        $tools='longreach-qt4-android-donut:llvm21'
        $hostDependencies=$null
        $dependencyBuildArgs=@()
        if ($HostDependenciesImage) {
            . "$repo/scripts/build/android-api21/host-dependencies.ps1"
            $hostDependencies=Resolve-AndroidHostDependencies -Reference $HostDependenciesImage -CompilerImage $tools
            $dependencyBuildArgs=@('--build-arg',"HOST_DEPENDENCIES_IMAGE=$($hostDependencies.BuildReference)",
                '--build-arg',"HOST_DEPENDENCIES_IMAGE_ID=$($hostDependencies.ImageId)")
        }
        & "$repo/scripts/fetch/qt5-android.ps1" -Abi $Abi -Scope sdk -AndroidSdk $AndroidSdk
        $buildContext=$repo
        if ($BuildContextDirectory) {
            $contextInfo=& python "$repo/scripts/build/android-api21/resolved-build-context.py" create --repo $repo --directory $BuildContextDirectory --qt-major 5 --abi $Abi
            if ($LASTEXITCODE) { throw 'Cannot materialize the pinned SDK build context.' }
            $buildContext=($contextInfo | ConvertFrom-Json).context
        }
        if (!$hostDependencies) {
            Invoke-AndroidBuildTool docker (@('build') + $buildFlags + @('--platform','linux/amd64','--file',
                "$buildContext/docker/qt4/android/Dockerfile",'--secret',"id=longreach-jobs,src=$jobsFile",'--tag',$tools,$buildContext))
        }
        $logAttempt=[guid]::NewGuid().ToString('N')
        $logIdFile=[IO.Path]::GetTempFileName()
        [IO.File]::WriteAllText($logIdFile,$logAttempt,[Text.Encoding]::ASCII)
        if ($hostDependencies) {
            $output=(New-Item -ItemType Directory -Force $OutputDirectory).FullName
            $hostDependencies | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath "$output/host-dependencies-$logAttempt.json"
            Assert-AndroidHostDependencyBindings $hostDependencies
        }
        try {
            if ($BuildContextDirectory) {
                & python "$repo/scripts/build/android-api21/resolved-build-context.py" verify --repo $repo --directory $buildContext --qt-major 5 --abi $Abi | Out-Null
                if ($LASTEXITCODE) { throw 'SDK build context changed during the build.' }
            }
            Invoke-AndroidBuildTool docker (@('build') + $buildFlags + $dependencyBuildArgs + @('--platform','linux/amd64','--progress','plain',
                '--file',"$buildContext/docker/qt5/android/Dockerfile",'--secret',"id=longreach-jobs,src=$jobsFile",
                '--secret',"id=longreach-sdk-log-id,src=$logIdFile",
                '--build-arg',"LLVM_TOOLS_IMAGE=$tools",'--build-arg',"ANDROID_ABI=$Abi",'--target','sdk','--tag',$SdkImage,$buildContext))
            if ($BuildContextDirectory) {
                & python "$repo/scripts/build/android-api21/resolved-build-context.py" verify --repo $repo --directory $buildContext --qt-major 5 --abi $Abi | Out-Null
                if ($LASTEXITCODE) { throw 'SDK build context changed during the build.' }
            }
            if ($hostDependencies) { Assert-AndroidHostDependencyBindings $hostDependencies }
        } catch {
            $sdkBuildError=$_
            try {
                $failure=(New-Item -ItemType Directory -Force (Join-Path $OutputDirectory "sdk-failures/$logAttempt")).FullName
                $sdkBuildError | Out-String | Set-Content -LiteralPath "$failure/build-error.txt"
                @{schema_version=1;qt_major=5;abi=$Abi;attempt_id=$logAttempt;api=$api;
                    host_dependencies=$hostDependencies;
                    cache_id="longreach-qt5-sdk-$Abi";cache_subdirectory=$logAttempt;qualification=$false;
                    dockerfile_sha256=(Get-FileHash "$buildContext/docker/qt5/android/Dockerfile").Hash.ToLowerInvariant();
                    wrapper_sha256=(Get-FileHash "$buildContext/scripts/build/qt5-android/record-sdk-attempt.sh").Hash.ToLowerInvariant()} |
                    ConvertTo-Json -Depth 10 | Set-Content -LiteralPath "$failure/build-attempt.json"
                try {
                    # Preserve the selected builder and cache namespace. NoCache and
                    # arbitrary native build flags must not replay compilation.
                    $builderFlags=@()
                    for ($i=0; $i -lt $buildFlags.Count; $i++) {
                        if ($buildFlags[$i] -eq '--builder' -and $i+1 -lt $buildFlags.Count) {
                            $builderFlags+=@($buildFlags[$i],$buildFlags[++$i])
                        } elseif ($buildFlags[$i].StartsWith('--builder=') -or $buildFlags[$i] -cmatch '^--build-arg=BUILDKIT_CACHE_MOUNT_NS=[a-f0-9]{32}$') { $builderFlags+=$buildFlags[$i] }
                    }
                    if ($hostDependencies) { Assert-AndroidHostDependencyBindings $hostDependencies }
                    Invoke-AndroidBuildTool docker (@('build') + $builderFlags + $dependencyBuildArgs + @('--platform','linux/amd64','--progress','plain',
                        '--file',"$buildContext/docker/qt5/android/Dockerfile",'--secret',"id=longreach-jobs,src=$jobsFile",
                        '--build-arg',"LLVM_TOOLS_IMAGE=$tools",'--build-arg',"ANDROID_ABI=$Abi",
                        '--build-arg',"QT_BUILD_LOG_ID=$logAttempt",'--target','sdk-failure-reports',
                        '--output',"type=local,dest=$failure/logs",$buildContext))
                    if (!(Test-Path -LiteralPath "$failure/logs/qt-sdk-build.log" -PathType Leaf)) {
                        throw 'No Qt native attempt log was exported; failure may precede Qt compilation'
                    }
                    Write-Warning "SDK build failed; available attempt logs exported in $failure/logs"
                } catch {
                    $_ | Out-String | Set-Content -LiteralPath "$failure/log-export-error.txt"
                    Write-Warning "SDK log export also failed; original build error and recovery diagnostics preserved in $failure"
                }
            } catch {
                Write-Warning "Could not persist SDK failure diagnostics: $($_.Exception.Message); original build failure retained"
            }
            throw $sdkBuildError
        }
        $output=(New-Item -ItemType Directory -Path $OutputDirectory -Force).FullName
        Invoke-AndroidBuildTool docker @('image','inspect','--format','{{.Id}}',$SdkImage) | Set-Content "$output/sdk-image-id.txt"
    }
    'examples' {
        try {
            $image=(Invoke-AndroidBuildTool docker @('image','inspect','--format','{{json .}}',$SdkImage)) | ConvertFrom-Json
        } catch { throw "Cannot use SDK image '$SdkImage'. Build it explicitly with -Mode sdk or select -SdkImage. $($_.Exception.Message)" }
        $labels=$image.Config.Labels
        if ($image.Os -ne 'linux' -or $image.Architecture -ne 'amd64' -or
                $labels.'org.openkaryon.longreach-qt.platform' -ne $platform -or
                $labels.'org.openkaryon.longreach-qt.android-api' -ne $api -or
                $labels.'org.openkaryon.longreach-qt.version' -ne '5.15.19' -or
                $labels.'org.openkaryon.longreach-qt.compiler' -ne 'LLVM 21.1.8') {
            throw "Image '$SdkImage' is not the Qt5.15.19 / LLVM21.1.8 API$api $Abi SDK."
        }
        $output=(New-Item -ItemType Directory -Path $OutputDirectory -Force).FullName
        & python "$repo/scripts/build/android-api21/artifact-manifest.py" begin --root $output --qt-major 5 --abi $Abi --sdk-image-id $image.Id --artifact-lease-held
        if ($LASTEXITCODE) { throw 'Cannot start an example generation' }
        $sdk=Join-Path $output 'sdk'
        if (Test-Path -LiteralPath $sdk) {
            $item=Get-Item -LiteralPath $sdk
            if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -or
                    ![string]::Equals([IO.Path]::GetDirectoryName($item.FullName),$output,[StringComparison]::OrdinalIgnoreCase) -or
                    !(Test-Path -LiteralPath "$sdk/.longreach-sdk-export")) { throw "Refusing to replace an unowned SDK export: $sdk" }
            Remove-Item -LiteralPath $item.FullName -Recurse -Force
        }
        New-Item -ItemType Directory -Path $sdk | Out-Null
        [IO.File]::WriteAllText("$sdk/.longreach-sdk-export","$($image.Id)`n")
        $native=(New-Item -ItemType Directory -Path "$output/native" -Force).FullName
        $container=((Invoke-AndroidBuildTool docker @('create',$image.Id)) -join '').Trim()
        if ($container -notmatch '^[0-9a-f]{64}$') { throw "Unexpected export container ID: $container" }
        try {
            Invoke-AndroidBuildTool docker @('cp',"${container}:/opt/qt5-android-$Abi-llvm/.",$sdk)
            Invoke-AndroidBuildTool docker @('cp',"${container}:/opt/longreach-android/lib/libc++_shared.so","$native/libc++_shared.so")
            . "$repo/scripts/build/android-api21/sdk-reports.ps1"
            Import-AndroidSdkReports -Container $container -ProducerDirectory /opt/longreach-reports -OutputDirectory $output -QtMajor 5 -Api $api -Abi $Abi -SdkImageId $image.Id
        } finally { Invoke-AndroidBuildTool docker @('rm',$container) | Out-Null }
        $image.Id | Set-Content "$output/sdk-image-id.txt"
        $limits=Get-AndroidExampleLimits
        Invoke-AndroidBuildTool docker @('run','--rm','--platform','linux/amd64','--cpus',$limits.Cpu,'--memory',$limits.Memory,'--network','none','--env',"PARALLEL_JOBS=$ParallelJobs",
            '--mount',"type=bind,source=$repo,target=/repo,readonly",'--mount',"type=bind,source=$output,target=/out",
            '--mount',"type=bind,source=$AndroidSdk,target=/android-sdk,readonly",'--env','ANDROID_SDK_ROOT=/android-sdk',
            $image.Id,'bash','/repo/scripts/build/qt5-android/build-examples.sh')
        $image.Id | Set-Content "$output/examples-sdk-image-id.txt"
        & python "$repo/scripts/build/android-api21/artifact-manifest.py" finish --root $output --qt-major 5 --abi $Abi --sdk-image-id $image.Id --artifact-lease-held
        if ($LASTEXITCODE) { throw 'Incomplete example generation' }
    }
    'package' {
        $output=(Resolve-Path -LiteralPath $OutputDirectory).Path
        & "$PSScriptRoot/qt5-android/package-suite.ps1" -TargetSdk24:$TargetSdk24 -Abi $Abi -AndroidSdk $AndroidSdk -OutputDirectory $output
    }
    'test' {
        $output=(Resolve-Path -LiteralPath $OutputDirectory).Path
        $testOptions=@{}
        if ($Emulator) { $testOptions.Emulator=$Emulator }
        & "$repo/scripts/run/qt5-android-suite.ps1" @testOptions -Abi $Abi -AndroidSdk $AndroidSdk -OutputDirectory $output `
            -RunName $RunName -Gpu $Gpu -CaseNames $CaseNames -DebugQtPlugins:$DebugQtPlugins -QtQuickBackend $QtQuickBackend
    }
}

} finally {
    if ($jobsFile) { [IO.File]::Delete($jobsFile) }
    if ($logIdFile) { [IO.File]::Delete($logIdFile) }
    if ($artifactLock) { $artifactLock.Dispose() }
}
