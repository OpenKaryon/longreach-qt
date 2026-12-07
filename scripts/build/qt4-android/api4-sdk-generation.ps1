# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Called under the artifact-root lease. Preserve each attempt and old metadata.
$script:Api4SdkGenerationFiles=@('sdk-manifest.json','sdk-qmake-query.txt','sdk-source-inputs.json','sdk-generation.json','sdk-image-id.txt')

function Assert-Api4SdkImage($Image) {
    $labels=$Image.Config.Labels
    if ($Image.Id -notmatch '^sha256:[0-9a-f]{64}$' -or $Image.Os -ne 'linux' -or $Image.Architecture -ne 'amd64' -or
        $labels.'org.openkaryon.longreach-qt.version' -ne '4.8.7' -or
        $labels.'org.openkaryon.longreach-qt.compiler' -ne 'LLVM 21.1.8' -or
        $labels.'org.openkaryon.longreach-qt.platform' -ne 'android-donut-armeabi' -or
        $labels.'org.openkaryon.longreach-qt.android-api' -ne '4') {
        throw 'The built image is not the installed Qt4 API4 armeabi SDK'
    }
}

function Test-Api4SdkReusable([string]$Root,[string]$Snapshot,[string]$SdkImage) {
    if (Test-Path -LiteralPath "$Root/api4-sdk-in-progress.json") { return $false }
    if (@($script:Api4SdkGenerationFiles | Where-Object { !(Test-Path -LiteralPath (Join-Path $Root $_) -PathType Leaf) }).Count) {
        return $false
    }
    try {
        $image=(Invoke-DonutCommand docker @('image','inspect','--format','{{json .}}',$SdkImage)) | ConvertFrom-Json
        Assert-Api4SdkImage $image
        # Verify the original completed receipts and their hashes, then bind
        # the producer to current SDK recipe/archive inputs. A new Git HEAD or
        # a client-only change must not rewrite a producer's original identity.
        Invoke-DonutCommand python @("$PSScriptRoot/api4-sdk.py",'check-generation','--root',$Root,
            '--sdk-image-id',$image.Id,'--snapshot',$Snapshot) | Out-Null
        return $true
    } catch {
        Write-Verbose "API4 SDK cannot be reused; preserving it before a new attempt: $_"
        return $false
    }
}

function Publish-Api4SdkGeneration([string]$Root,[string]$Attempt) {
    foreach ($name in $script:Api4SdkGenerationFiles) {
        if (!(Test-Path -LiteralPath (Join-Path $Attempt $name) -PathType Leaf)) {
            throw "Incomplete API4 SDK attempt: $name"
        }
    }
    $previous=(New-Item -ItemType Directory -Path (Join-Path $Attempt 'previous')).FullName
    foreach ($name in @($script:Api4SdkGenerationFiles)+@('api4-sdk-in-progress.json')) {
        $path=Join-Path $Root $name
        if (Test-Path -LiteralPath $path) { Copy-Item -LiteralPath $path -Destination (Join-Path $previous $name) }
    }
    # A partial publication must block clients. The next SDK invocation can
    # recover by publishing a complete attempt; old attempts remain untouched.
    $pending=Join-Path $Root 'api4-sdk-in-progress.json'
    [IO.File]::WriteAllText($pending,(@{schema_version=1;status='publishing';attempt=$Attempt}|ConvertTo-Json),[Text.UTF8Encoding]::new($false))
    foreach ($name in $script:Api4SdkGenerationFiles) {
        $source=Join-Path $Attempt $name
        $target=Join-Path $Root $name
        $temporary=Join-Path $Root ('.'+$name+'.'+[guid]::NewGuid().ToString('N')+'.tmp')
        [IO.File]::Copy($source,$temporary,$false)
        if ((Get-FileHash -LiteralPath $temporary -Algorithm SHA256).Hash -cne (Get-FileHash -LiteralPath $source -Algorithm SHA256).Hash) {
            throw "API4 SDK publication bytes differ: $name"
        }
        [IO.File]::Move($temporary,$target,$true)
    }
    [IO.File]::Delete($pending)
}
