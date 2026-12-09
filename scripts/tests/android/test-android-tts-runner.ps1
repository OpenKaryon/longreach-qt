# SPDX-License-Identifier: GPL-3.0-or-later
<# Execute the real TTS validation branch with transcript fixtures, no guest. #>
param([string]$RepoRoot=(Resolve-Path "$PSScriptRoot/../../..").Path)
$ErrorActionPreference='Stop'
$realPython=(Get-Command python).Source
$temporaryRoot=[IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetFullPath([IO.Path]::GetTempPath()))
$fixture=Join-Path $temporaryRoot ('tts runner '+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $fixture | Out-Null
try {
    $tokens=$null;$parseErrors=$null
    $ast=[Management.Automation.Language.Parser]::ParseFile("$RepoRoot/scripts/run/android-api21-suite.ps1",[ref]$tokens,[ref]$parseErrors)
    if($parseErrors){throw 'Runner parse failed'}
    $branches=@(foreach($node in $ast.FindAll({param($n) $n -is [Management.Automation.Language.IfStatementAst]},$true)) {
        foreach($clause in $node.Clauses) {
            if($clause.Item1.Extent.Text -ceq '$SpeechBehavior' -and $clause.Item2.Extent.Text.Contains('require-android-tts.py')) {$clause.Item2}
        }
    })
    if($branches.Count -ne 1){throw 'Expected one production TTS validation branch'}
    $text=$branches[0].Extent.Text
    $branch=[scriptblock]::Create($text.Substring(1,$text.Length-2))
    $code=@'
import sys
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1])/'scripts/tests/android'))
from test_android_tts_protocol import fixture,boundary_fixture
root=Path(sys.argv[2])
(root/'legacy.txt').write_text(fixture(),encoding='utf-8')
(root/'v2.txt').write_text(fixture()+boundary_fixture(),encoding='utf-8')
'@
    & $realPython -c $code $RepoRoot $fixture
    if($LASTEXITCODE){throw 'Could not create transcript fixtures'}
    function Get-AndroidVerifiedHash($Path,$Expected) {
        if((Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() -cne $Expected){throw 'Transcript changed'}
    }
    $repo=$RepoRoot
    foreach($QtMajor in 5,6) { foreach($format in 'legacy','v2') {
        $stdout=Join-Path $fixture "$format.txt"
        $stdoutSha=(Get-FileHash -LiteralPath $stdout -Algorithm SHA256).Hash.ToLowerInvariant()
        $failed=$false
        try { & $branch | Out-Null } catch {
            if($_.Exception.Message -cne 'TTS behavior observations failed'){throw}
            $failed=$true
        }
        if($failed -ne ($QtMajor -eq 6 -and $format -eq 'legacy')){throw "Unexpected Qt$QtMajor/$format acceptance"}
    } }
    Write-Output 'PASS: new Qt6 TTS runs require both input boundaries; Qt5 transcripts retain their protocol'
} finally {
    $absolute=[IO.Path]::GetFullPath($fixture)
    if([IO.Path]::GetDirectoryName($absolute) -ne $temporaryRoot){throw 'Unexpected fixture cleanup path'}
    Remove-Item -LiteralPath $absolute -Recurse -Force
}
