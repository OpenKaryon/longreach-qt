# SPDX-License-Identifier: GPL-3.0-or-later

# API21 logd can retain records across -c. Scope every check to a unique
# marker written after install/reset and before this application launch.
function Get-AndroidApi21CaseLog {
    param([Parameter(Mandatory)][AllowEmptyCollection()][AllowEmptyString()][string[]]$RawLog,
          [Parameter(Mandatory)][string]$Marker)
    if ($Marker -notmatch '^BEGIN-[0-9a-f]{32}$') { throw 'Invalid Android case log marker' }
    $pattern = '^[VDIWEF]/LongreachCase\s*\(\s*\d+\):\s*' + [regex]::Escape($Marker) + '\s*$'
    $indices = @(for ($index = 0; $index -lt $RawLog.Count; $index++) {
        if ($RawLog[$index] -match $pattern) { $index }
    })
    if ($indices.Count -ne 1) { throw 'Expected exactly one current Android case log marker' }
    $RawLog | Select-Object -Skip ($indices[0] + 1)
}

# Keep the launch marker resident during verbose emugl QML rendering. This is
# a fresh, task-owned API21 guest; change only main log storage, not filtering,
# renderer behavior, application timeouts or the strict unique-marker checks.
function Initialize-AndroidApi21MainLog {
    param([Parameter(Mandatory)][string]$RunDirectory)
    $before=@(Invoke-Adb @('logcat','-b','main','-g'))
    $before | Set-Content -LiteralPath "$RunDirectory/logcat-main-before.txt"
    $resize=@(Invoke-Adb @('logcat','-b','main','-G','16M'))
    # Successful logcat -G normally has no stdout; preserve an actual empty file.
    [IO.File]::WriteAllLines("$RunDirectory/logcat-main-resize.txt",[string[]]$resize,[Text.UTF8Encoding]::new($false))
    $after=@(Invoke-Adb @('logcat','-b','main','-g'))
    $after | Set-Content -LiteralPath "$RunDirectory/logcat-main-after.txt"
    # Android5.0.2 logcat prints powers-of-1024 sizes as Kb/Mb, where b means
    # bytes. Require the exact requested capacity, independently of set exit0.
    $sizes=@($after | Where-Object {$_ -cmatch '^main: ring buffer is ([0-9]+)([KM]?)b \('})
    if ($sizes.Count -ne 1) { throw 'Missing unique API21 main log capacity readback' }
    $match=[regex]::Match($sizes[0],'^main: ring buffer is ([0-9]+)([KM]?)b \(')
    $capacity=[long]$match.Groups[1].Value
    if ($match.Groups[2].Value -ceq 'K') {$capacity*=1024}
    if ($match.Groups[2].Value -ceq 'M') {$capacity*=1024*1024}
    if ($capacity -ne 16*1024*1024) { throw 'API21 main log capacity differs from requested16MiB' }
    @{schema_version=1;buffer='main';requested_bytes=16*1024*1024;observed_bytes=$capacity;
      before_sha256=(Get-FileHash -LiteralPath "$RunDirectory/logcat-main-before.txt").Hash.ToLowerInvariant();
      resize_sha256=(Get-FileHash -LiteralPath "$RunDirectory/logcat-main-resize.txt").Hash.ToLowerInvariant();
      after_sha256=(Get-FileHash -LiteralPath "$RunDirectory/logcat-main-after.txt").Hash.ToLowerInvariant()} |
        ConvertTo-Json | Set-Content -LiteralPath "$RunDirectory/logcat-main-capacity.json"
}
