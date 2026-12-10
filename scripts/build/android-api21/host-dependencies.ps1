# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Select a host-only cached dependency image without changing existing tags.
function Invoke-AndroidHostDependencyDocker {
    param([string[]]$Arguments)
    & docker @Arguments
    if ($LASTEXITCODE -ne 0) { throw "docker exited with code $LASTEXITCODE" }
}

function Resolve-AndroidHostDependencies {
    param([Parameter(Mandatory)][string]$Reference,[Parameter(Mandatory)][string]$CompilerImage)
    $compiler=(Invoke-AndroidHostDependencyDocker @('image','inspect','--format','{{json .}}',$CompilerImage)) | ConvertFrom-Json
    $provider=(Invoke-AndroidHostDependencyDocker @('image','inspect','--format','{{json .}}',$Reference)) | ConvertFrom-Json
    if ($compiler.Os -ne 'linux' -or $compiler.Architecture -ne 'amd64' -or
            $compiler.Config.Labels.'org.openkaryon.longreach-qt.role' -ne 'android-llvm-tools' -or
            $compiler.Config.Labels.'org.openkaryon.longreach-qt.llvm' -ne '21.1.8') {
        throw 'Cached host dependencies require the existing LLVM21 Android tools image'
    }
    if ($provider.Os -ne 'linux' -or $provider.Architecture -ne 'amd64' -or
            $provider.Config.Labels.'org.openkaryon.longreach-qt.platform' -or
            $provider.Config.Labels.'org.openkaryon.longreach-qt.role' -eq 'android-sdk') {
        throw 'Select Linux amd64 host dependencies, not an installed target SDK'
    }
    if ($compiler.Id -cnotmatch '^sha256:[0-9a-f]{64}$' -or $provider.Id -cnotmatch '^sha256:[0-9a-f]{64}$' -or
            !$compiler.RootFS.Layers -or !$provider.RootFS.Layers) {
        throw 'Missing immutable host image identity or root filesystem layers'
    }
    $prefix=@($compiler.RootFS.Layers);$layers=@($provider.RootFS.Layers)
    if ($layers.Count -lt $prefix.Count) { throw 'Host dependencies do not extend the compiler image' }
    for ($index=0;$index -lt $prefix.Count;$index++) {
        if ($layers[$index] -cne $prefix[$index]) { throw 'Host dependencies use a different compiler root filesystem' }
    }
    # Dockerfile FROM uses this local, content-specific name. Preserve it as a
    # replayable input; never retag the user's compiler/provider reference.
    $buildReference='longreach-android-host-dependencies-input:sha256-'+$provider.Id.Substring(7)
    $present=Invoke-AndroidHostDependencyDocker @('image','ls','--quiet','--filter',"reference=$buildReference")
    if (!$present) { Invoke-AndroidHostDependencyDocker @('image','tag',$provider.Id,$buildReference) | Out-Null }
    $actual=Invoke-AndroidHostDependencyDocker @('image','inspect','--format','{{.Id}}',$buildReference)
    if ($actual -cne $provider.Id) { throw 'Content-specific dependency reference already names another image' }
    [pscustomobject]@{RequestedReference=$Reference;ImageId=$provider.Id;BuildReference=$buildReference;
        CompilerReference=$CompilerImage;CompilerImageId=$compiler.Id;RootFSLayers=$layers}
}

function Assert-AndroidHostDependencyBindings {
    param([Parameter(Mandatory)]$Inputs)
    foreach($binding in @(@($Inputs.BuildReference,$Inputs.ImageId),@($Inputs.CompilerReference,$Inputs.CompilerImageId))) {
        $actual=Invoke-AndroidHostDependencyDocker @('image','inspect','--format','{{.Id}}',$binding[0])
        if ($actual -cne $binding[1]) { throw "Host image reference changed during SDK operation: $($binding[0])" }
    }
}
