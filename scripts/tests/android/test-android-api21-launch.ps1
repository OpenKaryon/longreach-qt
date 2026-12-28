# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Exercise actual startup argv/receipts with recording Docker/process boundaries.
param([string]$RepoRoot=(Resolve-Path "$PSScriptRoot/../../..").Path)
$ErrorActionPreference='Stop'
$parent=(New-Item -ItemType Directory -Force "$RepoRoot/build/fixtures").FullName
$fixture=Join-Path $parent ('api21-launch-'+[guid]::NewGuid())
$global:AndroidLaunchCalls=[Collections.Generic.List[object]]::new()
$global:AndroidLaunchPython=(@(Get-Command python -CommandType Application)[0]).Source
$global:AndroidLaunchMediaRepo=Join-Path $fixture 'synthetic-media-repo'
$global:AndroidLaunchRepo=$RepoRoot
$global:AndroidOwnedFixture=@{Repo=$RepoRoot;Python=$global:AndroidLaunchPython;RecordStart=$true}
$global:AndroidLaunchBusyProcess=''
function Get-Process {
    param($Name,$ErrorAction)
    if ($global:AndroidLaunchBusyProcess -and @($Name | Where-Object { $global:AndroidLaunchBusyProcess -like $_ }).Count) {
        return [pscustomobject]@{Name=$global:AndroidLaunchBusyProcess}
    }
    return $null
}
function docker { param([Parameter(ValueFromRemainingArguments)][string[]]$Arguments) $global:LASTEXITCODE=0 }
function python {
    param([Parameter(ValueFromRemainingArguments)][string[]]$Arguments)
    if ($Arguments[0] -notlike '*android-api21-identity.py' -or $Arguments[1] -ne 'capture') { throw 'Unexpected Python boundary' }
    $root=$Arguments[[Array]::IndexOf($Arguments,'--root')+1]
    $run=$Arguments[[Array]::IndexOf($Arguments,'--run')+1]
    $abi=$Arguments[[Array]::IndexOf($Arguments,'--abi')+1]
    # Use real capture/validation with a tiny pinned-archive fixture repository.
    & $global:AndroidLaunchPython -c 'import importlib.util,sys; from pathlib import Path; spec=importlib.util.spec_from_file_location("startup_identity",sys.argv[1]); module=importlib.util.module_from_spec(spec); spec.loader.exec_module(module); module.capture(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],Path(sys.argv[5])); module.validate(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],Path(sys.argv[5]))' "$global:AndroidLaunchRepo/scripts/run/android/android-api21-identity.py" $root $run $abi $global:AndroidLaunchMediaRepo
    if ($LASTEXITCODE) { throw 'Actual startup identity capture failed on synthetic files' }
    $global:LASTEXITCODE=0
}
function Start-Process {
    param($FilePath,[string[]]$ArgumentList,$WindowStyle,[switch]$PassThru,$RedirectStandardOutput,$RedirectStandardError)
    if (!(Test-Path -LiteralPath ((Split-Path $RedirectStandardOutput)+'/emulator-identity.json'))) { throw 'Emulator started before identity capture' }
    $global:AndroidLaunchCalls.Add(@{file=$FilePath;arguments=@($ArgumentList);window=$WindowStyle;path=$env:PATH
        gles=@($env:ANDROID_EGL_LIB,$env:ANDROID_GLESv1_LIB,$env:ANDROID_GLESv2_LIB)})
    return [pscustomobject]@{Id=4242;HasExited=$false;ExitCode=0}
}
function Refuse-Launch([scriptblock]$Action,[string]$Message) {
    try { & $Action | Out-Null } catch { if ($_.Exception.Message -notmatch $Message) { throw };return }
    throw 'Expected launch refusal'
}
function Invoke-LaunchContender([string]$Root,[string]$Emulator) {
    $code="function docker { throw 'Unexpected Docker call' }; function python { throw 'Unexpected tool call' }; try { & '"+$RepoRoot.Replace("'","''")+"/scripts/run/qt6-android-start.ps1' -Abi armeabi-v7a -OutputDirectory '"+$Root.Replace("'","''")+"' -Emulator '"+$Emulator.Replace("'","''")+"' -RunName blocked-child; exit 2 } catch { if (`$_.Exception.Message -like 'Another Longreach operation*') { exit 0 }; Write-Error `$_; exit 3 }"
    $info=[Diagnostics.ProcessStartInfo]::new((Get-Command pwsh).Source)
    $info.UseShellExecute=$false;$info.CreateNoWindow=$true
    foreach ($argument in @('-NoProfile','-EncodedCommand',[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code)))) { $info.ArgumentList.Add($argument) }
    $child=[Diagnostics.Process]::Start($info)
    try {
        if (!$child.WaitForExit(10000)) { throw 'Owned launch contender timed out' }
        if ($child.ExitCode -ne 0) { throw 'Starter did not reject the other process lease before tool calls' }
    } finally {
        if (!$child.HasExited) { $child.Kill();$null=$child.WaitForExit(5000) }
        $child.Dispose()
    }
}
try {
    New-Item -ItemType Directory -Force "$fixture/scripts/build/android-api21" | Out-Null
    Copy-Item -LiteralPath "$RepoRoot/scripts/build/android-api21/artifact-lock.ps1" -Destination "$fixture/scripts/build/android-api21/artifact-lock.ps1"
    New-Item -ItemType Directory -Force "$fixture/scripts/run/android" | Out-Null
    Copy-Item -LiteralPath "$RepoRoot/scripts/run/qt6-android-start.ps1" -Destination "$fixture/scripts/run/qt6-android-start.ps1"
    Copy-Item -LiteralPath "$RepoRoot/scripts/run/android/android-emulator-state.ps1" -Destination "$fixture/scripts/run/android/android-emulator-state.ps1"
    Copy-Item -LiteralPath "$RepoRoot/scripts/run/android/android-adb-endpoint.ps1" -Destination "$fixture/scripts/run/android/android-adb-endpoint.ps1"
    '. "$($global:AndroidOwnedFixture.Repo)/scripts/tests/android/android-owned-process-mock.ps1"' | Set-Content "$fixture/scripts/run/android/android-owned-process.ps1"
. "$RepoRoot/scripts/tests/android/android-owned-process-mock.ps1"
. "$RepoRoot/scripts/build/android-api21/artifact-lock.ps1"
    $root=(New-Item -ItemType Directory -Force "$fixture/output with spaces").FullName
    foreach ($selection in @('armeabi-v7a','arm64-v8a','x86','x86_64','single-core','stock32','classic25')) {
        $profile=if ($selection -in @('stock32','classic25')) { $selection } else { 'default' }
        $singleCore=$selection -eq 'single-core'
        $abi=if ($singleCore) { 'x86_64' } elseif ($selection -eq 'stock32') { 'arm64-v8a' } elseif ($selection -eq 'classic25') { 'armeabi-v7a' } else { $selection }
        & $global:AndroidLaunchPython -c 'import sys; from pathlib import Path; sys.path.insert(0,str(Path(sys.argv[1])/"scripts/tests/android")); import android_media_fixtures as fixture; fixture.archives(Path(sys.argv[2]),sys.argv[4],sys.argv[5]); fixture.media.prepare(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4],sys.argv[5])' $RepoRoot $global:AndroidLaunchMediaRepo $root $abi $profile
        if ($LASTEXITCODE) { throw 'Could not create small prepared-media fixture' }
        $emulator=switch ($abi) {
            'armeabi-v7a' { "$root/media/tools/emulator-arm.exe" }
            'arm64-v8a' { "$root/media/emulator-25.2.5/tools/emulator.exe" }
            default { "$root/media/emulator-32.1.11/emulator/emulator.exe" }
        }
        if ($profile -eq 'stock32') { $emulator="$root/media/emulator-32.1.11/emulator/emulator.exe" }
        if ($profile -eq 'classic25') { $emulator="$root/media/emulator-25.2.5/tools/emulator-arm.exe" }
        $modes=if ($profile -eq 'classic25') { 'swiftshader' } elseif ($selection -eq 'arm64-v8a') { 'on','mesa','swiftshader' } else { 'on','mesa' }
        foreach ($gpu in $modes) {
            $runName=('fixture-'+$selection+'-'+$gpu).Replace('_','-')
            [IO.File]::WriteAllText("$root/final-results.json",'old completed run')
            foreach ($busyName in @('qemu-system-armel-headless','qemu-system-aarch64-headless','qemu-system-mips64el')) {
                $global:AndroidLaunchBusyProcess=$busyName
                $before=$global:AndroidLaunchCalls.Count
                Refuse-Launch { & "$fixture/scripts/run/qt6-android-start.ps1" -Abi $abi -Gpu $gpu -OutputDirectory $root -Emulator $emulator -RunName $runName -EmulatorProfile $profile -PassThru } 'Another emulator is running'
                if ($global:AndroidLaunchCalls.Count -ne $before -or (Test-Path -LiteralPath "$root/$runName")) { throw 'Busy engine entered launch/run-data preparation' }
            }
            $global:AndroidLaunchBusyProcess=''
            $originalPath=$env:PATH
            $originalGles=@($env:ANDROID_EGL_LIB,$env:ANDROID_GLESv1_LIB,$env:ANDROID_GLESv2_LIB)
            $owned=& "$fixture/scripts/run/qt6-android-start.ps1" -Abi $abi -Gpu $gpu -OutputDirectory $root -Emulator $emulator -RunName $runName -EmulatorProfile $profile -SingleCore:$singleCore -PassThru
            if (Test-Path "$root/final-results.json") { throw 'Direct starter kept the prior aggregate PASS' }
            if ($global:AndroidLaunchCalls.Count -eq 1) {
                [IO.File]::WriteAllText("$root/final-results.json",'current active owner report')
                Refuse-Launch { & "$fixture/scripts/run/qt6-android-start.ps1" -Abi $abi -OutputDirectory $root -Emulator $emulator -RunName blocked-same } 'owned emulator still holds'
                Invoke-LaunchContender $root $emulator
                if ([IO.File]::ReadAllText("$root/final-results.json") -cne 'current active owner report') { throw 'Busy launch changed its owner report' }
                if ((Test-Path "$root/blocked-child") -or (Test-Path "$root/blocked-same")) { throw 'Busy launch created run data' }
            }
            $receipt=Get-Content -LiteralPath "$root/$runName/emulator-launch.json" -Raw | ConvertFrom-Json
            $actual=$global:AndroidLaunchCalls[$global:AndroidLaunchCalls.Count-1]
            if ($env:PATH -cne $originalPath) { throw 'Launcher leaked DLL search paths' }
            $restored=@($env:ANDROID_EGL_LIB,$env:ANDROID_GLESv1_LIB,$env:ANDROID_GLESv2_LIB)
            if (($restored -join [char]0) -cne ($originalGles -join [char]0)) { throw 'Launcher leaked GLES bindings' }
            $expectedGles=$originalGles
            if ($gpu -eq 'swiftshader') {
                $libraryDir=if ($abi -eq 'armeabi-v7a') { 'lib' } else { 'lib64' }
                $folder=Join-Path $root "media/emulator-25.2.5/tools/$libraryDir/gles_swiftshader"
                $expectedGles=@('libEGL.dll','libGLES_CM.dll','libGLESv2.dll') | ForEach-Object { Join-Path $folder $_ }
            }
            if (($actual.gles -join [char]0) -cne ($expectedGles -join [char]0)) { throw 'Wrong GLES bindings' }
            if ($profile -eq 'classic25') {
                $dlls="$(Split-Path -Parent $emulator)/lib/qt/lib;"
                if (!$actual.path.StartsWith($dlls)) { throw 'Missing 32-bit Qt dependencies for classic Tools 25' }
                $avdConfig=Get-Content "$root/$runName/avd/longreach-api21-$abi.avd/config.ini"
                if ($avdConfig -cnotcontains "image.sysdir.1=../$abi") { throw 'Wrong Tools 25 system image path' }
            }
            $expectedGpu=if ($abi -in @('x86','x86_64') -or $profile -eq 'stock32') { 'swiftshader_indirect' } else { $gpu }
            if ($receipt.emulator_profile -cne $profile -or $receipt.abi -ne $abi -or $receipt.gpu_requested -ne $gpu -or $receipt.gpu_effective -ne $expectedGpu) { throw 'Wrong GPU receipt' }
            if ([bool]$receipt.single_core -ne $singleCore) { throw 'Wrong single-core receipt' }
            if ($abi -eq 'x86_64') {
                $expectedCores=if ($singleCore) { 1 } else { 2 }
                $identity=Get-Content -Raw "$root/$runName/emulator-identity.json" | ConvertFrom-Json
                if ($identity.cpu_cores -ne $expectedCores -or $identity.cpu_model -ne 'Nehalem') { throw 'Wrong x86_64 CPU' }
            }
            $index=[Array]::IndexOf($receipt.arguments,'-gpu')
            if ($index -lt 0 -or $receipt.arguments[$index+1] -ne $expectedGpu) { throw 'Receipt differs from actual GPU arguments' }
            $quoted=@($receipt.arguments)
            if (($quoted -join [char]0) -cne ($actual.arguments -join [char]0) -or $actual.file -cne $emulator) { throw 'Receipt differs from actual process invocation' }
            if ($actual.window -ne 'Hidden') { throw 'Startup did not request a hidden process' }
            Stop-AndroidOwnedProcess $owned | Out-Null
        }
    }
    # Restore the ARM fixture lock before its independent casing check.
    & $global:AndroidLaunchPython -c 'import sys; from pathlib import Path; sys.path.insert(0,str(Path(sys.argv[1])/"scripts/tests/android")); import android_media_fixtures as fixture; fixture.archives(Path(sys.argv[2]),"armeabi-v7a"); fixture.media.prepare(Path(sys.argv[2]),Path(sys.argv[3]),"armeabi-v7a")' $RepoRoot $global:AndroidLaunchMediaRepo $root
    if ($LASTEXITCODE) { throw 'Could not prepare casing fixture' }
    $emulator="$root/media/tools/emulator-arm.exe"
    & "$fixture/scripts/run/qt6-android-start.ps1" -Abi armeabi-v7a -Gpu ON -OutputDirectory $root -Emulator $emulator -RunName 'uppercase-gpu' | Out-Null
    $receipt=Get-Content -LiteralPath "$root/uppercase-gpu/emulator-launch.json" -Raw | ConvertFrom-Json
    if ($receipt.gpu_requested -cne 'on' -or $receipt.gpu_effective -cne 'on') { throw 'GPU option casing was not normalized before launch' }
    Stop-AndroidOwnedProcess (Get-AndroidOwnedProcess "$root/uppercase-gpu") | Out-Null
    [IO.File]::WriteAllText("$root/final-results.json",'prior report before failed preparation')
    [IO.File]::Delete("$root/media/armeabi-v7a/userdata.img")
    try { & "$fixture/scripts/run/qt6-android-start.ps1" -Abi armeabi-v7a -OutputDirectory $root -Emulator $emulator -RunName failed-preparation -ErrorAction Stop | Out-Null; throw 'Expected failed preparation' }
    catch { if ($_.Exception.Message -eq 'Expected failed preparation') { throw } }
    $free=Enter-AndroidArtifactLock $root
    if (!$free) { throw 'Failed startup retained its parent lease' }
    $free.Dispose()
    if ($global:AndroidLaunchCalls.Count -ne 15) { throw 'Not all ABI/GPU combinations were exercised' }
    Write-Output 'PASS: actual API21 identity capture precedes recorded launch; default ABIs, single-core x86_64, ARM64 stock32 and both ARM SwiftShader routes'
} finally {
    if ($global:AndroidOwnedMockControls) {
        foreach ($control in $global:AndroidOwnedMockControls.Values) {
            if ($control.LeaseHandle) { $control.LeaseHandle.DangerousRelease();$control.LeaseHandle=$null }
        }
    }
    if (Test-Path -LiteralPath $fixture) {
        $resolved=(Resolve-Path -LiteralPath $fixture).Path
        if ([IO.Path]::GetDirectoryName($resolved) -ne $parent -or [IO.Path]::GetFileName($resolved) -notlike 'api21-launch-*') { throw 'Unexpected fixture cleanup path' }
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
    Remove-Variable AndroidOwnedFixture,AndroidOwnedMockControls,AndroidLaunchRepo -Scope Global -ErrorAction SilentlyContinue
    Remove-Variable AndroidLaunchBusyProcess,AndroidLaunchCalls,AndroidLaunchPython,AndroidLaunchMediaRepo -Scope Global -ErrorAction SilentlyContinue
}
