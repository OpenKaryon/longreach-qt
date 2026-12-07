# SPDX-License-Identifier: GPL-3.0-or-later
param([string]$RepoRoot=(Resolve-Path "$PSScriptRoot/../../..").Path)
$ErrorActionPreference='Stop'
$parent=[IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath([IO.Path]::GetTempPath()))
$fixture=Join-Path $parent ('qt6-package-fixture-'+[guid]::NewGuid().ToString('N'))
$oldMode=$env:LONGREACH_PACKAGE_FIXTURE_MODE
$oldReport=$env:LONGREACH_PACKAGE_FIXTURE_REPORT
try {
    New-Item -ItemType Directory -Path "$fixture/build/qt6-android", "$fixture/build/android-api21", "$fixture/sdk", "$fixture/apk" -Force | Out-Null
    Copy-Item -LiteralPath "$RepoRoot/scripts/build/qt6-android/package.ps1" -Destination "$fixture/build/qt6-android/package.ps1"
    @'
function Initialize-AndroidExamplesKey {
    [IO.File]::WriteAllText($env:LONGREACH_PACKAGE_FIXTURE_REPORT, $work)
    if ($env:LONGREACH_PACKAGE_FIXTURE_MODE -eq 'key') { throw 'fixture: signing-key initialization failed' }
    if ($env:LONGREACH_PACKAGE_FIXTURE_MODE -eq 'missing') {
        $absolute=[IO.Path]::GetFullPath($work)
        $temporary=[IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath([IO.Path]::GetTempPath()))
        if ([IO.Path]::GetDirectoryName($absolute) -ne $temporary -or [IO.Path]::GetFileName($absolute) -notlike 'lqt6-*') { throw 'Unexpected fixture staging path' }
        Remove-Item -LiteralPath $absolute -Recurse -Force
        throw 'fixture: staging directory removed by tool'
    }
    return 'unused-fixture-key'
}
function Save-AndroidApkHistory { throw 'fixture: APK history copy failed' }
'@ | Set-Content -LiteralPath "$fixture/build/android-api21/packaging-host.ps1"
    Set-Content -LiteralPath "$fixture/libfixture_x86.so", "$fixture/invalid.so", "$fixture/libc++_shared.so", "$fixture/apk/fixture.apk" -Value 'functional fixture'
    $env:LONGREACH_PACKAGE_FIXTURE_REPORT="$fixture/staging-path.txt"
    foreach ($mode in @('key','name','history','missing')) {
        $env:LONGREACH_PACKAGE_FIXTURE_MODE=$mode
        $native=if ($mode -eq 'name') { "$fixture/invalid.so" } else { "$fixture/libfixture_x86.so" }
        $expected=switch ($mode) {
            key { 'fixture: signing-key initialization failed' }
            name { 'Expected lib<application>_x86.so.' }
            history { 'fixture: APK history copy failed' }
            missing { 'fixture: staging directory removed by tool' }
        }
        $caught=$null
        try {
            & "$fixture/build/qt6-android/package.ps1" -Abi x86 -QtSdk "$fixture/sdk" -NativeLibrary $native -RuntimeLibrary "$fixture/libc++_shared.so" -OutputDirectory "$fixture/apk" -AndroidSdk "$fixture/sdk" -JavaTools @{javac='unused'}
        } catch { $caught=$_.Exception.Message }
        if ($caught -cne $expected) { throw "Original failure lost for ${mode}: $caught" }
        $staging=Get-Content -LiteralPath "$fixture/staging-path.txt" -Raw
        if ([IO.Path]::GetDirectoryName([IO.Path]::GetFullPath($staging)) -ne $parent) { throw 'Unexpected staging witness' }
        if (Test-Path -LiteralPath $staging) { throw "Leaked Qt6 staging directory after $mode" }
    }
    Write-Output 'PASS: Qt6 staging cleanup preserves key, name, history and missing-directory failures'
} finally {
    $env:LONGREACH_PACKAGE_FIXTURE_MODE=$oldMode
    $env:LONGREACH_PACKAGE_FIXTURE_REPORT=$oldReport
    $absolute=[IO.Path]::GetFullPath($fixture)
    if ([IO.Path]::GetDirectoryName($absolute) -ne $parent) { throw 'Unexpected fixture cleanup path' }
    if (Test-Path -LiteralPath $absolute) { Remove-Item -LiteralPath $absolute -Recurse -Force }
}
