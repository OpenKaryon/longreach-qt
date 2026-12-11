#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 OpenKaryon
# Shared target selection; the default remains the existing i386 Simulator.
export IOS_TARGET_PLATFORM=${IOS_TARGET_PLATFORM:-simulator}
export IOS_SDK_VERSION=${IOS_SDK_VERSION:-4.3}
case "$IOS_TARGET_PLATFORM" in
    simulator)
        export IOS_TARGET_ARCH=${IOS_TARGET_ARCH:-i386}
        test "$IOS_TARGET_ARCH" = i386
        export IOS_SDK_NAME=iPhoneSimulator
        export IOS_TARGET_TRIPLE=i386-apple-ios${IOS_SDK_VERSION}-simulator
        export IOS_QT4_SPEC=macx-iossimulator-longreach-llvm ;;
    device)
        export IOS_TARGET_ARCH=${IOS_TARGET_ARCH:-armv7}
        case "$IOS_TARGET_ARCH" in armv6|armv7) ;; *) return 2;; esac
        export IOS_SDK_NAME=iPhoneOS
        export IOS_TARGET_TRIPLE=${IOS_TARGET_ARCH}-apple-ios${IOS_SDK_VERSION}
        export IOS_QT4_SPEC=macx-iosdevice-longreach-llvm ;;
    *) return 2 ;;
esac
