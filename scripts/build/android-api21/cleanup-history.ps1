# SPDX-License-Identifier: GPL-3.0-or-later
param([Parameter(Mandatory)][string]$OutputDirectory,
      [ValidateRange(0,1000)][int]$Keep=2, [switch]$Apply,
      [ValidateSet('x86','x86_64','arm64-v8a')][string]$Qt4CacheAbi,
      [string]$ToolsImage='longreach-qt4-android-donut:llvm21')
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath $OutputDirectory).Path
if (!(Test-Path -LiteralPath "$root/sdk-image-id.txt") -or !(Test-Path -LiteralPath "$root/examples-manifest.json")) {
    throw 'Select an existing Android SDK/client artifact root'
}
. "$PSScriptRoot/artifact-lock.ps1"
$lease=Enter-AndroidArtifactLock $root
try {
    if (!$Qt4CacheAbi) {
        $options=@('--root',$root,'--kind','apk','--keep',[string]$Keep,'--lease-held')
        if ($Apply) { $options+='--apply' }
        & python "$PSScriptRoot/cleanup-history.py" @options
        if ($LASTEXITCODE) { throw 'APK history cleanup failed' }
    } else {
        $image=@(& docker image inspect --format '{{json .}}' $ToolsImage) | ConvertFrom-Json
        if ($LASTEXITCODE -or $image.Os -ne 'linux' -or $image.Architecture -ne 'amd64' -or
            $image.Config.Labels.'org.openkaryon.longreach-qt.role' -ne 'android-llvm-tools' -or
            $image.Config.Labels.'org.openkaryon.longreach-qt.platform') { throw 'Select the existing Android LLVM host-tools image' }
        $reference='longreach-history-tools-input:sha256-'+$image.Id.Substring(7)
        & docker tag $image.Id $reference
        if ($LASTEXITCODE) { throw 'Cannot bind history tools input' }
        $context=Join-Path ([IO.Path]::GetTempPath()) ('longreach-history-'+[guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $context | Out-Null
        try {
            Copy-Item -LiteralPath "$PSScriptRoot/cleanup-history.py" -Destination "$context/cleanup-history.py"
            $applyFlag=if ($Apply) { '--apply' } else { '' }
            # The SDK uses the same cache ID with sharing=locked. Maintenance
            # waits for a producer to release it; the cache volume is retained.
            $recipe="FROM $reference`nCOPY cleanup-history.py /cleanup-history.py`nRUN --network=none --mount=type=cache,id=qt4-android-$Qt4CacheAbi-sdk,target=/work,sharing=locked python3 /cleanup-history.py --root /work --kind legacy --keep $Keep --lease-held $applyFlag`n"
            [IO.File]::WriteAllText("$context/Dockerfile",$recipe,[Text.UTF8Encoding]::new($false))
            & docker build --platform linux/amd64 --no-cache --progress plain $context
            if ($LASTEXITCODE) { throw 'Qt4 legacy history cleanup failed' }
        } finally {
            $resolved=[IO.Path]::GetFullPath($context)
            if ([IO.Path]::GetDirectoryName($resolved) -ne [IO.Path]::TrimEndingDirectorySeparator([IO.Path]::GetTempPath()) -or
                [IO.Path]::GetFileName($resolved) -notlike 'longreach-history-*') { throw 'Unexpected maintenance context path' }
            Remove-Item -LiteralPath $resolved -Recurse -Force
        }
    }
} finally { $lease.Dispose() }
