# SPDX-License-Identifier: GPL-3.0-or-later
param([string]$RepoRoot=(Resolve-Path "$PSScriptRoot/../../..").Path)
$ErrorActionPreference='Stop'
. "$RepoRoot/scripts/build/qt5-android/package-example-policy.ps1"
$parent=(New-Item -ItemType Directory -Force "$RepoRoot/build/fixtures").FullName
$root=(New-Item -ItemType Directory (Join-Path $parent ('imageformats-'+[guid]::NewGuid()))).FullName
try {
    function docker { throw 'Unexpected Docker invocation' }
    function python { throw 'Unexpected Python invocation' }
    foreach ($qt in 4,5,6) {
        foreach ($mode in 'sdk','examples','test','package') {
            $abi=if ($mode -eq 'package') { 'x86' } else { 'x86_64' }
            $expected=if ($mode -eq 'package') { 'requires a 64-bit API21 profile' } else { 'applies only to -Mode package' }
            try {
                & "$RepoRoot/scripts/build/qt$qt-android.ps1" -Mode $mode -Abi $abi -TargetSdk24 -OutputDirectory $root
                throw 'Expected incompatible target SDK option to be refused'
            } catch {
                if ($_.Exception.Message -notlike "*$expected*") { throw }
            }
        }
    }
    foreach($name in @('libplugins_imageformats_qgif_x86.so','libplugins_imageformats_qjpeg_x86.so',
                      'libplugins_imageformats_qsvg_x86.so','libplugins_imageformats_qico_x86.so',
                      'libplugins_imageformats_qico_arm64-v8a.so','libQt5Gui_x86.so')) {
        [IO.File]::WriteAllText((Join-Path $root $name),'fixture')
    }
    Select-AndroidImageFormats $root x86 @()
    if(@(Get-ChildItem $root).Count -ne 6){throw 'Default selection removed a plugin'}
    Select-AndroidImageFormats $root x86 @('gif','jpeg','svg')
    if(@(Get-ChildItem $root).Count -ne 5 -or (Test-Path "$root/libplugins_imageformats_qico_x86.so")){throw 'Incorrect image-plugin selection'}
    if(!(Test-Path "$root/libQt5Gui_x86.so") -or !(Test-Path "$root/libplugins_imageformats_qsvg_x86.so")){throw 'Required library removed'}
    $metadata=Get-AndroidExampleMetadata qt-selftest
    if($metadata -notmatch 'android.app.background_running' -or $metadata -notmatch 'android:value="true"'){throw 'Headless selftest has no background event loop policy'}
    if(Get-AndroidExampleMetadata quick-qml-gallery){throw 'GUI example lifecycle was changed'}
    Write-Output 'PASS: image-plugin selection, headless selftest event loop and unchanged GUI lifecycle'
    . "$RepoRoot/scripts/build/android-api21/artifact-lock.ps1"
    foreach ($qt in 4,5,6) {
        $apk = switch ($qt) { 4 { 'painting.apk' } 5 { 'apk/extended/qt-selftest.apk' } 6 { 'apk/qt-selftest.apk' } }
        foreach ($relative in 'final-results.json','screenshots.json','apk-manifest.json',$apk) {
            $copy = (New-Item -ItemType Directory -Path "$root/qt$qt-$([guid]::NewGuid())").FullName
            $file = Join-Path $copy $relative
            New-Item -ItemType Directory -Force (Split-Path -Parent $file) | Out-Null
            [IO.File]::WriteAllText($file,'original')
            try {
                & "$RepoRoot/scripts/build/qt$qt-android.ps1" -Mode package -Abi x86_64 -TargetSdk24 -OutputDirectory $copy -AndroidSdk $root
                throw 'Expected existing packages and results to be protected'
            } catch {
                if ($_.Exception.Message -notlike '*Existing Android package or result*') { throw }
            }
            if ([IO.File]::ReadAllText($file) -cne 'original') { throw "Changed $relative" }
        }
    }
    $fresh = (New-Item -ItemType Directory -Path "$root/unused").FullName
    Clear-AndroidResultAggregates $fresh -PreserveExisting
    [IO.File]::WriteAllText("$fresh/final-results.json",'old')
    Clear-AndroidResultAggregates $fresh
    if (Test-Path -LiteralPath "$fresh/final-results.json") { throw 'Default packaging retained stale results' }
    Write-Output 'PASS: alternate target protects existing APKs and reports for Qt4, Qt5 and Qt6'
} finally {
    $resolved=(Resolve-Path $root).Path
    if([IO.Path]::GetDirectoryName($resolved) -ne $parent){throw 'Unexpected fixture cleanup path'}
    Remove-Item -LiteralPath $resolved -Recurse -Force
}
