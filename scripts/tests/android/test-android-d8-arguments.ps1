# SPDX-License-Identifier: GPL-3.0-or-later
param([string]$RepoRoot=(Resolve-Path "$PSScriptRoot/../../..").Path)
$ErrorActionPreference='Stop'
. "$RepoRoot/scripts/build/android-api21/packaging-host.ps1"
$temporaryRoot=[IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath([IO.Path]::GetTempPath()))
$root=Join-Path $temporaryRoot ('d8 arguments Юникод '+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $root | Out-Null
try {
    $script:expectedArguments=@('--min-api','10','--lib',(Join-Path $root 'android jar.jar'),'--output',$root)
    $script:expectedArguments+=@(0..999 | ForEach-Object { Join-Path $root "classes with spaces/Inventory$_.class" })
    if(($script:expectedArguments -join ' ').Length -le 8191){throw 'Fixture must exceed the Windows batch argument limit'}
    $script:observedInvocation=$false
    function Invoke-AndroidPackagingTool([string]$Program,[string[]]$Arguments) {
        if($Program -cne 'fixture-d8' -or $Arguments.Count -ne 1 -or !$Arguments[0].StartsWith('@')) {
            throw 'D8 must receive one argument-file reference, not an expanded class list'
        }
        $argumentFile=$Arguments[0].Substring(1)
        $actual=[IO.File]::ReadAllLines($argumentFile,[Text.UTF8Encoding]::new($false,$true))
        if(($actual -join "`0") -cne ($script:expectedArguments -join "`0")) {
            throw 'Argument inventory order, Unicode or spaces changed'
        }
        $script:observedInvocation=$true
    }
    Invoke-AndroidPackagingD8 fixture-d8 $script:expectedArguments $root
    if(!$script:observedInvocation){throw 'D8 was not invoked'}
    if(@(Get-ChildItem -LiteralPath $root -Filter 'd8-*.args').Count){throw 'Temporary D8 arguments were not removed'}
    Write-Output 'PASS: long D8 argument inventories preserve order, Unicode and spaces through one argument-file reference'
} finally {
    $absolute=[IO.Path]::GetFullPath($root)
    if([IO.Path]::GetDirectoryName($absolute) -ne $temporaryRoot){throw 'Unexpected fixture cleanup path'}
    Remove-Item -LiteralPath $absolute -Recurse -Force
}
