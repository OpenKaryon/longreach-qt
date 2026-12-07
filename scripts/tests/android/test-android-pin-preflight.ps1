# SPDX-License-Identifier: GPL-3.0-or-later
# CI regression: reject at the pinned-input boundary before any direct launch.
param([string]$RepoRoot=(Resolve-Path "$PSScriptRoot/../../..").Path)
$ErrorActionPreference='Stop'
. "$RepoRoot/scripts/run/android/android-process-exit.ps1"
. "$RepoRoot/scripts/run/android/android-owned-process.ps1"
$script:PreflightCalls=0
function Assert-AndroidPinnedAdb([string]$Adb) {
    $script:PreflightCalls++
    throw 'Recorded pin preflight rejection'
}
function Start-Process { throw 'Preflight unexpectedly reached process creation' }
function Get-AndroidOwnedProcess { throw 'Preflight unexpectedly reached owned capture setup' }
foreach ($action in @(
    { Invoke-AndroidExitQuery -Adb 'unselected.exe' -Serial emulator-5582 -Command @('shell','ps') -Directory 'unused' -Name query },
    { Start-AndroidOwnedLogCapture -Directory 'unused' -Adb 'unselected.exe' -Serial emulator-5582 -RemoteFile '/data/local/unused.log' }
)) {
    $caught=$null
    try { & $action } catch { $caught=$_.Exception.Message }
    if ($caught -cne 'Recorded pin preflight rejection') { throw "Direct ADB path bypassed input preflight: $caught" }
}
if ($script:PreflightCalls -ne 2) { throw 'A direct ADB path skipped its preflight' }
Write-Output 'PASS: direct exit query and owned log capture reject before their launch/setup boundaries'
