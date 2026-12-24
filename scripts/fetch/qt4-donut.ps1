# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Only SDK inputs. Emulator tools are staged separately for guest tests.
$ErrorActionPreference = 'Stop'
$repo = (Resolve-Path "$PSScriptRoot/../..").Path
$output = Join-Path $repo 'downloads/android-donut'
$shared = Get-Content -Raw "$PSScriptRoot/locks/qt4-android-api21-inputs.json" | ConvertFrom-Json
foreach ($source in $shared.shared_sources) {
    & python "$PSScriptRoot/fetch.py" $source.url "$repo/downloads/$($source.file)" $source.sha256
    if ($LASTEXITCODE) { throw "Cannot fetch $($source.file)" }
}
& python "$PSScriptRoot/fetch.py" 'https://dl.google.com/android/repository/android-1.6_r03-linux.zip' `
    "$output/android-1.6_r03-linux.zip" 'a8c4e3b32269c6b04c2adeabd112fce42f292dab1a40ef3b08ea7d4212be0df4'
if ($LASTEXITCODE) { throw 'Cannot fetch the Android 1.6 platform' }
# Git tree 63b9746394b64b2ba8d2ec044a5a5b64b137b15c
& python "$PSScriptRoot/aosp.py" `
    'https://android.googlesource.com/platform/prebuilt/+archive/968372cd8fffab51ff89c6b3cb40bc74ede24cb9/ndk/android-ndk-r7/platforms/android-4/arch-arm.tar.gz' `
    "$output/aosp-ndk-r7-api4-arm.tar.gz" 'c06bf8a243d95ca62db5d599c0d68b817459f31ae8b70889c48fa18c6152f847'
if ($LASTEXITCODE) { throw 'Cannot prepare the API4 sysroot' }
