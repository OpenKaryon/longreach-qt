# SPDX-License-Identifier: GPL-3.0-or-later
# Ordinary positive log-capacity/readback behavior only; no preflight rejection tests.
param([string]$RepoRoot=(Resolve-Path "$PSScriptRoot/../../..").Path)
$ErrorActionPreference='Stop'
. "$RepoRoot/scripts/run/android/android-api21-log.ps1"
$temporaryRoot=[IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath([IO.Path]::GetTempPath()))
$fixture=Join-Path $temporaryRoot ('longreach-api21-log-'+[guid]::NewGuid().ToString('N'))
$global:Api21LogFixtureCalls=[Collections.Generic.List[object]]::new()
$global:Api21LogFixtureCapacity='256Kb'
function Invoke-Adb {
    param([string[]]$Arguments)
    $global:Api21LogFixtureCalls.Add(@($Arguments))
    if($Arguments -ccontains '-G') {
        if(($Arguments -join ' ') -cne 'logcat -b main -G 16M'){throw 'Changed buffer/filter setup command'}
        $global:Api21LogFixtureCapacity='16Mb';return
    }
    if(($Arguments -join ' ') -cne 'logcat -b main -g'){throw 'Changed main log readback command'}
    return "main: ring buffer is $global:Api21LogFixtureCapacity (0b consumed), max entry is 5120b, max payload is 4076b"
}
try {
    New-Item -ItemType Directory $fixture | Out-Null
    Initialize-AndroidApi21MainLog -RunDirectory $fixture
    $record=Get-Content -LiteralPath "$fixture/logcat-main-capacity.json" -Raw|ConvertFrom-Json
    if($record.requested_bytes -ne 16777216 -or $record.observed_bytes -ne 16777216 -or
       $record.buffer -cne 'main' -or $global:Api21LogFixtureCalls.Count -ne 3){throw 'Lost observed capacity or command order'}
    foreach($part in 'before','resize','after') {
        $actual=(Get-FileHash -LiteralPath "$fixture/logcat-main-$part.txt").Hash.ToLowerInvariant()
        if($record.($part+'_sha256') -cne $actual){throw 'Log-capacity receipt lost actual stdout bytes'}
    }
    $marker='BEGIN-'+('a'*32)
    $scoped=@(Get-AndroidApi21CaseLog -RawLog @('I/noise( 1): earlier',"I/LongreachCase( 2): $marker",'E/emuglGLESv2_enc( 3): driver noise','I/ActivityManager( 1): current') -Marker $marker)
    if($scoped.Count -ne 2 -or $scoped[0] -notlike 'E/emuglGLESv2_enc*'){throw 'Strict case scoping discarded driver diagnostics'}
    Write-Output 'API21 main capacity/readback and unchanged strict case scope: PASS'
} finally {
    $resolved=[IO.Path]::GetFullPath($fixture)
    if(![IO.Path]::GetDirectoryName($resolved).Equals($temporaryRoot,[StringComparison]::OrdinalIgnoreCase) -or
       ![IO.Path]::GetFileName($resolved).StartsWith('longreach-api21-log-')){throw 'Unexpected fixture cleanup path'}
    if(Test-Path -LiteralPath $resolved){Remove-Item -LiteralPath $resolved -Recurse -Force}
}
