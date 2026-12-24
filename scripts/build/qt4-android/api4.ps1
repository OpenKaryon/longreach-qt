# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
#Requires -Version 7.0
param([ValidateSet('sdk','examples','package','test')][string]$Mode='sdk', [string]$SdkImage,
      [string]$InputDirectory, [string]$OutputDirectory, [string]$AndroidSdk=$env:ANDROID_HOME,
      [ValidateSet('bootstrap','strict','core','quick','selftest','graphics','network','painting')][string[]]$Profiles,
      [ValidateRange(1,256)][int]$ParallelJobs=2,
      [switch]$NoCache, [string]$DockerBuildFlagsJson='[]')
$ErrorActionPreference='Stop'
$repo=(Resolve-Path "$PSScriptRoot/../../..").Path
. "$PSScriptRoot/host.ps1"
. "$repo/scripts/run/android/android-emulator-state.ps1"
. "$repo/scripts/build/android-api21/artifact-lock.ps1"
. "$repo/scripts/build/android-api21/build-options.ps1"
if (!$InputDirectory) {
    $InputDirectory="$repo/downloads/android-donut"
    if ($Mode -eq 'sdk') { & "$repo/scripts/fetch/qt4-donut.ps1" }
}
if (!$OutputDirectory) { $OutputDirectory="$repo/artifacts/qt4-android-donut-sdk" }
if (!$SdkImage) { $SdkImage='longreach-qt4-android-donut-armeabi:llvm21' }
if ($SdkImage -ceq 'longreach-qt4-android-donut:llvm21') {
    throw 'The bootstrap tools tag is reserved; select a distinct installed SDK image'
}
$inputs=(Resolve-Path -LiteralPath $InputDirectory).Path
if ($Mode -eq 'sdk') {
    $flags=@(Get-AndroidDockerBuildFlags -NoCache:$NoCache -DockerBuildFlagsJson $DockerBuildFlagsJson)
    Assert-AndroidNoEmulatorRunning -Message 'Stop the Android emulator before compiling the API4 SDK'
    $root=(New-Item -ItemType Directory -Force -Path $OutputDirectory).FullName
    . "$PSScriptRoot/api4-sdk-generation.ps1"
    . "$PSScriptRoot/api4-sdk-logs.ps1"
    $lease=Enter-AndroidArtifactLock $root
    $jobsFile=$null
    $logIdFile=$null
    $pending=$null
    try {
        $attempt=(New-Item -ItemType Directory -Path (Join-Path $root ('sdk-attempts/'+[guid]::NewGuid().ToString('N')))).FullName
        $pending=Join-Path $attempt 'api4-sdk-in-progress.json'
        [IO.File]::WriteAllText($pending,(@{schema_version=1;status='building';sdk_image=$SdkImage}|ConvertTo-Json),[Text.UTF8Encoding]::new($false))
        Invoke-DonutCommand python @("$PSScriptRoot/api4-sdk.py",'capture-source','--repo',$repo,'--input-directory',$inputs,'--snapshot',"$attempt/sdk-source-inputs.json")
        if ($flags.Count -eq 0 -and (Test-Api4SdkReusable $root "$attempt/sdk-source-inputs.json" $SdkImage)) {
            Invoke-DonutCommand python @("$PSScriptRoot/api4-sdk.py",'compare-source','--repo',$repo,'--input-directory',$inputs,'--snapshot',"$attempt/sdk-source-inputs.json")
            [IO.File]::WriteAllText("$attempt/sdk-attempt.json",(@{schema_version=1;status='reused';sdk_image=$SdkImage}|ConvertTo-Json),[Text.UTF8Encoding]::new($false))
            [IO.File]::Delete($pending)
            Write-Output 'Reused the checked installed API4 SDK; original producer metadata unchanged'
            return
        }
        $jobsFile=New-AndroidBuildJobsFile $ParallelJobs
        $logAttempt=Split-Path -Leaf $attempt
        $logIdFile=[IO.Path]::GetTempFileName()
        [IO.File]::WriteAllText($logIdFile,$logAttempt,[Text.Encoding]::ASCII)
        try {
            Invoke-DonutCommand docker (@('build') + $flags + @('--platform','linux/amd64','--progress','plain','--target','api4-sdk',
                '--build-context',"android-api4-inputs=$inputs",'--secret',"id=longreach-jobs,src=$jobsFile",
                '--secret',"id=longreach-sdk-log-id,src=$logIdFile",'--file',"$repo/docker/qt4/android/Dockerfile",'--tag',$SdkImage,$repo))
        } catch {
            $sdkBuildError=$_
            Save-Api4SdkFailureLogs -Attempt $attempt -AttemptId $logAttempt -BuildFlags $flags -Repo $repo -BuildError $sdkBuildError
            throw $sdkBuildError
        }
        Invoke-DonutCommand python @("$PSScriptRoot/api4-sdk.py",'compare-source','--repo',$repo,'--input-directory',$inputs,'--snapshot',"$attempt/sdk-source-inputs.json")
        $image=(Invoke-DonutCommand docker @('image','inspect','--format','{{json .}}',$SdkImage)) | ConvertFrom-Json
        Assert-Api4SdkImage $image
        $container=((Invoke-DonutCommand docker @('create',$image.Id)) -join '').Trim()
        if ($container -notmatch '^[0-9a-f]{64}$') { throw 'Invalid SDK export container identity' }
        try {
            Invoke-DonutCommand docker @('cp',"${container}:/opt/qt4-android-armeabi-llvm/longreach-reports/api4-sdk.json","$attempt/sdk-manifest.json")
            Invoke-DonutCommand docker @('cp',"${container}:/opt/qt4-android-armeabi-llvm/longreach-reports/qmake-query.txt","$attempt/sdk-qmake-query.txt")
            Invoke-DonutCommand docker @('cp',"${container}:/opt/qt4-android-armeabi-llvm/longreach-reports/build-logs","$attempt/sdk-build-logs")
        } finally { Invoke-DonutCommand docker @('rm',$container) | Out-Null }
        $report=Get-Content -LiteralPath "$attempt/sdk-manifest.json" -Raw | ConvertFrom-Json
        if ($report.api -ne 4 -or $report.abi -ne 'armeabi' -or $report.qt -ne '4.8.7' -or $report.runtime_linkage -ne 'static') {
            throw 'Exported SDK report is not the API4 static SDK'
        }
        Invoke-DonutCommand python @("$PSScriptRoot/api4-sdk.py",'check-source-binding','--manifest',"$attempt/sdk-manifest.json",'--snapshot',"$attempt/sdk-source-inputs.json")
        Invoke-DonutCommand python @("$PSScriptRoot/api4-sdk.py",'verify-build-logs','--root',"$attempt/sdk-build-logs",'--manifest',"$attempt/sdk-manifest.json")
        $result=[ordered]@{schema_version=1;sdk_image=$SdkImage;sdk_image_id=$image.Id;
            sdk_generation_directory=[IO.Path]::GetRelativePath($root,$attempt).Replace('\','/');
            sdk_manifest_sha256=(Get-FileHash "$attempt/sdk-manifest.json" -Algorithm SHA256).Hash.ToLowerInvariant();
            sdk_source_inputs_sha256=(Get-FileHash "$attempt/sdk-source-inputs.json" -Algorithm SHA256).Hash.ToLowerInvariant();
            qt='4.8.7';api=4;abi='armeabi';guest_qualification=$false}
        [IO.File]::WriteAllText("$attempt/sdk-generation.json",($result|ConvertTo-Json)+"`n",[Text.UTF8Encoding]::new($false))
        [IO.File]::WriteAllText("$attempt/sdk-image-id.txt",$image.Id+"`n",[Text.UTF8Encoding]::new($false))
        Publish-Api4SdkGeneration $root $attempt
        [IO.File]::WriteAllText("$attempt/sdk-attempt.json",(@{schema_version=1;status='complete';sdk_image_id=$image.Id}|ConvertTo-Json),[Text.UTF8Encoding]::new($false))
        [IO.File]::Delete($pending)
        Write-Output 'Installed API4 SDK generation recorded; previous metadata and attempts preserved; guest qualification is separate'
    } catch {
        if ($pending -and (Test-Path -LiteralPath $pending)) {
            [IO.File]::WriteAllText($pending,(@{schema_version=1;status='failed';sdk_image=$SdkImage;error=$_.Exception.Message}|ConvertTo-Json),[Text.UTF8Encoding]::new($false))
        }
        throw
    } finally {
        if ($jobsFile) { [IO.File]::Delete($jobsFile) }
        if ($logIdFile) { [IO.File]::Delete($logIdFile) }
        if ($lease) { $lease.Dispose() }
    }
    return
}

if ($Mode -eq 'examples') { Assert-AndroidNoEmulatorRunning -Message 'Stop the Android emulator before compiling API4 examples' }
$root=(New-Item -ItemType Directory -Force -Path $OutputDirectory).FullName
. "$repo/scripts/run/android/android-owned-process.ps1"
Assert-AndroidOwnedArtifactRootAvailable $root
$lease=Enter-AndroidArtifactLock $root
function Invoke-Api4Artifact([string[]]$Arguments) {
    Invoke-DonutCommand python (@("$PSScriptRoot/donut-artifacts.py")+$Arguments+@('--artifact-lease-held'))
}
try {
    switch ($Mode) {
        'examples' {
            . "$PSScriptRoot/client-cache.ps1"
            $client=Get-Qt4ClientCacheIdentity $root 'armeabi'
            Assert-Qt4ClientCacheIdle $client
            $image=((Invoke-DonutCommand docker @('image','inspect','--format','{{.Id}}',$SdkImage)) -join '').Trim()
            if ($image -notmatch '^sha256:[0-9a-f]{64}$') { throw 'Invalid API4 SDK image identity' }
            Invoke-Api4Artifact @('begin','--root',$root,'--repo',$repo,'--input-directory',$inputs,'--sdk-image-id',$image)
            $stage=(New-Item -ItemType Directory -Path "$root/native-build-$([guid]::NewGuid().ToString('N'))").FullName
            $limits=Get-AndroidExampleLimits
            Invoke-DonutCommand docker @('run','--rm','--name',$client.Container,'--init','--platform','linux/amd64','--cpus',$limits.Cpu,'--memory',$limits.Memory,'--network','none',
                '--env',"PARALLEL_JOBS=$ParallelJobs",
                '--mount',"type=bind,source=$repo,target=/repo,readonly",'--mount',"type=bind,source=$stage,target=/out",
                '--workdir','/work',$image,'bash','/repo/scripts/build/qt4-android/build-api4-examples.sh')
            Assert-Qt4ClientCacheIdle $client
            Invoke-Api4Artifact @('finish-native','--root',$root,'--repo',$repo,'--input-directory',$inputs,'--native-directory',$stage,'--tool-image-id',$image)
        }
        'package' {
            Invoke-Api4Artifact @('check-native','--root',$root,'--installed-sdk')
            if (!$AndroidSdk) { throw 'Set ANDROID_HOME or pass -AndroidSdk' }
            $AndroidSdk=(Resolve-Path -LiteralPath $AndroidSdk).Path
            $jar=Expand-DonutInput "$inputs/android-1.6_r03-linux.zip" `
                'a8c4e3b32269c6b04c2adeabd112fce42f292dab1a40ef3b08ea7d4212be0df4' "$root/inputs" 'android-1.6_r03-linux/android.jar'
            $javaTools=Get-AndroidPackagingJava
            Initialize-DonutSigningKey $root (Split-Path $javaTools.javac) | Out-Null
            Invoke-Api4Artifact @('begin-apks','--root',$root,'--android-sdk',$AndroidSdk,'--android-jar',$jar,'--javac',$javaTools.launcher)
            foreach ($profile in 'bootstrap','strict','core','quick','selftest','graphics','network','painting') {
                & "$PSScriptRoot/package.ps1" -Profile $profile -NativeDirectory "$root/native" `
                    -OutputDirectory $root -AndroidSdk $AndroidSdk -AndroidJar $jar -JavaTools $javaTools
            }
            Invoke-Api4Artifact @('record-apks','--root',$root,'--android-sdk',$AndroidSdk,'--android-jar',$jar,'--javac',$javaTools.launcher)
        }
        'test' {
            Invoke-Api4Artifact @('check-native','--root',$root,'--installed-sdk')
            Invoke-Api4Artifact @('check-apks','--root',$root)
            $options=@{InputDirectory=$inputs;OutputDirectory=$root;AndroidSdk=$AndroidSdk}
            if ($Profiles) { $options.Profiles=$Profiles }
            & "$repo/scripts/run/qt4-android-donut.ps1" @options
        }
    }
} finally { if ($lease) { $lease.Dispose() } }
