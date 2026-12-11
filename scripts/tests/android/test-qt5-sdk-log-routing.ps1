# SPDX-License-Identifier: GPL-3.0-or-later
<# SDK success/failure routing with recorded Docker calls, no preflight rejection tests. #>
param([string]$RepoRoot=(Resolve-Path "$PSScriptRoot/../../..").Path)
$ErrorActionPreference='Stop'
$temporaryRoot=[IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath([IO.Path]::GetTempPath()))
$fixture=Join-Path $temporaryRoot ('qt5 SDK logs '+[guid]::NewGuid().ToString('N'))
$global:Qt5LogRoutingCalls=[Collections.Generic.List[object]]::new()
$global:Qt5LogRoutingSecrets=[Collections.Generic.List[string]]::new()
$global:Qt5LogRoutingFailureMode=''
function docker {
    param([Parameter(ValueFromRemainingArguments)][string[]]$Arguments)
    $global:Qt5LogRoutingCalls.Add([pscustomobject]@{Arguments=$Arguments})
    $global:LASTEXITCODE=0
    if($Arguments[0] -eq 'image') {
        $reference=$Arguments[-1]
        if($Arguments[1] -eq 'ls' -or $Arguments[1] -eq 'tag'){return}
        if($reference -eq 'longreach-qt4-android-donut:llvm21' -or $reference -eq 'ready-host-deps-fixture' -or
                $reference.StartsWith('longreach-android-host-dependencies-input:sha256-')) {
            $compiler=$reference -eq 'longreach-qt4-android-donut:llvm21'
            $id='sha256:'+$(if($compiler){'c'*64}else{'b'*64})
            if($Arguments -notcontains '{{json .}}'){return $id}
            $layers=@(('sha256:'+('d'*64)),('sha256:'+('e'*64)))
            if(!$compiler){$layers+=@('sha256:'+('f'*64))}
            return (@{Id=$id;Os='linux';Architecture='amd64';RootFS=@{Layers=$layers};Config=@{Labels=@{
                'org.openkaryon.longreach-qt.role'='android-llvm-tools'
                'org.openkaryon.longreach-qt.llvm'='21.1.8'}}}|ConvertTo-Json -Depth 6 -Compress)
        }
        return ('sha256:'+('a'*64))
    }
    if($Arguments[0] -ne 'build'){throw 'SDK mode unexpectedly entered another phase'}
    foreach($entry in $Arguments | Where-Object {$_ -like 'id=*,src=*'}) {
        $path=$entry.Substring($entry.IndexOf('src=')+4)
        if(!(Test-Path -LiteralPath $path)){throw 'Build secret is missing'}
        $global:Qt5LogRoutingSecrets.Add($path)
        if($entry -like 'id=longreach-sdk-log-id,*' -and [IO.File]::ReadAllText($path) -cnotmatch '^[0-9a-f]{32}$'){throw 'Invalid attempt ID'}
    }
    $index=[Array]::IndexOf($Arguments,'--target')
    if($index -lt 0){return}
    $target=$Arguments[$index+1]
    if($target -eq 'sdk') {
        if(@($Arguments | Where-Object {$_ -like 'id=longreach-sdk-log-id,src=*'}).Count -ne 1){throw 'Missing native log secret'}
        if($global:Qt5LogRoutingFailureMode){$global:LASTEXITCODE=17}
    } elseif($target -eq 'sdk-failure-reports') {
        if($Arguments -contains '--no-cache'){throw 'Recovery must not replay NoCache'}
        if($global:Qt5LogRoutingFailureMode -eq 'export'){$global:LASTEXITCODE=18;return}
        $destination=$Arguments[[Array]::IndexOf($Arguments,'--output')+1].Substring('type=local,dest='.Length)
        New-Item -ItemType Directory -Force $destination | Out-Null
        [IO.File]::WriteAllText("$destination/qt-sdk-build.log",'original complete configure/build/install log')
    } else {throw 'Unexpected SDK target'}
}
function python {
    param([Parameter(ValueFromRemainingArguments)][string[]]$Arguments)
    if ($Arguments[0] -notlike '*resolved-build-context.py') { throw 'Unexpected Python call' }
    $context=$Arguments[[Array]::IndexOf($Arguments,'--directory')+1]
    $global:LASTEXITCODE=0
    if ($Arguments[1] -eq 'create') {
        New-Item -ItemType Directory -Path $context | Out-Null
        foreach ($name in 'scripts','docker') { Copy-Item -LiteralPath "$fixture/$name" -Destination $context -Recurse }
        return (@{context=$context} | ConvertTo-Json -Compress)
    }
    if ($Arguments[1] -ne 'verify') { throw 'Unexpected context phase' }
}
try {
    foreach($relative in @('scripts/build/qt5-android.ps1','scripts/build/android-api21/build-options.ps1',
        'scripts/build/qt5-android/record-sdk-attempt.sh','scripts/build/android-api21/host-dependencies.ps1','docker/qt5/android/Dockerfile')) {
        $destination=Join-Path $fixture $relative
        New-Item -ItemType Directory -Force (Split-Path -Parent $destination) | Out-Null
        Copy-Item -LiteralPath "$RepoRoot/$relative" -Destination $destination
    }
    New-Item -ItemType Directory -Force "$fixture/scripts/run/android","$fixture/scripts/fetch","$fixture/sdk" | Out-Null
    'function Assert-AndroidNoEmulatorRunning { param($Message) }'|Set-Content "$fixture/scripts/run/android/android-emulator-state.ps1"
    @'
function Enter-AndroidArtifactLock {param($Root) return [IO.MemoryStream]::new()}
function Exit-AndroidArtifactLock {param($Lease)}
'@|Set-Content "$fixture/scripts/build/android-api21/artifact-lock.ps1"
    'param($Abi,$Scope,$AndroidSdk)'|Set-Content "$fixture/scripts/fetch/qt5-android.ps1"
    foreach($cached in @($false,$true)) { foreach($abi in 'armeabi-v7a','x86','arm64-v8a','x86_64') { foreach($mode in 'success','native','export') {
        $global:Qt5LogRoutingCalls.Clear();$global:Qt5LogRoutingSecrets.Clear()
        $global:Qt5LogRoutingFailureMode=if($mode -eq 'success'){''}else{$mode}
        $root=Join-Path $fixture "$abi-$mode-cached-$cached"
        $failed=$false
        $hostOptions=@{}
        if($cached){$hostOptions.HostDependenciesImage='ready-host-deps-fixture';$hostOptions.BuildContextDirectory=Join-Path $root 'resolved context'}
        try { & "$fixture/scripts/build/qt5-android.ps1" -Mode sdk -Abi $abi -AndroidSdk "$fixture/sdk" -OutputDirectory $root -NoCache -ParallelJobs 3 @hostOptions | Out-Null }
        catch {if($_.Exception.Message -notmatch 'docker exited with code 17'){throw};$failed=$true}
        if($failed -ne ($mode -ne 'success')){throw 'Wrong original build outcome'}
        $native=@($global:Qt5LogRoutingCalls | Where-Object {[Array]::IndexOf($_.Arguments,'--target') -ge 0 -and $_.Arguments[[Array]::IndexOf($_.Arguments,'--target')+1] -eq 'sdk'})
        $recovery=@($global:Qt5LogRoutingCalls | Where-Object {$_.Arguments -contains 'sdk-failure-reports'})
        if($native.Count -ne 1 -or $recovery.Count -ne [int]$failed){throw 'Native SDK build replayed during recovery'}
        if($cached) {
            $builds=@($global:Qt5LogRoutingCalls | Where-Object {$_.Arguments[0] -eq 'build'})
            if($builds.Count -ne (1+[int]$failed)){throw 'Cached host inputs unexpectedly rebuilt the compiler'}
            foreach($build in $builds) {
                if ($build.Arguments[-1] -cne $hostOptions.BuildContextDirectory) { throw 'Build or failure export lost the copied context' }
                $file=$build.Arguments[[Array]::IndexOf($build.Arguments,'--file')+1]
                if ($file -cne "$($hostOptions.BuildContextDirectory)/docker/qt5/android/Dockerfile") { throw 'Build or failure export used a different Dockerfile' }
            }
            foreach($call in @($native)+@($recovery)) {
                if($call.Arguments -notcontains ('HOST_DEPENDENCIES_IMAGE_ID=sha256:'+('b'*64)) -or
                        $call.Arguments -notcontains ('HOST_DEPENDENCIES_IMAGE=longreach-android-host-dependencies-input:sha256-'+('b'*64))) {
                    throw 'SDK build/recovery lost its exact host dependency input'
                }
            }
        }
        foreach($secretPath in $global:Qt5LogRoutingSecrets){if(Test-Path -LiteralPath $secretPath){throw 'Build secret was not removed'}}
        if($failed) {
            $attempt=Get-ChildItem -LiteralPath "$root/sdk-failures" -Directory | Select-Object -First 1
            $receipt=Get-Content -LiteralPath "$($attempt.FullName)/build-attempt.json" -Raw|ConvertFrom-Json
            if($receipt.cache_id -cne "longreach-qt5-sdk-$abi" -or $receipt.qualification){throw 'Failure cache binding changed'}
            if($cached -and $receipt.host_dependencies.ImageId -cne ('sha256:'+('b'*64))){throw 'Failure receipt lost its cached provider'}
            if($mode -eq 'native' -and !(Test-Path "$($attempt.FullName)/logs/qt-sdk-build.log")){throw 'Complete log not exported'}
            if($mode -eq 'export' -and !(Test-Path "$($attempt.FullName)/log-export-error.txt")){throw 'Recovery error was not preserved'}
        }
    } } }
    $global:LASTEXITCODE=0
    Write-Output 'PASS: four Qt5 ABIs preserve default/cached inputs and native failures, export logs without replay and clean up secrets'
} finally {
    $absolute=[IO.Path]::GetFullPath($fixture)
    if([IO.Path]::GetDirectoryName($absolute) -ne $temporaryRoot){throw 'Unexpected fixture cleanup path'}
    Remove-Item -LiteralPath $absolute -Recurse -Force
}
